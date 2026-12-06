# -*- coding: utf-8 -*-
"""
Microservice: Battle & Match-3 Engine Service (Prime Edition)
Central orchestrator for the entire match following Microservices architecture:
1. Receives and validates tile swaps (Dual-Pass Cluster Matching).
2. Handles Cascade Loop and spawns Equipment exactly at the swapped cell.
3. Equipment skills with condition checks (locked in Phase 1, 1 skill/turn, instant victory check).
4. Tactical Enemy AI on even turns (every 2 turns) with telegraphed intent.
5. Energy & Exhausted state management, and automatic board reshuffle on deadlock.
"""

from typing import List, Tuple, Dict, Any, Set, Optional
import random
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import (
    GRID_ROWS, GRID_COLS, TileCategory, FoodKind, EquipmentKind, EnemyType,
    MAX_ENERGY, PHASE_1_TARGET_SCORE, ENERGY_CONSUME_PER_MOVE, EQUIPMENT_STATS,
    EQUIPMENT_PIPS, pips_required, CANH_CA_HEAL_PCT,
    ENEMY_ACTION_STATS, BOSS_ENRAGE_HP_PCT, STUN_TURNS,
    Element, FOOD_ELEMENT_MAP, ENEMY_ELEMENT_MAP,
    calculate_elemental_multiplier, calculate_legendary_combo_multiplier, POWER_GEM_STATS,
    I18N, localize_enemy_name
)
from .models import Tile, BattleState, Enemy
from .grid_engine import BoardInitializer, DualPassGridScanner, GravityEngine, DeadlockManager
from .swap_validator import SwapValidator
from .combo_processor import ComboProcessor
from .phase_manager import PhaseManager

