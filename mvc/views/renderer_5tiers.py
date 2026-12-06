# -*- coding: utf-8 -*-
"""
MVC Presentation Layer: In-Game Layout Renderer (Matches Reference Layout 100%)
Ergonomic 420x720 px layout:
- Tier 1: HUD & Progress (0-80 px)
- Tier 2: Battlefield & Mount Soc Son (80-226 px)
- Tier 3: 4 Sacred Treasures Tray (230-282 px) & Energy Bar (288-304 px)
- Tier 4: 7x7 Match-3 Board Matrix with 48px cells & Dong Son golden frame (332-668 px)
- Tier 5: Bottom 3-Button Action Bar: PAUSE, HINT, SELECT TREASURE (674-714 px)
"""

import pygame
import math
from typing import List, Tuple, Optional
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import (
    SCREEN_WIDTH, SCREEN_HEIGHT,
    HUD_RECT, SCENE_RECT,
    TRAY_Y, TRAY_SLOT_W, TRAY_SLOT_H, TRAY_GAP,
    ENERGY_RECT, STATUS_Y,
    GRID_ROWS, GRID_COLS, CELL_SIZE, TILE_PX,
    GRID_MARGIN_X, GRID_MARGIN_Y, BOARD_RECT,
    BOTTOM_Y, BOTTOM_H, BTN_PAUSE_RECT, BTN_HINT_RECT, BTN_CAST_RECT,
    COLOR_BRONZE_DARK, COLOR_BRONZE_LIGHT, COLOR_GOLD_RICE,
    COLOR_AMBER_ORANGE, COLOR_BAMBOO_GREEN, COLOR_RED_GAC,
    COLOR_SLATE_DARK, COLOR_CREAM_WHITE, COLOR_WOOD_DARK, COLOR_ENERGY_BLUE,
    QUALITY_COLORS, EquipmentKind, TileCategory, EnemyType, I18N,
    AUTO_POP_BATTLE_PHASES, COLLAPSE_MAX_WAIT_SEC,
    BATTLE_STRIP_RECT, BATTLE_STRIP_SPRITE_SCALE, ENEMY_DEATH_ANIM_SEC,
    ENEMY_ACTION_STATS, BOSS_ENRAGE_HP_PCT, STUN_TURNS
)
from microservices.battle_engine_service.models import Tile, BattleState, Enemy
from microservices.inventory_service.models import EquipmentItem
from .ui_components import FontManager, AssetManager, ProgressBar, Button

SKILL_ORDER = [EquipmentKind.IRON_ROD, EquipmentKind.IRON_HORSE, EquipmentKind.IRON_ARMOR, EquipmentKind.BAMBOO]

def tray_slot_rect(i: int, is_collapsed: bool = False) -> Tuple[int, int, int, int]:
    x0 = (SCREEN_WIDTH - (4 * TRAY_SLOT_W + 3 * TRAY_GAP)) // 2
    y0 = 505 if is_collapsed else 82
    return (x0 + i * (TRAY_SLOT_W + TRAY_GAP), y0, TRAY_SLOT_W, TRAY_SLOT_H)

