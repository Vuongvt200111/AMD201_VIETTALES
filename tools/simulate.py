# -*- coding: utf-8 -*-
"""
Run batch headless match simulations directly on BattleEngineService (Version 3.2)
without Pygame or legacy core/ dependencies (Headless Bot Simulator).

Usage:
    python tools/simulate.py            # 200 matches per bot type
    python tools/simulate.py 500        # 500 matches per bot type
"""

import os
import random
import statistics
import sys
from collections import Counter

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from config.game_config import EquipmentKind, PHASE_1_MAX_ROUNDS
from microservices.battle_engine_service import BattleEngineService
from microservices.battle_engine_service.grid_engine import DualPassGridScanner, DeadlockManager


def maybe_cast_skill(eng: BattleEngineService, mode: str, rnd: random.Random):
    s = eng.state
    if s.phase < 2 or s.skill_used or s.is_game_over or s.is_victory:
        return
    if mode == "smart":
        order = []
        if s.giong_hp < s.giong_max_hp * 0.50:
            order.append(EquipmentKind.IRON_ARMOR)
        order += [EquipmentKind.BAMBOO, EquipmentKind.IRON_HORSE, EquipmentKind.IRON_ROD, EquipmentKind.IRON_ARMOR]
        for k in order:
            if s.equipment_energy.get(k.value, 0) >= s.equipment_max_energy[k.value]:
                eng.trigger_active_skill(k)
                return
    elif rnd.random() < 0.35:
        for k in rnd.sample(list(EquipmentKind), 4):
            if s.equipment_energy.get(k.value, 0) >= s.equipment_max_energy[k.value]:
                eng.trigger_active_skill(k)
                return


def play_one(seed: int, mode: str):
    random.seed(seed)
    rnd = random.Random(seed * 13 + 7)
    eng = BattleEngineService()
    eng.start_new_battle("ACT_1")
    problems = []

    steps = 0
    while not eng.state.is_game_over and not eng.state.is_victory and steps < 120:
        steps += 1
        s = eng.state

        # In Phase 1, if smart bot reached target score, manually advance when <= 2 turns remain
        if mode == "smart" and s.phase == 1 and s.can_advance_phase and s.current_round <= 2:
            eng.manual_advance_to_phase_2()
            continue

        maybe_cast_skill(eng, mode, rnd)
        if s.is_game_over or s.is_victory:
            break

        moves = DeadlockManager.valid_moves(eng.board)
        if not moves:
            problems.append("BÀN CỜ BẾ TẮC")
            break

        mv = eng.get_hint() if mode == "smart" else rnd.choice(moves)
        res = eng.process_swap(mv[0][0], mv[0][1], mv[1][0], mv[1][1])
        if not res["success"]:
            problems.append(f"NƯỚC ĐI BỊ TỪ CHỐI: {res.get('message')}")
            break

        if DualPassGridScanner.find_runs(eng.board):
            problems.append("CÒN CHUỖI 3 CHƯA XỬ LÝ")
        if not DeadlockManager.has_valid_moves(eng.board):
            problems.append("KHÔNG CÒN NƯỚC ĐI SAU LƯỢT")

        # Execute full enemy turn via the sequential enemy action queue
        if res.get("enemy_action_queue"):
            for act in res["enemy_action_queue"]:
                eng.apply_single_enemy_action(act)
                if eng.state.giong_hp <= 0:
                    break
            eng.finalize_enemy_turn()

        if eng.state.giong_hp < 0 or eng.state.energy < 0 or eng.state.energy > eng.state.max_energy:
            problems.append(f"CHỈ SỐ NGOÀI KHOẢNG: hp={eng.state.giong_hp} nl={eng.state.energy}")

    outcome = "WIN" if eng.state.is_victory else ("LOSE" if eng.state.is_game_over else "TIMEOUT")
    return outcome, eng.state, problems


def report(mode: str, n: int):
    outcomes, phases, turns, probs = Counter(), Counter(), [], Counter()
    for seed in range(n):
        out, st, pr = play_one(seed, mode)
        outcomes[out] += 1
        phases[st.phase] += 1
        turns.append(st.rounds_survived)
        for p in pr:
            probs[p] += 1
    win_pct = outcomes["WIN"] / n * 100.0
    print(f"[{mode:6}] {n} ván | thắng {win_pct:5.1f}% | {dict(outcomes)} | "
          f"phase cuối {dict(phases)} | TB {statistics.mean(turns):.1f} lượt")
    if probs:
        print("   LỖI PHÁT HIỆN:", dict(probs))
    return outcomes, probs


def phase1_stats(n: int):
    ready_turns = []
    for seed in range(n):
        random.seed(seed)
        eng = BattleEngineService()
        eng.start_new_battle("ACT_1")
        while eng.state.phase == 1 and not eng.state.can_advance_phase and not eng.state.is_game_over:
            mv = eng.get_hint()
            if not mv:
                break
            eng.process_swap(mv[0][0], mv[0][1], mv[1][0], mv[1][1])
        ready_turns.append(eng.state.rounds_survived)
    print(f"[Phase 1 đạt mốc 3,600đ] trung vị {statistics.median(ready_turns)} lượt "
          f"(min {min(ready_turns)}, max {max(ready_turns)}; giới hạn {PHASE_1_MAX_ROUNDS})")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    phase1_stats(min(n, 200))
    report("random", n)
    report("smart", n)
