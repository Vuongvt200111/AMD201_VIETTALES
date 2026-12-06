# -*- coding: utf-8 -*-
"""
Comprehensive Regression & Integration Test Suite - Games (Unified Edition)
Directly tests all 6 Microservices & UI Board-Lock (WITHOUT relying on the legacy core/ directory):
1. DualPassGridScanner, GravityEngine, DeadlockManager, SwapValidator
2. BattleEngineService (Five Elements +25%, Heroic Rush Combo, Parry 150%, Shield-Break, Broken Iron Rod P3, Sudden Death, Intent Badges)
3. StorageService (SQLite 15-column Migration, SHA-256 Anti-Cheat, Safe FIFO-50, Atomic Checkpoint)
4. SyncService + SyncApiClient + NetworkSyncWorker (Mock ASP.NET Core 8 Server with SnakeCaseLower & camelCase)
5. InGame5TierRenderer (Cinematic Dynamic Auto-Slide 2.5D + Board-Lock)

Run:
    python tests/test_battle_and_microservices.py
"""

import hashlib
import json
import os
import random
import sqlite3
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from config.game_config import (
    EquipmentKind, FoodKind, TileCategory, EnemyType, Element,
    calculate_legendary_combo_multiplier, SCREEN_WIDTH, SCREEN_HEIGHT
)
from microservices.battle_engine_service import BattleEngineService
from microservices.battle_engine_service.models import Tile, Enemy
from microservices.battle_engine_service.grid_engine import (
    BoardInitializer, DualPassGridScanner, DeadlockManager
)
from microservices.battle_engine_service.phase_manager import PhaseManager
from microservices.gateway_orchestrator import GatewayOrchestrator
from microservices.storage_service import StorageService

FOODS = list(FoodKind)


def make_food(r: int, c: int, kind: FoodKind) -> Tile:
    return Tile(row=r, col=c, category=TileCategory.FOOD, kind=kind, quality=1)


def make_equip(r: int, c: int, kind: EquipmentKind, quality: int = 2) -> Tile:
    return Tile(row=r, col=c, category=TileCategory.EQUIPMENT, kind=kind, quality=quality)


def blank_board():
    """Clean 7x7 board with no pre-existing Match-3 clusters."""
    return [[make_food(r, c, FOODS[(r + 2 * c) % 5]) for c in range(7)] for r in range(7)]


# ==================== PART 1: MATCH-3 GRID ENGINE TESTS ====================

def test_01_l_shape_armor_and_t_shape_horse():
    # L-shape with corner at (3, 0) -> Iron Armor
    b = blank_board()
    for c in range(4):
        b[3][c] = make_food(3, c, FoodKind.RICE)
    for r in (4, 5):
        b[r][0] = make_food(r, 0, FoodKind.RICE)
    clusters = DualPassGridScanner.scan_clusters(b)
    assert len(clusters) == 1 and len(clusters[0].cells) == 6
    kind, _, pos = DualPassGridScanner.classify(clusters[0], [])
    assert kind == EquipmentKind.IRON_ARMOR and pos == (3, 0), (kind, pos)

    # T-shape intersecting at (3, 1) -> Iron Horse
    b2 = blank_board()
    for c in range(3):
        b2[3][c] = make_food(3, c, FoodKind.RICE)
    for r in (4, 5):
        b2[r][1] = make_food(r, 1, FoodKind.RICE)
    clusters2 = DualPassGridScanner.scan_clusters(b2)
    assert len(clusters2) == 1 and len(clusters2[0].cells) == 5
    kind2, _, pos2 = DualPassGridScanner.classify(clusters2[0], [])
    assert kind2 == EquipmentKind.IRON_HORSE and pos2 == (3, 1), (kind2, pos2)


def test_02_match4_rod_and_match5_bamboo_at_swap_cell():
    b = blank_board()
    for c in range(4):
        b[2][c] = make_food(2, c, FoodKind.MEAT)
    kind, _, pos = DualPassGridScanner.classify(DualPassGridScanner.scan_clusters(b)[0], [(2, 3)])
    assert kind == EquipmentKind.IRON_ROD and pos == (2, 3)

    for c in range(5):
        b[2][c] = make_food(2, c, FoodKind.MEAT)
    kind5, _, pos5 = DualPassGridScanner.classify(DualPassGridScanner.scan_clusters(b)[0], [(2, 4)])
    assert kind5 == EquipmentKind.BAMBOO and pos5 == (2, 4)


def test_03_equipment_tiles_never_self_match():
    b = blank_board()
    for c in range(3):
        b[0][c] = make_equip(0, c, EquipmentKind.BAMBOO, quality=5)
    assert not DualPassGridScanner.find_runs(b)


def test_04_special_swap_resolves_all_cascades_and_valid_board():
    for seed in range(25):
        random.seed(seed)
        eng = BattleEngineService()
        eng.start_new_battle("ACT_1")
        eng.board[3][3] = make_equip(3, 3, EquipmentKind.IRON_ROD, quality=2)
        res = eng.process_swap(3, 3, 3, 4)
        assert res["success"]
        assert not DualPassGridScanner.find_runs(eng.board), "Còn cụm Match-3 chưa xử lý sau khi tráo bảo vật"
        assert DeadlockManager.has_valid_moves(eng.board), "Bàn cờ bế tắc sau lượt đi"


def test_05_invalid_swap_does_not_cost_turn():
    eng = BattleEngineService()
    eng.start_new_battle("ACT_1")
    eng.board = blank_board()
    rounds_before = eng.state.rounds_survived
    curr_before = eng.state.current_round
    res = eng.process_swap(0, 0, 0, 1)
    assert not res["success"]
    assert eng.state.rounds_survived == rounds_before
    assert eng.state.current_round == curr_before


def test_06_reshuffle_always_leaves_valid_board():
    rng = random.Random(42)
    for _ in range(50):
        b = BoardInitializer.create_initial_board(rng)
        assert DeadlockManager.reshuffle_board(b, rng) is True
        assert not DualPassGridScanner.find_runs(b)
        assert DeadlockManager.has_valid_moves(b)


def test_07_same_seed_produces_deterministic_board_and_score():
    def run_steps(seed: int):
        random.seed(seed)
        eng = BattleEngineService()
        eng.start_new_battle("ACT_1")
        for _ in range(5):
            mv = eng.get_hint()
            assert mv is not None
            eng.process_swap(mv[0][0], mv[0][1], mv[1][0], mv[1][1])
        return eng.state.score, eng.state.giong_hp, eng.state.atk_bonus

    assert run_steps(101) == run_steps(101)


