# -*- coding: utf-8 -*-
"""
MVC Presentation Layer: Master Game Controller (Full Upgraded Edition)
"""

import pygame
import math
from typing import Optional, Tuple, List, Dict, Any, Iterable
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import (
    SCREEN_WIDTH, SCREEN_HEIGHT,
    GRID_ROWS, GRID_COLS, CELL_SIZE, GRID_MARGIN_X, GRID_MARGIN_Y,
    TRAY_Y, TRAY_SLOT_W, TRAY_SLOT_H, TRAY_GAP,
    COLOR_GOLD_RICE, COLOR_RED_GAC, COLOR_BAMBOO_GREEN,
    COLOR_CREAM_WHITE, COLOR_AMBER_ORANGE,
    EquipmentKind, I18N
)
from microservices.gateway_orchestrator import GatewayOrchestrator, ServiceUnavailableError
from microservices.battle_engine_service.swap_validator import SwapValidator
from mvc.models.view_models import ScreenState, FloatingText, Particle
from mvc.views.renderer_5tiers import InGame5TierRenderer, tray_slot_rect, SKILL_ORDER
from mvc.views.menu_views import MainMenuView, ActSelectView, SettingsModalView, RunHistoryModalView
from mvc.views.tutorial_overlay import TutorialOverlay
from mvc.views.story_view import StoryView
from mvc.views.ui_components import AssetManager, Button, FontManager


