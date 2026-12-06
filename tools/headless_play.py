# -*- coding: utf-8 -*-
"""
Run a full headless single match directly on BattleEngineService (Version 3.2)
without a GUI (Headless Single-Run Inspector).

Usage:
    python tools/headless_play.py [seed]
"""

import os
import random
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from config.game_config import EquipmentKind
from microservices.battle_engine_service import BattleEngineService


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 42
    random.seed(seed)
    eng = BattleEngineService()
    eng.start_new_battle("ACT_1")

    print(f"=== HEADLESS PLAY (seed={seed}) ===")
    step = 0
    while not eng.state.is_game_over and not eng.state.is_victory and step < 80:
        step += 1
        s = eng.state
        if s.phase == 1 and s.can_advance_phase and s.current_round <= 2:
            eng.manual_advance_to_phase_2()
            print(f"[Turn {step:02d}] VƯƠN VAI -> Phase 2! HP={s.giong_hp}/{s.giong_max_hp}, ATK=80+{s.atk_bonus}")
            continue

        if s.phase >= 2 and not s.skill_used:
            for k in (EquipmentKind.BAMBOO, EquipmentKind.IRON_ARMOR, EquipmentKind.IRON_HORSE, EquipmentKind.IRON_ROD):
                if s.equipment_energy.get(k.value, 0) >= s.equipment_max_energy[k.value]:
                    ok, desc, dmg, ev = eng.trigger_active_skill(k)
                    if ok:
                        print(f"[Turn {step:02d}] SKILL {k.value}: {desc} (dmg={dmg}, ev={ev})")
                    break

        if s.is_game_over or s.is_victory:
            break

        mv = eng.get_hint()
        if not mv:
            print(f"[Turn {step:02d}] Không còn nước đi!")
            break
        res = eng.process_swap(mv[0][0], mv[0][1], mv[1][0], mv[1][1])
        print(f"[Turn {step:02d}] P{s.phase} Swap {mv} -> +{res['score_gained']}đ, cascade={res['cascade_count']}, dmg={res['damage_dealt']}, ev={res['phase_event']}")

        if res.get("enemy_action_queue"):
            for act in res["enemy_action_queue"]:
                eres = eng.apply_single_enemy_action(act)
                print(f"    -> Enemy {eres['enemy_name']}: {eres['action_title']} (parry={eres['is_parried']}, dmg={eres['dmg_dealt']})")
                if eng.state.giong_hp <= 0:
                    break
            fin = eng.finalize_enemy_turn()
            print(f"    -> End Enemy Turn: HP={s.giong_hp}/{s.giong_max_hp}, round_left={s.current_round}, ev={fin['phase_event']}")

    result_str = "VICTORY" if eng.state.is_victory else ("GAME OVER" if eng.state.is_game_over else "STOPPED")
    print(f"=== KẾT THÚC: {result_str} | Score={eng.state.score:,} | Phase={eng.state.phase} | Rounds={eng.state.rounds_survived} ===")


if __name__ == "__main__":
    main()