# ==================== PART 2: BATTLE ENGINE & COMBAT MECHANICS ====================

def test_08_heroic_rush_combo_and_elemental_resonance():
    assert calculate_legendary_combo_multiplier(1) == 1.0
    assert calculate_legendary_combo_multiplier(4) == 1.75
    assert abs(calculate_legendary_combo_multiplier(5) - 2.10) < 1e-6
    assert abs(calculate_legendary_combo_multiplier(6) - 2.45) < 1e-6

    # Five Elements Resonance: Fire vs Earth (+25%), no penalty on disadvantage (100% damage)
    eng = BattleEngineService()
    eng.start_new_battle("ACT_1")
    PhaseManager.transition_to_phase_2(eng.state)
    e_earth = Enemy(name="Cung", type=EnemyType.ARCHER, hp=1000, max_hp=1000, attack_power=10, element=Element.EARTH)
    e_water = Enemy(name="Khiên", type=EnemyType.SHIELDMAN, hp=1000, max_hp=1000, attack_power=10, shield_cracked=True, element=Element.WATER)
    eng.state.enemies = [e_earth]
    eng._apply_damage_to_enemies(100, is_aoe=False, attacking_element=Element.FIRE)
    assert e_earth.hp == 875, f"Hỏa khắc Mộc phải +25% (125 DMG), còn {e_earth.hp}"

    eng.state.enemies = [e_water]
    eng._apply_damage_to_enemies(100, is_aoe=False, attacking_element=Element.FIRE)
    assert e_water.hp == 900, f"Không phạt ngược hệ (giữ nguyên 100 DMG), còn {e_water.hp}"


def test_09_skill_locked_in_phase1_and_instant_win_on_boss_kill():
    eng = BattleEngineService()
    eng.start_new_battle("ACT_1")
    ok, msg, _, _ = eng.trigger_active_skill(EquipmentKind.IRON_ROD)
    assert not ok and "nhỏ" in msg

    PhaseManager.transition_to_phase_3(eng.state)
    eng.state.enemies[0].hp = 10
    eng.state.equipment_energy["BAMBOO"] = 5
    ok2, _, dmg2, ev2 = eng.trigger_active_skill(EquipmentKind.BAMBOO)
    assert ok2 and dmg2 > 0 and ev2 == "VICTORY" and eng.state.is_victory is True


def test_10_intents_parry_stun_shield_break_and_broken_rod_p3():
    eng = BattleEngineService()
    eng.start_new_battle("ACT_1")
    eng.state.score = 4000
    eng.state.can_advance_phase = True
    ok, ev = eng.manual_advance_to_phase_2()
    assert ok and ev == "TRANSITION_TO_PHASE_2" and eng.state.phase == 2

    # Intent Badges
    intents = eng.get_enemy_intents()
    assert len(intents) == 4 and all("kind" in it and "dmg" in it for it in intents)

    # Shield-Break on Shieldman: first hit deals 50% and cracks shield, subsequent hits deal 100%
    shieldman = [e for e in eng.state.enemies if e.type == EnemyType.SHIELDMAN][0]
    eng.state.enemies = [shieldman]
    hp0 = shieldman.hp
    eng._apply_damage_to_enemies(100, is_aoe=False)
    assert shieldman.shield_cracked is True and shieldman.hp == hp0 - 50
    eng._apply_damage_to_enemies(100, is_aoe=False)
    assert shieldman.hp == hp0 - 150

    # Parry 150% from Iron Armor
    PhaseManager.transition_to_phase_2(eng.state)
    eng.state.equipment_energy["IRON_ARMOR"] = 3
    s_ok, _, _, _ = eng.trigger_active_skill(EquipmentKind.IRON_ARMOR)
    assert s_ok and eng.state.is_parrying is True
    parry_intents = eng.get_enemy_intents()
    assert any(it["is_parried"] for it in parry_intents)

    # Stun
    eng.state.enemies[0].stun_turns = 1
    assert eng.get_enemy_intents()[0]["kind"] == "STUN"

    # Broken Iron Rod in Phase 3
    PhaseManager.transition_to_phase_3(eng.state)
    eng.state.equipment_energy["IRON_ROD"] = 3
    eng.state.skill_used = False
    r_ok, _, r_dmg, _ = eng.trigger_active_skill(EquipmentKind.IRON_ROD)
    assert r_ok and r_dmg > 0 and eng.state.last_skill_anim == "IRON_ROD_BROKEN"


def test_11_sudden_death_triggers_when_boss_low_hp():
    eng = BattleEngineService()
    eng.start_new_battle("ACT_1")
    PhaseManager.transition_to_phase_3(eng.state)
    boss = eng.state.enemies[0]
    boss.hp = int(boss.max_hp * 0.25)
    eng.state.current_round = 0
    _, ev = PhaseManager.evaluate_turn_progression(eng.state)
    assert ev == "SUDDEN_DEATH_START" and eng.state.is_sudden_death is True and eng.state.current_round == 3


# ==================== PART 3: STORAGE, ANTI-CHEAT, CHECKPOINT & SYNC ====================

def test_12_storage_sha256_tamper_and_safe_fifo():
    with tempfile.TemporaryDirectory() as tmp:
        st = StorageService(base_dir=tmp, data_dir=tmp)
        assert st.save_run_result("ACT_1", 2, 14, 4800, "WIN", {"Roi Sắt": {"quality": 2}})
        hist = st.get_run_history(limit=5)
        assert len(hist) == 1 and hist[0]["is_data_valid"] is True and hist[0]["sync_status"] == "PENDING"

        # Simulate direct score tampering in SQLite -> Anti-Cheat must detect it
        conn = sqlite3.connect(st.db_path)
        conn.execute("UPDATE run_history SET final_score = 999999 WHERE run_id = ?", (hist[0]["run_id"],))
        conn.commit()
        conn.close()
        assert st.get_run_history(limit=5)[0]["is_data_valid"] is False

        # Safe FIFO-50: never delete PENDING records
        for i in range(55):
            st.save_run_result("ACT_1", 1, 5, 100 + i, "LOSE", {})
        assert st.get_sync_status()["pending"] == 56
        assert st.enforce_fifo_limit(limit=50) == 0

        # Mark 10 records as SYNCED -> FIFO deletes only the 6 excess SYNCED records
        for rec in st.get_pending_sync_records(limit=10):
            st.mark_records_synced(rec["run_id"], 1000 + rec["run_id"])
        deleted = st.enforce_fifo_limit(limit=50)
        assert deleted == 6, f"Phải xóa 6 bản ghi SYNCED thừa, thực tế xóa {deleted}"


