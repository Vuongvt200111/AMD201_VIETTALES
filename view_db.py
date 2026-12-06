# -*- coding: utf-8 -*-
"""
Utility to inspect the local SQLite database (saves/game_data.db),
verify SHA-256 anti-cheat checksums, and check Cloud Sync status.

Usage:
    python view_db.py
"""
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from microservices.storage_service import StorageService


def main():
    storage = StorageService(base_dir=BASE_DIR)
    profile = storage.get_player_profile()
    sync_status = storage.get_sync_status()
    history = storage.get_history_with_active_run(limit=20)

    print(" HUYỀN THOẠI CỔ TÍCH VIỆT - SQLITE & HYBRID CLOUD SYNC INSPECTOR ")
    print(f"DB Path      : {storage.db_path}")
    print(f"Player       : {profile.get('player_name')} | Total Score: {profile.get('total_score', 0):,}")
    print(f"Sync Status  : Total={sync_status['total']} | SYNCED={sync_status['synced']} | "
          f"PENDING={sync_status['pending']} | SYNCING={sync_status['syncing']} | FAILED={sync_status['failed']}")
    print(f"Active Run   : {'YES (checkpoint ready)' if storage.has_active_run() else 'None'}")
    print("-" * 76)

    if not history:
        print("Chưa có ván đấu nào trong cơ sở dữ liệu.")
        return

    print(f"{'ID':<6} {'RESULT':<12} {'PHASE':<6} {'TURNS':<6} {'SCORE':>10} {'SHA-256':<10} {'SYNC':<10} {'PLAYED AT'}")
    print("-" * 76)
    for rec in history:
        rid = "ACTIVE" if rec.get("is_active_run") else str(rec.get("run_id", ""))
        sha = "VALID" if rec.get("is_data_valid", True) else "TAMPERED"
        sync_st = rec.get("sync_status", "PENDING")
        print(f"{rid:<6} {rec.get('result', ''):<12} P{rec.get('phase_reached', 1):<5} "
              f"{rec.get('rounds_survived', 0):<6} {rec.get('final_score', 0):>10,} "
              f"{sha:<10} {sync_st:<10} {rec.get('played_at', '')}")


if __name__ == "__main__":
    main()
