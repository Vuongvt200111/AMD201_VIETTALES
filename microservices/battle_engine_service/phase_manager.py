# -*- coding: utf-8 -*-
"""
Microservice: Phase Manager (Finite State Machine - FSM Prime Edition)
Orchestrates the 3 story phases, tactical enemies, and even-turn AI:
[Phase 1: Raise Giong] --> [Phase 2: Fight An Invaders] --> [Phase 3: Survival Countdown]
"""

from typing import List, Tuple
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import (
    PHASE_1_MAX_ROUNDS, PHASE_1_TARGET_SCORE,
    PHASE_2_MAX_ROUNDS, PHASE_3_MAX_ROUNDS,
    EnemyType, ENEMY_ELEMENT_MAP, localize_enemy_name
)
from .models import BattleState, Enemy


class PhaseManager:
    @staticmethod
    def init_phase_1(state: BattleState, lang: str = "vi"):
        is_en = (lang == "en")
        state.phase = 1
        state.current_round = PHASE_1_MAX_ROUNDS
        state.max_rounds = PHASE_1_MAX_ROUNDS
        state.enemies = []
        if is_en:
            state.status_message = "Phase 1: Gather 3,600 food points to raise young Giong!"
            state.transition_banner = "PHASE 1: GATHER FOLK FOODS TO RAISE GIONG"
        else:
            state.status_message = "Giai đoạn 1: Gom đủ 3,600 điểm lương thảo để nuôi Gióng lớn!"
            state.transition_banner = "GIAI ĐOẠN 1: GOM LƯƠNG THẢO NUÔI GIÓNG"
        state.transition_timer = 2.0

    @staticmethod
    def transition_to_phase_2(state: BattleState, lang: str = "vi"):
        is_en = (lang == "en")
        state.phase = 2
        state.current_round = PHASE_2_MAX_ROUNDS
        state.max_rounds = PHASE_2_MAX_ROUNDS
        state.transition_banner = (
            "PHASE 2: AN INVASION - SAINT GIONG CHARGES INTO BATTLE!"
            if is_en else
            "GIAI ĐOẠN 2: GIẶC ÂN XÂM LƯỢC - TRÁNG SĨ NGHÊNH CHIẾN!"
        )
        state.transition_timer = 2.5
        # 4 tactical enemies: balanced HP for Match-3 RPG pacing
        state.enemies = [
            Enemy(name=localize_enemy_name("ARCHER", False, lang), type=EnemyType.ARCHER, hp=350, max_hp=350, attack_power=18, element=ENEMY_ELEMENT_MAP[EnemyType.ARCHER]),
            Enemy(name=localize_enemy_name("SPEARMAN", False, lang), type=EnemyType.SPEARMAN, hp=400, max_hp=400, attack_power=22, element=ENEMY_ELEMENT_MAP[EnemyType.SPEARMAN]),
            Enemy(name=localize_enemy_name("SHIELDMAN", False, lang), type=EnemyType.SHIELDMAN, hp=500, max_hp=500, attack_power=14, element=ENEMY_ELEMENT_MAP[EnemyType.SHIELDMAN]),
            Enemy(name=localize_enemy_name("GENERAL", False, lang), type=EnemyType.GENERAL, hp=1200, max_hp=1200, attack_power=35, is_boss=True, element=ENEMY_ELEMENT_MAP[EnemyType.GENERAL])
        ]
        state.status_message = (
            "Giong rises as a giant warrior! Charge Relic Tokens to unleash Ultimates!"
            if is_en else
            "Gióng Vươn Vai Thành Tráng Sĩ! Tích đủ Token bảo vật xuất Thần Binh!"
        )

    @staticmethod
    def transition_to_phase_3(state: BattleState, lang: str = "vi"):
        is_en = (lang == "en")
        state.phase = 3
        state.current_round = PHASE_3_MAX_ROUNDS
        state.max_rounds = PHASE_3_MAX_ROUNDS
        state.transition_banner = (
            "PHASE 3: IRON ROD BROKEN - GIONG UPROOTS SACRED BAMBOO!"
            if is_en else
            "GIAI ĐOẠN 3: ROI SẮT GÃY - THÁNH GIÓNG VUNG BỤI TRE TRẢM TƯỚNG!"
        )
        state.transition_timer = 2.8

        # Force-reset turn lock and active enemy index when entering Phase 3
        state.turn_phase = "PLAYER_TURN"
        state.active_enemy_index = -1
        state.skill_used = False

        # Broken Iron Rod: still usable with reduced damage (handled in trigger_active_skill)
        state.giong_hp = max(state.giong_hp, 500)
        # Giant An General: 3,600 HP, balanced for 13 intense rounds
        state.enemies = [
            Enemy(
                name=localize_enemy_name("GENERAL", True, lang),
                type=EnemyType.GENERAL, hp=3600, max_hp=3600, attack_power=42, is_boss=True,
                element=ENEMY_ELEMENT_MAP[EnemyType.GENERAL]
            )
        ]
        state.status_message = (
            "Phase 3: Final Showdown! Match-5 for Divine Bamboo to defeat the Colossal Warlord!"
            if is_en else
            "Giai đoạn 3: Quyết chiến sinh tử! Ghép Bụi Tre liên kết 5 spam Thần Chiêu hạ Đại Tướng!"
        )

    @classmethod
    def evaluate_turn_progression(cls, state: BattleState, lang: str = "vi") -> Tuple[bool, str]:
        """Evaluate phase transition progress and win/loss conditions."""
        is_en = (lang == "en")
        # ================= PHASE 1 =================
        if state.phase == 1:
            if state.score >= PHASE_1_TARGET_SCORE:
                state.can_advance_phase = True
                excess = state.score - PHASE_1_TARGET_SCORE
                state.bonus_starting_energy = min(30, excess // 80)
                if is_en:
                    state.status_message = f"Giong is ready! Click 'RISE TO WAR' or keep gathering (+{state.bonus_starting_energy} bonus Energy)!"
                else:
                    state.status_message = f"Gióng đã đủ lớn! Bấm 'VƯƠN VAI' hoặc gom thêm lương thảo (+{state.bonus_starting_energy} NL dự trữ)!"

            if state.current_round <= 0:
                if state.score >= PHASE_1_TARGET_SCORE:
                    cls.transition_to_phase_2(state, lang=lang)
                    state.energy = min(state.max_energy, state.energy + state.bonus_starting_energy)
                    state.can_advance_phase = False
                    return True, "TRANSITION_TO_PHASE_2"
                else:
                    state.is_game_over = True
                    state.status_message = (
                        "Out of turns before gathering enough provisions. GAME OVER!"
                        if is_en else
                        "Hết lượt nhưng chưa đủ lương thảo nuôi Gióng. GAME OVER!"
                    )
                    return True, "GAME_OVER"

        # ================= PHASE 2 =================
        elif state.phase == 2:
            alive_enemies = [e for e in state.enemies if not e.is_dead]
            if len(alive_enemies) == 0:
                cls.transition_to_phase_3(state, lang=lang)
                return True, "TRANSITION_TO_PHASE_3"
            elif state.current_round <= 0:
                state.is_game_over = True
                state.status_message = (
                    "Out of campaign turns before defeating the An invaders. GAME OVER!"
                    if is_en else
                    "Hết lượt chiến dịch nhưng chưa quét sạch giặc Ân. GAME OVER!"
                )
                return True, "GAME_OVER"

        # ================= PHASE 3 =================
        elif state.phase == 3:
            alive_boss = [e for e in state.enemies if not e.is_dead]
            if len(alive_boss) == 0:
                state.is_victory = True
                if is_en:
                    state.status_message = "VICTORY! Saint Giong crushed the An invaders and ascended to heaven!"
                    state.transition_banner = "GLORIOUS VICTORY! SAINT GIONG ASCENDS TO HEAVEN!"
                else:
                    state.status_message = "THẮNG LỢI! Thánh Gióng dẹp tan giặc Ân, cởi giáp bay về trời!"
                    state.transition_banner = "ĐẠI THẮNG! THÁNH GIÓNG BAY VỀ TRỜI!"
                state.transition_timer = 3.0
                return True, "VICTORY"
            elif state.current_round <= 0:
                boss = alive_boss[0] if alive_boss else None
                # Sudden Death mechanic: if Boss <= 35% HP, trigger 3 decisive overtime turns
                if boss and (boss.hp <= boss.max_hp * 0.35) and not state.is_sudden_death and state.giong_hp > 0:
                    state.is_sudden_death = True
                    state.sudden_death_turn = 1
                    state.current_round = 3  # 3 tense sudden death turns
                    if is_en:
                        state.transition_banner = "SUDDEN DEATH! BOTH SIDES LOSE 15% HP PER TURN!"
                        state.status_message = "SOC SON SUDDEN DEATH! Both Giong and the Warlord lose vitality every turn!"
                    else:
                        state.transition_banner = "HIỆP PHỤ QUYẾT TỬ! MỖI LƯỢT TRỪ 15% MÁU!"
                        state.status_message = "QUYẾT TỬ SÓC SƠN! Cả Gióng và Tướng Giặc đều tổn hao sinh lực mỗi lượt!"
                    state.transition_timer = 3.0
                    return False, "SUDDEN_DEATH_START"
                elif state.is_sudden_death and state.current_round <= 0:
                    boss_pct = (boss.hp / boss.max_hp) if boss else 0
                    giong_pct = (state.giong_hp / state.giong_max_hp)
                    if giong_pct >= boss_pct and boss:
                        boss.take_damage(boss.hp)
                        state.is_victory = True
                        if is_en:
                            state.status_message = "OVERTIME VICTORY! Saint Giong outlasted and crushed the invaders!"
                            state.transition_banner = "GLORIOUS SUDDEN DEATH VICTORY!"
                        else:
                            state.status_message = "ĐẠI THẮNG HIỆP PHỤ! Thánh Gióng kiên cường dẹp tan giặc Ân!"
                            state.transition_banner = "ĐẠI THẮNG HIỆP PHỤ QUYẾT TỬ!"
                        state.transition_timer = 3.0
                        return True, "VICTORY"
                    else:
                        state.is_game_over = True
                        state.status_message = (
                            "Saint Giong was exhausted in the final clash. GAME OVER!"
                            if is_en else
                            "Thánh Gióng đã kiệt sức trước đòn thù. GAME OVER!"
                        )
                        return True, "GAME_OVER"
                else:
                    state.is_game_over = True
                    state.status_message = (
                        "Out of turns before liberating the realm. GAME OVER!"
                        if is_en else
                        "Hết lượt chiến dịch, không kịp giải phóng đất nước. GAME OVER!"
                    )
                    return True, "GAME_OVER"

        # Check Thanh Giong HP
        if state.giong_hp <= 0:
            state.is_game_over = True
            state.status_message = (
                "Saint Giong has fallen in battle. GAME OVER!"
                if is_en else
                "Thánh Gióng đã ngã xuống. GAME OVER!"
            )
            return True, "GAME_OVER"

        return False, "CONTINUE"