def test_13_checkpoint_save_resume_tamper_and_abandon():
    with tempfile.TemporaryDirectory() as tmp:
        gw = GatewayOrchestrator(base_dir=tmp, data_dir=tmp)
        gw.start_new_run("ACT_1")
        snap_payload = {
            "run_id": "run-test-001",
            "act_id": "ACT_1",
            "phase": 2,
            "current_round": 15,
            "rounds_survived": 17,
            "score": 4320,
            "giong_hp": 380,
            "giong_max_hp": 480,
            "equipment_energy": {"IRON_ROD": 2},
            "board": [],
            "enemies": []
        }
        assert gw.save_active_run_snapshot(dict(snap_payload)) is True
        assert gw.has_active_run() is True

        # History with Active Run must show the in-progress match first
        hist_active = gw.get_history_with_active_run(limit=10)
        assert len(hist_active) >= 1 and hist_active[0]["is_active_run"] is True

        # Manually tamper with score in active_run.json -> must be rejected as invalid
        snap_path = gw.storage_service._get_active_run_path()
        with open(snap_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        raw["score"] = 999999
        with open(snap_path, "w", encoding="utf-8") as f:
            json.dump(raw, f)
        assert gw.load_active_run_snapshot() is None

        # Re-save a valid snapshot and Abandon -> saves ABANDONED in SQLite and clears snapshot
        assert gw.save_active_run_snapshot(dict(snap_payload)) is True
        assert gw.abandon_active_run() is True
        assert gw.has_active_run() is False
        assert gw.get_history(limit=5)[0]["result"] == "ABANDONED"


def test_14_hybrid_cloud_sync_snake_case_csharp_contract():
    """Simulate an ASP.NET Core 8 Server configured with JsonNamingPolicy.SnakeCaseLower."""
    received_batches = []
    salt = StorageService.SECRET_SALT

    class MockCSharpSnakeCaseHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def _send_json(self, code, payload):
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if self.path == "/api/v1/auth/register":
                assert "player_name" in body
                self._send_json(200, {"token": "jwt-snake-token-2026", "user_id": 99})
                return
            if self.path == "/api/v1/sync/batch":
                assert self.headers.get("Authorization") == "Bearer jwt-snake-token-2026"
                received_batches.append(body)
                results = []
                for idx, r in enumerate(body["runs"], start=1):
                    raw_p = f"{r['act_id']}_{r['final_score']}_{r['result']}_{r['played_at']}_{salt}"
                    expected = hashlib.sha256(raw_p.encode("utf-8")).hexdigest()
                    if r["checksum_hash"] == expected:
                        results.append({
                            "client_run_id": r["client_run_id"],
                            "status": "SYNCED",
                            "cloud_run_id": 700 + idx,
                            "message": "Accepted"
                        })
                    else:
                        results.append({
                            "client_run_id": r["client_run_id"],
                            "status": "INVALID_CHECKSUM",
                            "message": "Checksum mismatch"
                        })
                self._send_json(200, {"batch_id": body["batch_id"], "success": True, "results": results})
                return
            self._send_json(404, {"message": "Not found"})

        def do_GET(self):
            if self.path == "/api/v1/leaderboard/top100":
                self._send_json(200, [{"user_name": "giong", "player_name": "Thánh Gióng", "final_score": 8800, "act_id": "ACT_1", "rank": 1}])
                return
            self._send_json(404, {"message": "Not found"})

    server = HTTPServer(("127.0.0.1", 0), MockCSharpSnakeCaseHandler)
    port = server.server_address[1]
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()

    try:
        with tempfile.TemporaryDirectory() as tmp:
            api_url = f"http://127.0.0.1:{port}/api/v1"
            gw = GatewayOrchestrator(base_dir=tmp, data_dir=tmp, api_base_url=api_url)
            gw.storage_service.save_run_result("ACT_1", 3, 25, 8800, "WIN", {})
            assert gw.get_sync_status()["pending"] == 1

            # Direct sync
            res = gw.sync_service.sync_pending_batch()
            assert res["synced_count"] == 1 and res["failed_count"] == 0, res
            assert gw.get_sync_status()["synced"] == 1

            # Leaderboard Top 100
            lb = gw.get_leaderboard()
            assert lb and lb[0]["final_score"] == 8800

            # Background worker + trigger_sync_now
            gw.storage_service.save_run_result("ACT_1", 2, 12, 3200, "LOSE", {})
            gw.start_sync_worker()
            gw.trigger_sync_now()
            deadline = time.time() + 4.0
            while time.time() < deadline and gw.get_sync_status()["synced"] < 2:
                time.sleep(0.1)
            gw.stop_sync_worker()
            assert gw.get_sync_status()["synced"] == 2
            assert len(received_batches) == 2
    finally:
        server.shutdown()
        server.server_close()


# ==================== PART 4: UI CINEMATIC AUTO-SLIDE & BOARD-LOCK ====================

def test_15_ui_cinematic_auto_slide_board_lock():
    import pygame
    pygame.init()
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    from mvc.views.renderer_5tiers import InGame5TierRenderer

    renderer = InGame5TierRenderer(surf)
    assert renderer.auto_slide_mode is True, "UI phải ở chế độ Cinematic Auto-Slide (có Board-Lock)"
    assert renderer.is_collapsed is False
    assert renderer.can_open_board() is True

    # Trigger Phase 2 combat + hero attack -> auto-collapse and lock the board
    renderer._phase = 2
    renderer.trigger_hero_attack(200, "Lôi Phong Roi Trảm", duration=0.9)
    renderer.update(0.85, is_enemy_turn=False)
    assert renderer.is_collapsed is True, "Bàn cờ phải tự trượt thu gọn khi chiến đấu Phase 2"
    assert renderer.can_open_board() is False, "Phải khóa mở bàn cờ khi hero_attack_timer > 0"
    assert any("hero_attack" in r for r in renderer.open_block_reasons())

    # Cannot open the board while locked
    renderer.open_board()
    assert renderer.is_collapsed is True

    # Once animations and enemy turn finish -> board unlocks cleanly
    renderer.update(1.5, is_enemy_turn=False)
    assert renderer.can_open_board() is True
    assert renderer.open_block_reasons() == []
    renderer.open_board()
    assert renderer.is_collapsed is False

    # Test zoom/view battle button (view_battle)
    renderer.view_battle()
    assert renderer.is_collapsed is True
    pygame.quit()


# ==================== PART 5: UPGRADE REGRESSION TESTS ====================

def test_16_best_hint_prioritizes_combos_and_match5_over_match3():
    # Create a clean 2-color checkerboard that cannot contain accidental matches
    b = [
        [make_food(r, c, FoodKind.BANH_CHUNG if (r + c) % 2 == 0 else FoodKind.CANH_CA) for c in range(7)]
        for r in range(7)
    ]
    # 1. Match-3 on row 0: swap (0,2) <-> (1,2) to form 3 RICE at (0,0), (0,1), (0,2)
    b[0][0] = make_food(0, 0, FoodKind.RICE)
    b[0][1] = make_food(0, 1, FoodKind.RICE)
    b[1][2] = make_food(1, 2, FoodKind.RICE)
    # 2. Match-5 on row 4: swap (4,2) <-> (5,2) to form 5 XOI_GAC at (4,0..4)
    for c in (0, 1, 3, 4):
        b[4][c] = make_food(4, c, FoodKind.XOI_GAC)
    b[5][2] = make_food(5, 2, FoodKind.XOI_GAC)
    assert not DualPassGridScanner.find_runs(b)
    hint = DeadlockManager.best_hint(b)
    assert hint is not None
    assert set(hint) == {(4, 2), (5, 2)}, f"best_hint phải chọn Match-5 tại (4,2)-(5,2), nhận được {hint}"

    # 3. A 2-Relic Combo must take higher priority than even a Match-5
    b[6][5] = make_equip(6, 5, EquipmentKind.IRON_ROD)
    b[6][6] = make_equip(6, 6, EquipmentKind.IRON_HORSE)
    hint_eq = DeadlockManager.best_hint(b)
    assert set(hint_eq) == {(6, 5), (6, 6)}, f"best_hint phải ưu tiên Combo 2 Bảo Vật, nhận được {hint_eq}"


def test_17_chain_explosion_grants_pips_for_all_caught_relics_including_bamboo():
    random.seed(7)
    eng = BattleEngineService()
    eng.start_new_battle("ACT_1")
    PhaseManager.transition_to_phase_2(eng.state)
    eng.board = blank_board()
    # 4-relic chain explosion:
    # (3,0) IRON_ROD swapped with (3,1) -> row 3 blast hits (3,3) IRON_HORSE
    # -> (3,3) IRON_HORSE 3x3 blast hits (2,4) BAMBOO
    # -> (2,4) BAMBOO 3x3 chain blast hits (1,5) IRON_ARMOR!
    eng.board[3][0] = make_equip(3, 0, EquipmentKind.IRON_ROD)
    eng.board[3][3] = make_equip(3, 3, EquipmentKind.IRON_HORSE)
    eng.board[2][4] = make_equip(2, 4, EquipmentKind.BAMBOO)
    eng.board[1][5] = make_equip(1, 5, EquipmentKind.IRON_ARMOR)

    res = eng.process_swap(3, 0, 3, 1)
    assert res["success"] is True
    for k in ("IRON_ROD", "IRON_HORSE", "BAMBOO", "IRON_ARMOR"):
        assert eng.state.equipment_energy[k] >= 1, (
            f"Bảo vật {k} nằm trong vùng nổ dây chuyền phải được ghi nhận Pip (>=1), thực tế: {eng.state.equipment_energy}"
        )


def test_18_armor_tile_detonation_adds_shield_in_phase3_and_no_free_relic_drop():
    random.seed(11)
    eng = BattleEngineService()
    eng.start_new_battle("ACT_1")
    PhaseManager.transition_to_phase_3(eng.state)
    eng.board = blank_board()
    eng.state.giong_shield = 0

    # 1. Swapping 1 Iron Armor tile with food in the final stage (Phase 3) -> adds +70 Shield
    eng.board[3][3] = make_equip(3, 3, EquipmentKind.IRON_ARMOR)
    res1 = eng.process_swap(3, 3, 3, 4)
    assert res1["success"] is True
    assert eng.state.giong_shield >= 70, f"Ăn Áo Giáp ở Phase 3 phải cộng >=70 giáp, thực tế {eng.state.giong_shield}"
    assert any(ev.get("type") == "ARMOR_SHIELD" for ev in res1["events"])

    # 2. Swapping a Combo pair containing Iron Armor in Phase 3 -> adds +120 Shield
    shield_before = eng.state.giong_shield
    eng.board = blank_board()
    eng.board[4][2] = make_equip(4, 2, EquipmentKind.IRON_ARMOR)
    eng.board[4][3] = make_equip(4, 3, EquipmentKind.IRON_ROD)
    res2 = eng.process_swap(4, 2, 4, 3)
    assert res2["success"] is True
    assert eng.state.giong_shield >= shield_before + 120, (
        f"Combo có Áo Giáp ở Phase 3 phải cộng >=120 giáp, trước={shield_before}, sau={eng.state.giong_shield}"
    )

    # 3. Verify gravity rule (Bug A): never drop free Equipment tiles without a Match-4/L/T/5
    eng2 = BattleEngineService()
    eng2.start_new_battle("ACT_1")
    from microservices.battle_engine_service.grid_engine import GravityEngine
    for _ in range(30):
        b = blank_board()
        # Clear 10 cells and apply Gravity -> all newly spawned tiles must be 100% FOOD
        removed = {(0, c) for c in range(7)} | {(1, 0), (1, 1), (1, 2)}
        GravityEngine.apply_gravity(b, removed)
        for r in range(7):
            for c in range(7):
                assert b[r][c].category == TileCategory.FOOD, "Không được rơi Bảo vật tự do khi áp dụng trọng lực!"


def test_19_auto_slide_toggle_switches_board_lock_and_persists():
    import pygame
    pygame.init()
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    from mvc.controllers.game_controller import GameController

    with tempfile.TemporaryDirectory() as tmp:
        ctrl = GameController(surf, base_dir=tmp, seed=42)
        # Default: 2.5D Cinematic mode ENABLED (with Board-Lock)
        assert ctrl.ingame_renderer.auto_slide_mode is True
        ctrl.ingame_renderer._phase = 2
        ctrl.ingame_renderer.trigger_hero_attack(100, "Roi Sắt", duration=0.9)
        ctrl.ingame_renderer.update(0.85, is_enemy_turn=False)
        assert ctrl.ingame_renderer.is_collapsed is True
        assert ctrl.ingame_renderer.can_open_board() is False

        # Toggle switch in Settings -> DISABLE Auto-Slide (switch to Arcade Non-Stop)
        ctrl.settings_view._toggle_auto_slide()
        assert ctrl.ingame_renderer.auto_slide_mode is False
        assert ctrl.ingame_renderer.is_collapsed is False
        assert ctrl.ingame_renderer.can_open_board() is True

        # Verify persisted in settings.json
        reloaded = ctrl.gateway.get_settings()
        assert reloaded["settings"]["auto_slide_mode"] is False

        # Toggle switch again -> RE-ENABLE 2.5D Cinematic mode
        ctrl.settings_view._toggle_auto_slide()
        assert ctrl.ingame_renderer.auto_slide_mode is True
        assert ctrl.gateway.get_settings()["settings"]["auto_slide_mode"] is True

        # Verify SettingsModalView & Phase 3 HUD with virtual shield render without error
        from mvc.models.view_models import ScreenState
        ctrl.settings_view.render(lang="vi")
        ctrl.settings_view.render(lang="en")
        PhaseManager.transition_to_phase_3(ctrl.gateway.get_battle_state())
        ctrl.gateway.get_battle_state().giong_shield = 120
        ctrl.current_screen = ScreenState.IN_GAME
        ctrl.render()
    pygame.quit()


def test_20_idle_10s_auto_triggers_best_hint():
    import pygame
    pygame.init()
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    from mvc.controllers.game_controller import GameController
    from mvc.models.view_models import ScreenState

    with tempfile.TemporaryDirectory() as tmp:
        ctrl = GameController(surf, base_dir=tmp, seed=99)
        ctrl.current_screen = ScreenState.IN_GAME
        ctrl.ingame_renderer.is_collapsed = False
        ctrl.animation_timer = 0.0
        ctrl.hint_cells = None
        ctrl.idle_timer = 0.0

        # After 9 seconds, auto-hint must not trigger yet
        for _ in range(9):
            ctrl.update(1.0)
        assert ctrl.hint_cells is None, "Trước 10 giây không được bật auto-hint sớm"

        # At 10 seconds -> automatically trigger the best move hint
        ctrl.update(1.1)
        assert ctrl.hint_cells is not None, "Sau 10 giây không thao tác phải tự động gợi ý nước đi tốt nhất!"
        assert ctrl.hint_show_timer > 0
        # Suggested move must be valid (matching best_hint)
        expected = ctrl.gateway.battle_service.get_hint()
        assert ctrl.hint_cells == expected
    pygame.quit()


def test_21_times_new_roman_symmetric_intro_frames_and_square_avatar():
    import pygame
    pygame.init()
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    from mvc.views.ui_components import FontManager
    from mvc.views.tutorial_overlay import TutorialOverlay
    from mvc.views.story_view import StoryView, STORY_SCENES
    from mvc.views.renderer_5tiers import InGame5TierRenderer
    from config.game_config import COLOR_GOLD_RICE, I18N

    # 1. Confirm all text & numbers use Times New Roman
    FontManager.reset_cache()
    f = FontManager.get_font(14, bold=True)
    assert f is not None
    assert FontManager.get_font_family() == "Times New Roman"
    assert FontManager._font_path and "times" in os.path.basename(FontManager._font_path).lower()

    # 2. Confirm all 5 TutorialOverlay steps fit inside the symmetric box & 3 bottom buttons fit within 420x720
    tut = TutorialOverlay(surf, on_finish_tutorial=lambda: None)
    for step in range(1, tut.max_steps + 1):
        tut.step = step
        tut._update_buttons()
        surf.fill((0, 0, 0))
        tut.render(lang="vi")
        assert tut.last_text_bottom <= tut.last_guide_box.bottom - 4, (
            f"Bước {step} Tutorial bị tràn chữ: text_bottom={tut.last_text_bottom} > box_bottom={tut.last_guide_box.bottom}"
        )
        assert tut.last_guide_box.bottom < tut.btn_prev.rect.top, (
            f"Bước {step} khung Tutorial đè lên nút đáy!"
        )
        for btn in (tut.btn_prev, tut.btn_skip, tut.btn_next):
            assert 0 <= btn.rect.top and btn.rect.bottom <= SCREEN_HEIGHT, (
                f"Nút {btn.text} bị cắt khỏi màn hình 720px: {btn.rect}"
            )

    # 3. Confirm all 14 StoryView scenes (VI & EN) fit inside the symmetric card frame
    story = StoryView(surf, base_dir=ROOT_DIR)
    for lang in ("vi", "en"):
        for idx in range(len(STORY_SCENES)):
            story.is_active = True
            story.current_scene_idx = idx
            story.render(lang=lang)
            assert story.last_text_bottom <= story.last_card_rect.bottom - 4, (
                f"Story cảnh {idx} ({lang}) bị tràn chữ: {story.last_text_bottom} > {story.last_card_rect.bottom}"
            )
            assert story.last_card_rect.bottom < story.btn_next.rect.top
            assert story.btn_next.rect.bottom <= SCREEN_HEIGHT

    # 4. Confirm the Tier 1 HUD Avatar frame has square corners (border_radius=0 -> outer 4 corners match gold border)
    eng = BattleEngineService()
    eng.start_new_battle("ACT_1")
    PhaseManager.transition_to_phase_3(eng.state)
    eng.state.giong_shield = 95
    renderer = InGame5TierRenderer(surf)
    surf.fill((0, 0, 0))
    renderer._render_tier1_hud(eng.state, I18N["vi"])
    for corner in ((10, 10), (65, 10), (10, 65), (65, 65)):
        px = surf.get_at(corner)[:3]
        assert px == COLOR_GOLD_RICE, f"Góc khung Avatar tại {corner} phải vuông vức màu {COLOR_GOLD_RICE}, thực tế {px}"
    pygame.quit()


# ==================== PART 6: PRODUCTION OFFLINE-TO-ONLINE HARDENING TESTS ====================

def test_22_zombie_syncing_crash_recovery_and_wal_mode():
    with tempfile.TemporaryDirectory() as tmp:
        st = StorageService(base_dir=tmp, data_dir=tmp)
        for i in range(3):
            st.save_run_result("ACT_1", 2, 10 + i, 4000 + i * 100, "LOSE", {})
        pending = st.get_pending_sync_records(limit=10)
        assert len(pending) == 3
        # Simulate worker moving 2 records to SYNCING right before an abrupt crash (Alt+F4 / Crash)
        st.mark_records_syncing([pending[0]["run_id"], pending[1]["run_id"]])
        assert st.get_sync_status()["syncing"] == 2
        assert st.get_sync_status()["pending"] == 1

        # Restart StorageService -> must auto-recover the 2 SYNCING records to PENDING and enable WAL mode
        st_reboot = StorageService(base_dir=tmp, data_dir=tmp)
        status_after = st_reboot.get_sync_status()
        assert status_after["syncing"] == 0, f"Không được còn bản ghi treo SYNCING: {status_after}"
        assert status_after["pending"] == 3, f"Phải khôi phục đủ 3 bản ghi PENDING: {status_after}"

        conn = st_reboot._connect_db()
        mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        conn.close()
        assert str(mode).lower() == "wal", f"SQLite phải chạy WAL mode, thực tế: {mode}"


def test_23_global_uuid_client_run_id_device_id_and_utc_clock_skew_safety():
    import uuid as _uuid
    with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
        st1 = StorageService(base_dir=tmp1, data_dir=tmp1)
        st2 = StorageService(base_dir=tmp2, data_dir=tmp2)

        dev1 = st1.get_or_create_device_id()
        dev2 = st2.get_or_create_device_id()
        assert dev1 != dev2, "Hai thiết bị độc lập phải có device_id UUIDv4 khác nhau!"
        _uuid.UUID(dev1)
        _uuid.UUID(dev2)

        st1.save_run_result("ACT_1", 3, 22, 8200, "WIN", {})
        st2.save_run_result("ACT_1", 3, 20, 7500, "WIN", {})
        p1 = st1.get_pending_sync_records(limit=5)[0]
        p2 = st2.get_pending_sync_records(limit=5)[0]

        assert p1["client_run_id"] != p2["client_run_id"], "Hai máy cùng run_id=1 không được trùng client_run_id!"
        _uuid.UUID(p1["client_run_id"])
        assert p1["played_at"].endswith("Z"), f"Timestamp phải chuẩn UTC ISO-8601 (kết thúc bằng Z): {p1['played_at']}"

        # Verify clock-skew immunity: set played_at on later record earlier than first -> still ordered by run_id ASC
        st1.save_run_result("ACT_1", 2, 12, 4100, "LOSE", {})
        conn = st1._connect_db()
        conn.execute("UPDATE run_history SET played_at = '2020-01-01T00:00:00Z' WHERE run_id = 2")
        conn.commit()
        conn.close()
        ordered = st1.get_pending_sync_records(limit=10)
        assert [r["run_id"] for r in ordered] == [1, 2], "Thứ tự sync phải theo run_id đơn điệu, miễn nhiễm lệch đồng hồ!"


def test_24_full_snapshot_checksum_blocks_offline_hp_shield_tampering():
    with tempfile.TemporaryDirectory() as tmp:
        st = StorageService(base_dir=tmp, data_dir=tmp)
        snap = {
            "run_id": "11111111-2222-3333-4444-555555555555",
            "act_id": "ACT_1",
            "phase": 2,
            "current_round": 15,
            "rounds_survived": 17,
            "score": 4320,
            "giong_hp": 380,
            "giong_max_hp": 480,
            "giong_shield": 25,
            "energy": 20,
            "atk_bonus": 18,
            "equipment_energy": {"IRON_ROD": 2, "BAMBOO": 1},
            "enemies": [{"type": "GENERAL", "hp": 1200, "is_dead": False}],
            "board": []
        }
        assert st.save_active_run_snapshot(dict(snap)) is True
        assert st.load_active_run_snapshot() is not None

        snap_path = st._get_active_run_path()
        # Keep run_id, phase, score intact, tamper with individual survival stats -> all must be detected!
        tamper_cases = [
            ("giong_hp", 999999),
            ("giong_shield", 999999),
            ("current_round", 1),
            ("atk_bonus", 50000),
        ]
        for field, bad_val in tamper_cases:
            assert st.save_active_run_snapshot(dict(snap)) is True
            with open(snap_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            raw[field] = bad_val
            with open(snap_path, "w", encoding="utf-8") as f:
                json.dump(raw, f)
            assert st.load_active_run_snapshot() is None, f"Sửa tay '{field}' trong active_run.json phải bị SHA-256 chặn!"

        # Tampering with Boss HP in the snapshot must also be detected!
        assert st.save_active_run_snapshot(dict(snap)) is True
        with open(snap_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        raw["enemies"][0]["hp"] = 1
        with open(snap_path, "w", encoding="utf-8") as f:
            json.dump(raw, f)
        assert st.load_active_run_snapshot() is None, "Sửa tay HP kẻ địch trong snapshot phải bị chặn!"


def test_25_thread_safe_settings_and_concurrent_sqlite_writes():
    with tempfile.TemporaryDirectory() as tmp:
        st = StorageService(base_dir=tmp, data_dir=tmp)
        errors = []

        def sync_thread_work():
            try:
                for i in range(25):
                    def _set_tok(d, idx=i):
                        d.setdefault("sync", {})["jwt_token"] = f"tok-{idx}"
                    st.update_settings(_set_tok)
                    st.get_sync_status()
            except Exception as e:
                errors.append(e)

        def main_thread_work():
            try:
                for i in range(25):
                    ok = st.save_run_result("ACT_1", 2, 10, 4000 + i * 10, "LOSE", {})
                    if not ok:
                        errors.append(RuntimeError("save_run_result returned False"))
            except Exception as e:
                errors.append(e)

        t1 = threading.Thread(target=sync_thread_work)
        t2 = threading.Thread(target=main_thread_work)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        assert not errors, f"Ghi đồng thời 2 luồng phát sinh lỗi: {errors}"
        final_settings = st.load_settings()
        assert final_settings["sync"]["jwt_token"] == "tok-24"
        assert final_settings["user_progress"]["total_runs"] == 25
        assert final_settings["user_progress"]["high_score"] == 4240
        assert st.get_sync_status()["total"] == 25


def test_26_proactive_wifi_reconnect_probe_and_two_way_cloud_pull():
    import socket as _socket
    from microservices.sync_service import NetworkSyncWorker

    # Bind a free port then CLOSE it immediately (simulates lost Wi-Fi / server offline)
    probe_sock = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)
    probe_sock.bind(("127.0.0.1", 0))
    free_port = probe_sock.getsockname()[1]
    probe_sock.close()

    received_device_ids = []
    salt = StorageService.SECRET_SALT
    cloud_old_played = "2026-10-01T10:00:00Z"
    cloud_old_hash = hashlib.sha256(f"ACT_1_12500_WIN_{cloud_old_played}_{salt}".encode("utf-8")).hexdigest()

    class ReconnectMockHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def _send_json(self, code, payload):
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            if self.path == "/api/v1/auth/register":
                received_device_ids.append(body.get("device_id"))
                self._send_json(200, {"token": "jwt-reconnect-ok", "user_id": 7})
                return
            if self.path == "/api/v1/sync/batch":
                results = [
                    {"client_run_id": r["client_run_id"], "status": "SYNCED", "cloud_run_id": 900 + i}
                    for i, r in enumerate(body["runs"], start=1)
                ]
                self._send_json(200, {"batch_id": body["batch_id"], "success": True, "results": results})
                return
            self._send_json(404, {})

        def do_GET(self):
            if self.path.startswith("/api/v1/sync/my-runs"):
                self._send_json(200, [{
                    "cloud_run_id": 501,
                    "client_run_id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
                    "act_id": "ACT_1",
                    "phase_reached": 3,
                    "rounds_survived": 24,
                    "final_score": 12500,
                    "result": "WIN",
                    "played_at": cloud_old_played,
                    "checksum_hash": cloud_old_hash
                }])
                return
            self._send_json(404, {})

    server = None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            api_url = f"http://127.0.0.1:{free_port}/api/v1"
            gw = GatewayOrchestrator(base_dir=tmp, data_dir=tmp, api_base_url=api_url)
            # Use a worker with short probe_interval (0.15s) and long backoff (60s) to prove it does not sleep for 60s
            gw.sync_worker = NetworkSyncWorker(gw.sync_service, poll_interval=30.0, max_backoff=60.0, probe_interval=0.15)
            gw.storage_service.save_run_result("ACT_1", 3, 21, 9100, "WIN", {})

            # 1. Run worker while OFFLINE -> must fail & enter _was_offline = True
            gw.start_sync_worker()
            gw.trigger_sync_now()
            t_wait = time.time() + 3.0
            while time.time() < t_wait and not gw.sync_worker._was_offline:
                time.sleep(0.05)
            assert gw.sync_worker._was_offline is True, "Worker phải ghi nhận trạng thái ngoại tuyến!"

            # 2. Simulate RE-ENABLING WI-FI (start server on the same port) WITHOUT calling trigger_sync_now()!
            server = HTTPServer(("127.0.0.1", free_port), ReconnectMockHandler)
            st_thread = threading.Thread(target=server.serve_forever, daemon=True)
            st_thread.start()

            # 3. Worker must auto-detect connectivity in < 3s, push 1 offline run & pull 1 old Cloud run!
            deadline = time.time() + 4.0
            while time.time() < deadline and gw.get_sync_status()["synced"] < 2:
                time.sleep(0.1)
            gw.stop_sync_worker()

            st_final = gw.get_sync_status()
            assert st_final["synced"] == 2 and st_final["pending"] == 0, f"Phải đồng bộ 2 chiều (1 push + 1 pull): {st_final}"
            assert received_device_ids and received_device_ids[0] == gw.storage_service.get_or_create_device_id()
            assert gw.get_settings()["user_progress"]["high_score"] == 12500
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()


def test_27_docker_and_android_apk_packaging_readiness():
    # 1. Verify standard Microservices Docker packaging files (Server/Dockerfile + docker-compose.yml + .dockerignore)
    dockerfile_path = os.path.join(ROOT_DIR, "Server", "Dockerfile")
    compose_path = os.path.join(ROOT_DIR, "docker-compose.yml")
    dockerignore_path = os.path.join(ROOT_DIR, ".dockerignore")
    csproj_path = os.path.join(ROOT_DIR, "Server", "Server.csproj")

    assert os.path.exists(dockerfile_path), "Thiếu Server/Dockerfile"
    assert os.path.exists(compose_path), "Thiếu docker-compose.yml"
    assert os.path.exists(dockerignore_path), "Thiếu .dockerignore"

    with open(dockerfile_path, "r", encoding="utf-8") as f:
        df_txt = f.read()
    assert "mcr.microsoft.com/dotnet/sdk:8.0" in df_txt and "mcr.microsoft.com/dotnet/aspnet:8.0" in df_txt

    with open(compose_path, "r", encoding="utf-8") as f:
        dc_txt = f.read()
    assert "amd201-sqlserver" in dc_txt and "amd201-sync-api" in dc_txt and "5000:5000" in dc_txt

    with open(csproj_path, "r", encoding="utf-8") as f:
        cs_txt = f.read()
    assert "Swashbuckle.AspNetCore" in cs_txt, "Server.csproj phải khai báo Swashbuckle.AspNetCore cho Swagger"

    # 2. Verify Android APK build configuration (buildozer.spec, GitHub Actions CI/CD, Colab Notebook VIETTALES)
    spec_path = os.path.join(ROOT_DIR, "buildozer.spec")
    wf_path = os.path.join(ROOT_DIR, ".github", "workflows", "build_apk.yml")
    colab_path = os.path.join(ROOT_DIR, "mobile_buildozer", "Build_APK_VIETTALES.ipynb")

    assert os.path.exists(spec_path) and os.path.exists(wf_path) and os.path.exists(colab_path)
    with open(spec_path, "r", encoding="utf-8") as f:
        spec_txt = f.read()
    assert "package.name = viettales" in spec_txt
    assert "package.domain = org.greenwich.amd201" in spec_txt
    assert "orientation = portrait" in spec_txt
    assert "warn_on_root = 0" in spec_txt
    assert "p4a.bootstrap = sdl2" in spec_txt
    assert "p4a.branch = develop" in spec_txt
    assert "p4a.local_recipes = ./p4a-recipes" in spec_txt
    assert "android.api = 34" in spec_txt and "android.minapi = 24" in spec_txt
    # Ensure recipe name 'pygame' is used (pointing to local recipe p4a-recipes/pygame compiling pygame-ce 2.5.8) and numpy is excluded
    req_line = [ln for ln in spec_txt.splitlines() if ln.strip().startswith("requirements =")][0]
    assert "sdl2" in req_line and "pygame" in req_line and "pygame-ce" not in req_line and "numpy" not in req_line
    local_recipe_path = os.path.join(ROOT_DIR, "p4a-recipes", "pygame", "__init__.py")
    assert os.path.exists(local_recipe_path), "Thiếu local recipe p4a-recipes/pygame/__init__.py"
    with open(local_recipe_path, "r", encoding="utf-8") as f:
        rcp_txt = f.read()
    assert "pygame-ce" in rcp_txt and "2.5.8" in rcp_txt and "hostpython_prerequisites" in rcp_txt and "Cython>=3.0.11" in rcp_txt
    # Ensure Colab notebook is valid JSON, uses libtinfo6 for Ubuntu 24.04 compatibility, and Cython>=3.0.11 for Python 3.14
    with open(colab_path, "r", encoding="utf-8") as f:
        nb_txt = f.read()
    nb_obj = json.loads(nb_txt)
    assert len(nb_obj.get("cells", [])) >= 5
    assert "'libtinfo6'" in nb_txt and "'libtinfo5'" not in nb_txt and "Cython>=3.0.11" in nb_txt
    # Ensure VIETTALES_Source_for_APK.zip uses 100% POSIX '/' separators (no Windows '\')
    zip_path = os.path.join(ROOT_DIR, "VIETTALES_Source_for_APK.zip")
    if os.path.exists(zip_path):
        import zipfile
        with zipfile.ZipFile(zip_path, "r") as zf:
            znames = zf.namelist()
        assert all("\\" not in n for n in znames), "ZIP phải dùng chuẩn POSIX '/' để Linux/Colab giải nén đúng cây thư mục!"
        assert "p4a-recipes/pygame/__init__.py" in znames and "main.py" in znames and "assets/fonts/TimesNewRoman.ttf" in znames


def test_28_circuit_breaker_disable_service_fault_isolation():
    """Verify runtime fault isolation when individual client microservices are disabled via --disable-service."""
    import pygame
    from microservices.gateway_orchestrator import GatewayOrchestrator, ServiceUnavailableError
    from mvc.controllers.game_controller import GameController
    from mvc.models.view_models import ScreenState
    from mvc.views.ui_components import FontManager

    pygame.init()
    FontManager.reset_cache()
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            # 1. Disable S2 (battle_engine): App boots, Menu/ActSelect/Settings/History still work; only Play triggers Circuit Breaker
            ctrl_b = GameController(surf, base_dir=tmp, disabled_services=["battle_engine"])
            health_b = ctrl_b.gateway.get_service_health()
            assert health_b["battle_engine"] == "DISABLED"
            assert health_b["storage"] == "UP" and health_b["auth_profile"] == "UP" and health_b["inventory"] == "UP"
            ctrl_b._go_to_act_select()
            assert ctrl_b.current_screen == ScreenState.ACT_SELECT
            ctrl_b._go_to_history()
            assert ctrl_b.current_screen == ScreenState.RUN_HISTORY_MODAL
            ctrl_b._go_to_settings()
            assert ctrl_b.current_screen == ScreenState.SETTINGS_MODAL
            ctrl_b._go_to_main_menu()
            ctrl_b._start_act1_battle()
            assert ctrl_b.current_screen == ScreenState.MAIN_MENU
            assert "BattleEngineService" in ctrl_b.service_alert_text and ctrl_b.service_alert_timer > 0
            ctrl_b.update(0.016)
            ctrl_b.render()

            # 2. Disable S4 (storage): App boots and plays Match-3 in RAM; only History/Save trigger Circuit Breaker
            ctrl_s = GameController(surf, base_dir=tmp, disabled_services=["storage"])
            assert ctrl_s.gateway.get_service_health()["storage"] == "DISABLED"
            assert ctrl_s.gateway.get_service_health()["battle_engine"] == "UP"
            state = ctrl_s.gateway.start_new_run("ACT_1")
            assert state.phase == 1
            ctrl_s._go_to_history()
            assert ctrl_s.current_screen == ScreenState.MAIN_MENU
            assert "StorageService" in ctrl_s.service_alert_text
            ctrl_s.render()

            # 3. Disable S6 (sync): Offline play and local SQLite work; only manual Cloud Sync triggers Circuit Breaker
            ctrl_y = GameController(surf, base_dir=tmp, disabled_services=["sync"])
            assert ctrl_y.gateway.get_service_health()["sync"] == "DISABLED"
            assert ctrl_y.gateway.get_service_health()["storage"] == "UP"
            ctrl_y._trigger_manual_sync()
            assert "SyncService" in ctrl_y.service_alert_text

            # 4. Disable S3 (inventory): Battle Match-3 works; only activating Relic skill triggers Circuit Breaker
            ctrl_i = GameController(surf, base_dir=tmp, disabled_services=["inventory"])
            assert ctrl_i.gateway.get_service_health()["inventory"] == "DISABLED"
            assert ctrl_i.gateway.get_equipment_list() == []
            ctrl_i._trigger_equipment_skill(EquipmentKind.IRON_ROD)
            assert "InventoryService" in ctrl_i.service_alert_text

            # 5. Disable S1 (auth_profile): Gateway raises ServiceUnavailableError only on profile lookup
            gw_a = GatewayOrchestrator(data_dir=tmp, disabled_services=["s1"])
            assert gw_a.get_service_health()["auth_profile"] == "DISABLED"
            raised = False
            try:
                gw_a.get_player_profile()
            except ServiceUnavailableError as err:
                raised = (err.service_name == "auth_profile")
            assert raised, "Expected ServiceUnavailableError for disabled auth_profile service"
    finally:
        pygame.quit()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print("OK  ", fn.__name__)
    print(f"\nAll {len(fns)}/{len(fns)} test PASS 100%!")