class InGame5TierRenderer:
    def __init__(self, surface: pygame.Surface):
        self.surface = surface
        self.asset_mgr = AssetManager()
        self.parallax_offset: float = 0.0
        self._sky_surfaces = {}

        # Smart Auto-Slide Mode (Cinematic Dynamic Slide 2.5D with Board-Lock during combat animations)
        self.is_collapsed: bool = False
        self.auto_slide_mode: bool = True
        self.slide_progress: float = 0.0  # 0.0: Board Open (Player Turn) -> 1.0: Collapsed (Enemy Turn / Combat Cinema)
        self.btn_toggle_road = Button((100, 606, 220, 32), "MỞ BÀN CỜ >>", bg_color=COLOR_BAMBOO_GREEN, font_size=12, on_click=self.open_board)
        self.btn_view_battle = Button((BATTLE_STRIP_RECT[0] + BATTLE_STRIP_RECT[2] - 92, BATTLE_STRIP_RECT[1] + 4, 84, 18), "PHÓNG TO", font_size=9, bg_color=(60, 48, 38), on_click=self.view_battle)

        # Semi-automatic board hide/show
        self.pending_collapse = False
        self._collapse_wait = 0.0
        self._enemy_turn = False
        self._phase = 1

        # Enemy death animation registry
        self._death_t: Dict[int, float] = {}
        self._death_owner = None

        # Intent badges
        self._intents: Dict[int, dict] = {}

        # Battle VFX
        self.battle_vfx: List[dict] = []

        # Game Juice: Projectiles & Floating Damage Numbers
        self.projectiles: List[dict] = []
        self.floating_numbers: List[dict] = []
        self._enemy_display_hp: Dict[int, float] = {}
        self._enemy_hit_shake: Dict[int, float] = {}

        # Scaled sprite cache
        self._scaled_cache: dict = {}

        # Marching state along the straight path between phases
        self.is_marching: bool = False
        self.march_timer: float = 0.0
        self.march_duration: float = 2.8
        self.march_text: str = ""
        self.road_scroll_offset: float = 0.0

        # Bottom 3-Button Action Bar matching Reference Layout (Y = 674, H = 40)
        self.btn_pause = Button(BTN_PAUSE_RECT, "TẠM DỪNG", font_size=12, bg_color=(44, 34, 28))
        self.btn_hint = Button(BTN_HINT_RECT, "GỢI Ý", font_size=12, bg_color=(44, 34, 28))
        self.btn_cast = Button(BTN_CAST_RECT, "CHỌN BẢO VẬT", font_size=13, bg_color=(44, 34, 28))

        # Food & Tactical Intent Guidebook Button (Codex) - Safe non-overlapping position
        self.btn_codex = Button((306, 14, 22, 22), "?", bg_color=COLOR_BRONZE_LIGHT, font_size=11)
        self.show_codex: bool = False
        self.codex_tab: int = 0  # 0: Folk Foods, 1: Enemy Intents
        self.btn_codex_tab_food = Button((30, 140, 175, 28), "1. THỨC ĂN DÂN GIAN", font_size=9, bg_color=COLOR_AMBER_ORANGE)
        self.btn_codex_tab_intent = Button((215, 140, 175, 28), "2. Ý ĐỊNH QUÂN GIẶC", font_size=9, bg_color=(45, 34, 28))

        # Boss Ultimate & Giong's Iron Rod Break Cutscene (Climax Phase 2)
        self.sword_break_timer: float = 0.0
        self.sword_break_duration: float = 3.5
        self.broken_sword_shards: List[dict] = []

        # Store currently selected treasure
        self.selected_skill_kind: Optional[EquipmentKind] = None

        # Match-3 pop effects, screen shake & treasure VFX (Version 2 standard)
        self.pop_effects: List[dict] = []
        self.particles: List[dict] = []
        self.special_vfx: List[dict] = []
        self.screen_shake: float = 0.0
        self.bounce_effect: Optional[dict] = None

        # Yu-Gi-Oh-style turn separation effects (Enemy Step & Turn Banners)
        self.lunge_enemy_idx: int = -1
        self.lunge_title: str = ""
        self.lunge_timer: float = 0.0
        self.lunge_duration: float = 0.65
        self.enemy_banner_timer: float = 0.0
        self.player_banner_timer: float = 0.0

        # Thanh Giong attack animation on the 2.5D battlefield
        self.hero_attack_timer: float = 0.0
        self.hero_attack_duration: float = 0.95
        self.hero_attack_dmg: int = 0
        self.hero_attack_title: str = ""

    def add_floating_number(self, text: str, x: float, y: float, color=(255, 230, 90), is_crit: bool = False):
        """Create popping damage/heal floating numbers for Game Juice"""
        self.floating_numbers.append({
            "text": str(text),
            "x": float(x),
            "y": float(y),
            "color": color,
            "is_crit": is_crit,
            "timer": 0.0,
            "duration": 0.85
        })

    def set_auto_slide_mode(self, enabled: bool):
        """Toggle between Cinematic Auto-Slide 2.5D mode (with Board-Lock) and Arcade Split-View (Non-Stop)."""
        self.auto_slide_mode = bool(enabled)
        if not self.auto_slide_mode:
            self.is_collapsed = False
            self.pending_collapse = False
            self._collapse_wait = 0.0

    def trigger_hero_attack(self, dmg: int, skill_title: str = "", duration: float = 0.85):
        """Trigger Thanh Giong's charge attack animation dealing damage to enemies on the 2.5D battlefield"""
        self.hero_attack_timer = duration
        self.hero_attack_duration = duration
        self.hero_attack_dmg = dmg
        self.hero_attack_title = skill_title
        if self.auto_slide_mode and not self.is_collapsed:
            self.pending_collapse = True
        self.add_shake(8.0)
        
        # Spawn popping damage number above enemy
        if dmg > 0:
            t = I18N.get(getattr(self, "_lang", "vi"), I18N["vi"])
            crit = (dmg >= 140)
            c_col = (255, 75, 50) if crit else (255, 220, 80)
            txt = t["crit_dmg_fmt"].format(dmg=dmg) if crit else f"-{dmg}"
            self.add_floating_number(txt, SCREEN_WIDTH // 2, 145, color=c_col, is_crit=crit)

    def trigger_enemy_step(self, enemy_idx: int, action_title: str, duration: float = 0.65):
        """Trigger enemy forward lunge animation to attack Thanh Giong"""
        self.lunge_enemy_idx = enemy_idx
        self.lunge_title = action_title
        self.lunge_timer = duration
        self.lunge_duration = duration

    def start_march(self, text: Optional[str] = None, duration: float = 2.8):
        """Trigger Thanh Giong walking animation along the straight path between phases"""
        t = I18N.get(getattr(self, "_lang", "vi"), I18N["vi"])
        self.is_marching = True
        self.march_timer = duration
        self.march_duration = duration
        self.march_text = text if text else t["march_start"]
        if self.auto_slide_mode:
            self.is_collapsed = True  # Auto-collapse board to reveal the marching road

    def trigger_sword_break(self):
        """Trigger Boss ultimate animation slashing the board & snapping the Iron Rod in two"""
        self.sword_break_timer = 2.0
        self.sword_break_duration = 2.0
        self.screen_shake = 16.0
        if self.auto_slide_mode:
            self.is_collapsed = True
        import random
        self.broken_sword_shards = [
            {"x": 210, "y": 240, "vx": random.uniform(-6, -2), "vy": random.uniform(-8, -4), "rot": 0, "vrot": random.uniform(-15, -5)},
            {"x": 210, "y": 240, "vx": random.uniform(2, 6), "vy": random.uniform(-7, -3), "rot": 0, "vrot": random.uniform(5, 15)}
        ]

    def toggle_layout_mode(self):
        """Toggle between board and battlefield views"""
        self.view_battle() if not self.is_collapsed else self.open_board()

    @property
    def board_input_enabled(self) -> bool:
        return not self.is_collapsed and not self._enemy_turn

    def _board_fx_active(self) -> bool:
        return bool(self.pop_effects or self.special_vfx or self.particles or self.bounce_effect)

    def can_open_board(self) -> bool:
        if not self.auto_slide_mode:
            return True
        return not (self.is_marching or self.sword_break_timer > 0 or self.hero_attack_timer > 0
                    or self.lunge_enemy_idx >= 0 or self.enemy_banner_timer > 0
                    or self._enemy_turn)

    def open_block_reasons(self) -> List[str]:
        if not self.auto_slide_mode:
            return []
        r = []
        if self.is_marching: r.append("is_marching")
        if self.sword_break_timer > 0: r.append(f"sword_break {self.sword_break_timer:.1f}s")
        if self.hero_attack_timer > 0: r.append(f"hero_attack {self.hero_attack_timer:.1f}s")
        if self.lunge_enemy_idx >= 0: r.append("lunge")
        if self.enemy_banner_timer > 0: r.append(f"enemy_banner {self.enemy_banner_timer:.1f}s")
        if self._enemy_turn: r.append("enemy_turn")
        return r

    def open_board(self):
        if self.can_open_board():
            self.is_collapsed = False
            self.pending_collapse = False
            self._collapse_wait = 0.0

    def view_battle(self):
        if self.auto_slide_mode:
            self.is_collapsed = True

    def reset_view(self):
        self.is_collapsed = False
        self.pending_collapse = False
        self._collapse_wait = 0.0
        self.is_marching = False
        self.sword_break_timer = 0.0
        self.hero_attack_timer = 0.0
        self.lunge_enemy_idx = -1
        self.enemy_banner_timer = 0.0
        self.pop_effects.clear()
        self.particles.clear()
        self.special_vfx.clear()
        self._death_t.clear()
        self._death_owner = None
        self._enemy_display_hp.clear()
        self._enemy_hit_shake.clear()

    def handle_view_event(self, event) -> bool:
        """Called by Controller BEFORE handling board input. Returns True if the event was consumed."""
        if not self.auto_slide_mode:
            return False
        if self.is_collapsed:
            return self.btn_toggle_road.handle_event(event)
        return self.btn_view_battle.handle_event(event)

    def trigger_skill_vfx(self, anim_key: str):
        """Trigger skill VFX on the battlefield."""
        vfx_map = {"IRON_ROD": "FX_ROD", "IRON_ROD_BROKEN": "FX_ROD_BROKEN", "IRON_HORSE": "FX_FIRE",
                   "IRON_ARMOR": "FX_SHIELD", "BAMBOO": "FX_BAMBOO"}
        key = vfx_map.get(anim_key, anim_key)
        if key == "FX_ROD_BROKEN" and "FX_ROD_BROKEN" not in self.asset_mgr.gif_frames:
            key = "FX_ROD"
        self.battle_vfx.append({"key": key, "timer": 0.0, "duration": 0.5})

    def _scaled(self, key: str, frame, sc: float):
        """Scale sprite with caching."""
        if sc == 1.0:
            return frame
        fid = id(frame)
        cache_key = (key, fid, sc)
        if cache_key in self._scaled_cache:
            return self._scaled_cache[cache_key]
        f = frame.copy()
        w, h = f.get_width(), f.get_height()
        scaled = pygame.transform.smoothscale(f, (int(w * sc), int(h * sc)))
        self._scaled_cache[cache_key] = scaled
        return scaled

    def _sync_death_registry(self, state):
        owner = (id(state), id(state.enemies))
        if owner != self._death_owner:
            self._death_t.clear()
            self._death_owner = owner
        for e in state.enemies:
            if e.is_dead and id(e) not in self._death_t:
                self._death_t[id(e)] = 0.0

    def _death_progress(self, e) -> float:
        if not e.is_dead:
            return -1.0
        return min(1.0, self._death_t.get(id(e), 0.0) / ENEMY_DEATH_ANIM_SEC)

    def _enemy_visible(self, e) -> bool:
        return (not e.is_dead) or self._death_progress(e) < 1.0

    def _intent_badge(self, a):
        """-> (text, bg, border, text_color). All numbers come from the intent dict."""
        t = I18N.get(getattr(self, "_lang", "vi"), I18N["vi"])
        k = a["kind"]
        if a["is_parried"]:
            return (t["intent_reflected"], (50, 40, 10), (255, 215, 0), (255, 235, 150))
        if k == "STUN":
            return (t["stun_badge"] if a["is_boss"] else "zZ", (45, 32, 12), (255, 240, 150), (255, 240, 150))
        if k == "SNIPE":
            return (t["intent_snipe_fmt"].format(dmg=a["dmg"], drain=a["energy_drain"]), (42, 12, 38), (220, 100, 240), (240, 140, 255))
        if k == "STAB":
            return (t["intent_pierce_fmt"].format(dmg=a["dmg"]), (48, 14, 10), (255, 180, 50), (255, 200, 90))
        if k == "GUARD":
            return (t["intent_guard_fmt"].format(heal=a["shield_gain"]), (12, 30, 48), (80, 180, 255), (140, 215, 255))
        if k == "MELEE":
            return (t["intent_melee_fmt"].format(dmg=a["dmg"]), (48, 14, 10), (255, 180, 50), (255, 200, 90))
        if k == "SLASH":
            return (t["intent_slash_fmt"].format(dmg=a["dmg"]), (48, 14, 10), (255, 180, 50), (255, 200, 90))
        return (t["intent_enrage_fmt"].format(dmg=a["dmg"]), (60, 12, 16), (255, 60, 40), (255, 240, 160))

    def trigger_enemy_turn_banner(self):
        """Trigger Enemy Turn banner"""
        self.enemy_banner_timer = 1.3

    def trigger_player_turn_banner(self):
        """Trigger Player Turn banner"""
        self.player_banner_timer = 1.2

    def add_shake(self, amount: float):
        self.screen_shake = max(self.screen_shake, amount)

    def trigger_bounce(self, cell_a: Tuple[int, int], cell_b: Tuple[int, int]):
        """Trigger elastic bounce-back animation when a swap produces no Match-3"""
        self.bounce_effect = {
            "cell_a": cell_a,
            "cell_b": cell_b,
            "timer": 0.0,
            "duration": 0.22
        }

    def trigger_match_pop(self, cleared_tiles: List[dict], special_bursts: Optional[List[dict]] = None, combo_name: Optional[str] = None):
        """Trigger Match-3 pop animation: shrink, fade, sparkle burst, and screen shake for Game Feel"""
        if not cleared_tiles:
            return

        pop_dur = 0.28
        import random
        for item in cleared_tiles:
            r = item.get("row", 0)
            c = item.get("col", 0)
            delay = item.get("delay", 0.0)
            self.pop_effects.append({
                "row": r,
                "col": c,
                "category": item.get("category", "FOOD"),
                "kind": item.get("kind", ""),
                "quality": item.get("quality", 1),
                "timer": -delay,
                "duration": pop_dur,
                "burst_done": False
            })

            # Spawn flying energy orbs/projectiles from popped tiles up to the battlefield (Projectiles Game Juice)
            if self._phase >= 2:
                target_x = SCREEN_WIDTH // 2
                target_y = 150
                st_x = GRID_MARGIN_X + c * CELL_SIZE + CELL_SIZE // 2
                st_y = GRID_MARGIN_Y + r * CELL_SIZE + CELL_SIZE // 2
                k = item.get("kind", "")
                p_col = (255, 90, 40) if k == "XOI_GAC" else (80, 230, 100) if k == "BANH_CHUNG" else (60, 160, 255) if k == "CANH_CA" else (255, 240, 160)
                self.projectiles.append({
                    "x": float(st_x), "y": float(st_y),
                    "start_x": float(st_x), "start_y": float(st_y),
                    "target_x": float(target_x + random.uniform(-40, 40)),
                    "target_y": float(target_y + random.uniform(-25, 25)),
                    "timer": -delay,
                    "duration": random.uniform(0.32, 0.45),
                    "color": p_col,
                    "size": random.uniform(5.5, 7.5)
                })

        # Screen Shake intensity
        if combo_name and combo_name not in ("Không có", "None"):
            self.add_shake(9.0)
        elif len(cleared_tiles) >= 5:
            self.add_shake(8.0)
        elif len(cleared_tiles) >= 4:
            self.add_shake(6.0)
        else:
            self.add_shake(4.5)

        # Handle special treasure burst explosions
        if special_bursts:
            for sb in special_bursts:
                stype = sb.get("type", "").upper()
                board_cx = SCREEN_WIDTH // 2
                board_cy = GRID_MARGIN_Y + (GRID_ROWS * CELL_SIZE) // 2
                if "ROI" in stype or "ROD" in stype or "3X3" in stype:
                    self.trigger_special_vfx("FX_ROD", (board_cx, board_cy), 0.40)
                elif "HỎA" in stype or "NGỰA" in stype or "HORSE" in stype or "FLAME" in stype or "FIRE" in stype or "ROW" in stype:
                    self.trigger_special_vfx("FX_FIRE", (board_cx, board_cy), 0.40)
                elif "TRE" in stype or "BỤI" in stype or "BAMBOO" in stype:
                    self.trigger_special_vfx("FX_BAMBOO", (board_cx, board_cy), 0.40)

    def trigger_special_vfx(self, key: str, center_pos: Tuple[int, int], duration: float = 0.35):
        self.special_vfx.append({
            "key": key,
            "center": center_pos,
            "timer": 0.0,
            "duration": duration
        })

    def update(self, dt: float, is_enemy_turn: bool = False):
        # Update screen shake
        self.screen_shake = max(0.0, self.screen_shake - dt * 16.0)

        # Update Match-3 tile pop animations
        for pe in self.pop_effects:
            pe["timer"] += dt
        self.pop_effects = [pe for pe in self.pop_effects if pe["timer"] < pe["duration"]]

        # Update sparkle particles
        for pt in self.particles:
            pt["life"] += dt
            pt["x"] += pt["vx"] * dt
            pt["y"] += pt["vy"] * dt
            pt["vy"] += 120 * dt
        self.particles = [pt for pt in self.particles if pt["life"] < pt["max_life"]]

        # Update special VFX
        for sv in self.special_vfx:
            sv["timer"] += dt
        self.special_vfx = [sv for sv in self.special_vfx if sv["timer"] < sv["duration"]]

        # Update flying energy projectiles (Game Juice)
        import random
        for p in self.projectiles:
            p["timer"] += dt
            if p["timer"] < 0:
                continue
            prog = min(1.0, p["timer"] / max(0.01, p["duration"]))
            p["x"] = p["start_x"] + (p["target_x"] - p["start_x"]) * (prog * prog)
            p["y"] = p["start_y"] + (p["target_y"] - p["start_y"]) * prog
        
        expired_p = [p for p in self.projectiles if p["timer"] >= p["duration"]]
        for exp in expired_p:
            for _ in range(4):
                angle = random.uniform(0, 2 * math.pi)
                spd = random.uniform(30, 80)
                self.particles.append({
                    "x": exp["target_x"], "y": exp["target_y"],
                    "vx": math.cos(angle) * spd, "vy": math.sin(angle) * spd,
                    "color": exp["color"], "radius": 2.5, "life": 0.0, "max_life": 0.22
                })
        self.projectiles = [p for p in self.projectiles if p["timer"] < p["duration"]]

        # Update popping damage numbers
        for fn in self.floating_numbers:
            fn["timer"] += dt
            fn["y"] -= 35 * dt
        self.floating_numbers = [fn for fn in self.floating_numbers if fn["timer"] < fn["duration"]]

        # Update elastic bounce-back animation
        if self.bounce_effect:
            self.bounce_effect["timer"] += dt
            if self.bounce_effect["timer"] >= self.bounce_effect["duration"]:
                self.bounce_effect = None

        # Update Yu-Gi-Oh turn counters
        self.lunge_timer = max(0.0, self.lunge_timer - dt)
        if self.lunge_timer <= 0:
            self.lunge_enemy_idx = -1
        self.enemy_banner_timer = max(0.0, self.enemy_banner_timer - dt)
        self.player_banner_timer = max(0.0, self.player_banner_timer - dt)

        # Update Iron Rod break cutscene timer (completely fixes permanent red screen bug in Phase 3)
        if getattr(self, "sword_break_timer", 0.0) > 0:
            self.sword_break_timer = max(0.0, self.sword_break_timer - dt)
            if self.sword_break_timer <= 0:
                self.broken_sword_shards.clear()

        # Update Thanh Giong attack strike timer
        if getattr(self, "hero_attack_timer", 0.0) > 0:
            self.hero_attack_timer = max(0.0, self.hero_attack_timer - dt)

        # Update semi-auto Auto-Slide mode (Cinematic 2.5D with Board-Lock)
        self._enemy_turn = is_enemy_turn
        force = self.is_marching or self.sword_break_timer > 0
        want = (self.hero_attack_timer > 0 or self.lunge_enemy_idx >= 0 or self.enemy_banner_timer > 0
                or is_enemy_turn or self.pending_collapse)

        if self.is_collapsed:
            # Already in battlefield view: nothing left waiting to collapse.
            self.pending_collapse = False
            self._collapse_wait = 0.0
        elif self.auto_slide_mode:
            if force:
                self.is_collapsed = True
                self.pending_collapse = False
                self._collapse_wait = 0.0
            elif want and self._phase in AUTO_POP_BATTLE_PHASES:
                self._collapse_wait += dt
                if not self._board_fx_active() or self._collapse_wait >= COLLAPSE_MAX_WAIT_SEC:
                    self.is_collapsed = True
                    self.pending_collapse = False
                    self._collapse_wait = 0.0
            else:
                self._collapse_wait = 0.0
                self.pending_collapse = False      # Phase does not auto-collapse: clear pending flag so it never gets stuck

        # Diagnostics when locked - log once every 4 seconds
        if not hasattr(self, "_lock_log_t"):
            self._lock_log_t = 0.0
        if self.is_collapsed and not self.can_open_board():
            self._lock_log_t += dt
            if self._lock_log_t >= 4.0:
                self._lock_log_t = 0.0
                print("[BoardLock]", self.open_block_reasons())
        else:
            self._lock_log_t = 0.0

        # Update marching movement along the straight road
        if self.is_marching:
            self.march_timer -= dt
            self.road_scroll_offset += dt * 140.0
            if self.march_timer <= 0:
                self.is_marching = False
        elif self.is_collapsed:
            self.road_scroll_offset += dt * 15.0

        # Update enemy death animation registry
        for k in self._death_t:
            self._death_t[k] += dt

        # Update Battle VFX
        for bv in self.battle_vfx:
            bv["timer"] += dt
        self.battle_vfx = [bv for bv in self.battle_vfx if bv["timer"] < bv["duration"]]

        # Update enemy hit recoil shake timer
        for k in list(self._enemy_hit_shake.keys()):
            self._enemy_hit_shake[k] = max(0.0, self._enemy_hit_shake[k] - dt)
            if self._enemy_hit_shake[k] <= 0:
                del self._enemy_hit_shake[k]

    def render_all(
        self,
        board: List[List[Tile]],
        state: BattleState,
        equipment_list: List[EquipmentItem],
        selected_cell: Optional[Tuple[int, int]] = None,
        hint_cells: Optional[Tuple[Tuple[int, int], Tuple[int, int]]] = None,
        lang: str = "vi",
        selected_skill: Optional[EquipmentKind] = None,
        enemy_intents: Optional[List[dict]] = None
    ):
        self.selected_skill_kind = selected_skill
        self._phase = state.phase
        # Sync death registry
        self._sync_death_registry(state)
        # Store intent map
        if enemy_intents is not None:
            self._intents = {a["enemy_idx"]: a for a in enemy_intents}
        # Full-screen folk art background synchronized with the current Phase
        full_bg = self.asset_mgr.get_background_frame(state.phase, (SCREEN_WIDTH, SCREEN_HEIGHT))
        if full_bg:
            self.surface.blit(full_bg, (0, 0))
            dark_dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            dark_dim.fill((16, 18, 24, 150))
            self.surface.blit(dark_dim, (0, 0))
        else:
            self.surface.fill(COLOR_SLATE_DARK)
        self.parallax_offset = (self.parallax_offset + 0.3) % SCREEN_WIDTH
        self._lang = lang
        t = I18N.get(lang, I18N["vi"])

        # Update Bottom Action Bar button labels
        self.btn_pause.text = t["btn_pause_upper"]
        self.btn_hint.text = t["btn_hint_upper"]

        # Update OPEN BOARD button
        self.btn_toggle_road.enabled = self.can_open_board()
        self.btn_toggle_road.text = t["btn_open_board"]

        equip_names = t["equip_names"]
        if self.selected_skill_kind:
            skill_name = equip_names.get(self.selected_skill_kind.value, t["btn_skill"])
            k_val = self.selected_skill_kind.value
            curr_p = state.equipment_energy.get(k_val, 0)
            max_p = state.equipment_max_energy[k_val]
            is_ready = (curr_p >= max_p)
            self.btn_cast.text = (
                t["cast_prefix_fmt"].format(name=skill_name.upper())
                if is_ready else f"{skill_name.upper()} ({curr_p}/{max_p})"
            )
            self.btn_cast.bg_color = COLOR_RED_GAC if is_ready else (60, 46, 38)
            self.btn_cast.enabled = (state.phase >= 2 and is_ready and not getattr(state, "skill_used", False))
        else:
            if state.phase == 1:
                if getattr(state, "can_advance_phase", False):
                    self.btn_cast.text = t["btn_stretch_battle"]
                    self.btn_cast.bg_color = COLOR_GOLD_RICE
                    self.btn_cast.enabled = True
                else:
                    self.btn_cast.text = t["btn_grow_giong"]
                    self.btn_cast.bg_color = (44, 34, 28)
                    self.btn_cast.enabled = False
            else:
                # Auto-scan if any treasure has accumulated enough Tokens
                ready_k = None
                for k_cand in SKILL_ORDER:
                    if state.equipment_energy.get(k_cand.value, 0) >= state.equipment_max_energy[k_cand.value]:
                        ready_k = k_cand
                        break
                if ready_k:
                    k_name = equip_names.get(ready_k.value, t["btn_skill"])
                    self.btn_cast.text = t["cast_prefix_fmt"].format(name=k_name.upper())
                    self.btn_cast.bg_color = COLOR_RED_GAC
                    self.btn_cast.enabled = not getattr(state, "skill_used", False)
                else:
                    self.btn_cast.text = t["btn_gather_tokens"]
                    self.btn_cast.bg_color = (44, 34, 28)
                    self.btn_cast.enabled = False

        # 1. Draw the 5 UI Tiers matching Reference Layout 100%
        self._render_tier1_hud(state, t)
        if self.is_collapsed:
            self._render_battlefield(state, t, pygame.Rect(SCENE_RECT), False, self._intents)
        else:
            self._render_battle_strip(state, t, self._intents)
        self._render_tier3_equipment(state, equipment_list, t)
        self._render_tier4_grid(board, selected_cell, hint_cells, state)
        self._render_tier5_actions()

        # 2. Draw Transition Banners if active
        self._render_banners(state)

        # 3. Draw Food Guidebook (Codex Modal) if open
        if self.show_codex:
            self._render_codex_modal(t)

        # 4. Boss Ultimate & Iron Rod Break Cutscene (Climax Phase 2)
        if getattr(self, "sword_break_timer", 0.0) > 0:
            self._render_sword_break_cinematic()

        # 5. Draw Game Juice effects (Flying projectiles & Popping damage numbers)
        self._render_juice_effects()

    def _render_juice_effects(self):
        """Draw flying projectiles and popping damage numbers for Game Feel"""
        # 1. Draw flying energy projectiles
        for p in self.projectiles:
            if p.get("timer", 0) < 0:
                continue
            sz = int(p.get("size", 6))
            glow = pygame.Surface((sz * 4, sz * 4), pygame.SRCALPHA)
            col = p.get("color", (255, 230, 80))
            pygame.draw.circle(glow, (*col, 120), (sz * 2, sz * 2), int(sz * 1.8))
            pygame.draw.circle(glow, (255, 255, 255), (sz * 2, sz * 2), max(2, int(sz * 0.7)))
            self.surface.blit(glow, (int(p["x"] - sz * 2), int(p["y"] - sz * 2)))

        # 2. Draw popping damage numbers
        f_num = FontManager.get_font(13, bold=True)
        for fn in self.floating_numbers:
            dur = max(0.01, fn.get("duration", 0.85))
            ratio = min(1.0, max(0.0, fn["timer"] / dur))
            alpha = int(255 * (1.0 - ratio))
            txt_surf = f_num.render(fn["text"], True, fn["color"])
            txt_surf.set_alpha(alpha)
            # Dark drop shadow
            sh_surf = f_num.render(fn["text"], True, (15, 10, 5))
            sh_surf.set_alpha(alpha)
            self.surface.blit(sh_surf, (int(fn["x"] - txt_surf.get_width() // 2 + 1), int(fn["y"] + 1)))
            self.surface.blit(txt_surf, (int(fn["x"] - txt_surf.get_width() // 2), int(fn["y"])))

    def _render_sword_break_cinematic(self):
        if getattr(self, "sword_break_timer", 0.0) <= 0:
            return

        # Fade-out transparency based on remaining time, never stays permanently red
        fade_ratio = min(1.0, max(0.0, self.sword_break_timer / max(0.1, self.sword_break_duration)))
        alpha = int(140 * fade_ratio)
        if alpha <= 0:
            return

        overlay_slash = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay_slash.fill((42, 14, 18, alpha))
        self.surface.blit(overlay_slash, (0, 0))

        # Slash mark tearing across the board (fades out over time)
        line_alpha = int(220 * fade_ratio)
        slash_surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        pygame.draw.line(slash_surf, (200, 45, 35, line_alpha), (16, 178), (404, 522), 8)
        pygame.draw.line(slash_surf, (255, 245, 220, line_alpha), (20, 180), (400, 520), 4)
        self.surface.blit(slash_surf, (0, 0))

        # Broken Iron Rod shards flying out to both sides
        f_iron = self.asset_mgr.gif_frames.get("EQUIP_IRON_ROD", [])
        for shard in self.broken_sword_shards:
            shard["x"] += shard["vx"]
            shard["y"] += shard["vy"]
            shard["vy"] += 0.35
            shard["rot"] += shard["vrot"]
            if f_iron:
                half_surf = pygame.transform.rotate(f_iron[0], shard["rot"])
                half_surf.set_alpha(int(255 * fade_ratio))
                self.surface.blit(half_surf, half_surf.get_rect(center=(int(shard["x"]), int(shard["y"]))))

        # Solemn classical-style banner box following traditional aesthetics, fades out with the effect
        banner_rect = pygame.Rect(15, 270, 390, 85)
        banner_surf = pygame.Surface((390, 85), pygame.SRCALPHA)
        banner_surf.fill((28, 16, 18, int(240 * fade_ratio)))
        pygame.draw.rect(banner_surf, (255, 215, 0, int(220 * fade_ratio)), (0, 0, 390, 85), width=2, border_radius=10)
        pygame.draw.rect(banner_surf, (180, 45, 35, int(180 * fade_ratio)), (3, 3, 384, 79), width=1, border_radius=8)
        t = I18N.get(getattr(self, "_lang", "vi"), I18N["vi"])
        f_b1 = FontManager.get_font(11, bold=True)
        f_b2 = FontManager.get_font(10, bold=True)
        t_b1 = f_b1.render(t["phase3_cutscene_l1"], True, (255, 120, 100))
        t_b2 = f_b2.render(t["phase3_cutscene_l2"], True, COLOR_GOLD_RICE)
        t_b1.set_alpha(int(255 * fade_ratio))
        t_b2.set_alpha(int(255 * fade_ratio))
        banner_surf.blit(t_b1, t_b1.get_rect(center=(195, 28)))
        banner_surf.blit(t_b2, t_b2.get_rect(center=(195, 58)))
        self.surface.blit(banner_surf, (15, 270))

    # ==================== TIER 1: HUD & PROGRESS (Y: 0 - 80) ====================
    def _render_tier1_hud(self, state: BattleState, t: dict):
        hud_box = pygame.Rect(4, 4, SCREEN_WIDTH - 8, 72)
        pygame.draw.rect(self.surface, COLOR_BRONZE_DARK, hud_box, border_radius=10)
        pygame.draw.rect(self.surface, COLOR_GOLD_RICE, hud_box, width=2, border_radius=10)

        # Thanh Giong Avatar frame on the left (56x56 px) - square on all 4 corners
        avatar_rect = pygame.Rect(10, 10, 56, 56)
        pygame.draw.rect(self.surface, (20, 16, 14), avatar_rect, border_radius=0)
        pygame.draw.rect(self.surface, COLOR_GOLD_RICE, avatar_rect, width=2, border_radius=0)

        if state.phase == 1:
            ava_key = "GIONG_BABY"
        elif state.phase == 2:
            ava_key = "GIONG_SUB"
        else:
            ava_key = "GIONG_ULTRA"
        frames = self.asset_mgr.gif_frames.get(ava_key) or self.asset_mgr.gif_frames.get("GIONG_ADULT", [])
        if frames:
            f = frames[(self.asset_mgr.frame_ticker // 10) % len(frames)]
            f_scaled = pygame.transform.smoothscale(f, (50, 50))
            self.surface.blit(f_scaled, f_scaled.get_rect(center=avatar_rect.center))
        else:
            txt_ava = FontManager.get_font(18, bold=True).render("TG", True, COLOR_CREAM_WHITE)
            self.surface.blit(txt_ava, txt_ava.get_rect(center=avatar_rect.center))

        # Green HP bar + cyan virtual Shield overlay: (74, 10, 226, 16)
        hp_text = f"{state.giong_hp}/{state.giong_max_hp}"
        if state.giong_shield > 0:
            hp_text += f" (+{state.giong_shield} {t['shield']})"
        ProgressBar.render(
            self.surface,
            (74, 10, 226, 16),
            current=state.giong_hp,
            maximum=state.giong_max_hp,
            fill_color=(46, 190, 100),
            text_label="" if state.giong_shield > 0 else hp_text
        )
        if state.giong_shield > 0:
            # Draw cyan virtual Shield bar/border overlaid directly on the HP bar
            sh_ratio = min(1.0, state.giong_shield / max(1, state.giong_max_hp))
            sh_w = max(6, int(226 * sh_ratio))
            sh_surf = pygame.Surface((sh_w, 16), pygame.SRCALPHA)
            sh_surf.fill((80, 200, 255, 130))
            self.surface.blit(sh_surf, (74, 10))
            pygame.draw.rect(self.surface, (110, 225, 255), (74, 10, 226, 16), width=2, border_radius=4)
            t_hp = FontManager.render_outlined(hp_text, size=10, color=COLOR_CREAM_WHITE, bold=True)
            self.surface.blit(t_hp, t_hp.get_rect(center=(74 + 113, 18)))

        # Gold progress bar: (74, 30, 226, 14)
        pct = state.get_progress_percent()
        if state.phase == 1:
            p_label = t["growth_pct_fmt"].format(pct=int(pct * 100))
            p_color = COLOR_GOLD_RICE
        elif state.phase == 2:
            p_label = t["battle_pct_fmt"].format(pct=int(pct * 100))
            p_color = COLOR_AMBER_ORANGE
        else:
            p_label = t["survival_left_fmt"].format(left=state.max_rounds - state.current_round + 1)
            p_color = COLOR_RED_GAC

        ProgressBar.render(
            self.surface,
            (74, 30, 226, 14),
            current=pct * 100,
            maximum=100,
            fill_color=p_color,
            text_label=p_label
        )

        # Small hint line below progress bar: bright and high-contrast
        f_hint = FontManager.get_font(10, bold=True)
        if state.phase == 1:
            hint_msg = t["hint_p1"]
        elif state.phase == 2:
            hint_msg = t["hint_p2"]
        else:
            hint_msg = t["hint_p3"]
        t_hint = f_hint.render(hint_msg, True, (240, 232, 212))
        self.surface.blit(t_hint, (74, 52))

        # Right block (right-aligned: 410 px) - crisp digits with 1px dark outline, avoiding [?] button
        lbl_round = FontManager.render_outlined(
            t["round_fmt"].format(cur=state.current_round, max=state.max_rounds),
            size=12, color=COLOR_CREAM_WHITE, bold=True
        )
        self.surface.blit(lbl_round, lbl_round.get_rect(midright=(410, 17)))

        score_str = t["score_fmt"].format(score=state.score)
        score_sz = 11 if len(score_str) <= 11 else 10
        lbl_score = FontManager.render_outlined(score_str, size=score_sz, color=COLOR_GOLD_RICE, bold=True)
        self.surface.blit(lbl_score, lbl_score.get_rect(midright=(410, 36)))

        phase_str = t["phase1_name"] if state.phase == 1 else (t["phase2_name"] if state.phase == 2 else t["phase3_name"])
        lbl_phase = FontManager.render_outlined(phase_str, size=11, color=COLOR_AMBER_ORANGE, bold=True)
        self.surface.blit(lbl_phase, lbl_phase.get_rect(midright=(410, 56)))

        # Small Food Guidebook (Codex) button placed safely
        self.btn_codex.render(self.surface)

    # ==================== TIER 2: 2.5D PERSPECTIVE FOLK BATTLEFIELD (BLACK MYTH WUKONG) ====================
    def _render_battle_strip(self, state: BattleState, t: dict, intents: dict):
        r = pygame.Rect(BATTLE_STRIP_RECT)
        pygame.draw.rect(self.surface, (26, 20, 16), r, border_radius=10)
        self._render_battlefield(state, t, r, True, intents)
        pygame.draw.rect(self.surface, COLOR_GOLD_RICE, r, width=2, border_radius=10)
        if self.auto_slide_mode:
            self.btn_view_battle.text = t.get("btn_view_battle", "PHÓNG TO")
            self.btn_view_battle.render(self.surface)

    def _render_tier2_arena(self, state: BattleState, t: dict):
        """Legacy wrapper - kept for compatibility."""
        if not self.is_collapsed:
            return
        self._render_battlefield(state, t, pygame.Rect(SCENE_RECT), False, self._intents)

    def _draw_enemy_health_bar(
        self,
        enemy: Enemy,
        en_x: int,
        top_y: int,
        bar_w: int,
        bar_h: int,
        sc: float,
        is_boss: bool = False
    ):
        """Draw overhead enemy health bar with hit recoil shake and smooth yellow damage buffer drain"""
        eid = id(enemy)
        curr_hp = max(0, enemy.hp)
        max_hp = max(1, enemy.max_hp)

        # 1. Initialize & track draining HP
        if eid not in self._enemy_display_hp:
            self._enemy_display_hp[eid] = float(curr_hp)
        else:
            prev = self._enemy_display_hp[eid]
            if curr_hp < prev:
                # Enemy just took damage! Trigger Hit Shake
                if eid not in self._enemy_hit_shake:
                    self._enemy_hit_shake[eid] = 0.35
                # Smoothly drain yellow buffer toward current HP
                diff = prev - curr_hp
                drain_speed = max(40.0, diff * 5.0)
                self._enemy_display_hp[eid] = max(float(curr_hp), prev - drain_speed * (1.0 / 60.0))
            elif curr_hp > prev:
                self._enemy_display_hp[eid] = float(curr_hp)
            else:
                self._enemy_display_hp[eid] = float(curr_hp)

        disp_hp = self._enemy_display_hp[eid]
        bx = en_x - bar_w // 2
        by = top_y
        rad = max(2, int(3 * sc))

        # 2. Health bar background frame (Dark)
        bg_rect = pygame.Rect(bx, by, bar_w, bar_h)
        pygame.draw.rect(self.surface, (20, 14, 16), bg_rect, border_radius=rad)

        # 3. Amber-yellow buffer bar (Damage Buffer - recently lost HP)
        if disp_hp > curr_hp:
            disp_pct = max(0.0, min(1.0, disp_hp / max_hp))
            disp_w = int(bar_w * disp_pct)
            if disp_w > 0:
                buff_rect = pygame.Rect(bx, by, disp_w, bar_h)
                pygame.draw.rect(self.surface, (255, 205, 50), buff_rect, border_radius=rad)

        # 4. Actual HP bar (Vibrant Green -> Amber Orange -> Crimson Red)
        act_pct = max(0.0, min(1.0, curr_hp / max_hp))
        act_w = int(bar_w * act_pct)
        if act_w > 0:
            if act_pct > 0.5:
                hp_col = (46, 204, 113)  # Healthy green
            elif act_pct > 0.25:
                hp_col = (243, 156, 18)  # Warning amber
            else:
                hp_col = (231, 76, 60)   # Critical red
            act_rect = pygame.Rect(bx, by, act_w, bar_h)
            pygame.draw.rect(self.surface, hp_col, act_rect, border_radius=rad)

        # 5. Protective golden metallic border
        border_col = COLOR_GOLD_RICE if is_boss else (190, 175, 140)
        pygame.draw.rect(self.surface, border_col, bg_rect, width=max(1, int(sc)), border_radius=rad)

        # 6. Crisp outlined HP numbers (e.g., 350/400)
        f_size = max(8, int((10 if is_boss else 8.5) * sc))
        txt_str = f"{curr_hp}/{max_hp}" if (bar_w >= 36) else f"{curr_hp}"
        txt_main = FontManager.render_outlined(txt_str, size=f_size, color=(255, 255, 255), bold=True)
        c_pos = (bx + bar_w // 2, by + bar_h // 2)
        self.surface.blit(txt_main, txt_main.get_rect(center=c_pos))

    def _render_battlefield(self, state: BattleState, t: dict, rect: pygame.Rect, compact: bool, intents: dict):
        x = rect.x
        y = rect.y
        w = rect.w
        h = rect.h
        sc = BATTLE_STRIP_SPRITE_SCALE if compact else 1.0

        # Set clip region
        self.surface.set_clip(rect)

        bg_frame = self.asset_mgr.get_background_frame(state.phase, (w, h))
        if bg_frame:
            scene_bg = bg_frame.copy()
        else:
            # 1. Atmospheric Night Sky Gradient (cached)
            if h not in self._sky_surfaces:
                sky_surf = pygame.Surface((w, h))
                for i in range(h):
                    k = i / max(1, h)
                    r_c = int(18 + 26 * k)
                    g_c = int(22 + 30 * k)
                    b_c = int(36 + 40 * k)
                    pygame.draw.line(sky_surf, (r_c, g_c, b_c), (0, i), (w, i))
                self._sky_surfaces[h] = sky_surf

            scene_bg = self._sky_surfaces[h].copy()

            # 2. Mount Soc Son ridges flanking the road (Perspective Side Mountains)
            pygame.draw.polygon(scene_bg, (26, 30, 48), [
                (0, h), (0, int(h * 0.25)), (55, int(h * 0.12)), (115, int(h * 0.40)), (145, int(h * 0.60)), (0, h)
            ])
            pygame.draw.polygon(scene_bg, (26, 30, 48), [
                (w, h), (w, int(h * 0.25)), (w - 55, int(h * 0.12)), (w - 115, int(h * 0.40)), (w - 145, int(h * 0.60)), (w, h)
            ])
            pygame.draw.polygon(scene_bg, (36, 42, 64), [
                (0, h), (0, int(h * 0.45)), (75, int(h * 0.22)), (135, int(h * 0.55)), (160, int(h * 0.75)), (0, h)
            ])
            pygame.draw.polygon(scene_bg, (36, 42, 64), [
                (w, h), (w, int(h * 0.45)), (w - 75, int(h * 0.22)), (w - 135, int(h * 0.55)), (w - 160, int(h * 0.75)), (w, h)
            ])

            # Drifting five-colored clouds
            cloud_frames = self.asset_mgr.gif_frames.get("CLOUD_ASCEND", [])
            if cloud_frames:
                cf = cloud_frames[(self.asset_mgr.frame_ticker // 10) % len(cloud_frames)]
                c_scaled = pygame.transform.smoothscale(cf, (85, 45))
                c_offset = int(self.parallax_offset * 0.4)
                scene_bg.blit(c_scaled, ((20 + c_offset) % (w + 100) - 80, 8))
                scene_bg.blit(c_scaled, ((240 + c_offset) % (w + 100) - 80, 18))

        # 3. Straight 2.5D perspective road
        if compact:
            top_y = 8
            bot_y = h - 8
        else:
            top_y = 12
            bot_y = h - 10
        cx = rect.centerx

        top_rw = int(96 * sc)
        bot_rw = int(140 + h * 0.46)
        road_poly = [
            (cx - top_rw // 2, top_y),
            (cx + top_rw // 2, top_y),
            (cx + bot_rw // 2, bot_y),
            (cx - bot_rw // 2, bot_y)
        ]
        road_surf = pygame.Surface((w, h), pygame.SRCALPHA)
        road_alpha = 85 if bg_frame else 255
        border_alpha = 180 if bg_frame else 255
        pygame.draw.polygon(road_surf, (55, 68, 88, road_alpha), road_poly)
        pygame.draw.line(road_surf, (215, 195, 140, border_alpha), (cx - top_rw // 2, top_y), (cx - bot_rw // 2, bot_y), 3)
        pygame.draw.line(road_surf, (215, 195, 140, border_alpha), (cx + top_rw // 2, top_y), (cx + bot_rw // 2, bot_y), 3)

        for d_ratio in [0.28, 0.52, 0.78]:
            dy = top_y + int((bot_y - top_y) * (d_ratio ** 1.5))
            hw = int((top_rw + (bot_rw - top_rw) * d_ratio) // 2)
            pygame.draw.line(road_surf, (160, 180, 205, border_alpha), (cx - hw + 4, dy), (cx + hw - 4, dy), 1)

        num_stripes = 10
        for s_idx in range(num_stripes):
            base_p = (s_idx + (self.road_scroll_offset % 30.0) / 30.0) / num_stripes
            if 0.05 <= base_p <= 0.95:
                sy1 = top_y + int((bot_y - top_y) * (base_p ** 1.6))
                seg_len = int(6 + 18 * base_p)
                sy2 = min(bot_y - 2, sy1 + seg_len)
                sw = max(2, int(4 * base_p))
                pygame.draw.line(road_surf, (235, 242, 255, border_alpha), (cx, sy1), (cx, sy2), sw)

        scene_bg.blit(road_surf, (0, 0))
        self.surface.blit(scene_bg, (x, y))

        mouse_pos = pygame.mouse.get_pos()
        hovered_enemy_desc = None

        # 4. Thanh Giong character in the road foreground
        hero_x = cx
        hero_y = y + bot_y - int(12 * sc) if compact else y + bot_y - 12

        # Bouncing footstep animation while marching or lunge when Giong attacks
        walk_bounce = 0
        if self.is_marching and not compact:
            walk_bounce = int(4 * abs(math.sin(self.march_timer * 14)))
            hero_y -= walk_bounce
        elif getattr(self, "hero_attack_timer", 0.0) > 0:
            p = self.hero_attack_timer / max(0.1, self.hero_attack_duration)
            lunge_dist = int(55 * math.sin(p * math.pi) * sc)
            hero_y -= lunge_dist
            # Golden shock slash trail toward the enemy forces
            pygame.draw.line(self.surface, (255, 235, 120), (hero_x, hero_y - int(20*sc)), (hero_x, hero_y - int(110*sc)), int(4*sc))
            pygame.draw.circle(self.surface, COLOR_GOLD_RICE, (hero_x, hero_y - int(110*sc)), int(14*sc))

        # Character drop shadow on the road
        shadow_surf = pygame.Surface((int(64*sc), int(18*sc)), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow_surf, (20, 24, 34, 160), (0, 0, int(64*sc), int(18*sc)))
        self.surface.blit(shadow_surf, shadow_surf.get_rect(center=(hero_x, hero_y + int(4*sc) + walk_bounce)))

        # Draw Thanh Giong Sprite
        if state.phase == 1:
            frames = self.asset_mgr.gif_frames.get("GIONG_BABY", [])
            if frames:
                f = frames[(self.asset_mgr.frame_ticker // 8) % len(frames)]
                f_scaled = self._scaled("GIONG_BABY", f, sc)
                self.surface.blit(f_scaled, f_scaled.get_rect(midbottom=(hero_x, hero_y)))
            else:
                pygame.draw.circle(self.surface, COLOR_GOLD_RICE, (hero_x, hero_y - int(25*sc)), int(24*sc))
        else:
            hero_key = "GIONG_SUB" if state.phase == 2 else "GIONG_ULTRA"
            adult_frames = self.asset_mgr.gif_frames.get(hero_key) or self.asset_mgr.gif_frames.get("GIONG_ADULT", [])
            if adult_frames:
                f = adult_frames[(self.asset_mgr.frame_ticker // 6) % len(adult_frames)]
                f_scaled = self._scaled(hero_key, f, sc)
                self.surface.blit(f_scaled, f_scaled.get_rect(midbottom=(hero_x, hero_y)))
            else:
                pygame.draw.circle(self.surface, COLOR_GOLD_RICE, (hero_x, hero_y - int(25*sc)), int(26*sc))

        # Protective Shield Aura Effect
        if getattr(state, "giong_shield", 0) > 0 or getattr(state, "is_parrying", False):
            aura_w = int(114 * sc)
            aura_h = int(92 * sc)
            aura_surf = pygame.Surface((aura_w, aura_h), pygame.SRCALPHA)
            pulse = int(3 * sc * math.sin(pygame.time.get_ticks() * 0.006))
            pygame.draw.ellipse(aura_surf, (100, 195, 245, 60), (4, 4, aura_w - 8, aura_h - 8))
            pygame.draw.ellipse(aura_surf, (160, 225, 255, 180), (4, 4, aura_w - 8, aura_h - 8), width=int(2*sc))
            pygame.draw.ellipse(aura_surf, (200, 240, 255, 120), (8 - pulse, 8 - pulse, aura_w - 16 + pulse * 2, aura_h - 16 + pulse * 2), width=int(sc))
            idle_shield_frames = self.asset_mgr.gif_frames.get("FX_SHIELD_IDLE", [])
            if idle_shield_frames:
                sf = idle_shield_frames[(self.asset_mgr.frame_ticker // 10) % len(idle_shield_frames)]
                sf_scaled = self._scaled("FX_SHIELD_IDLE", sf, sc)
                aura_surf.blit(sf_scaled, sf_scaled.get_rect(center=(aura_w // 2, aura_h // 2)))
            self.surface.blit(aura_surf, aura_surf.get_rect(center=(hero_x, hero_y - int(34*sc))))
            if not compact:
                if getattr(state, "is_parrying", False):
                    lbl_parry = FontManager.get_font(9, bold=True).render(t["parry_badge"], True, COLOR_GOLD_RICE)
                    self.surface.blit(lbl_parry, lbl_parry.get_rect(center=(hero_x, hero_y - int(84*sc))))
                elif getattr(state, "giong_shield", 0) > 0:
                    lbl_sh = FontManager.get_font(9, bold=True).render(
                        t["shield_badge_fmt"].format(shield=state.giong_shield), True, (130, 220, 255)
                    )
                    self.surface.blit(lbl_sh, lbl_sh.get_rect(center=(hero_x, hero_y - int(84*sc))))

        # Thanh Giong HP bar and Name
        hp_bar_w = int(90 * sc)
        hp_bar_h = int(7 * sc)
        hp_bar_x = hero_x - hp_bar_w // 2
        hp_bar_y = hero_y + int(7 * sc) + walk_bounce
        pygame.draw.rect(self.surface, (20, 16, 14), (hp_bar_x, hp_bar_y, hp_bar_w, hp_bar_h), border_radius=int(3*sc))
        g_fill = max(0, min(hp_bar_w, int(hp_bar_w * (state.giong_hp / max(1, state.giong_max_hp)))))
        pygame.draw.rect(self.surface, (46, 204, 113), (hp_bar_x, hp_bar_y, g_fill, hp_bar_h), border_radius=int(3*sc))
        pygame.draw.rect(self.surface, (15, 40, 20), (hp_bar_x, hp_bar_y, hp_bar_w, hp_bar_h), width=int(sc), border_radius=int(3*sc))
        f_gname = FontManager.get_font(max(7, int(9*sc)), bold=True)
        txt_gn = f_gname.render(t["hero_name"], True, COLOR_GOLD_RICE)
        self.surface.blit(txt_gn, txt_gn.get_rect(midright=(hp_bar_x - int(6*sc), hp_bar_y + int(3*sc))))

        if not compact:
            phase_subtext = t["phase1_sub"] if state.phase == 1 else (t["phase2_sub"] if state.phase == 2 else t["phase3_sub"])
            txt_psub = FontManager.get_font(9, bold=True).render(phase_subtext, True, COLOR_GOLD_RICE)
            self.surface.blit(txt_psub, txt_psub.get_rect(midleft=(hp_bar_x + hp_bar_w + 10, hp_bar_y + 3)))

        # 5. Enemies & Enemy General on the straight road
        if state.phase >= 2:
            # Ground Y position
            if compact:
                en_ground_y = y + top_y + int((bot_y - top_y) * 0.55)
            else:
                en_ground_y = y + top_y + int((bot_y - top_y) * 0.36)

            is_flash = (self.asset_mgr.frame_ticker // 12) % 2 == 0

            if state.phase == 2:
                # Phase 2: Iterate all enemies (using ORIGINAL indices)
                pos_map = {0: 160, 1: 190, 2: 280, 3: 245}
                for idx in range(min(4, len(state.enemies))):
                    enemy = state.enemies[idx]
                    if not self._enemy_visible(enemy):
                        continue

                    is_boss = enemy.is_boss
                    en_x = 245 if is_boss else pos_map.get(idx, 160 + idx * 36)
                    en_y = en_ground_y + (4 if not is_boss else 0)

                    # Death animation
                    dp = self._death_progress(enemy)
                    if dp >= 0:
                        # Draw death animation
                        death_key = "BOSS_DEATH" if is_boss else "ENEMY_DEATH"
                        death_frames = self.asset_mgr.gif_frames.get(death_key, [])
                        if death_frames:
                            f_idx = min(len(death_frames) - 1, int(dp * len(death_frames)))
                            ef = death_frames[f_idx]
                            alpha = 255 if dp < 0.6 else int(255 * (1 - dp))
                            ef = ef.copy()
                            ef.set_alpha(alpha)
                            ef_scaled = self._scaled(death_key, ef, sc)
                            self.surface.blit(ef_scaled, ef_scaled.get_rect(midbottom=(en_x, en_y)))
                        continue

                    # Compute hit recoil shake offset
                    eid = id(enemy)
                    shake_offset = 0
                    if self._enemy_hit_shake.get(eid, 0) > 0:
                        st = self._enemy_hit_shake[eid]
                        shake_offset = int(math.sin(st * 45.0) * 3.5 * sc)
                    final_en_x = en_x + shake_offset

                    # Animation of enemy general/soldiers diving forward sequentially to attack Thanh Giong
                    dive_offset_y = 0
                    if getattr(self, "lunge_timer", 0.0) > 0 and getattr(self, "lunge_enemy_idx", -1) == idx:
                        lp = self.lunge_timer / max(0.1, getattr(self, "lunge_duration", 0.65))
                        dive_offset_y = int(50 * math.sin(lp * math.pi) * sc)
                    final_en_y = en_y + dive_offset_y

                    sw = int((44 if is_boss else 28) * sc)
                    pygame.draw.ellipse(self.surface, (20, 24, 34, 150), (final_en_x - sw // 2, final_en_y + int(sc), sw, int(10*sc)))

                    # Sprite
                    if is_boss:
                        en_frames = self.asset_mgr.gif_frames.get("ENEMY_BOSS_SOUTH") or self.asset_mgr.gif_frames.get("ENEMY_BOSS_P2", [])
                        head_h = int(78 * sc)
                    elif enemy.type == EnemyType.SHIELDMAN:
                        en_frames = self.asset_mgr.gif_frames.get("ENEMY_SHIELD", [])
                        head_h = int(42 * sc)
                    elif enemy.type == EnemyType.ARCHER:
                        en_frames = self.asset_mgr.gif_frames.get("ENEMY_ARCHER", [])
                        head_h = int(42 * sc)
                    else:
                        en_frames = self.asset_mgr.gif_frames.get("ENEMY_SPEAR", [])
                        head_h = int(42 * sc)

                    if en_frames:
                        ef = en_frames[(self.asset_mgr.frame_ticker // 8) % len(en_frames)]
                        ef_scaled = self._scaled(enemy.type.value, ef, sc)
                        self.surface.blit(ef_scaled, ef_scaled.get_rect(midbottom=(final_en_x, final_en_y)))

                    # 1. Draw overhead health bars for enemy group (with RPG hit shake & damage buffer)
                    bar_w = int((56 if is_boss else 36) * sc)
                    bar_h = int((8 if is_boss else 7) * sc)
                    top_bar_y = final_en_y - head_h - bar_h - int(4 * sc)
                    self._draw_enemy_health_bar(enemy, final_en_x, top_bar_y, bar_w, bar_h, sc, is_boss=is_boss)

                    # 2. Stun Stars & Cracked Shield effects
                    if enemy.stun_turns > 0:
                        f_st = FontManager.get_font(max(6, int(8*sc)), bold=True)
                        t_st = f_st.render(t["stun_small_badge"], True, (255, 230, 60))
                        self.surface.blit(t_st, t_st.get_rect(center=(final_en_x, top_bar_y - int(10*sc))))
                    if enemy.type == EnemyType.SHIELDMAN and getattr(enemy, "shield_cracked", False):
                        f_crk = FontManager.get_font(max(6, int(7*sc)), bold=True)
                        t_crk = f_crk.render(t["shield_broken_badge"], True, (240, 80, 80))
                        self.surface.blit(t_crk, t_crk.get_rect(center=(final_en_x, final_en_y + int(10*sc))))

                    # Tooltip hover
                    if not compact:
                        hit_w = int((70 if is_boss else 34) * sc)
                        hit_h = head_h + int(8*sc)
                        enemy_hit = pygame.Rect(final_en_x - hit_w // 2, final_en_y - hit_h, hit_w, hit_h)
                        if enemy_hit.collidepoint(mouse_pos):
                            intent = intents.get(idx)
                            if intent:
                                hovered_enemy_desc = intent.get("desc", f"{enemy.name}: {enemy.hp}/{enemy.max_hp} HP")
                            else:
                                hovered_enemy_desc = f"{enemy.name}: {enemy.hp}/{enemy.max_hp} HP"

            elif state.phase == 3:
                # Phase 3: Boss
                enemy = state.enemies[0] if state.enemies else None
                if enemy and self._enemy_visible(enemy):
                    en_x = cx
                    if compact:
                        en_y = en_ground_y
                        head_offset = int(86 * sc)
                        badge_offset = int(112 * sc)
                        boss_frames = self.asset_mgr.gif_frames.get("ENEMY_BOSS_SOUTH", [])
                        bar_w = int(60 * sc)
                    else:
                        en_y = y + top_y + int((bot_y - top_y) * 0.58)
                        head_offset = 136
                        title_offset = 146
                        badge_offset = 168
                        boss_frames = self.asset_mgr.gif_frames.get("ENEMY_BOSS_SOUTH_LOOMING") or self.asset_mgr.gif_frames.get("ENEMY_BOSS_SOUTH", [])
                        bar_w = 130

                    # Death animation
                    dp = self._death_progress(enemy)
                    if dp >= 0:
                        death_frames = self.asset_mgr.gif_frames.get("BOSS_DEATH", [])
                        if death_frames:
                            f_idx = min(len(death_frames) - 1, int(dp * len(death_frames)))
                            ef = death_frames[f_idx]
                            alpha = 255 if dp < 0.6 else int(255 * (1 - dp))
                            ef = ef.copy()
                            ef.set_alpha(alpha)
                            extra_sc = 1.25 if not compact else 1.0
                            ef_scaled = self._scaled("BOSS_DEATH", ef, sc * extra_sc)
                            self.surface.blit(ef_scaled, ef_scaled.get_rect(midbottom=(en_x, en_y)))
                    else:
                        # Compute hit recoil shake offset
                        eid = id(enemy)
                        shake_offset = 0
                        if self._enemy_hit_shake.get(eid, 0) > 0:
                            st = self._enemy_hit_shake[eid]
                            shake_offset = int(math.sin(st * 45.0) * 4.0 * sc)
                        final_en_x = en_x + shake_offset

                        # Enraged Grand Boss diving forward to attack Thanh Giong
                        dive_offset_y = 0
                        if getattr(self, "lunge_timer", 0.0) > 0 and getattr(self, "lunge_enemy_idx", -1) == 0:
                            lp = self.lunge_timer / max(0.1, getattr(self, "lunge_duration", 0.65))
                            dive_offset_y = int(60 * math.sin(lp * math.pi) * sc)
                        final_en_y = en_y + dive_offset_y

                        # Ring under boss
                        ring_w = int((110 if not compact else 70) * sc)
                        ring_surf = pygame.Surface((ring_w, int(24*sc)), pygame.SRCALPHA)
                        pulse = int(170 + 75 * math.sin(self.asset_mgr.frame_ticker * 0.12))
                        pygame.draw.ellipse(ring_surf, (140, 20, 180, pulse), (0, 0, ring_w, int(24*sc)))
                        pygame.draw.ellipse(ring_surf, (255, 40, 80, pulse // 2), (int(10*sc), int(4*sc), ring_w - int(20*sc), int(16*sc)))
                        self.surface.blit(ring_surf, ring_surf.get_rect(center=(final_en_x, final_en_y + int(4*sc))))

                        # Boss sprite
                        if boss_frames:
                            ef = boss_frames[(self.asset_mgr.frame_ticker // 6) % len(boss_frames)]
                            extra_sc = 1.25 if not compact else 1.0
                            ef_scaled = self._scaled("ENEMY_BOSS_SOUTH", ef, sc * extra_sc)
                            self.surface.blit(ef_scaled, ef_scaled.get_rect(midbottom=(final_en_x, final_en_y)))

                        # Intent badge
                        intent = intents.get(0)
                        if intent and state.turn_phase == "PLAYER_TURN":
                            badge_text, bg_c, border_c, txt_c = self._intent_badge(intent)
                            f_in = FontManager.get_font(max(6, int((9 if not compact else 7)*sc)), bold=True)
                            t_in = f_in.render(badge_text, True, txt_c)
                            p_w = t_in.get_width() + int(10*sc)
                            p_h = int((18 if not compact else 14) * sc)
                            p_rect = pygame.Rect(final_en_x - p_w // 2, final_en_y - badge_offset, p_w, p_h)
                            pygame.draw.rect(self.surface, bg_c, p_rect, border_radius=int(5*sc))
                            pygame.draw.rect(self.surface, border_c, p_rect, width=int((2 if not compact else 1)*sc), border_radius=int(5*sc))
                            self.surface.blit(t_in, t_in.get_rect(center=p_rect.center))

                        # Boss Stun effect in Phase 3
                        if enemy.stun_turns > 0:
                            f_st = FontManager.get_font(max(7, int((10 if not compact else 8)*sc)), bold=True)
                            t_st = f_st.render(t["stun_boss_badge"], True, (255, 230, 60))
                            self.surface.blit(t_st, t_st.get_rect(center=(final_en_x, final_en_y - badge_offset - int(16*sc))))

                        # Boss health bar with hit recoil and yellow damage buffer drain
                        boss_bar_h = int((10 if not compact else 8) * sc)
                        self._draw_enemy_health_bar(enemy, final_en_x, final_en_y - head_offset, bar_w, boss_bar_h, sc, is_boss=True)

                        # Boss name (only full mode)
                        if not compact:
                            f_boss_t = FontManager.get_font(10, bold=True)
                            t_bt = f_boss_t.render(t["boss_enraged_title"], True, (255, 230, 140))
                            self.surface.blit(t_bt, t_bt.get_rect(center=(final_en_x, final_en_y - title_offset)))

                        # Tooltip
                        if not compact:
                            boss_hit = pygame.Rect(final_en_x - int(55*sc), final_en_y - int(120*sc), int(110*sc), int(125*sc))
                            if boss_hit.collidepoint(mouse_pos):
                                intent = intents.get(0)
                                if intent:
                                    hovered_enemy_desc = intent.get("desc", f"{enemy.name}: {enemy.hp}/{enemy.max_hp} HP")
                                else:
                                    hovered_enemy_desc = f"{enemy.name}: {enemy.hp}/{enemy.max_hp} HP"

        # 6. Marching banner (full mode only)
        if self.is_marching and not compact:
            banner_surf = pygame.Surface((SCREEN_WIDTH, 48), pygame.SRCALPHA)
            banner_surf.fill((16, 14, 22, 225))
            self.surface.blit(banner_surf, (0, y + int(h * 0.44)))
            pygame.draw.line(self.surface, COLOR_GOLD_RICE, (0, y + int(h * 0.44)), (SCREEN_WIDTH, y + int(h * 0.44)), 1)
            pygame.draw.line(self.surface, COLOR_GOLD_RICE, (0, y + int(h * 0.44) + 48), (SCREEN_WIDTH, y + int(h * 0.44) + 48), 1)
            f_m = FontManager.get_font(12, bold=True)
            t_m = f_m.render(self.march_text or t["march_default"], True, COLOR_GOLD_RICE)
            self.surface.blit(t_m, t_m.get_rect(center=(SCREEN_WIDTH // 2, y + int(h * 0.44) + 24)))

        # 7. Turn banners & tooltip (full mode only)
        if not compact:
            b_w = 360
            b_rect = pygame.Rect(SCREEN_WIDTH // 2 - b_w // 2, y + 5, b_w, 22)

            if hovered_enemy_desc:
                pygame.draw.rect(self.surface, (30, 22, 16), b_rect, border_radius=5)
                pygame.draw.rect(self.surface, COLOR_GOLD_RICE, b_rect, width=1, border_radius=5)
                f_bn = FontManager.get_font(9, bold=True)
                t_bn = f_bn.render(hovered_enemy_desc, True, COLOR_GOLD_RICE)
                self.surface.blit(t_bn, t_bn.get_rect(center=b_rect.center))
            elif self.lunge_timer > 0 and self.lunge_title:
                pygame.draw.rect(self.surface, (30, 22, 16), b_rect, border_radius=5)
                pygame.draw.rect(self.surface, COLOR_GOLD_RICE, b_rect, width=1, border_radius=5)
                f_bn = FontManager.get_font(9, bold=True)
                t_bn = f_bn.render(self.lunge_title, True, COLOR_GOLD_RICE)
                self.surface.blit(t_bn, t_bn.get_rect(center=b_rect.center))
            elif self.enemy_banner_timer > 0 or getattr(state, "turn_phase", "PLAYER_TURN") == "ENEMY_TURN":
                pulse_b = (self.asset_mgr.frame_ticker // 10) % 2 == 0
                b_color = (255, 75, 65) if pulse_b else (255, 195, 60)
                pygame.draw.rect(self.surface, (45, 12, 12), b_rect, border_radius=5)
                pygame.draw.rect(self.surface, b_color, b_rect, width=1, border_radius=5)
                f_bn = FontManager.get_font(10, bold=True)
                t_bn = f_bn.render(t["enemy_turn_banner"], True, b_color)
                self.surface.blit(t_bn, t_bn.get_rect(center=b_rect.center))
            elif self.player_banner_timer > 0:
                pygame.draw.rect(self.surface, (18, 34, 22), b_rect, border_radius=5)
                pygame.draw.rect(self.surface, COLOR_GOLD_RICE, b_rect, width=1, border_radius=5)
                f_bn = FontManager.get_font(10, bold=True)
                t_bn = f_bn.render(
                    t["player_turn_banner_fmt"].format(cur=state.current_round, max=state.max_rounds),
                    True, COLOR_GOLD_RICE
                )
                self.surface.blit(t_bn, t_bn.get_rect(center=b_rect.center))
            elif state.phase >= 2:
                pygame.draw.rect(self.surface, (24, 28, 22), b_rect, border_radius=5)
                pygame.draw.rect(self.surface, (95, 120, 95), b_rect, width=1, border_radius=5)
                f_bn = FontManager.get_font(9)
                t_bn = f_bn.render(t["player_turn_tip"], True, (215, 230, 205))
                self.surface.blit(t_bn, t_bn.get_rect(center=b_rect.center))
        else:
            # Compact mode: tooltip/strip title
            if hovered_enemy_desc:
                tt_rect = pygame.Rect(rect.x + 8, rect.y + 4, rect.w - 104, 18)
                pygame.draw.rect(self.surface, (30, 22, 16), tt_rect, border_radius=3)
                pygame.draw.rect(self.surface, COLOR_GOLD_RICE, tt_rect, width=1, border_radius=3)
                f_bn = FontManager.get_font(8)
                t_bn = f_bn.render(hovered_enemy_desc, True, COLOR_GOLD_RICE)
                self.surface.blit(t_bn, t_bn.get_rect(center=tt_rect.center))
            else:
                strip_title = t.get("strip_title", "CHIẾN TRƯỜNG")
                f_st = FontManager.get_font(9)
                t_st = f_st.render(strip_title, True, (255, 215, 0))
                self.surface.blit(t_st, (rect.x + 10, rect.y + 7))

        # Battle VFX (drawn in both compact and full modes)
        for bv in self.battle_vfx:
            v_key = bv["key"]
            v_frames = self.asset_mgr.gif_frames.get(v_key, [])
            if v_frames:
                v_p = min(1.0, bv["timer"] / bv["duration"])
                v_idx = min(len(v_frames) - 1, int(v_p * len(v_frames)))
                v_img = v_frames[v_idx]
                v_scaled = self._scaled(v_key, v_img, sc)
                # Center on enemy group
                v_center = (cx, en_ground_y if state.phase >= 2 else y + bot_y)
                self.surface.blit(v_scaled, v_scaled.get_rect(center=v_center))

        # Reset clip region
        self.surface.set_clip(None)

    # ==================== TIER 3: TREASURE TRAY WITH SEGMENTED ENERGY BARS ====================
    def _render_tier3_equipment(self, state: BattleState, equipment_list: List[EquipmentItem], t: dict):
        kinds = [EquipmentKind.IRON_ROD, EquipmentKind.IRON_HORSE, EquipmentKind.IRON_ARMOR, EquipmentKind.BAMBOO]
        equip_names = t["equip_names"]
        names = {k: equip_names.get(k.value, k.value) for k in kinds}
        pip_colors = {
            EquipmentKind.IRON_ROD: (70, 205, 255),      # Lightning blue
            EquipmentKind.IRON_HORSE: (255, 145, 45),    # Blazing fire orange
            EquipmentKind.IRON_ARMOR: (90, 210, 255),    # Protective armor cyan
            EquipmentKind.BAMBOO: (60, 240, 130)         # Bamboo emerald green
        }

        # 1. Draw 4 Treasure Slots with Segmented Energy Bars (3, 4, 3, 5 segments)
        for i, k in enumerate(kinds):
            rx, ry, rw, rh = tray_slot_rect(i, self.is_collapsed)
            s_rect = pygame.Rect(rx, ry, rw, rh)

            is_broken = (state.phase == 3 and k == EquipmentKind.IRON_ROD)
            is_selected = (self.selected_skill_kind == k)
            max_pips = state.equipment_max_energy[k.value]
            curr_pips = state.equipment_energy.get(k.value, 0)
            is_ready = (curr_pips >= max_pips)

            # Slot background & border
            if is_ready:
                bg_col = (75, 58, 30) if is_selected else (50, 42, 26)
                border_col = (255, 215, 0)
                border_w = 2
            else:
                bg_col = (65, 50, 36) if is_selected else (44, 34, 28)
                border_col = COLOR_GOLD_RICE if is_selected else (110, 86, 50)
                border_w = 2 if is_selected else 1

            pygame.draw.rect(self.surface, bg_col, s_rect, border_radius=8)
            pygame.draw.rect(self.surface, border_col, s_rect, width=border_w, border_radius=8)

            # Treasure icon
            icon_box = pygame.Rect(rx + 4, ry + 6, 34, 34)
            pygame.draw.rect(self.surface, (20, 16, 14), icon_box, border_radius=6)

            surf = self.asset_mgr.get_tile_surface("EQUIP", k.value, 1)
            surf_mini = pygame.transform.smoothscale(surf, (28, 28))
            if is_broken:
                surf_mini = surf_mini.copy()
                surf_mini.fill((200, 170, 170, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.surface.blit(surf_mini, surf_mini.get_rect(center=icon_box.center))

            # Treasure name (auto-shrink if long to fit cleanly inside slot)
            name_text = t["broken_rod_label"] if is_broken else names[k]
            name_col = (225, 195, 195) if is_broken else (COLOR_CREAM_WHITE if not is_ready else COLOR_GOLD_RICE)
            f_sz = 10
            f_name = FontManager.get_font(f_sz, bold=True)
            while f_sz > 8 and f_name.size(name_text)[0] > rw - 44:
                f_sz -= 1
                f_name = FontManager.get_font(f_sz, bold=True)
            txt_n = f_name.render(name_text, True, name_col)
            self.surface.blit(txt_n, (rx + 41, ry + 6))

            # Small segmented energy bar - always draw normal pips (even for broken Rod)
            bar_x = rx + 41
            bar_y = ry + 24
            bar_w = 48
            bar_h = 9
            # Draw individual energy segments
            gap = 2
            pip_w = (bar_w - (max_pips - 1) * gap) // max_pips
            col_active = pip_colors.get(k, (100, 200, 255))
            for p_idx in range(max_pips):
                px = bar_x + p_idx * (pip_w + gap)
                p_rect = pygame.Rect(px, bar_y, pip_w, bar_h)
                if p_idx < curr_pips:
                    pygame.draw.rect(self.surface, col_active, p_rect, border_radius=2)
                    pygame.draw.line(self.surface, (255, 255, 255), (px + 1, bar_y + 1), (px + pip_w - 2, bar_y + 1), 1)
                else:
                    pygame.draw.rect(self.surface, (24, 20, 18), p_rect, border_radius=2)
                    pygame.draw.rect(self.surface, (55, 46, 40), p_rect, width=1, border_radius=2)

            if is_ready:
                glow_rect = pygame.Rect(bar_x - 1, bar_y - 1, bar_w + 2, bar_h + 2)
                pygame.draw.rect(self.surface, (255, 215, 0), glow_rect, width=1, border_radius=3)

        # 2. Battle status message line - auto-fit horizontally to prevent screen edge clipping
        status_y_curr = 502 if not self.is_collapsed else 575
        if state.status_message:
            msg = state.status_message
            f_stat = FontManager.get_font(10, bold=True)
            if f_stat.size(msg)[0] > SCREEN_WIDTH - 16:
                f_stat = FontManager.get_font(9, bold=True)
            while len(msg) > 10 and f_stat.size(msg)[0] > SCREEN_WIDTH - 16:
                msg = msg[:-4].rstrip() + "..."
            txt_sm = f_stat.render(msg, True, COLOR_GOLD_RICE)
            self.surface.blit(txt_sm, txt_sm.get_rect(center=(SCREEN_WIDTH // 2, status_y_curr)))

        # 3. When Collapsed: Draw [ AUTO-OPEN ON YOUR TURN ] Button
        if self.is_collapsed:
            self.btn_toggle_road.rect = pygame.Rect(100, 606, 220, 32)
            self.btn_toggle_road.render(self.surface)

    # ==================== TIER 4: 7X7 BOARD MATRIX (Matches Reference Layout 100%) ====================
    def _render_tier4_grid(
        self,
        board: List[List[Tile]],
        selected_cell: Optional[Tuple[int, int]],
        hint_cells: Optional[Tuple[Tuple[int, int], Tuple[int, int]]] = None,
        state: Optional[BattleState] = None
    ):
        if self.is_collapsed:
            return

        # Compute Screen Shake Offset
        shake_x, shake_y = 0, 0
        if self.screen_shake > 0.05:
            t_ms = pygame.time.get_ticks()
            shake_x = int(self.screen_shake * math.sin(t_ms * 0.045))
            shake_y = int(self.screen_shake * 0.65 * math.cos(t_ms * 0.065))

        # Dong Son golden frame surrounding the board (Matches Reference Layout 100%)
        board_panel = pygame.Rect(
            BOARD_RECT[0] + shake_x, BOARD_RECT[1] + shake_y, BOARD_RECT[2], BOARD_RECT[3]
        ).inflate(10, 10)
        pygame.draw.rect(self.surface, (26, 20, 16), board_panel, border_radius=10)
        pygame.draw.rect(self.surface, COLOR_GOLD_RICE, board_panel, width=2, border_radius=10)

        if not board or len(board) < GRID_ROWS or len(board[0]) < GRID_COLS:
            return

        # Only trigger pop animation on tiles whose Cascade wait timer has elapsed (timer >= 0)
        active_pops = {(pe["row"], pe["col"]): pe for pe in self.pop_effects if pe["timer"] >= 0}

        for r in range(GRID_ROWS):
            for c in range(GRID_COLS):
                cell_x = GRID_MARGIN_X + c * CELL_SIZE + shake_x
                cell_y = GRID_MARGIN_Y + r * CELL_SIZE + shake_y
                center_pos = (cell_x + CELL_SIZE // 2, cell_y + CELL_SIZE // 2)

                # Subtle checkered cell shading matching Reference Layout
                shade = (38, 30, 26) if (r + c) % 2 == 0 else (32, 25, 22)
                pygame.draw.rect(self.surface, shade, (cell_x + 1, cell_y + 1, CELL_SIZE - 2, CELL_SIZE - 2), border_radius=6)

                # 1. If tile is in Popping state (Match-3 Pop Effect Version 2 standard)
                if (r, c) in active_pops:
                    pe = active_pops[(r, c)]
                    # Trigger sparkle particle burst right when this tile starts popping
                    if not pe.get("burst_done", False):
                        pe["burst_done"] = True
                        palette = [COLOR_GOLD_RICE, COLOR_AMBER_ORANGE, COLOR_CREAM_WHITE, (255, 230, 150), COLOR_BAMBOO_GREEN]
                        import random
                        for _ in range(7):
                            angle = random.uniform(0, 2 * math.pi)
                            speed = random.uniform(35, 130)
                            self.particles.append({
                                "x": float(center_pos[0]),
                                "y": float(center_pos[1]),
                                "vx": math.cos(angle) * speed,
                                "vy": math.sin(angle) * speed,
                                "color": random.choice(palette),
                                "radius": random.uniform(2.5, 4.0),
                                "life": 0.0,
                                "max_life": random.uniform(0.25, 0.45)
                            })

                    p = min(1.0, pe["timer"] / pe["duration"])

                    # a. Shrink and fade out tile
                    if p < 0.95:
                        scale = max(0.08, 1.0 - 0.85 * p)
                        alpha = int(255 * (1.0 - 0.7 * p))
                        tile_surf = self.asset_mgr.get_tile_surface(pe["category"], pe["kind"], pe["quality"])
                        scaled_w = max(2, int(TILE_PX * scale))
                        scaled_h = max(2, int(TILE_PX * scale))
                        shrinking_tile = pygame.transform.smoothscale(tile_surf, (scaled_w, scaled_h))
                        shrinking_tile.set_alpha(alpha)
                        self.surface.blit(shrinking_tile, shrinking_tile.get_rect(center=center_pos))

                    # b. Bursting FX_POP GIF animation (match_pop.gif 7 frames)
                    pop_frames = self.asset_mgr.gif_frames.get("FX_POP", [])
                    if pop_frames:
                        f_idx = min(len(pop_frames) - 1, int(p * len(pop_frames)))
                        f_pop = pop_frames[f_idx]
                        self.surface.blit(f_pop, f_pop.get_rect(center=center_pos))

                    # c. Expanding Golden Shockwave Ring
                    ring_radius = int(CELL_SIZE * 0.2 + CELL_SIZE * 0.65 * p)
                    ring_alpha = int(220 * (1.0 - p))
                    if ring_alpha > 0 and ring_radius > 2:
                        ring_surf = pygame.Surface((CELL_SIZE * 2, CELL_SIZE * 2), pygame.SRCALPHA)
                        pygame.draw.circle(ring_surf, (*COLOR_GOLD_RICE, ring_alpha), (CELL_SIZE, CELL_SIZE), ring_radius, width=2)
                        self.surface.blit(ring_surf, ring_surf.get_rect(center=center_pos))

                else:
                    # 2. Draw normal tile (with smooth gravity drop & elastic bounce)
                    tile = board[r][c]
                    cat_str = "FOOD" if tile.category == TileCategory.FOOD else "EQUIP"
                    kind_str = tile.kind.value
                    tile_surf = self.asset_mgr.get_tile_surface(cat_str, kind_str, tile.quality)
                    tile_scaled = pygame.transform.smoothscale(tile_surf, (TILE_PX, TILE_PX))

                    # Elastic Bounce Back offset on invalid swap (Version 2 standard)
                    bounce_dx, bounce_dy = 0.0, 0.0
                    if self.bounce_effect:
                        ca = self.bounce_effect["cell_a"]
                        cb = self.bounce_effect["cell_b"]
                        p_b = min(1.0, self.bounce_effect["timer"] / self.bounce_effect["duration"])
                        e_b = math.sin(p_b * math.pi) * 0.45
                        if (r, c) == ca:
                            bounce_dx = (cb[1] - ca[1]) * CELL_SIZE * e_b
                            bounce_dy = (cb[0] - ca[0]) * CELL_SIZE * e_b
                        elif (r, c) == cb:
                            bounce_dx = (ca[1] - cb[1]) * CELL_SIZE * e_b
                            bounce_dy = (ca[0] - cb[0]) * CELL_SIZE * e_b

                    draw_x = cell_x + bounce_dx
                    draw_y = cell_y + tile.anim_offset_y + bounce_dy
                    if tile.anim_offset_y != 0:
                        tile.anim_offset_y += (0.0 - tile.anim_offset_y) * 0.35
                        if abs(tile.anim_offset_y) < 1.0:
                            tile.anim_offset_y = 0.0

                    tile_center = (int(draw_x + CELL_SIZE // 2), int(draw_y + CELL_SIZE // 2))
                    # Glowing aura ring around treasure tiles (Games_testD standard)
                    if tile.category == TileCategory.EQUIPMENT:
                        glow_map = {
                            "IRON_ROD": (120, 200, 255),
                            "IRON_HORSE": (255, 150, 70),
                            "IRON_ARMOR": (100, 210, 255),
                            "BAMBOO": (140, 255, 160)
                        }
                        glow_col = glow_map.get(kind_str, (255, 220, 120))
                        pulse_r = int(17 + 2 * math.sin(pygame.time.get_ticks() / 180.0))
                        g_surf = pygame.Surface((44, 44), pygame.SRCALPHA)
                        pygame.draw.circle(g_surf, (*glow_col, 80), (22, 22), pulse_r)
                        self.surface.blit(g_surf, g_surf.get_rect(center=tile_center))

                    self.surface.blit(tile_scaled, tile_scaled.get_rect(center=tile_center))

                # Highlight golden border on selected cell (Smart Select)
                if selected_cell == (r, c):
                    pygame.draw.rect(self.surface, COLOR_GOLD_RICE, (cell_x + 1, cell_y + 1, CELL_SIZE - 2, CELL_SIZE - 2), width=3, border_radius=8)

                # Pulsing golden hint border on idle (Move Hint)
                if hint_cells and (r, c) in hint_cells:
                    pulse_val = int(180 + 75 * math.sin(self.parallax_offset * 5))
                    gold_pulse = (255, 215, min(255, max(0, pulse_val)))
                    pygame.draw.rect(self.surface, gold_pulse, (cell_x + 1, cell_y + 1, CELL_SIZE - 2, CELL_SIZE - 2), width=3, border_radius=8)

        # 3. Draw sparkle Particles
        for pt in self.particles:
            p_life = pt["life"] / pt["max_life"]
            p_alpha = int(255 * (1.0 - p_life))
            p_radius = max(1, int(pt["radius"] * (1.0 - 0.4 * p_life)))
            p_surf = pygame.Surface((p_radius * 2 + 2, p_radius * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(p_surf, (*pt["color"], p_alpha), (p_radius + 1, p_radius + 1), p_radius)
            self.surface.blit(p_surf, p_surf.get_rect(center=(int(pt["x"] + shake_x), int(pt["y"] + shake_y))))

        # 4. Draw Special Burst VFX (Iron Rod 3x3, Fire Dragon, Cross Bamboo)
        for sv in self.special_vfx:
            v_key = sv["key"]
            v_frames = self.asset_mgr.gif_frames.get(v_key, [])
            if v_frames:
                v_p = min(1.0, sv["timer"] / sv["duration"])
                v_idx = min(len(v_frames) - 1, int(v_p * len(v_frames)))
                v_img = v_frames[v_idx]
                self.surface.blit(v_img, v_img.get_rect(center=sv["center"]))

        # 5. Dim & lock board during Enemy Turn (Yu-Gi-Oh Enemy Phase Input Lock & Dimming)
        if state and getattr(state, "turn_phase", "PLAYER_TURN") == "ENEMY_TURN":
            gw = GRID_COLS * CELL_SIZE
            gh = GRID_ROWS * CELL_SIZE
            dim_surf = pygame.Surface((gw, gh), pygame.SRCALPHA)
            dim_surf.fill((10, 8, 14, 105))
            self.surface.blit(dim_surf, (GRID_MARGIN_X, GRID_MARGIN_Y))

            pill_w, pill_h = 210, 30
            pill_rect = pygame.Rect((SCREEN_WIDTH - pill_w) // 2, GRID_MARGIN_Y + (gh - pill_h) // 2, pill_w, pill_h)
            pygame.draw.rect(self.surface, (36, 14, 14), pill_rect, border_radius=15)
            pygame.draw.rect(self.surface, (255, 80, 70), pill_rect, width=2, border_radius=15)
            f_lock = FontManager.get_font(11, bold=True)
            t_cur = I18N.get(getattr(self, "_lang", "vi"), I18N["vi"])
            t_lock = f_lock.render(t_cur["board_locked_banner"], True, (255, 220, 180))
            self.surface.blit(t_lock, t_lock.get_rect(center=pill_rect.center))

    # ==================== TIER 5: BOTTOM 3-BUTTON ACTION BAR (Matches Reference Layout 100%) ====================
    def _render_tier5_actions(self):
        self.btn_pause.render(self.surface)
        self.btn_hint.render(self.surface)
        self.btn_cast.render(self.surface)

    # ==================== TRANSITION & RESHUFFLE BANNERS ====================
    def _render_banners(self, state: BattleState):
        if state.transition_timer > 0:
            alpha = max(0, min(240, int(240 * min(1.0, state.transition_timer * 2.0))))
            b_w = SCREEN_WIDTH - 24
            banner_txt = state.transition_banner or ""
            f_sz = 12
            f_ban = FontManager.get_font(f_sz, bold=True)
            # Auto-shrink font size or wrap to 2 lines if banner is too wide to prevent horizontal clipping
            while f_sz > 9 and f_ban.size(banner_txt)[0] > b_w - 22:
                f_sz -= 1
                f_ban = FontManager.get_font(f_sz, bold=True)
            lines = [banner_txt]
            if f_ban.size(banner_txt)[0] > b_w - 22:
                words = banner_txt.split(" ")
                lines, cur = [], ""
                for w in words:
                    cand = f"{cur} {w}".strip() if cur else w
                    if f_ban.size(cand)[0] <= b_w - 22:
                        cur = cand
                    else:
                        if cur:
                            lines.append(cur)
                        cur = w
                if cur:
                    lines.append(cur)
            b_h = 46 if len(lines) == 1 else (16 + len(lines) * (f_ban.get_linesize() + 2))
            b_surf = pygame.Surface((b_w, b_h), pygame.SRCALPHA)
            pygame.draw.rect(b_surf, (24, 18, 14, alpha), b_surf.get_rect(), border_radius=10)
            pygame.draw.rect(b_surf, (*COLOR_GOLD_RICE, alpha), b_surf.get_rect(), width=2, border_radius=10)
            lh = f_ban.get_linesize() + 2
            start_y = (b_h - len(lines) * lh) // 2 + lh // 2
            for idx_l, ln in enumerate(lines):
                txt = f_ban.render(ln, True, COLOR_GOLD_RICE)
                txt.set_alpha(alpha)
                b_surf.blit(txt, txt.get_rect(center=(b_w // 2, start_y + idx_l * lh)))
            self.surface.blit(b_surf, (12, 138))

        if state.reshuffle_timer > 0:
            alpha = max(0, min(240, int(240 * min(1.0, state.reshuffle_timer * 2.0))))
            r_w = SCREEN_WIDTH - 48
            r_txt = state.reshuffle_banner or ""
            rf_sz = 12
            f_r = FontManager.get_font(rf_sz, bold=True)
            while rf_sz > 9 and f_r.size(r_txt)[0] > r_w - 20:
                rf_sz -= 1
                f_r = FontManager.get_font(rf_sz, bold=True)
            r_surf = pygame.Surface((r_w, 42), pygame.SRCALPHA)
            pygame.draw.rect(r_surf, (40, 24, 15, alpha), r_surf.get_rect(), border_radius=8)
            pygame.draw.rect(r_surf, (*COLOR_AMBER_ORANGE, alpha), r_surf.get_rect(), width=2, border_radius=8)
            txt_r = f_r.render(r_txt, True, COLOR_AMBER_ORANGE)
            txt_r.set_alpha(alpha)
            r_surf.blit(txt_r, txt_r.get_rect(center=(r_w // 2, 21)))
            reshuffle_y = 280 if self.is_collapsed else (GRID_MARGIN_Y + 140)
            self.surface.blit(r_surf, (24, reshuffle_y))

        # Flashing Sudden Death Banner
        if getattr(state, "is_sudden_death", False) and state.transition_timer <= 0:
            t_cur = I18N.get(getattr(self, "_lang", "vi"), I18N["vi"])
            pulse_sd = (self.asset_mgr.frame_ticker // 15) % 2 == 0
            sd_surf = pygame.Surface((250, 26), pygame.SRCALPHA)
            sd_surf.fill((70, 15, 10, 200 if pulse_sd else 140))
            pygame.draw.rect(sd_surf, (255, 90, 80), sd_surf.get_rect(), width=1, border_radius=6)
            f_sd_b = FontManager.get_font(10, bold=True)
            t_sd_b = f_sd_b.render(t_cur["sudden_death_banner"], True, (255, 210, 120))
            sd_surf.blit(t_sd_b, t_sd_b.get_rect(center=(125, 13)))
            self.surface.blit(sd_surf, (SCREEN_WIDTH // 2 - 125, 84))

    # ==================== TACTICAL & FOLK GUIDEBOOK (CODEX MODAL) ====================
    def _render_codex_modal(self, t: dict):
        is_en = (getattr(self, "_lang", "vi") == "en")
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 205))
        self.surface.blit(overlay, (0, 0))

        box = pygame.Rect(14, 74, SCREEN_WIDTH - 28, 542)
        pygame.draw.rect(self.surface, COLOR_BRONZE_DARK, box, border_radius=10)
        pygame.draw.rect(self.surface, COLOR_GOLD_RICE, box, width=2, border_radius=10)

        f_t = FontManager.get_font(13, bold=True)
        txt_t = f_t.render(t["food_codex_title"], True, COLOR_GOLD_RICE)
        if txt_t.get_width() > box.w - 20:
            f_t = FontManager.get_font(11, bold=True)
            txt_t = f_t.render(t["food_codex_title"], True, COLOR_GOLD_RICE)
        self.surface.blit(txt_t, txt_t.get_rect(center=(SCREEN_WIDTH // 2, 100)))

        # 2 Content Tab Buttons
        self.btn_codex_tab_food.text = t["codex_tab_food"]
        self.btn_codex_tab_intent.text = t["codex_tab_intent"]
        self.btn_codex_tab_food.bg_color = COLOR_AMBER_ORANGE if self.codex_tab == 0 else (42, 32, 26)
        self.btn_codex_tab_intent.bg_color = COLOR_AMBER_ORANGE if self.codex_tab == 1 else (42, 32, 26)
        self.btn_codex_tab_food.render(self.surface)
        self.btn_codex_tab_intent.render(self.surface)

        if self.codex_tab == 0:
            # TAB 0: FOLK FOOD EFFECTS (TACTICAL BALANCE)
            foods = t["codex_foods"]
            f_name = FontManager.get_font(12, bold=True)
            f_p1 = FontManager.get_font(11)
            f_p2 = FontManager.get_font(11)

            cur_y = 178
            for name, p1_txt, p2_txt in foods:
                t_n = f_name.render(name, True, COLOR_AMBER_ORANGE)
                self.surface.blit(t_n, (28, cur_y))
                t_1 = f_p1.render(p1_txt, True, (245, 240, 228))
                self.surface.blit(t_1, (28, cur_y + 20))
                t_2 = f_p2.render(p2_txt, True, COLOR_GOLD_RICE)
                self.surface.blit(t_2, (28, cur_y + 39))
                pygame.draw.line(self.surface, (85, 65, 50), (28, cur_y + 62), (SCREEN_WIDTH - 28, cur_y + 62), 1)
                cur_y += 72

        else:
            # TAB 1: ENEMY TACTICAL INTENTS - built from ENEMY_ACTION_STATS
            st_archer = ENEMY_ACTION_STATS[EnemyType.ARCHER]
            st_spear = ENEMY_ACTION_STATS[EnemyType.SPEARMAN]
            st_shield = ENEMY_ACTION_STATS[EnemyType.SHIELDMAN]
            st_general = ENEMY_ACTION_STATS[EnemyType.GENERAL]
            if is_en:
                intents = [
                    (f"SNIPE {st_archer['dmg']}", (42, 12, 38), (235, 130, 255), 76,
                     "An Archer - Energy Drain Shot",
                     f"Deals {st_archer['dmg']} DMG and drains {st_archer['energy_drain']} Energy."),
                    (f"THRUST {st_spear['dmg']}", (48, 14, 10), (255, 195, 80), 76,
                     "An Spearman - Piercing Thrust",
                     f"Piercing strike dealing {st_spear['dmg']} damage."),
                    (f"HEAL +{st_shield['guard_heal']}", (12, 30, 48), (110, 205, 255), 76,
                     "An Shieldbearer - Iron Guard",
                     f"Intact shield: heals {st_shield['guard_heal']} HP. Broken: {st_shield['melee_dmg']} DMG."),
                    (f"SLASH {st_general[2]['normal']}", (48, 14, 10), (255, 195, 80), 76,
                     "An General - Heavy Blade Cleave",
                     f"Deals {st_general[2]['normal']} DMG (Phase 2) / {st_general[3]['normal']} DMG (Phase 3)."),
                    (f"RAGE {st_general[2]['enraged']}/{st_general[3]['enraged']}", (58, 10, 10), (255, 95, 85), 76,
                     "An General - Enraged Execution",
                     f"Giong HP < {BOSS_ENRAGE_HP_PCT*100:.0f}%: {st_general[2]['enraged']} (P2) / {st_general[3]['enraged']} DMG (P3)."),
                    ("STUN", (45, 32, 12), (255, 240, 150), 76,
                     "Stunned & Immobilized",
                     f"Enemy skips {STUN_TURNS} turn and cannot counterattack."),
                ]
            else:
                intents = [
                    (f"BẮN {st_archer['dmg']}", (42, 12, 38), (235, 130, 255), 76,
                     "Lính Cung - Bắn Tỉa Đoạt Lực",
                     f"Gây {st_archer['dmg']} sát thương và trừ {st_archer['energy_drain']} NL."),
                    (f"ĐÂM {st_spear['dmg']}", (48, 14, 10), (255, 195, 80), 76,
                     "Lính Giáo - Đâm Thương Xé Gió",
                     f"Đâm xuyên phá gây {st_spear['dmg']} sát thương."),
                    (f"HỒI +{st_shield['guard_heal']}", (12, 30, 48), (110, 205, 255), 76,
                     "Lính Khiên - Kim Cang Hộ Vệ",
                     f"Khiên nguyên: hồi {st_shield['guard_heal']} HP. Vỡ khiên: đánh {st_shield['melee_dmg']} DMG."),
                    (f"CHÉM {st_general[2]['normal']}", (48, 14, 10), (255, 195, 80), 76,
                     "Tướng Ân - Đại Đao Xung Trận",
                     f"Gây {st_general[2]['normal']} sát thương (GĐ2) / {st_general[3]['normal']} DMG (GĐ3)."),
                    (f"NỘ {st_general[2]['enraged']}/{st_general[3]['enraged']}", (58, 10, 10), (255, 95, 85), 76,
                     "Tướng Ân - Trảm Kích Cuồng Nộ",
                     f"HP Gióng < {BOSS_ENRAGE_HP_PCT*100:.0f}%: {st_general[2]['enraged']} (GĐ2) / {st_general[3]['enraged']} DMG (GĐ3)."),
                    ("CHOÁNG", (45, 32, 12), (255, 240, 150), 76,
                     "Choáng Váng Thất Thần",
                     f"Kẻ địch mất {STUN_TURNS} lượt, không thể ra đòn."),
                ]
            f_badge = FontManager.get_font(9, bold=True)
            f_title = FontManager.get_font(11, bold=True)
            f_desc = FontManager.get_font(10)

            cur_y = 178
            max_desc_w = SCREEN_WIDTH - 126
            for badge_txt, bg_c, border_c, b_w, title_txt, desc_txt in intents:
                b_rect = pygame.Rect(24, cur_y + 4, b_w, 20)
                pygame.draw.rect(self.surface, bg_c, b_rect, border_radius=4)
                pygame.draw.rect(self.surface, border_c, b_rect, width=1, border_radius=4)
                t_b = f_badge.render(badge_txt, True, border_c)
                self.surface.blit(t_b, t_b.get_rect(center=b_rect.center))

                text_x = 108
                t_tit = f_title.render(title_txt, True, COLOR_GOLD_RICE)
                self.surface.blit(t_tit, (text_x, cur_y))

                # Auto-wrap description lines so they never overflow the right border
                words = desc_txt.split(" ")
                d_lines, cur_l = [], ""
                for w in words:
                    cand = f"{cur_l} {w}".strip() if cur_l else w
                    if f_desc.size(cand)[0] <= max_desc_w:
                        cur_l = cand
                    else:
                        if cur_l:
                            d_lines.append(cur_l)
                        cur_l = w
                if cur_l:
                    d_lines.append(cur_l)

                dy = cur_y + 18
                for dl in d_lines[:2]:
                    t_d = f_desc.render(dl, True, (242, 236, 224))
                    self.surface.blit(t_d, (text_x, dy))
                    dy += 16

                row_h = max(52, (dy - cur_y) + 10)
                pygame.draw.line(self.surface, (70, 56, 46), (24, cur_y + row_h - 4), (SCREEN_WIDTH - 24, cur_y + row_h - 4), 1)
                cur_y += row_h

        # Modal bottom: Close prompt
        f_close = FontManager.get_font(11, bold=True)
        t_c = f_close.render(t["codex_close_tip"], True, COLOR_GOLD_RICE)
        self.surface.blit(t_c, t_c.get_rect(center=(SCREEN_WIDTH // 2, 594)))