class BattleEngineService:
    def __init__(self, lang: str = "vi"):
        self.lang: str = lang
        self.board: List[List[Tile]] = []
        self.state: BattleState = BattleState()

    def set_language(self, lang: str) -> None:
        """Synchronize combat logs, enemy names, and banners with active UI language ('vi' or 'en')."""
        self.lang = "en" if lang == "en" else "vi"
        is_en = (self.lang == "en")
        if self.state:
            for e in self.state.enemies:
                e.name = localize_enemy_name(e.type.value, is_phase3_boss=(self.state.phase == 3 and e.is_boss), lang=self.lang)
            t = I18N.get(self.lang, I18N["vi"])
            if self.state.phase == 1:
                self.state.status_message = t["status_p1_resume"]
                if self.state.transition_banner:
                    self.state.transition_banner = (
                        "PHASE 1: GATHER FOLK FOODS TO RAISE GIONG"
                        if is_en else
                        "GIAI ĐOẠN 1: GOM LƯƠNG THẢO NUÔI GIÓNG"
                    )
            elif self.state.phase == 2:
                self.state.status_message = t["status_p2_resume"]
                if self.state.transition_banner:
                    self.state.transition_banner = (
                        "PHASE 2: AN INVASION - SAINT GIONG CHARGES INTO BATTLE!"
                        if is_en else
                        "GIAI ĐOẠN 2: GIẶC ÂN XÂM LƯỢC - TRÁNG SĨ NGHÊNH CHIẾN!"
                    )
            elif self.state.phase == 3:
                self.state.status_message = t["status_p3_resume"]
                if self.state.transition_banner:
                    self.state.transition_banner = (
                        "PHASE 3: IRON ROD BROKEN - GIONG UPROOTS SACRED BAMBOO!"
                        if is_en else
                        "GIAI ĐOẠN 3: ROI SẮT GÃY - THÁNH GIÓNG VUNG BỤI TRE TRẢM TƯỚNG!"
                    )
            if self.state.reshuffle_banner:
                self.state.reshuffle_banner = (
                    "NO VALID MOVES - AUTO-RESHUFFLING BOARD!"
                    if is_en else
                    "HẾT NƯỚC ĐI - TỰ ĐỘNG ĐỔI THẾ BÀN CỜ!"
                )

    def start_new_battle(self, act_id: str = "ACT_1") -> BattleState:
        self.board = BoardInitializer.create_initial_board()
        self.state = BattleState()
        PhaseManager.init_phase_1(self.state, lang=self.lang)
        return self.state

    def get_board(self) -> List[List[Tile]]:
        return self.board

    def get_state(self) -> BattleState:
        return self.state

    def get_hint(self) -> Optional[Tuple[Tuple[int, int], Tuple[int, int]]]:
        """Return the best move hint when the player is idle."""
        return DeadlockManager.best_hint(self.board)

    def _add_pip(self, kind_value: str, amount: int = 1) -> None:
        """Accumulate energy pips for an equipment item, capped at max pips."""
        cur = self.state.equipment_energy.get(kind_value, 0)
        self.state.equipment_energy[kind_value] = min(pips_required(kind_value), cur + amount)

    def process_swap(self, r1: int, c1: int, r2: int, c2: int) -> Dict[str, Any]:
        is_en = (self.lang == "en")
        result = {
            "success": False,
            "cascade_count": 0,
            "score_gained": 0,
            "combo_name": "None" if is_en else "Không có",
            "damage_dealt": 0,
            "enemy_damage": 0,
            "phase_event": "CONTINUE",
            "reshuffled": False,
            "food_effects": [],
            "events": [],
            "message": ""
        }

        if self.state.is_game_over or self.state.is_victory:
            result["message"] = "The battle has already ended." if is_en else "Trận đấu đã kết thúc."
            return result

        # 1. Validate move legality and return specific reason
        can_move, reason = SwapValidator.validate_swap(r1, c1, r2, c2, self.board, lang=self.lang)
        if not can_move:
            result["message"] = reason
            return result

        # Reset skill-used flag for the new turn
        self.state.skill_used = False

        # Cyclic Energy mechanic: normal moves cost 0 energy (prevents exhaustion spiral)
        if ENERGY_CONSUME_PER_MOVE > 0 and self.state.phase >= 2:
            self.state.energy = max(0, self.state.energy - ENERGY_CONSUME_PER_MOVE)
        self.state.is_exhausted = (self.state.energy < 8) # Flag exhausted state only when lacking energy for an equipment skill

        t1 = self.board[r1][c1]
        t2 = self.board[r2][c2]
        is_equipment_swap = (t1.category == TileCategory.EQUIPMENT or t2.category == TileCategory.EQUIPMENT)

        # Swap tiles on the board
        self.board[r1][c1], self.board[r2][c2] = self.board[r2][c2], self.board[r1][c1]
        self.board[r1][c1].row, self.board[r1][c1].col = r1, c1
        self.board[r2][c2].row, self.board[r2][c2].col = r2, c2

        total_score = 0
        total_damage = 0
        food_effects_list = []
        cleared_tiles_list = []
        special_bursts_list = []
        cascade_level = 0

        # Thanh Giong base ATK: 80 base + growth bonus from food gathered in Phases 1 & 2
        base_atk = 80 + self.state.atk_bonus

        # --- CASE A: EQUIPMENT TILE INVOLVED IN SWAP ---
        if is_equipment_swap:
            destroyed_cells, combo_title, combo_dmg, stun_boss = ComboProcessor.process_equipment_swap(
                r1, c1, r2, c2, self.board, lang=self.lang
            )
            armor_detonated_count = 0
            for r, c in destroyed_cells:
                t = self.board[r][c]
                cleared_tiles_list.append({
                    "row": r, "col": c,
                    "category": t.category.value,
                    "kind": t.kind.value,
                    "quality": t.quality,
                    "cascade": 1,
                    "delay": 0.0
                })
                self.board[r][c].is_matched = True

                # Accumulate equipment tokens when destroying/detonating equipment on board (including chain blasts)
                if t.category == TileCategory.EQUIPMENT:
                    self._add_pip(t.kind.value)
                    if t.kind == EquipmentKind.IRON_ARMOR:
                        armor_detonated_count += 1

            # Add virtual shield directly to HP bar when consuming/detonating Iron Armor on board (all phases)
            if armor_detonated_count > 0:
                is_dual_relic_swap = (
                    self.board[r1][c1].category == TileCategory.EQUIPMENT
                    and self.board[r2][c2].category == TileCategory.EQUIPMENT
                )
                shield_per_armor = 120 if is_dual_relic_swap else 70
                gained_shield = armor_detonated_count * shield_per_armor
                self.state.giong_shield += gained_shield
                food_effects_list.append(
                    f"+{gained_shield} Shield (Iron Armor)" if is_en else f"+{gained_shield} Giáp Ảo (Áo Giáp)"
                )
                result["events"].append({"type": "ARMOR_SHIELD", "amount": gained_shield})

            if combo_title:
                special_bursts_list.append({"type": combo_title, "cells": list(destroyed_cells)})

            # Apply gravity after equipment detonation
            self.board = GravityEngine.apply_gravity(self.board, phase=self.state.phase)

            # Fair scoring: 20 points per destroyed cell
            score_gained = len(destroyed_cells) * 20
            total_score += score_gained

            # Apply Equipment Combo AoE damage to enemies
            if self.state.phase >= 2 and combo_dmg > 0:
                self._apply_damage_to_enemies(combo_dmg, is_aoe=True)
                total_damage += combo_dmg

            result["combo_name"] = combo_title
            result["events"].append({"type": "COMBO", "tag": combo_title})

            # Apply boss stun if triggered
            if stun_boss:
                for e in self.state.enemies:
                    if e.is_boss and not e.is_dead:
                        e.stun_turns = max(e.stun_turns, STUN_TURNS)
                        result["events"].append({"type": "STUN", "target": e.name})

        # --- CASCADE LOOP (Combo chains & Match-3 RPG damage) ---
        while True:
            matched_cells, clusters = DualPassGridScanner.scan_matches(self.board)
            if not matched_cells:
                break

            cascade_level += 1
            # Combo Multiplier modeled after Legendary: Game of Heroes (stepwise scaling)
            cascade_mult = calculate_legendary_combo_multiplier(cascade_level)

            # Prefer spawning generated equipment at the player's swapped cells
            prefer_cells = [(r1, c1), (r2, c2)]

            for cluster in clusters:
                # Apply food effects
                eff_text = self._apply_food_effects(cluster.kind, len(cluster.cells))
                if eff_text:
                    food_effects_list.append(eff_text)

                # Classify cluster to spawn special Equipment
                classified = DualPassGridScanner.classify(cluster, prefer_cells)
                spawn_cell = None
                new_artifact = None

                if classified:
                    eq_kind, quality, spawn_cell = classified
                    new_artifact = Tile(
                        row=spawn_cell[0],
                        col=spawn_cell[1],
                        category=TileCategory.EQUIPMENT,
                        kind=eq_kind,
                        quality=quality
                    )
                    result["events"].append({"type": "SPAWN", "tag": eq_kind.value})
                    special_bursts_list.append({"type": "SPAWN", "kind": eq_kind.value, "cell": spawn_cell})

                # THANH GIONG ATTACK DAMAGE (WITH HEROIC RUSH COMBO MULTIPLIER):
                # 1. Cleared gem count: proportional scaling (3 = 1.0, 4 = 1.33, 5 = 1.67)
                cell_scale = len(cluster.cells) / 3.0

                # 2. Crit: triggered by Pork or randomly via crit_rate
                is_crit = self.state.next_hit_crit or (random.random() < self.state.crit_rate)
                crit_factor = 1.75 if is_crit else 1.0
                if is_crit and self.state.next_hit_crit:
                    self.state.next_hit_crit = False

                if self.state.phase >= 2:
                    step_dmg = int(base_atk * cell_scale * cascade_mult * crit_factor)
                    if step_dmg > 0:
                        is_aoe_hit = (len(cluster.cells) >= 5)
                        cluster_element = FOOD_ELEMENT_MAP.get(cluster.kind, None)
                        self._apply_damage_to_enemies(step_dmg, is_aoe=is_aoe_hit, attacking_element=cluster_element)
                        total_damage += step_dmg

                # Record cleared cells with Cascade index and Staggered Delay
                for r, c in cluster.cells:
                    t = self.board[r][c]
                    cleared_tiles_list.append({
                        "row": r, "col": c,
                        "category": t.category.value,
                        "kind": t.kind.value,
                        "quality": t.quality,
                        "cascade": cascade_level,
                        "delay": (cascade_level - 1) * 0.35
                    })
                    self.board[r][c].is_matched = True

                # Place spawned equipment at the exact position (not cleared)
                if new_artifact and spawn_cell:
                    self.board[spawn_cell[0]][spawn_cell[1]] = new_artifact
                    self.board[spawn_cell[0]][spawn_cell[1]].is_matched = False

                # Accumulated score
                pts = int(len(cluster.cells) * 50 * cascade_mult)
                total_score += pts

            # Apply gravity to drop tiles
            self.board = GravityEngine.apply_gravity(self.board, phase=self.state.phase)

        # Update total score
        self.state.score += total_score
        result["success"] = True
        result["cascade_count"] = cascade_level
        result["score_gained"] = total_score
        result["food_effects"] = food_effects_list
        result["cleared_tiles"] = cleared_tiles_list
        result["special_bursts"] = special_bursts_list
        # Record damage dealt from Equipment Combos (regular food builds energy)
        result["damage_dealt"] = total_damage

        # 5. Check and auto-reshuffle board if no valid moves remain
        if not DeadlockManager.has_valid_moves(self.board):
            DeadlockManager.reshuffle_board(self.board)
            result["reshuffled"] = True
            self.state.reshuffle_banner = (
                "NO VALID MOVES - AUTO-RESHUFFLING BOARD!"
                if is_en else
                "HẾT NƯỚC ĐI - TỰ ĐỘNG ĐỔI THẾ BÀN CỜ!"
            )
            self.state.reshuffle_timer = 2.0

        # Check phase transition / victory IMMEDIATELY if Giong's attack wiped out all enemies
        alive_after = [e for e in self.state.enemies if not e.is_dead]
        if self.state.phase >= 2 and len(alive_after) == 0:
            if self.state.phase == 2:
                PhaseManager.transition_to_phase_3(self.state, lang=self.lang)
                self.state.turn_phase = "PLAYER_TURN"
                self.state.active_enemy_index = -1
                result["phase_event"] = "TRANSITION_TO_PHASE_3"
            elif self.state.phase == 3:
                self.state.is_victory = True
                if is_en:
                    self.state.status_message = "GLORIOUS VICTORY! Saint Giong vanquished the invaders and ascended!"
                    self.state.transition_banner = "GLORIOUS VICTORY! SAINT GIONG ASCENDS TO HEAVEN!"
                else:
                    self.state.status_message = "ĐẠI THẮNG! Thánh Gióng quét sạch giặc Ân, bay về trời!"
                    self.state.transition_banner = "ĐẠI THẮNG! THÁNH GIÓNG BAY VỀ TRỜI!"
                self.state.transition_timer = 3.0
                result["phase_event"] = "VICTORY"
            return result

        # 4. Sequential Turn Phases (Yu-Gi-Oh style)
        if self.state.phase >= 2 and alive_after:
            enemy_queue = self.build_enemy_action_queue()
            result["enemy_action_queue"] = enemy_queue
            self.state.turn_phase = "ENEMY_TURN"
            self.state.status_message = (
                "Giong's turn ended! Invaders prepare to counterattack!"
                if is_en else
                "Hết lượt của Gióng! Đến lượt quân giặc ra đòn!"
            )
            result["phase_event"] = "ENEMY_TURN_START"
        else:
            # Phase 1: Raise Giong
            self.state.rounds_survived += 1
            self.state.current_round = max(0, self.state.current_round - 1)
            self.state.turn_phase = "PLAYER_TURN"
            has_trans, event_code = PhaseManager.evaluate_turn_progression(self.state, lang=self.lang)
            result["phase_event"] = event_code

        return result

    def _apply_food_effects(self, food: FoodKind, cell_count: int) -> str:
        is_en = (self.lang == "en")
        multiplier = cell_count / 3.0
        # Phase 1: Growth (Gather food to raise Giong)
        if self.state.phase == 1:
            if food == FoodKind.RICE:
                hp_gain = int(18 * multiplier)
                atk_gain = int(6 * multiplier)
                self.state.giong_max_hp += hp_gain
                self.state.giong_hp += hp_gain
                self.state.atk_bonus += atk_gain
                self.state.score += int(120 * multiplier)
                return f"+{hp_gain} HP & +{atk_gain} ATK"
            elif food == FoodKind.BANH_CHUNG:
                sh_gain = int(25 * multiplier)
                hp_heal = int(self.state.giong_max_hp * 0.04 * multiplier)
                self.state.giong_shield += sh_gain
                self.state.giong_hp = min(self.state.giong_max_hp, self.state.giong_hp + hp_heal)
                self.state.score += int(100 * multiplier)
                return f"+{sh_gain} Shield & +{hp_heal} HP" if is_en else f"+{sh_gain} Giáp & +{hp_heal} HP"
            elif food == FoodKind.CANH_CA:
                pts = int(130 * multiplier)
                self.state.score += pts
                return f"+{pts} Growth Pts" if is_en else f"+{pts} Điểm Nuôi Lớn"
            elif food == FoodKind.MEAT:
                self.state.crit_rate = min(0.50, self.state.crit_rate + 0.10 * multiplier)
                self.state.giong_max_hp += int(12 * multiplier)
                self.state.giong_hp += int(12 * multiplier)
                self.state.score += int(110 * multiplier)
                return "+10% Crit & +12 HP" if is_en else "+10% Bạo Kích & +12 HP"
            elif food == FoodKind.XOI_GAC:
                pts = int(180 * multiplier)
                self.state.score += pts
                return f"+{pts} Power Pts" if is_en else f"+{pts} Điểm Thần Lực"

        # Phases 2 & 3: Combat & Survival (Cyclic Energy)
        else:
            if food == FoodKind.RICE:
                en_gain = int(8 * multiplier)
                self.state.energy = min(self.state.max_energy, self.state.energy + en_gain)
                self.state.is_exhausted = (self.state.energy < 8)
                return f"+{en_gain} Energy" if is_en else f"+{en_gain} Năng Lượng"
            elif food == FoodKind.BANH_CHUNG:
                sh_gain = int(25 * multiplier)
                self.state.giong_shield += sh_gain
                return f"+{sh_gain} Shield" if is_en else f"+{sh_gain} Giáp Ảo"
            elif food == FoodKind.CANH_CA:
                heal = int(self.state.giong_max_hp * CANH_CA_HEAL_PCT * multiplier)
                self.state.giong_hp = min(self.state.giong_max_hp, self.state.giong_hp + heal)
                return f"+{heal} HP"
            elif food == FoodKind.MEAT:
                self.state.next_hit_crit = True
                return "Next Hit Crit x1.5!" if is_en else "Bạo Kích Kế Tiếp x1.5!"
            elif food == FoodKind.XOI_GAC:
                self.state.energy = min(self.state.max_energy, self.state.energy + 20)
                self.state.is_exhausted = False
                return "+20 Energy (Vitality!)" if is_en else "+20 NL (Hồi Sinh Lực!)"
        return ""

    def build_enemy_action_queue(self) -> List[Dict[str, Any]]:
        """
        Build the Sequential Action Queue for each living enemy (Yu-Gi-Oh Turn style).
        Each enemy steps forward to execute its signature move.
        Values are read from ENEMY_ACTION_STATS as the single source of truth.
        """
        is_en = (self.lang == "en")
        queue = []
        parry_handled = False

        for idx, enemy in enumerate(self.state.enemies):
            if enemy.is_dead:
                continue

            action = {
                "enemy_idx": idx,
                "enemy_name": enemy.name,
                "enemy_type": enemy.type.value,
                "is_boss": enemy.is_boss,
                "action_title": "",
                "dmg": 0,
                "energy_drain": 0,
                "shield_gain": 0,
                "is_parried": False,
                "reflected_dmg": 0,
                "desc": "",
                "kind": "",
                "stunned": False,
                "is_enraged": False
            }

            # Skip action if stunned
            if enemy.stun_turns > 0:
                action.update(
                    kind="STUN", stunned=True,
                    action_title="STUNNED" if is_en else "CHOÁNG",
                    desc=f"{enemy.name} is stunned and skips its turn!" if is_en else f"{enemy.name} đang choáng, mất lượt!"
                )
            elif enemy.type == EnemyType.ARCHER:
                st = ENEMY_ACTION_STATS[enemy.type]
                action.update(
                    kind="SNIPE", dmg=st["dmg"], energy_drain=st["energy_drain"],
                    action_title=f"SNIPE ({st['dmg']} DMG, -{st['energy_drain']} EN)" if is_en else f"BẮN TỈA ({st['dmg']} DMG, -{st['energy_drain']} NL)",
                    desc=(
                        f"{enemy.name} fires a draining arrow! -{st['energy_drain']} EN & {st['dmg']} DMG!"
                        if is_en else
                        f"{enemy.name} giương cung bắn tỉa! Trừ {st['energy_drain']} NL & gây {st['dmg']} sát thương!"
                    )
                )
            elif enemy.type == EnemyType.SPEARMAN:
                st = ENEMY_ACTION_STATS[enemy.type]
                action.update(
                    kind="STAB", dmg=st["dmg"],
                    action_title=f"PIERCE ({st['dmg']} DMG)" if is_en else f"ĐÂM THƯƠNG ({st['dmg']} DMG)",
                    desc=(
                        f"{enemy.name} thrusts a piercing spear! Deals {st['dmg']} DMG!"
                        if is_en else
                        f"{enemy.name} đâm thương xé gió! Gây {st['dmg']} sát thương!"
                    )
                )
            elif enemy.type == EnemyType.SHIELDMAN:
                st = ENEMY_ACTION_STATS[enemy.type]
                if not getattr(enemy, "shield_cracked", False):
                    action.update(
                        kind="GUARD", shield_gain=st["guard_heal"],
                        action_title=f"IRON GUARD (+{st['guard_heal']} HP)" if is_en else f"HỘ VỆ (+{st['guard_heal']} HP)",
                        desc=(
                            f"{enemy.name} raises its shield to fortify! Heals +{st['guard_heal']} HP!"
                            if is_en else
                            f"{enemy.name} nâng khiên gồng thủ! Tự hồi +{st['guard_heal']} HP!"
                        )
                    )
                else:
                    action.update(
                        kind="MELEE", dmg=st["melee_dmg"],
                        action_title=f"MELEE ({st['melee_dmg']} DMG)" if is_en else f"CẬN CHIẾN ({st['melee_dmg']} DMG)",
                        desc=(
                            f"{enemy.name}'s shield is broken! Strikes in melee for {st['melee_dmg']} DMG!"
                            if is_en else
                            f"{enemy.name} khiên đã vỡ, chỉ có thể đánh cận chiến {st['melee_dmg']} DMG!"
                        )
                    )
            elif enemy.is_boss:
                st = ENEMY_ACTION_STATS[EnemyType.GENERAL]
                enraged = (self.state.giong_hp < self.state.giong_max_hp * BOSS_ENRAGE_HP_PCT) or self.state.phase == 3
                tier = st[self.state.phase]
                dmg = tier["enraged"] if enraged else tier["normal"]
                action.update(
                    kind="ENRAGE" if enraged else "SLASH", dmg=dmg, is_enraged=enraged,
                    action_title=(
                        f"{'ENRAGED' if enraged else 'CLEAVE'} ({dmg} DMG)"
                        if is_en else
                        f"{'CUỒNG NỘ' if enraged else 'ĐAO TRẢM'} ({dmg} DMG)"
                    ),
                    desc=(
                        f"{enemy.name} {'roars in fury and unleashes a brutal cleave!' if enraged else 'swings a heavy warblade!'} Deals {dmg} DMG!"
                        if is_en else
                        f"{enemy.name} {'gầm thét cuồng nộ! Vung đao chém dũng mãnh' if enraged else 'vung đại đao xung trận!'} Gây {dmg} sát thương!"
                    )
                )

            # Check Counter Parry mechanic (Iron Armor):
            # Boss attack or first damaging hit is reflected back at 150%!
            if getattr(self.state, "is_parrying", False) and not parry_handled and action["dmg"] > 0:
                action["is_parried"] = True
                action["reflected_dmg"] = int(action["dmg"] * 1.5)
                action["desc"] = (
                    f"PARRY! Giong blocks {enemy.name}'s attack and reflects {action['reflected_dmg']} DMG!"
                    if is_en else
                    f"PHẢN KÍCH! Gióng chặn đứng chiêu thức của {enemy.name} và phản dội {action['reflected_dmg']} sát thương!"
                )
                parry_handled = True

            queue.append(action)

        return queue

    def get_enemy_intents(self) -> List[Dict[str, Any]]:
        """Next enemy turn intents; shares source with actual enemy turn so numbers always match."""
        if self.state.phase < 2 or self.state.is_game_over or self.state.is_victory:
            return []
        intents = self.build_enemy_action_queue()
        self.state.is_enraged = any(a["is_enraged"] for a in intents if a["is_boss"])
        return intents

    def apply_single_enemy_action(self, action: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single enemy action from the sequential queue (with animation & sound)."""
        idx = action["enemy_idx"]
        self.state.active_enemy_index = idx

        res = {
            "enemy_idx": idx,
            "enemy_name": action["enemy_name"],
            "enemy_type": action["enemy_type"],
            "is_boss": action["is_boss"],
            "action_title": action["action_title"],
            "is_parried": action.get("is_parried", False),
            "reflected_dmg": action.get("reflected_dmg", 0),
            "dmg_dealt": 0,
            "energy_drained": 0,
            "shield_gained": 0,
            "desc": action["desc"]
        }

        # 1. If Parried
        if action.get("is_parried", False):
            self.state.is_parrying = False
            ref_dmg = action["reflected_dmg"]
            res["reflected_dmg"] = ref_dmg
            # Reflect damage directly onto the attacker (or Boss)
            if idx < len(self.state.enemies):
                self.state.enemies[idx].take_damage(ref_dmg)
            self.state.parry_reflected_dmg = ref_dmg
            self.state.status_message = res["desc"]
            return res

        # 2. Drain Energy (Archer)
        if action.get("energy_drain", 0) > 0:
            drain = action["energy_drain"]
            self.state.energy = max(0, self.state.energy - drain)
            self.state.is_exhausted = (self.state.energy <= 0)
            res["energy_drained"] = drain

        # 3. Restore Guard HP (Shieldman)
        if action.get("shield_gain", 0) > 0:
            sg = action["shield_gain"]
            if idx < len(self.state.enemies):
                self.state.enemies[idx].hp = min(self.state.enemies[idx].max_hp, self.state.enemies[idx].hp + sg)
            res["shield_gained"] = sg

        # 4. Deal damage to Giong
        if action.get("dmg", 0) > 0:
            dmg = action["dmg"]
            self._apply_damage_to_giong(dmg)
            res["dmg_dealt"] = dmg

        self.state.status_message = res["desc"]
        return res

    def finalize_enemy_turn(self) -> Dict[str, Any]:
        """
        End the enemy turn, decrement campaign rounds, apply Sudden Death, and unlock player turn.
        """
        self.state.active_enemy_index = -1
        self.state.skill_used = False
        # Decrement stun turns after each enemy turn
        for e in self.state.enemies:
            if not e.is_dead and e.stun_turns > 0:
                e.stun_turns -= 1
        self.state.rounds_survived += 1
        self.state.current_round = max(0, self.state.current_round - 1)

        events = []
        # Sudden Death decay if active
        if getattr(self.state, "is_sudden_death", False):
            g_decay = int(self.state.giong_max_hp * 0.15)
            self.state.giong_hp = max(0, self.state.giong_hp - g_decay)
            for e in self.state.enemies:
                if not e.is_dead and e.is_boss:
                    b_decay = int(e.max_hp * 0.15)
                    e.take_damage(b_decay)
                    events.append({"type": "SUDDEN_DEATH_DECAY", "boss_decay": b_decay, "giong_decay": g_decay})

        # Evaluate FSM phase transition / Victory / Defeat
        has_trans, event_code = PhaseManager.evaluate_turn_progression(self.state, lang=self.lang)

        if not self.state.is_game_over and not self.state.is_victory:
            self.state.turn_phase = "PLAYER_TURN"
            self.state.status_message = (
                f">> YOUR TURN! (Turn {self.state.current_round}/{self.state.max_rounds})"
                if self.lang == "en" else
                f">> LƯỢT CỦA BẠN! (Lượt {self.state.current_round}/{self.state.max_rounds})"
            )

        return {
            "phase_event": event_code,
            "events": events,
            "is_game_over": self.state.is_game_over,
            "is_victory": self.state.is_victory,
            "current_round": self.state.current_round
        }

    def _execute_tactical_enemy_turn(self) -> int:
        """Enemy tactics: Archer drains energy, Shieldman guards, General scales damage."""
        total_dmg = 0
        alive_enemies = [e for e in self.state.enemies if not e.is_dead]

        for enemy in alive_enemies:
            dmg = enemy.attack_power

            # Archer AI: Snipe drains 8 Energy from Giong
            if enemy.type == EnemyType.ARCHER:
                self.state.energy = max(0, self.state.energy - 8)
                self.state.is_exhausted = (self.state.energy <= 0)

            # General AI: Enrage boosts damage when Giong < 30% HP
            if enemy.is_boss and self.state.giong_hp < (self.state.giong_max_hp * 0.3):
                dmg = int(dmg * 1.3)

            total_dmg += dmg

        if total_dmg > 0:
            if getattr(self.state, "is_parrying", False):
                # Counter Parry: block 100% of this wave's damage and reflect 150% back at enemies
                self.state.is_parrying = False
                reflect_dmg = int(total_dmg * 1.5)
                self.state.parry_reflected_dmg = reflect_dmg
                target = None
                for e in alive_enemies:
                    if e.is_boss:
                        target = e
                        break
                if not target and alive_enemies:
                    target = alive_enemies[0]
                if target:
                    target.take_damage(reflect_dmg)
                self.state.status_message = (
                    f"PARRY! Blocked all damage and reflected {reflect_dmg} DMG back!"
                    if self.lang == "en" else
                    f"PHẢN KÍCH! Miễn nhiễm đòn đánh và dội ngược {reflect_dmg} sát thương vào giặc!"
                )
                return -reflect_dmg
            else:
                self._apply_damage_to_giong(total_dmg)

        return total_dmg

    def _apply_damage_to_enemies(self, dmg: int, is_aoe: bool = False, attacking_element: Optional[Element] = None):
        alive_enemies = [e for e in self.state.enemies if not e.is_dead]
        if not alive_enemies:
            return

        if is_aoe:
            for enemy in alive_enemies:
                # Elemental Resonance: element advantage adds +25% damage without penalizing base damage
                elem_mult = 1.0
                if attacking_element and getattr(enemy, "element", None):
                    if (attacking_element, enemy.element) in [
                        (Element.FIRE, Element.EARTH),
                        (Element.EARTH, Element.WATER),
                        (Element.WATER, Element.FIRE),
                        (Element.LIGHT, Element.DARK),
                        (Element.DARK, Element.LIGHT)
                    ]:
                        elem_mult = 1.25
                scaled_dmg = int(dmg * elem_mult)

                # Shieldman reduces first AoE hit by 30% (then cracks shield)
                if enemy.type == EnemyType.SHIELDMAN and not getattr(enemy, "shield_cracked", False):
                    actual_dmg = int(scaled_dmg * 0.7)
                    enemy.shield_cracked = True
                else:
                    actual_dmg = scaled_dmg
                enemy.take_damage(actual_dmg)
        else:
            # Deal damage to the first living enemy blocking the front
            target = alive_enemies[0]
            elem_mult = 1.0
            if attacking_element and getattr(target, "element", None):
                if (attacking_element, target.element) in [
                    (Element.FIRE, Element.EARTH),
                    (Element.EARTH, Element.WATER),
                    (Element.WATER, Element.FIRE),
                    (Element.LIGHT, Element.DARK),
                    (Element.DARK, Element.LIGHT)
                ]:
                    elem_mult = 1.25
            scaled_dmg = int(dmg * elem_mult)

            if target.type == EnemyType.SHIELDMAN and not getattr(target, "shield_cracked", False):
                # First hit is reduced by 50% by the shield, then shatters it completely
                actual_dmg = int(scaled_dmg * 0.5)
                target.shield_cracked = True
                self.state.status_message = (
                    f"SHIELD BROKEN! Shattered {target.name}'s shield; future strikes deal 100% DMG!"
                    if self.lang == "en" else
                    f"VỠ KHIÊN! Đã phá vỡ khiên của {target.name}, các đòn sau nhận 100% sát thương!"
                )
            else:
                actual_dmg = scaled_dmg
            target.take_damage(actual_dmg)

    def _apply_damage_to_giong(self, dmg: int):
        if self.state.giong_shield > 0:
            if self.state.giong_shield >= dmg:
                self.state.giong_shield -= dmg
                dmg = 0
            else:
                dmg -= self.state.giong_shield
                self.state.giong_shield = 0

        self.state.giong_hp = max(0, self.state.giong_hp - dmg)

    def trigger_active_skill(self, equip_kind: EquipmentKind) -> Tuple[bool, str, int, str]:
        """
        Activate the Active Skill of one of the 4 Great Equipment items (core Thanh Giong logic).
        Returns: (success, message, damage, phase transition event code)
        """
        is_en = (self.lang == "en")
        if self.state.is_game_over or self.state.is_victory:
            return False, "The battle has already ended!" if is_en else "Trận đấu đã kết thúc!", 0, "CONTINUE"

        # Locked in Phase 1 (young Giong has no weapons yet)
        if self.state.phase == 1:
            return False, "Giong is too young to wield weapons!" if is_en else "Gióng còn nhỏ, chưa thể dùng bảo vật!", 0, "CONTINUE"

        # Limit to 1 active skill per turn
        if getattr(self.state, "skill_used", False):
            return False, "Only 1 relic skill can be cast per turn!" if is_en else "Mỗi lượt chỉ được kích hoạt 1 lần kỹ năng bảo vật!", 0, "CONTINUE"

        stats = EQUIPMENT_STATS.get(equip_kind)
        if not stats:
            return False, "Invalid relic!" if is_en else "Bảo vật không hợp lệ!", 0, "CONTINUE"

        # Check energy pips (pip counts read from EQUIPMENT_PIPS SSOT)
        k_val = equip_kind.value
        req_pips = pips_required(equip_kind)
        curr_pips = self.state.equipment_energy.get(k_val, 0)
        if curr_pips < req_pips:
            return (
                False,
                f"Not enough Energy Pips! Need {req_pips} pips (currently {curr_pips}/{req_pips})"
                if is_en else
                f"Chưa đủ Năng Lượng! Cần tích đủ {req_pips} khúc (hiện có {curr_pips}/{req_pips} khúc)",
                0, "CONTINUE"
            )

        # Broken Iron Rod: reduced damage in Phase 3 (broken_damage_mult = 0.5)
        is_broken = (self.state.phase == 3 and equip_kind == EquipmentKind.IRON_ROD)
        if is_en:
            skill_name = stats["skill_en_broken"] if is_broken else stats["skill_en"]
            desc_tpl = stats["desc_en_broken"] if is_broken else stats["desc_en"]
        else:
            skill_name = stats["skill_vi_broken"] if is_broken else stats["skill_vi"]
            desc_tpl = stats["desc_vi_broken"] if is_broken else stats["desc_vi"]
        desc = f"{skill_name}! {desc_tpl.format(pips=req_pips)}"
        self.state.last_skill_anim = stats["anim_key_broken"] if is_broken else stats["anim_key"]

        # Consume all energy pips for this equipment
        self.state.equipment_energy[k_val] = 0
        self.state.skill_used = True

        base_atk = 80 + self.state.atk_bonus
        dmg = 0
        phase_event = "CONTINUE"

        # Execute skill effect per Thanh Giong combat design
        if equip_kind == EquipmentKind.IRON_ARMOR:
            shield_gain = stats.get("shield", 140) + int(self.state.giong_max_hp * 0.3)
            self.state.giong_shield += shield_gain
            self.state.is_parrying = True
            desc = (
                f"{skill_name}! Grants +{shield_gain} Shield & Counter Parry (Blocks 100% + Reflects 150% DMG)!"
                if is_en else
                f"{skill_name}! Tạo +{shield_gain} Giáp ảo & Bật Hộ Thể Phản Kích (Miễn nhiễm 100% + Phản 150% DMG)!"
            )

        elif equip_kind == EquipmentKind.IRON_ROD:
            # Single-target lightning strike x2.4 (Phase 3 broken rod reduced to 50%)
            dmg = int(base_atk * 2.4) + stats.get("damage", 180)
            if is_broken:
                dmg = int(dmg * stats.get("broken_damage_mult", 0.5))
            alive = [e for e in self.state.enemies if not e.is_dead]
            if alive:
                target = alive[-1] if alive[-1].is_boss else alive[0]
                if target.type == EnemyType.SHIELDMAN and not getattr(target, "shield_cracked", False):
                    final_dmg = int(dmg * 0.5)
                    target.shield_cracked = True
                    desc = (
                        f"{skill_name}! Shatters {target.name}'s shield and deals {final_dmg} DMG!"
                        if is_en else
                        f"{skill_name}! Phá vỡ khiên của {target.name} và gây {final_dmg} DMG!"
                    )
                else:
                    final_dmg = dmg
                    desc = (
                        f"{skill_name}! Unleashes thunderous Iron Rod strike dealing {final_dmg} DMG to {target.name}!"
                        if is_en else
                        f"{skill_name}! Vung Roi Sắt giáng sấm sét gây {final_dmg} sát thương lên {target.name}!"
                    )
                target.take_damage(final_dmg)

        elif equip_kind == EquipmentKind.IRON_HORSE:
            # AoE fire damage x1.3 scorching all enemies
            dmg = int(base_atk * 1.3) + stats.get("damage", 160)
            self._apply_damage_to_enemies(dmg, is_aoe=True, attacking_element=Element.FIRE)
            desc = (
                f"{skill_name}! Iron Horse breathes fire scorching all invaders for {dmg} AoE DMG!"
                if is_en else
                f"{skill_name}! Ngựa Sắt phun lửa thiêu đốt toàn bộ giặc gây {dmg} AoE DMG!"
            )

        elif equip_kind == EquipmentKind.BAMBOO:
            # Massive piercing AoE x4.5 sweeping the battlefield
            dmg = int(base_atk * 4.5) + stats.get("damage", 320)
            self._apply_damage_to_enemies(dmg, is_aoe=True, attacking_element=Element.EARTH)
            desc = (
                f"{skill_name}! Saint Giong sweeps the battlefield with Divine Bamboo for {dmg} massive DMG!"
                if is_en else
                f"{skill_name}! Thánh Gióng nhổ Bụi Tre quét sạch chiến trường gây {dmg} DMG cực đại!"
            )

        # Check phase transition / victory IMMEDIATELY if the skill defeated all enemies
        alive_after = [e for e in self.state.enemies if not e.is_dead]
        if len(alive_after) == 0:
            if self.state.phase == 2:
                PhaseManager.transition_to_phase_3(self.state, lang=self.lang)
                self.state.turn_phase = "PLAYER_TURN"
                self.state.active_enemy_index = -1
                phase_event = "TRANSITION_TO_PHASE_3"
            elif self.state.phase == 3:
                self.state.is_victory = True
                if is_en:
                    self.state.status_message = "GLORIOUS VICTORY! Saint Giong vanquished the invaders and ascended!"
                    self.state.transition_banner = "GLORIOUS VICTORY! SAINT GIONG ASCENDS TO HEAVEN!"
                else:
                    self.state.status_message = "ĐẠI THẮNG! Thánh Gióng quét sạch giặc Ân, bay về trời!"
                    self.state.transition_banner = "ĐẠI THẮNG! THÁNH GIÓNG BAY VỀ TRỜI!"
                self.state.transition_timer = 3.0
                phase_event = "VICTORY"

        return True, desc, dmg, phase_event

    def manual_advance_to_phase_2(self) -> Tuple[bool, str]:
        """Player manually clicks Advance to enter Phase 2 once target score is reached."""
        is_en = (self.lang == "en")
        if self.state.phase != 1:
            return False, "Can only Rise to War during Phase 1!" if is_en else "Chỉ có thể Vươn Vai trong Giai đoạn 1!"
        if not getattr(self.state, "can_advance_phase", False):
            return False, "Gather 3,600 food points before Rising to War!" if is_en else "Chưa gom đủ 3,600 điểm lương thảo để vươn vai!"

        PhaseManager.transition_to_phase_2(self.state, lang=self.lang)
        bonus_en = getattr(self.state, "bonus_starting_energy", 0)
        self.state.energy = min(self.state.max_energy, self.state.energy + bonus_en)
        self.state.can_advance_phase = False
        return True, "TRANSITION_TO_PHASE_2"