class GameController:
    def __init__(
        self,
        surface: pygame.Surface,
        base_dir: Optional[str] = None,
        seed: Optional[int] = None,
        disabled_services: Optional[Iterable[str]] = None
    ):
        self.surface = surface
        if seed is not None:
            import random
            random.seed(seed)
            print(f"[SEED] GameController: Da khoa Hat Ngau Nhien Co Dinh (Fixed Seed) = {seed}")
        self.gateway = GatewayOrchestrator(base_dir=base_dir, disabled_services=disabled_services)
        self.asset_mgr = AssetManager(base_dir=base_dir)
        self.service_alert_text: str = ""
        self.service_alert_timer: float = 0.0

        # User configuration settings
        settings_data = self.gateway.get_settings()
        self.current_lang = settings_data.get("settings", {}).get("language", "vi")
        self.gateway.set_language(self.current_lang)
        self._apply_window_caption()
        bgm_vol = settings_data.get("settings", {}).get("bgm_volume", 0.8)
        sfx_vol = settings_data.get("settings", {}).get("sfx_volume", 1.0)
        self.asset_mgr.set_bgm_volume(bgm_vol)
        self.asset_mgr.set_sfx_volume(sfx_vol)
        self.asset_mgr.play_bgm()

        self.current_screen: ScreenState = ScreenState.MAIN_MENU
        self.previous_screen: ScreenState = ScreenState.MAIN_MENU
        self.selected_tile: Optional[Tuple[int, int]] = None
        self.selected_skill: Optional[EquipmentKind] = None
        self.drag_start_pos: Optional[Tuple[int, int]] = None
        self.floating_texts: List[FloatingText] = []
        self._zone_delay: Dict[str, float] = {}
        self.animation_timer: float = 0.0
        self.idle_timer: float = 0.0
        self.hint_cells: Optional[Tuple[Tuple[int, int], Tuple[int, int]]] = None
        self.hint_cooldown: float = 0.0
        self.hint_show_timer: float = 0.0

        # Sequential enemy turn queue (Yu-Gi-Oh Enemy Turn Queue)
        self.enemy_action_queue: List[Dict[str, Any]] = []
        self.enemy_action_timer: float = 0.0
        self.pending_hero_attack: Optional[Dict[str, Any]] = None

        # Initialize a default game session only if battle_engine service is enabled
        if self.gateway.is_service_enabled("battle_engine"):
            self.gateway.start_new_run("ACT_1")

        # Initialize Views
        self.ingame_renderer = InGame5TierRenderer(surface)
        self.ingame_renderer._lang = self.current_lang
        auto_slide_enabled = bool(settings_data.get("settings", {}).get("auto_slide_mode", True))
        self.ingame_renderer.set_auto_slide_mode(auto_slide_enabled)
        self.main_menu_view = MainMenuView(
            surface,
            on_new_run=self._go_to_act_select,
            on_continue=self._continue_active_run,
            on_history=self._go_to_history,
            on_settings=self._go_to_settings,
            on_quit=self._quit_game
        )
        self.act_select_view = ActSelectView(
            surface,
            on_select_act1=self._start_act1_battle,
            on_back=self._go_to_main_menu
        )
        self.settings_view = SettingsModalView(
            surface,
            settings_data,
            on_close=self._close_modal,
            on_change_volume=self._on_change_volume,
            on_toggle_lang=self._on_toggle_lang,
            on_quit=self._go_to_main_menu,
            on_show_tutorial=self._reopen_tutorial,
            on_sync_now=self._trigger_manual_sync,
            on_toggle_auto_slide=self._on_toggle_auto_slide
        )
        initial_history = (
            self.gateway.get_history_with_active_run(limit=20)
            if self.gateway.is_service_enabled("storage")
            else []
        )
        self.history_view = RunHistoryModalView(
            surface,
            initial_history,
            on_close=self._close_modal
        )
        self.tutorial_view = TutorialOverlay(
            surface,
            on_finish_tutorial=self._finish_tutorial
        )
        self.story_view = StoryView(
            surface,
            base_dir=base_dir
        )

        # Buttons for Game Over / Victory Modals
        self.btn_retry = Button((55, 520, 145, 44), "CHƠI LẠI", on_click=self._start_act1_battle,
                                bg_color=COLOR_BAMBOO_GREEN, font_size=12)
        self.btn_menu = Button((220, 520, 145, 44), "VỀ MENU", on_click=self._go_to_main_menu, bg_color=COLOR_RED_GAC,
                               font_size=12)

        self.is_running: bool = True

    def _t(self) -> Dict[str, Any]:
        return I18N.get(self.current_lang, I18N["vi"])

    def _apply_window_caption(self):
        try:
            if pygame.display.get_init():
                pygame.display.set_caption(self._t()["window_caption"])
        except Exception:
            pass

    def _open_board(self) -> bool:
        """Attempt to open the board via renderer; returns True if opened successfully."""
        self.ingame_renderer.open_board()
        return not self.ingame_renderer.is_collapsed

    def _show_service_alert(self, err: ServiceUnavailableError):
        """Display a non-crashing Circuit Breaker banner when a disabled microservice is invoked."""
        label_map = {
            "auth_profile": "S1: AuthProfileService",
            "battle_engine": "S2: BattleEngineService",
            "inventory": "S3: InventoryService",
            "storage": "S4: StorageService",
            "sync": "S6: SyncService",
        }
        svc_label = label_map.get(err.service_name, err.service_name)
        self.service_alert_text = self._t()["svc_disabled_fmt"].format(svc=svc_label)
        self.service_alert_timer = 4.5
        print(f"[CircuitBreaker] {err}", flush=True)
        self.asset_mgr.play_sfx("sound_lose")

    # ==================== SCREEN NAVIGATION ====================
    def _go_to_act_select(self):
        self.current_screen = ScreenState.ACT_SELECT

    def _go_to_history(self):
        try:
            history_rows = self.gateway.get_history_with_active_run(limit=20)
        except ServiceUnavailableError as err:
            self._show_service_alert(err)
            return
        self.previous_screen = self.current_screen
        self.history_view.history = history_rows
        self.history_view.page = 0
        self.current_screen = ScreenState.RUN_HISTORY_MODAL

    def _go_to_settings(self):
        self.previous_screen = self.current_screen
        self.settings_view.settings = self.gateway.get_settings()
        self.settings_view.sync_status = self.gateway.get_sync_status()
        self.current_screen = ScreenState.SETTINGS_MODAL
        if not self.gateway.is_service_enabled("auth_profile"):
            self._show_service_alert(ServiceUnavailableError("auth_profile"))

    def _trigger_manual_sync(self):
        """Trigger manual Cloud sync from Settings screen (non-blocking)."""
        try:
            self.gateway.trigger_sync_now()
        except ServiceUnavailableError as err:
            self._show_service_alert(err)
            return
        self.settings_view.sync_status = self.gateway.get_sync_status()
        self.asset_mgr.play_sfx("sound_drum_tap")
        self._add_floating_text(self._t()["syncing_cloud_toast"], SCREEN_WIDTH // 2, 360, COLOR_GOLD_RICE)

    def _go_to_main_menu(self):
        # Save snapshot before returning to menu (if currently in-game)
        if self.current_screen == ScreenState.IN_GAME and self.gateway.is_service_enabled("battle_engine"):
            state = self.gateway.get_battle_state()
            if not state.is_game_over and not state.is_victory:
                self._save_snapshot()
        self.current_screen = ScreenState.MAIN_MENU
        # Update CONTINUE button and Cloud Sync status
        self._update_continue_button()
        self.main_menu_view.set_sync_status(self.gateway.get_sync_status())

    def _close_modal(self):
        try:
            self.gateway.save_settings(self.settings_view.settings)
        except ServiceUnavailableError as err:
            self._show_service_alert(err)
        self.current_screen = self.previous_screen

    def _reopen_tutorial(self):
        """Reopen the tutorial screen from Settings."""
        self.tutorial_view.reset()
        self.previous_screen = self.current_screen
        self.current_screen = ScreenState.TUTORIAL_MODAL

    def _quit_game(self):
        # Stop sync worker before exiting
        self.gateway.stop_sync_worker()
        self.is_running = False

    def _on_change_volume(self, vol_type: str, new_val: float):
        if vol_type == "bgm":
            self.asset_mgr.set_bgm_volume(new_val)
        else:
            self.asset_mgr.set_sfx_volume(new_val)
        try:
            self.gateway.save_settings(self.settings_view.settings)
        except ServiceUnavailableError as err:
            self._show_service_alert(err)

    def _on_toggle_lang(self, new_lang: str):
        self.current_lang = new_lang
        self.ingame_renderer._lang = new_lang
        self.gateway.set_language(new_lang)
        self._apply_window_caption()
        try:
            self.gateway.save_settings(self.settings_view.settings)
        except ServiceUnavailableError as err:
            self._show_service_alert(err)

    def _on_toggle_auto_slide(self, enabled: bool):
        """Toggle between Cinematic Auto-Slide 2.5D mode (with Board-Lock) and Arcade Split-View immediately."""
        self.ingame_renderer.set_auto_slide_mode(enabled)
        self.settings_view.settings.setdefault("settings", {})["auto_slide_mode"] = bool(enabled)
        try:
            self.gateway.save_settings(self.settings_view.settings)
        except ServiceUnavailableError as err:
            self._show_service_alert(err)
        self.asset_mgr.play_sfx("sound_drum_tap")

    def _start_act1_battle(self):
        # Verify battle_engine service is available before starting a match
        try:
            self.gateway.start_new_run("ACT_1")
        except ServiceUnavailableError as err:
            self._show_service_alert(err)
            return
        # Ensure battle assets finish loading
        self.asset_mgr.ensure_battle_assets_loaded()
        # Clear old snapshot if any (start a new run)
        self.gateway.clear_active_run()
        self.selected_tile = None
        self.selected_skill = None
        self.pending_hero_attack = None
        self.enemy_action_queue.clear()
        self.enemy_action_timer = 0.0
        self.floating_texts.clear()
        self.ingame_renderer.reset_view()

        # Play Group 1: Story opening
        self.current_screen = ScreenState.STORY_SCENE
        self.story_view.play_sequence([0, 1, 2], on_complete=self._on_prologue_complete)

    # ==================== SNAPSHOT ACTIVE RUN (SAVE/LOAD RUN) ====================

    def _build_snapshot_data(self) -> Dict[str, Any]:
        """Build snapshot dictionary from current BattleState."""
        import uuid
        state = self.gateway.get_battle_state()
        board = self.gateway.get_board()

        # Serialize board
        board_data = []
        for row in board:
            board_row = []
            for tile in row:
                board_row.append({
                    "row": tile.row,
                    "col": tile.col,
                    "category": tile.category.value,
                    "kind": tile.kind.value,
                    "quality": tile.quality
                })
            board_data.append(board_row)

        # Serialize enemies
        enemies_data = []
        for enemy in state.enemies:
            enemies_data.append({
                "name": enemy.name,
                "type": enemy.type.value,
                "hp": enemy.hp,
                "max_hp": enemy.max_hp,
                "attack_power": enemy.attack_power,
                "is_boss": enemy.is_boss,
                "is_dead": enemy.is_dead,
                "stun_turns": enemy.stun_turns,
                "shield_cracked": getattr(enemy, "shield_cracked", False)
            })

        return {
            "run_id": str(uuid.uuid4()),
            "act_id": "ACT_1",
            "phase": state.phase,
            "current_round": state.current_round,
            "max_rounds": state.max_rounds,
            "rounds_survived": state.rounds_survived,
            "score": state.score,
            "giong_hp": state.giong_hp,
            "giong_max_hp": state.giong_max_hp,
            "giong_shield": state.giong_shield,
            "energy": state.energy,
            "max_energy": state.max_energy,
            "equipment_energy": dict(state.equipment_energy),
            "equipment_max_energy": dict(state.equipment_max_energy),
            "atk_bonus": state.atk_bonus,
            "crit_rate": state.crit_rate,
            "next_hit_crit": state.next_hit_crit,
            "is_exhausted": state.is_exhausted,
            "is_enraged": state.is_enraged,
            "is_parrying": getattr(state, "is_parrying", False),
            "can_advance_phase": getattr(state, "can_advance_phase", False),
            "bonus_starting_energy": getattr(state, "bonus_starting_energy", 0),
            "is_sudden_death": getattr(state, "is_sudden_death", False),
            "sudden_death_turn": getattr(state, "sudden_death_turn", 0),
            "skill_used": getattr(state, "skill_used", False),
            "turn_phase": "PLAYER_TURN",
            "board": board_data,
            "enemies": enemies_data
        }

    def _save_snapshot(self):
        """Save snapshot of the active run."""
        try:
            snapshot = self._build_snapshot_data()
            self.gateway.save_active_run_snapshot(snapshot)
        except Exception as e:
            print(f"[GameController Error] Failed to save snapshot: {e}")

    def _restore_from_snapshot(self, snapshot: Dict[str, Any]) -> bool:
        """Restore BattleState from snapshot."""
        try:
            state = self.gateway.get_battle_state()

            # Restore BattleState attributes
            state.phase = snapshot.get("phase", 1)
            state.current_round = snapshot.get("current_round", 1)
            state.max_rounds = snapshot.get("max_rounds", state.max_rounds)
            state.rounds_survived = snapshot.get("rounds_survived", 0)
            state.score = snapshot.get("score", 0)
            state.giong_hp = snapshot.get("giong_hp", state.giong_hp)
            state.giong_max_hp = snapshot.get("giong_max_hp", state.giong_max_hp)
            state.giong_shield = snapshot.get("giong_shield", 0)
            state.energy = snapshot.get("energy", state.energy)
            state.max_energy = snapshot.get("max_energy", state.max_energy)
            state.equipment_energy = snapshot.get("equipment_energy", state.equipment_energy)
            state.equipment_max_energy = snapshot.get("equipment_max_energy", state.equipment_max_energy)
            state.atk_bonus = snapshot.get("atk_bonus", 0)
            state.crit_rate = snapshot.get("crit_rate", 0.0)
            state.next_hit_crit = snapshot.get("next_hit_crit", False)
            state.is_exhausted = snapshot.get("is_exhausted", False)
            state.is_enraged = snapshot.get("is_enraged", False)
            state.is_parrying = snapshot.get("is_parrying", False)
            state.can_advance_phase = snapshot.get("can_advance_phase", False)
            state.bonus_starting_energy = snapshot.get("bonus_starting_energy", 0)
            state.is_sudden_death = snapshot.get("is_sudden_death", False)
            state.sudden_death_turn = snapshot.get("sudden_death_turn", 0)
            state.skill_used = bool(snapshot.get("skill_used", False))
            # Always restore to PLAYER_TURN because enemy_action_queue is transient and cleared on resume (prevents soft-lock)
            state.turn_phase = "PLAYER_TURN"

            # Restore board
            from microservices.battle_engine_service.models import Tile
            from config.game_config import TileCategory, FoodKind, EquipmentKind

            board_data = snapshot.get("board", [])
            board = []
            for row_data in board_data:
                board_row = []
                for tile_data in row_data:
                    cat = TileCategory(tile_data["category"])
                    kind = FoodKind(tile_data["kind"]) if cat == TileCategory.FOOD else EquipmentKind(tile_data["kind"])
                    tile = Tile(
                        row=tile_data["row"],
                        col=tile_data["col"],
                        category=cat,
                        kind=kind,
                        quality=tile_data["quality"]
                    )
                    board_row.append(tile)
                board.append(board_row)

            # Update board in battle_service
            self.gateway.battle_service.board = board

            # Restore enemies
            enemies_data = snapshot.get("enemies", [])
            from microservices.battle_engine_service.models import Enemy
            from config.game_config import EnemyType, ENEMY_ELEMENT_MAP

            enemies = []
            for e_data in enemies_data:
                e_type = EnemyType(e_data["type"])
                enemy = Enemy(
                    name=e_data["name"],
                    type=e_type,
                    hp=e_data["hp"],
                    max_hp=e_data["max_hp"],
                    attack_power=e_data["attack_power"],
                    is_boss=e_data.get("is_boss", False),
                    is_dead=e_data.get("is_dead", False),
                    stun_turns=e_data.get("stun_turns", 0),
                    shield_cracked=e_data.get("shield_cracked", False),
                    element=ENEMY_ELEMENT_MAP.get(e_type)
                )
                enemies.append(enemy)

            state.enemies = enemies

            # Update status message by phase
            t = self._t()
            if state.phase == 1:
                state.status_message = t["status_p1_resume"]
            elif state.phase == 2:
                state.status_message = t["status_p2_resume"]
            elif state.phase == 3:
                state.status_message = t["status_p3_resume"]
            self.gateway.set_language(self.current_lang)

            return True
        except Exception as e:
            print(f"[GameController Error] Failed to restore from snapshot: {e}")
            return False

    def _continue_active_run(self):
        """Continue active run from snapshot."""
        try:
            if not self.gateway.is_service_enabled("battle_engine"):
                raise ServiceUnavailableError("battle_engine")
            snapshot = self.gateway.load_active_run_snapshot()
        except ServiceUnavailableError as err:
            self._show_service_alert(err)
            return
        if snapshot is None:
            self._add_floating_text(self._t()["no_active_run_toast"], SCREEN_WIDTH // 2, 360, COLOR_AMBER_ORANGE)
            return

        # Restore state
        if self._restore_from_snapshot(snapshot):
            self.asset_mgr.ensure_battle_assets_loaded()
            self.selected_tile = None
            self.selected_skill = None
            self.pending_hero_attack = None
            self.enemy_action_queue.clear()
            self.enemy_action_timer = 0.0
            self.floating_texts.clear()
            self.ingame_renderer.reset_view()

            # If phase >= 2, trigger story transition
            if snapshot.get("phase", 1) >= 2:
                self.current_screen = ScreenState.IN_GAME
            else:
                self.current_screen = ScreenState.IN_GAME

            self.asset_mgr.play_sfx("sound_drum_tap")
        else:
            self._add_floating_text(self._t()["restore_failed_toast"], SCREEN_WIDTH // 2, 360, COLOR_RED_GAC)

    def _update_continue_button(self):
        """Update enabled state of the CONTINUE button."""
        has_run = self.gateway.has_active_run()
        self.main_menu_view.set_continue_enabled(has_run)

    def _on_prologue_complete(self):
        if not self.gateway.is_tutorial_completed():
            self.current_screen = ScreenState.TUTORIAL_MODAL
        else:
            self.current_screen = ScreenState.IN_GAME

    def _resume_ingame(self):
        self.current_screen = ScreenState.IN_GAME
        state = self.gateway.get_battle_state()

        self.ingame_renderer.reset_view()

        if state.phase == 3:
            self.ingame_renderer.trigger_sword_break()
        self.asset_mgr.play_sfx("sound_drum_tap")

    def _show_victory_modal(self):
        # Clear snapshot when game ends (WIN/LOSE already saved to SQLite)
        self.gateway.clear_active_run()
        self.current_screen = ScreenState.VICTORY_MODAL

    def _finish_tutorial(self):
        self.gateway.complete_tutorial()
        self.current_screen = ScreenState.IN_GAME

    # ==================== MOUSE / SWIPE EVENT HANDLING ====================
    def handle_event(self, event: pygame.event.Event):
        if event.type == pygame.QUIT:
            self.gateway.stop_sync_worker()
            self.is_running = False
            return

        if self.current_screen == ScreenState.MAIN_MENU:
            self.main_menu_view.handle_event(event)
        elif self.current_screen == ScreenState.ACT_SELECT:
            self.act_select_view.handle_event(event)
        elif self.current_screen == ScreenState.SETTINGS_MODAL:
            self.settings_view.handle_event(event)
        elif self.current_screen == ScreenState.RUN_HISTORY_MODAL:
            self.history_view.handle_event(event)
        elif self.current_screen == ScreenState.TUTORIAL_MODAL:
            self.tutorial_view.handle_event(event)
        elif self.current_screen == ScreenState.STORY_SCENE:
            self.story_view.handle_event(event)
        elif self.current_screen == ScreenState.IN_GAME:
            self._handle_ingame_event(event)
        elif self.current_screen in (ScreenState.GAME_OVER_MODAL, ScreenState.VICTORY_MODAL):
            self.btn_retry.handle_event(event)
            self.btn_menu.handle_event(event)

    def _handle_ingame_event(self, event: pygame.event.Event):
        state = self.gateway.get_battle_state()

        # LOCK ALL INPUT DURING ENEMY TURN
        if getattr(state, "turn_phase", "PLAYER_TURN") == "ENEMY_TURN" or self.enemy_action_queue:
            return

        # Handle view toggle event from renderer
        if self.ingame_renderer.handle_view_event(event):
            self.asset_mgr.play_sfx("sound_drum_tap")
            return

        # Handle Codex Modal if open
        if getattr(self.ingame_renderer, "show_codex", False):
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mouse_pos = event.pos
                if hasattr(self.ingame_renderer,
                           "btn_codex_tab_food") and self.ingame_renderer.btn_codex_tab_food.rect.collidepoint(
                        mouse_pos):
                    self.ingame_renderer.codex_tab = 0
                    self.asset_mgr.play_sfx("sound_drum_tap")
                    return
                if hasattr(self.ingame_renderer,
                           "btn_codex_tab_intent") and self.ingame_renderer.btn_codex_tab_intent.rect.collidepoint(
                        mouse_pos):
                    self.ingame_renderer.codex_tab = 1
                    self.asset_mgr.play_sfx("sound_drum_tap")
                    return

                modal_rect = pygame.Rect(18, 95, SCREEN_WIDTH - 36, 480)
                close_rect = pygame.Rect(SCREEN_WIDTH // 2 - 120, 540, 240, 30)
                if not modal_rect.collidepoint(mouse_pos) or close_rect.collidepoint(mouse_pos):
                    self.ingame_renderer.show_codex = False
                    return
                return

        # Codex Button
        if hasattr(self.ingame_renderer, "btn_codex") and self.ingame_renderer.btn_codex.handle_event(event):
            self.ingame_renderer.show_codex = not self.ingame_renderer.show_codex
            return

        # Tier 5 Buttons (PAUSE, HINT, SELECT TREASURE/CAST SKILL)
        if self.ingame_renderer.btn_pause.handle_event(event):
            self._go_to_settings()
            return

        if self.ingame_renderer.btn_hint.handle_event(event):
            t = self._t()
            if getattr(self, "hint_cooldown", 0.0) > 0:
                self._add_floating_text(
                    t["hint_cooldown_fmt"].format(sec=int(self.hint_cooldown) + 1),
                    SCREEN_WIDTH // 2, 360, COLOR_GOLD_RICE
                )
                return
            if self.ingame_renderer.is_collapsed:
                self.ingame_renderer.open_board()
                if self.ingame_renderer.is_collapsed:
                    self._add_floating_text(t["wait_turn_toast"], SCREEN_WIDTH // 2, 360, COLOR_AMBER_ORANGE)
                    return
            self.hint_cells = self.gateway.battle_service.get_hint()
            if self.hint_cells:
                self.hint_cooldown = 12.0
                self.hint_show_timer = 2.5
                self.asset_mgr.play_sfx("sound_drum_tap")
                self._add_floating_text(t["hint_shown_toast"], SCREEN_WIDTH // 2, 360, COLOR_GOLD_RICE)
            else:
                self._add_floating_text(t["deadlock_toast"], SCREEN_WIDTH // 2, 360, COLOR_AMBER_ORANGE)
            return

        if self.ingame_renderer.btn_cast.handle_event(event):
            t = self._t()
            state = self.gateway.get_battle_state()
            if state.phase < 2:
                if getattr(state, "can_advance_phase", False):
                    success, msg = self.gateway.advance_to_phase_2()
                    if success:
                        self.asset_mgr.play_sfx("sound_drum_tap")
                        self.current_screen = ScreenState.STORY_SCENE
                        self.story_view.play_sequence([3, 4, 5, 6], on_complete=self._resume_ingame)
                    return
                self._add_floating_text(t["p1_target_toast"], SCREEN_WIDTH // 2, 360, COLOR_GOLD_RICE)
                return

            if self.selected_skill:
                self._trigger_equipment_skill(self.selected_skill)
            else:
                ready_k = None
                for k_cand in [EquipmentKind.BAMBOO, EquipmentKind.IRON_ARMOR, EquipmentKind.IRON_HORSE,
                               EquipmentKind.IRON_ROD]:
                    if state.equipment_energy.get(k_cand.value, 0) >= state.equipment_max_energy[k_cand.value]:
                        ready_k = k_cand
                        break
                if ready_k:
                    self.selected_skill = ready_k
                    self._trigger_equipment_skill(ready_k)
                else:
                    self._add_floating_text(t["no_relic_ready_toast"], SCREEN_WIDTH // 2, 360, COLOR_AMBER_ORANGE)
            return

        if self.animation_timer > 0:
            return

        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION):
            self.idle_timer = 0.0
            self.hint_cells = None

        # Tier 3 Equipment Tray
        is_collapsed = self.ingame_renderer.is_collapsed
        tray_y_curr = 505 if is_collapsed else TRAY_Y

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            if tray_y_curr <= my <= tray_y_curr + TRAY_SLOT_H:
                for idx, k in enumerate(SKILL_ORDER):
                    rx, ry, rw, rh = tray_slot_rect(idx, is_collapsed)
                    if rx <= mx <= rx + rw and ry <= my <= ry + rh:
                        t = self._t()
                        state = self.gateway.get_battle_state()
                        if state.phase < 2:
                            self._add_floating_text(t["p1_relic_locked_toast"], SCREEN_WIDTH // 2, 350, COLOR_GOLD_RICE)
                            return

                        max_p = state.equipment_max_energy[k.value]
                        curr_p = state.equipment_energy.get(k.value, 0)
                        self.selected_skill = k
                        self.asset_mgr.play_sfx("sound_drum_tap")

                        if curr_p >= max_p:
                            self._trigger_equipment_skill(k)
                        else:
                            eq_name = t["equip_names"].get(k.value, k.value)
                            self._add_floating_text(
                                t["relic_selected_fmt"].format(name=eq_name, curr=curr_p, req=max_p),
                                SCREEN_WIDTH // 2, 350, COLOR_GOLD_RICE
                            )
                        return

        # Match-3 Tile Swap Handling
        if not self.ingame_renderer.is_collapsed:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.drag_start_pos = event.pos

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if self.drag_start_pos:
                    dx = event.pos[0] - self.drag_start_pos[0]
                    dy = event.pos[1] - self.drag_start_pos[1]
                    dist = math.hypot(dx, dy)

                    if dist > 18:
                        start_gx = self.drag_start_pos[0] - GRID_MARGIN_X
                        start_gy = self.drag_start_pos[1] - GRID_MARGIN_Y
                        if 0 <= start_gx < GRID_COLS * CELL_SIZE and 0 <= start_gy < GRID_ROWS * CELL_SIZE:
                            r1 = start_gy // CELL_SIZE
                            c1 = start_gx // CELL_SIZE
                            if abs(dx) > abs(dy):
                                r2, c2 = r1, c1 + (1 if dx > 0 else -1)
                            else:
                                r2, c2 = r1 + (1 if dy > 0 else -1), c1

                            if 0 <= r2 < GRID_ROWS and 0 <= c2 < GRID_COLS:
                                self._execute_swap(r1, c1, r2, c2)
                                self.selected_tile = None
                    else:
                        gx = event.pos[0] - GRID_MARGIN_X
                        gy = event.pos[1] - GRID_MARGIN_Y
                        if 0 <= gx < GRID_COLS * CELL_SIZE and 0 <= gy < GRID_ROWS * CELL_SIZE:
                            clicked_r = gy // CELL_SIZE
                            clicked_c = gx // CELL_SIZE
                            self._handle_tile_click(clicked_r, clicked_c)

                self.drag_start_pos = None

    def _handle_tile_click(self, r: int, c: int):
        if self.selected_tile is None:
            self.selected_tile = (r, c)
            self.asset_mgr.play_sfx("sound_drum_tap")
        else:
            r1, c1 = self.selected_tile
            r2, c2 = r, c

            if (r1, c1) == (r2, c2):
                self.selected_tile = None
                return

            if SwapValidator.is_adjacent(r1, c1, r2, c2):
                self._execute_swap(r1, c1, r2, c2)
                self.selected_tile = None
            else:
                self.selected_tile = (r2, c2)
                self.asset_mgr.play_sfx("sound_drum_tap")

    def _trigger_equipment_skill(self, kind: EquipmentKind):
        self._zone_delay.clear()
        try:
            skill_res = self.gateway.handle_skill(kind)
        except ServiceUnavailableError as err:
            self._show_service_alert(err)
            return
        success = skill_res[0]
        desc = skill_res[1]
        dmg = skill_res[2] if len(skill_res) > 2 else 0
        phase_event = skill_res[3] if len(skill_res) > 3 else "CONTINUE"

        if success:
            sfx_map = {
                EquipmentKind.IRON_ROD: "sound_slash",
                EquipmentKind.IRON_HORSE: "sound_fire",
                EquipmentKind.IRON_ARMOR: "sound_drum_tap",
                EquipmentKind.BAMBOO: "sound_bamboo"
            }
            self.asset_mgr.play_sfx(sfx_map.get(kind, "sound_slash"))
            self._add_floating_text(desc, SCREEN_WIDTH // 2, 250, COLOR_GOLD_RICE, size=15, zone="board")

            board_cx = SCREEN_WIDTH // 2
            board_cy = GRID_MARGIN_Y + (GRID_ROWS * CELL_SIZE) // 2
            if kind == EquipmentKind.IRON_ROD:
                self.ingame_renderer.trigger_special_vfx("FX_ROD", (board_cx, board_cy), 0.45)
                self.ingame_renderer.add_shake(8.0)
            elif kind == EquipmentKind.IRON_HORSE:
                self.ingame_renderer.trigger_special_vfx("FX_FIRE", (board_cx, board_cy), 0.45)
                self.ingame_renderer.add_shake(10.0)
            elif kind == EquipmentKind.IRON_ARMOR:
                hero_vfx_y = 460 if self.ingame_renderer.is_collapsed else 190
                self.ingame_renderer.trigger_special_vfx("FX_SHIELD", (210, hero_vfx_y), 0.45)
                self.ingame_renderer.add_shake(6.0)
            elif kind == EquipmentKind.BAMBOO:
                self.ingame_renderer.trigger_special_vfx("FX_BAMBOO", (board_cx, board_cy), 0.50)
                self.ingame_renderer.add_shake(11.0)

            state = self.gateway.get_battle_state()
            if state.last_skill_anim:
                self.ingame_renderer.trigger_skill_vfx(state.last_skill_anim)

            state = self.gateway.get_battle_state()
            if dmg > 0 and state.phase >= 2:
                self.ingame_renderer.trigger_hero_attack(dmg, kind.value, duration=0.9)
                self._add_floating_text(self._t()["dmg_relic_fmt"].format(dmg=dmg), 300, 160, COLOR_RED_GAC, size=18, zone="enemy")
            if phase_event == "TRANSITION_TO_PHASE_3":
                self.current_screen = ScreenState.STORY_SCENE
                self.story_view.play_sequence([7, 8, 9], on_complete=self._resume_ingame)
            elif state.is_victory:
                self.asset_mgr.play_sfx("sound_win")
                self.current_screen = ScreenState.STORY_SCENE
                self.story_view.play_sequence([10, 11, 12, 13], on_complete=self._show_victory_modal)
            elif state.is_game_over:
                self.asset_mgr.play_sfx("sound_lose")
                self.current_screen = ScreenState.GAME_OVER_MODAL
        else:
            self._add_floating_text(desc, SCREEN_WIDTH // 2, 350, COLOR_RED_GAC, size=14)

    def _execute_swap(self, r1: int, c1: int, r2: int, c2: int):
        self.idle_timer = 0.0
        self.hint_cells = None
        self._zone_delay.clear()
        result = self.gateway.handle_swap(r1, c1, r2, c2)
        if result["success"]:
            cascade_count = result.get("cascade_count", 1)
            self.animation_timer = 0.35 + max(0, cascade_count - 1) * 0.35

            cleared_tiles = result.get("cleared_tiles", [])
            special_bursts = result.get("special_bursts", [])
            combo_name = result.get("combo_name")
            self.ingame_renderer.trigger_match_pop(cleared_tiles, special_bursts, combo_name)

            t = self._t()
            self.asset_mgr.play_sfx("sound_match_pop")
            score_txt = t["score_gain_fmt"].format(score=result["score_gained"])
            self._add_floating_text(score_txt, SCREEN_WIDTH // 2, 390, COLOR_GOLD_RICE, size=15, zone="board")

            # Display Combo text sequentially for each cascade level
            if cascade_count > 1:
                for c_lvl in range(2, cascade_count + 1):
                    c_del = (c_lvl - 1) * 0.35
                    self._add_floating_text(f"COMBO x{c_lvl}!", SCREEN_WIDTH // 2, 355, (255, 230, 80), size=16, zone="board", delay=c_del)

            if result.get("combo_name") and result["combo_name"] not in ("Không có", "None"):
                self._add_floating_text(result["combo_name"], SCREEN_WIDTH // 2, 335, COLOR_BAMBOO_GREEN, size=16,
                                        zone="board")

            for eff in result.get("food_effects", []):
                self._add_floating_text(eff, 95, 140, COLOR_AMBER_ORANGE, size=13, zone="hero")

            state = self.gateway.get_battle_state()
            dmg_dealt = result.get("damage_dealt", 0)
            hero_attack_delay = 0.45 + max(0, cascade_count - 1) * 0.35
            if state.phase >= 2:
                # Delay slightly so the player sees gem pops & spirit charge before Giong lunges
                self.pending_hero_attack = {
                    "dmg": dmg_dealt,
                    "combo_name": result.get("combo_name", ""),
                    "timer": hero_attack_delay
                }
            else:
                self.pending_hero_attack = None

            if result.get("reshuffled", False):
                self._add_floating_text(t["board_reshuffle_toast"], SCREEN_WIDTH // 2, 420, COLOR_AMBER_ORANGE, size=15,
                                        zone="board")

            if result.get("enemy_action_queue"):
                self.enemy_action_queue = list(result["enemy_action_queue"])
                # Enemies only attack after Giong finishes his strike and returns to position
                self.enemy_action_timer = hero_attack_delay + 0.95 + 0.45 if state.phase >= 2 else 0.65
                self.ingame_renderer.trigger_enemy_turn_banner()
            else:
                phase_event = result.get("phase_event")
                if phase_event == "TRANSITION_TO_PHASE_2":
                    self.current_screen = ScreenState.STORY_SCENE
                    self.story_view.play_sequence([3, 4, 5, 6], on_complete=self._resume_ingame)
                elif phase_event == "TRANSITION_TO_PHASE_3":
                    self.current_screen = ScreenState.STORY_SCENE
                    self.story_view.play_sequence([7, 8, 9], on_complete=self._resume_ingame)
                elif state.is_victory:
                    self.asset_mgr.play_sfx("sound_win")
                    self.current_screen = ScreenState.STORY_SCENE
                    self.story_view.play_sequence([10, 11, 12, 13], on_complete=self._show_victory_modal)
                elif state.is_game_over:
                    self.asset_mgr.play_sfx("sound_lose")
                    self.current_screen = ScreenState.GAME_OVER_MODAL

            # Auto-save snapshot after every successful move
            self._save_snapshot()

        else:
            self.asset_mgr.play_sfx("sound_drum_tap")
            self.ingame_renderer.trigger_bounce((r1, c1), (r2, c2))
            self.animation_timer = 0.22
            msg = result.get("message") or self._t()["invalid_move_toast"]
            self._add_floating_text(msg, SCREEN_WIDTH // 2, 450, (255, 130, 110), size=13)

    def _add_floating_text(
            self,
            text: str,
            x: float,
            y: float,
            color: Tuple[int, int, int],
            size: int = 14,
            zone: str = "",
            delay: float = 0.0
    ):
        if zone == "hero" and getattr(self.ingame_renderer, "is_collapsed", False):
            y = 440.0
        elif zone == "enemy" and getattr(self.ingame_renderer, "is_collapsed", False):
            y = 160.0
        if zone:
            extra = self._zone_delay.get(zone, 0.0)
            self._zone_delay[zone] = extra + 0.26
            delay += extra
            k = int(round(extra / 0.26))
            side = (k // 4) * 45 * (1 if (k // 4) % 2 else -1)
            y = max(110.0, y - (k % 4) * 18.0)
            x = max(40.0, min(SCREEN_WIDTH - 40.0, x + side))
        self.floating_texts.append(FloatingText(text=text, x=x, y=y, color=color, size=size, delay=delay))

    # ==================== UPDATE & RENDER ====================
    def update(self, dt: float):
        self.asset_mgr.update_ticker()
        self.floating_texts = [ft for ft in self.floating_texts if ft.update(dt)]
        if self.service_alert_timer > 0:
            self.service_alert_timer = max(0.0, self.service_alert_timer - dt)

        battle_enabled = self.gateway.is_service_enabled("battle_engine")
        state = self.gateway.get_battle_state() if battle_enabled else None
        is_enemy_turn = bool(self.enemy_action_queue) or (
            state is not None and getattr(state, "turn_phase", "PLAYER_TURN") == "ENEMY_TURN"
        )

        try:
            self.ingame_renderer.update(dt, is_enemy_turn=is_enemy_turn)
        except TypeError:
            self.ingame_renderer.update(dt)

        if self.current_screen == ScreenState.STORY_SCENE:
            self.story_view.update(dt)
            return

        if not battle_enabled:
            return

        # Handle Thanh Giong's delayed attack (creates natural, unhurried pacing)
        if getattr(self, "pending_hero_attack", None):
            self.pending_hero_attack["timer"] -= dt
            if self.pending_hero_attack["timer"] <= 0:
                p_atk = self.pending_hero_attack
                self.pending_hero_attack = None
                dmg = p_atk["dmg"]
                self.ingame_renderer.trigger_hero_attack(dmg, p_atk["combo_name"], duration=0.95)
                if dmg > 0:
                    self._add_floating_text(self._t()["dmg_attack_fmt"].format(dmg=dmg), 300, 160, COLOR_RED_GAC, size=18, zone="enemy")

        # Sequential enemy turn queue (each enemy lunges down to attack Giong)
        if self.enemy_action_queue and self.current_screen == ScreenState.IN_GAME:
            self.enemy_action_timer -= dt
            if self.enemy_action_timer <= 0:
                t = self._t()
                action = self.enemy_action_queue.pop(0)
                res = self.gateway.apply_enemy_action(action)

                enemy_idx = action["enemy_idx"]
                e_type = action["enemy_type"]
                is_boss = action["is_boss"]

                if action.get("is_parried", False):
                    self.asset_mgr.play_sfx("sound_win")
                    hero_vfx_y = 460 if self.ingame_renderer.is_collapsed else 190
                    self.ingame_renderer.trigger_special_vfx("FX_SHIELD", (210, hero_vfx_y), 0.5)
                    self.ingame_renderer.add_shake(10.0)
                    self._add_floating_text(
                        t["parry_reflect_fmt"].format(dmg=res["reflected_dmg"]),
                        300, 130, COLOR_GOLD_RICE, size=18, zone="enemy"
                    )
                else:
                    if is_boss:
                        self.asset_mgr.play_sfx("sound_slash")
                        self.ingame_renderer.add_shake(8.0)
                    elif e_type == "ARCHER":
                        self.asset_mgr.play_sfx("sound_fire")
                    elif e_type == "SPEARMAN":
                        self.asset_mgr.play_sfx("sound_slash")
                        self.ingame_renderer.add_shake(4.5)
                    elif e_type == "SHIELDMAN":
                        self.asset_mgr.play_sfx("sound_drum_tap")

                    if res.get("dmg_dealt", 0) > 0:
                        self._add_floating_text(
                            t["dmg_hp_fmt"].format(dmg=res["dmg_dealt"]),
                            95, 150, (255, 90, 80), size=16, zone="hero"
                        )
                    if res.get("energy_drained", 0) > 0:
                        en_unit = "NL" if self.current_lang == "vi" else "EN"
                        self._add_floating_text(
                            f"-{res['energy_drained']} {en_unit}!", 95, 130, (255, 185, 50), size=15, zone="hero"
                        )
                    if res.get("shield_gained", 0) > 0:
                        self._add_floating_text(
                            t["gain_shield_fmt"].format(shield=res["shield_gained"]),
                            260 + enemy_idx * 46, 140, (100, 200, 255), size=14, zone="enemy"
                        )

                # Pull enemy forward toward Giong with a smooth 0.65s lunge animation
                self.ingame_renderer.trigger_enemy_step(enemy_idx, action["action_title"], 0.65)
                self.enemy_action_timer = 0.75

                state = self.gateway.get_battle_state()
                if state.giong_hp <= 0:
                    self.enemy_action_queue.clear()
                    self.gateway.finalize_enemy_turn()
                    self.asset_mgr.play_sfx("sound_lose")
                    self.current_screen = ScreenState.GAME_OVER_MODAL
                    return

                if not self.enemy_action_queue:
                    fin_res = self.gateway.finalize_enemy_turn()
                    state = self.gateway.get_battle_state()

                    for ev in fin_res.get("events", []):
                        if ev.get("type") == "SUDDEN_DEATH_DECAY":
                            self._add_floating_text(
                                t["sudden_death_decay_fmt"].format(dmg=ev["giong_decay"]),
                                95, 140, (255, 60, 60), size=14, zone="hero"
                            )
                            self._add_floating_text(
                                t["sudden_death_decay_fmt"].format(dmg=ev["boss_decay"]),
                                320, 140, (255, 180, 50), size=14, zone="enemy"
                            )
                            self.ingame_renderer.add_shake(5.0)

                    phase_event = fin_res.get("phase_event")
                    if phase_event == "TRANSITION_TO_PHASE_3":
                        self.current_screen = ScreenState.STORY_SCENE
                        self.story_view.play_sequence([7, 8, 9], on_complete=self._resume_ingame)
                    elif state.is_victory:
                        self.asset_mgr.play_sfx("sound_win")
                        self.current_screen = ScreenState.STORY_SCENE
                        self.story_view.play_sequence([10, 11, 12, 13], on_complete=self._show_victory_modal)
                    elif state.is_game_over:
                        self.asset_mgr.play_sfx("sound_lose")
                        self.current_screen = ScreenState.GAME_OVER_MODAL
                    else:
                        self.ingame_renderer.trigger_player_turn_banner()

        if self.animation_timer > 0:
            self.animation_timer -= dt

        if getattr(self, "hint_cooldown", 0.0) > 0:
            self.hint_cooldown = max(0.0, self.hint_cooldown - dt)
        if getattr(self, "hint_show_timer", 0.0) > 0:
            self.hint_show_timer = max(0.0, self.hint_show_timer - dt)
            if self.hint_show_timer <= 0:
                self.hint_cells = None

        # Auto-suggest best valid move after 10 seconds of inactivity during battle
        can_idle_hint = (
            self.current_screen == ScreenState.IN_GAME
            and not is_enemy_turn
            and not self.ingame_renderer.is_collapsed
            and not getattr(self.ingame_renderer, "show_codex", False)
            and self.animation_timer <= 0
            and not state.is_game_over
            and not state.is_victory
        )
        if can_idle_hint:
            if self.hint_cells is None:
                self.idle_timer += dt
                if self.idle_timer >= 10.0:
                    auto_mv = self.gateway.battle_service.get_hint()
                    if auto_mv:
                        self.hint_cells = auto_mv
                        self.hint_show_timer = 4.0
                    self.idle_timer = 0.0
        else:
            self.idle_timer = 0.0

        if self.service_alert_timer > 0:
            self.service_alert_timer = max(0.0, self.service_alert_timer - dt)

        if not self.gateway.is_service_enabled("battle_engine"):
            return

        state = self.gateway.get_battle_state()
        if state.transition_timer > 0:
            state.transition_timer -= dt
        if state.reshuffle_timer > 0:
            state.reshuffle_timer -= dt

        for enemy in state.enemies:
            if enemy.is_dying:
                enemy.death_timer -= dt
                if enemy.death_timer <= 0:
                    enemy.is_dying = False

    def render(self):
        try:
            if self.current_screen == ScreenState.MAIN_MENU:
                # Update CONTINUE button and Hybrid Cloud Sync status when showing main menu
                self._update_continue_button()
                self.main_menu_view.set_sync_status(self.gateway.get_sync_status())
                self.main_menu_view.render(self.current_lang)

            elif self.current_screen == ScreenState.ACT_SELECT:
                self.act_select_view.render(self.current_lang)

            elif self.current_screen == ScreenState.STORY_SCENE:
                self.story_view.render(self.current_lang)

            elif self.current_screen == ScreenState.SETTINGS_MODAL:
                if self.previous_screen == ScreenState.IN_GAME:
                    board = self.gateway.get_board()
                    state = self.gateway.get_battle_state()
                    equips = self.gateway.get_equipment_list()
                    self.ingame_renderer.render_all(board, state, equips, self.selected_tile, self.hint_cells,
                                                    lang=self.current_lang, selected_skill=self.selected_skill)
                    self.settings_view.render(self.current_lang, is_modal=True)
                else:
                    self.main_menu_view.render(self.current_lang)
                    self.settings_view.render(self.current_lang, is_modal=True)

            elif self.current_screen == ScreenState.RUN_HISTORY_MODAL:
                if self.previous_screen == ScreenState.IN_GAME:
                    board = self.gateway.get_board()
                    state = self.gateway.get_battle_state()
                    equips = self.gateway.get_equipment_list()
                    self.ingame_renderer.render_all(board, state, equips, self.selected_tile, self.hint_cells,
                                                    lang=self.current_lang, selected_skill=self.selected_skill)
                    self.history_view.render(self.current_lang, is_modal=True)
                else:
                    self.main_menu_view.render(self.current_lang)
                    self.history_view.render(self.current_lang, is_modal=True)

            elif self.current_screen == ScreenState.TUTORIAL_MODAL:
                board = self.gateway.get_board()
                state = self.gateway.get_battle_state()
                equips = self.gateway.get_equipment_list()
                self.ingame_renderer.render_all(board, state, equips, None, None, lang=self.current_lang,
                                                selected_skill=self.selected_skill)
                self.tutorial_view.render(self.current_lang)

            elif self.current_screen == ScreenState.IN_GAME:
                board = self.gateway.get_board()
                state = self.gateway.get_battle_state()
                equips = self.gateway.get_equipment_list()
                enemy_intents = self.gateway.battle_service.get_enemy_intents() if state.phase >= 2 and state.turn_phase == "PLAYER_TURN" else None
                self.ingame_renderer.render_all(board, state, equips, self.selected_tile, self.hint_cells,
                                                lang=self.current_lang, selected_skill=self.selected_skill,
                                                enemy_intents=enemy_intents)

            elif self.current_screen in (ScreenState.GAME_OVER_MODAL, ScreenState.VICTORY_MODAL):
                self._render_endgame_modal()

            for ft in self.floating_texts:
                if ft.elapsed < ft.delay:
                    continue
                p = (ft.elapsed - ft.delay) / ft.life_time
                alpha = 255 if p < 0.6 else int(255 * max(0.0, 1.0 - (p - 0.6) / 0.4))
                font = FontManager.get_font(ft.size, bold=True)
                txt_surf = font.render(ft.text, True, ft.color)
                outline_surf = font.render(ft.text, True, (0, 0, 0))
                if alpha < 255:
                    txt_surf.set_alpha(alpha)
                    outline_surf.set_alpha(int(alpha * 0.85))
                ox, oy = int(ft.x), int(ft.y)
                for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    self.surface.blit(outline_surf, outline_surf.get_rect(center=(ox + dx, oy + dy)))
                self.surface.blit(txt_surf, txt_surf.get_rect(center=(ox, oy)))

            # Render Chaos Mode badge & Circuit Breaker alert banner on top of all screens
            if self.gateway.disabled_services:
                badge_txt = self._t()["svc_offline_badge_fmt"].format(
                    svcs=",".join(sorted(self.gateway.disabled_services))
                )
                b_font = FontManager.get_font(11, bold=True)
                b_surf = b_font.render(badge_txt, True, (255, 220, 140))
                b_rect = pygame.Rect(SCREEN_WIDTH - b_surf.get_width() - 18, 6, b_surf.get_width() + 12, 20)
                pygame.draw.rect(self.surface, (90, 22, 24), b_rect, border_radius=5)
                pygame.draw.rect(self.surface, (235, 95, 95), b_rect, width=1, border_radius=5)
                self.surface.blit(b_surf, (b_rect.x + 6, b_rect.y + 3))

            if self.service_alert_timer > 0 and self.service_alert_text:
                import textwrap
                a_font = FontManager.get_font(13, bold=True)
                wrapped_alert = textwrap.wrap(self.service_alert_text, width=42)[:2]
                box_h = 22 + len(wrapped_alert) * 20
                box_rect = pygame.Rect(14, 34, SCREEN_WIDTH - 28, box_h)
                pygame.draw.rect(self.surface, (72, 18, 22), box_rect, border_radius=8)
                pygame.draw.rect(self.surface, COLOR_GOLD_RICE, box_rect, width=2, border_radius=8)
                ay = box_rect.y + 10
                for aln in wrapped_alert:
                    asurf = a_font.render(aln, True, COLOR_CREAM_WHITE)
                    self.surface.blit(asurf, asurf.get_rect(center=(SCREEN_WIDTH // 2, ay + 8)))
                    ay += 20
        except Exception as e:
            print(f"[Render Error Protected]: {e}")

    def _render_endgame_modal(self):
        # Clear snapshot when game ends (WIN/LOSE already saved to SQLite)
        self.gateway.clear_active_run()
        state = self.gateway.get_battle_state()
        is_win = (self.current_screen == ScreenState.VICTORY_MODAL)
        t = I18N.get(self.current_lang, I18N["vi"])

        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 225))
        self.surface.blit(overlay, (0, 0))

        cx = SCREEN_WIDTH // 2

        box_w = 370
        box_h = 510 if is_win else 440
        box_y = (SCREEN_HEIGHT - box_h) // 2
        box_rect = pygame.Rect((SCREEN_WIDTH - box_w) // 2, box_y, box_w, box_h)

        pygame.draw.rect(self.surface, (28, 22, 18), box_rect, border_radius=12)
        border_c = COLOR_GOLD_RICE if is_win else COLOR_RED_GAC
        pygame.draw.rect(self.surface, border_c, box_rect, width=2, border_radius=12)

        if is_win:
            hover_y = int(4 * math.sin(self.asset_mgr.frame_ticker * 0.08))
            cloud_cy = box_y + 105 + hover_y

            giong_frames = self.asset_mgr.gif_frames.get("GIONG_ULTRA") or self.asset_mgr.gif_frames.get("GIONG_ADULT",
                                                                                                         [])
            if giong_frames:
                gf = giong_frames[(self.asset_mgr.frame_ticker // 6) % len(giong_frames)]
                gf_scaled = pygame.transform.smoothscale(gf, (116, 105))
                self.surface.blit(gf_scaled, gf_scaled.get_rect(midbottom=(cx + 4, cloud_cy + 8)))

            cloud_frames = self.asset_mgr.gif_frames.get("CLOUD_ASCEND", [])
            if cloud_frames:
                cf = cloud_frames[(self.asset_mgr.frame_ticker // 6) % len(cloud_frames)]
                cf_scaled = pygame.transform.smoothscale(cf, (195, 100))
                self.surface.blit(cf_scaled, cf_scaled.get_rect(center=(cx, cloud_cy + 18)))

        title_y = (box_y + 190) if is_win else (box_y + 40)
        title_txt = t["victory_title"] if is_win else t["game_over_title"]
        title_color = COLOR_GOLD_RICE if is_win else COLOR_RED_GAC
        t_surf = FontManager.get_font(17, bold=True).render(title_txt, True, title_color)
        self.surface.blit(t_surf, t_surf.get_rect(center=(cx, title_y)))

        desc_y = title_y + 28
        desc_txt = t["victory_desc"] if is_win else t["game_over_desc"]
        d_surf = FontManager.get_font(11).render(desc_txt, True, COLOR_CREAM_WHITE)
        self.surface.blit(d_surf, d_surf.get_rect(center=(cx, desc_y)))

        f_stats = FontManager.get_font(13, bold=True)
        stats_lines = [
            (t["stat_total_score_fmt"].format(score=state.score), COLOR_GOLD_RICE),
            (t["stat_phase_reached_fmt"].format(phase=state.phase), COLOR_CREAM_WHITE),
            (t["stat_rounds_survived_fmt"].format(rounds=state.rounds_survived), COLOR_AMBER_ORANGE),
            (t["stat_saved_sqlite"], COLOR_BAMBOO_GREEN)
        ]

        stats_y0 = desc_y + 36
        line_h = 28
        card_w, card_h = 330, len(stats_lines) * line_h + 16
        card_rect = pygame.Rect(cx - card_w // 2, stats_y0 - 8, card_w, card_h)
        pygame.draw.rect(self.surface, (20, 16, 14), card_rect, border_radius=8)
        pygame.draw.rect(self.surface, (60, 48, 38), card_rect, width=1, border_radius=8)

        for idx, (line_text, color) in enumerate(stats_lines):
            ly = stats_y0 + idx * line_h + 6
            s_surf = f_stats.render(line_text, True, color)
            self.surface.blit(s_surf, s_surf.get_rect(center=(cx, ly)))

        btn_y = card_rect.bottom + 20
        self.btn_retry.rect = pygame.Rect(55, btn_y, 145, 44)
        self.btn_menu.rect = pygame.Rect(220, btn_y, 145, 44)
        self.btn_retry.text = t["btn_retry"]
        self.btn_menu.text = t["btn_menu"]
        self.btn_retry.render(self.surface)
        self.btn_menu.render(self.surface)