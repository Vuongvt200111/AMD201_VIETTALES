# -*- coding: utf-8 -*-
"""
Microservice: Local Storage & Security Anti-Cheat Service
Responsibilities:
1. Read/write system configuration in settings.json (BGM/SFX volume, language, onboarding tutorial flag).
2. Manage the SQLite database (game_data.db) storing match history (Run History).
3. Compute SHA-256 checksums to protect data integrity against tampering.
"""

import os
import json
import uuid
import sqlite3
import hashlib
import threading
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Callable

class StorageService:
    SECRET_SALT = "ThanhGiong_Act1_Offline_2026_SecureSalt"

    def __init__(self, base_dir: Optional[str] = None, data_dir: Optional[str] = None):
        if base_dir is None:
            # Support Android environment (python-for-android / APK)
            android_private = os.environ.get("ANDROID_PRIVATE") or os.environ.get("ANDROID_APP_PATH")
            if android_private and os.path.exists(android_private):
                base_dir = android_private
            else:
                base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        self.base_dir = base_dir
        self.saves_dir = data_dir if data_dir is not None else os.path.join(base_dir, "saves")
        self.settings_path = os.path.join(self.saves_dir, "settings.json")
        self.db_path = os.path.join(self.saves_dir, "game_data.db")
        self._settings_lock = threading.RLock()
        self._db_lock = threading.RLock()
        
        if data_dir is None:
            self._migrate_old_paths(base_dir)
        else:
            os.makedirs(self.saves_dir, exist_ok=True)
        self._init_settings_file()
        self._init_sqlite_db()

    def _connect_db(self) -> sqlite3.Connection:
        """Open a production-ready SQLite connection with WAL mode and busy_timeout to prevent 'database is locked' errors."""
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA busy_timeout=5000;")
        except Exception:
            pass
        return conn

    @staticmethod
    def _utc_now_iso() -> str:
        """Return UTC ISO-8601 timestamp to avoid Client-Server timezone skew."""
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def _migrate_old_paths(self, base_dir: str):
        """Automatically migrate legacy data files from config/ to saves/ to separate source code from dynamic data."""
        os.makedirs(self.saves_dir, exist_ok=True)
        old_cfg_dir = os.path.join(base_dir, "config")
        old_settings = os.path.join(old_cfg_dir, "settings.json")
        old_db = os.path.join(old_cfg_dir, "game_data.db")

        import shutil
        if not os.path.exists(self.settings_path) and os.path.exists(old_settings):
            try:
                shutil.copy2(old_settings, self.settings_path)
            except Exception:
                pass

        if not os.path.exists(self.db_path) and os.path.exists(old_db):
            try:
                shutil.copy2(old_db, self.db_path)
            except Exception:
                pass

    # ==================== 1. SETTINGS MANAGEMENT (JSON - THREAD-SAFE & ATOMIC) ====================
    def _init_settings_file(self):
        with self._settings_lock:
            os.makedirs(self.saves_dir, exist_ok=True)
            if not os.path.exists(self.settings_path):
                default_data = {
                    "app_name": "VIETTALES - Discover the Magic of Vietnamese Folklore",
                    "act_name": "Act 1: Thánh Gióng - Trở Thành Anh Hùng",
                    "app_version": "0.0.1",
                    "settings": {
                        "bgm_volume": 0.8,
                        "sfx_volume": 1.0,
                        "language": "vi",
                        "screen_fps": 60,
                        "vibration_enabled": True,
                        "auto_slide_mode": True
                    },
                    "user_progress": {
                        "tutorial_completed": False,
                        "unlocked_acts": ["ACT_1"],
                        "player_name": "Thánh Gióng",
                        "high_score": 0,
                        "total_runs": 0
                    },
                    "sync": {
                        "device_id": str(uuid.uuid4())
                    }
                }
                self.save_settings(default_data)
            else:
                # Ensure legacy installations have a unique device_id
                self.get_or_create_device_id()

    def load_settings(self) -> Dict[str, Any]:
        with self._settings_lock:
            try:
                with open(self.settings_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"[StorageService Error] Failed to load settings.json: {e}")
                return {}

    def save_settings(self, data: Dict[str, Any]):
        """Safely write settings.json (thread-safe + atomic write to prevent data loss between Main Thread & Sync Worker)."""
        with self._settings_lock:
            try:
                os.makedirs(self.saves_dir, exist_ok=True)
                tmp_path = self.settings_path + ".tmp"
                with open(tmp_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                self._safe_replace_file(tmp_path, self.settings_path)
            except Exception as e:
                print(f"[StorageService Error] Failed to save settings.json: {e}")

    def update_settings(self, mutator: Callable[[Dict[str, Any]], None]) -> Dict[str, Any]:
        """Perform an atomic read-modify-write under RLock to prevent concurrent overwrite races."""
        with self._settings_lock:
            data = self.load_settings()
            mutator(data)
            self.save_settings(data)
            return data

    def get_or_create_device_id(self) -> str:
        """Generate or return a unique device identifier (UUIDv4) to prevent account collisions across devices."""
        with self._settings_lock:
            data = self.load_settings()
            sync_sec = data.setdefault("sync", {})
            device_id = sync_sec.get("device_id")
            if not device_id or not isinstance(device_id, str):
                device_id = str(uuid.uuid4())
                sync_sec["device_id"] = device_id
                self.save_settings(data)
            return device_id

    def is_tutorial_completed(self) -> bool:
        data = self.load_settings()
        return data.get("user_progress", {}).get("tutorial_completed", False)

    def set_tutorial_completed(self, status: bool = True):
        def _mut(d):
            d.setdefault("user_progress", {})["tutorial_completed"] = status
        self.update_settings(_mut)

    def update_volume(self, bgm: float, sfx: float):
        def _mut(d):
            sec = d.setdefault("settings", {})
            sec["bgm_volume"] = max(0.0, min(1.0, bgm))
            sec["sfx_volume"] = max(0.0, min(1.0, sfx))
        self.update_settings(_mut)

    # ==================== 2. RUN HISTORY MANAGEMENT (SQLITE - WAL + RECOVERY) ====================
    def _init_sqlite_db(self):
        with self._db_lock:
            conn = self._connect_db()
            try:
                cursor = conn.cursor()

                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS player_profile (
                        profile_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        player_name TEXT NOT NULL DEFAULT 'Thánh Gióng',
                        total_score INTEGER DEFAULT 0,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')

                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS run_history (
                        run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        profile_id INTEGER DEFAULT 1,
                        act_id TEXT NOT NULL,
                        phase_reached INTEGER NOT NULL,
                        rounds_survived INTEGER NOT NULL,
                        final_score INTEGER NOT NULL,
                        result TEXT NOT NULL,
                        equipment_snapshot TEXT,
                        played_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        checksum_hash TEXT NOT NULL,
                        FOREIGN KEY (profile_id) REFERENCES player_profile (profile_id)
                    )
                ''')

                cursor.execute("SELECT COUNT(*) FROM player_profile")
                if cursor.fetchone()[0] == 0:
                    cursor.execute("INSERT INTO player_profile (player_name) VALUES ('Thánh Gióng')")

                # === DATABASE MIGRATION: Add sync columns + client_run_id UUIDv4 ===
                self._migrate_sync_columns(cursor, conn)

                conn.commit()
            finally:
                conn.close()

            # Crash Recovery: Rescue records stuck in SYNCING state due to an abrupt app shutdown during a network call
            self.recover_stuck_syncing_records()
            # Transient Failure Recovery: Restore offline/server-5xx FAILED records (excluding anti-cheat rejections) to PENDING
            self.reset_retryable_failed_records()

    def _migrate_sync_columns(self, cursor, conn):
        """Safe migration: verify column existence before running ALTER TABLE for the 7 sync and client_run_id columns."""
        sync_columns = [
            ("synced", "INTEGER NOT NULL DEFAULT 0"),
            ("sync_status", "TEXT DEFAULT 'PENDING'"),
            ("cloud_run_id", "TEXT DEFAULT NULL"),
            ("sync_attempts", "INTEGER NOT NULL DEFAULT 0"),
            ("last_sync_error", "TEXT DEFAULT NULL"),
            ("last_sync_at", "TIMESTAMP DEFAULT NULL"),
            ("client_run_id", "TEXT DEFAULT NULL"),
        ]

        # Fetch existing column names
        cursor.execute("PRAGMA table_info(run_history)")
        existing_columns = [row[1] for row in cursor.fetchall()]

        for col_name, col_def in sync_columns:
            if col_name not in existing_columns:
                try:
                    cursor.execute(f"ALTER TABLE run_history ADD COLUMN {col_name} {col_def}")
                    print(f"[StorageService Migration] Added column: {col_name}")
                except Exception as e:
                    print(f"[StorageService Migration] Failed to add {col_name}: {e}")

        # Update legacy records: set synced=0, sync_status='PENDING'
        try:
            cursor.execute("""
                UPDATE run_history
                SET synced = 0, sync_status = 'PENDING'
                WHERE sync_status IS NULL
            """)
            updated = cursor.rowcount
            if updated > 0:
                print(f"[StorageService Migration] Updated {updated} old records to PENDING")
        except Exception as e:
            print(f"[StorageService Migration] Failed to update old records: {e}")

        # Backfill UUIDv4 for legacy records missing client_run_id to avoid multi-device collisions
        try:
            cursor.execute("SELECT run_id FROM run_history WHERE client_run_id IS NULL OR client_run_id = ''")
            missing_rows = cursor.fetchall()
            for (rid,) in missing_rows:
                cursor.execute(
                    "UPDATE run_history SET client_run_id = ? WHERE run_id = ?",
                    (str(uuid.uuid4()), rid)
                )
        except Exception as e:
            print(f"[StorageService Migration] Failed to backfill client_run_id: {e}")

    def recover_stuck_syncing_records(self) -> int:
        """
        Crash Recovery: If the game terminates unexpectedly while the worker is sending an HTTP request
        (sync_status='SYNCING'), reset incomplete records back to 'PENDING' so they never stay stuck.
        """
        with self._db_lock:
            conn = None
            try:
                conn = self._connect_db()
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE run_history
                    SET sync_status = 'PENDING',
                        last_sync_error = 'Recovered from interrupted SYNCING'
                    WHERE sync_status = 'SYNCING' AND synced = 0
                ''')
                recovered = cursor.rowcount
                conn.commit()
                if recovered > 0:
                    print(f"[StorageService Recovery] Recovered {recovered} stuck SYNCING record(s) back to PENDING")
                return recovered
            except Exception as e:
                print(f"[StorageService Error] Failed to recover stuck syncing records: {e}")
                return 0
            finally:
                if conn is not None:
                    conn.close()

    def get_player_profile(self, profile_id: int = 1) -> Dict[str, Any]:
        """Query the player profile from SQLite to ensure consistent state."""
        with self._db_lock:
            conn = None
            try:
                conn = self._connect_db()
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT profile_id, player_name, total_score, created_at 
                    FROM player_profile 
                    WHERE profile_id = ?
                ''', (profile_id,))
                row = cursor.fetchone()
                if row:
                    return {
                        "profile_id": row[0],
                        "player_name": row[1],
                        "total_score": row[2],
                        "created_at": row[3]
                    }
            except Exception as e:
                print(f"[Database Error] Failed to get player profile: {e}")
            finally:
                if conn is not None:
                    conn.close()
        return {"profile_id": 1, "player_name": "Thánh Gióng", "total_score": 0}

    def _generate_checksum(self, act_id: str, final_score: int, result: str, played_at: str) -> str:
        raw_payload = f"{act_id}_{final_score}_{result}_{played_at}_{self.SECRET_SALT}"
        return hashlib.sha256(raw_payload.encode('utf-8')).hexdigest()

    def save_run_result(self, act_id: str, phase_reached: int, rounds_survived: int,
                        final_score: int, result: str, equipment_used: dict,
                        client_run_id: Optional[str] = None) -> bool:
        with self._db_lock:
            conn = None
            try:
                played_at = self._utc_now_iso()
                run_uuid = client_run_id if (client_run_id and len(str(client_run_id)) >= 8) else str(uuid.uuid4())
                checksum = self._generate_checksum(act_id, final_score, result, played_at)
                equip_json = json.dumps(equipment_used, ensure_ascii=False)

                conn = self._connect_db()
                cursor = conn.cursor()

                cursor.execute('''
                    INSERT INTO run_history 
                    (profile_id, act_id, phase_reached, rounds_survived, final_score, result, 
                     equipment_snapshot, played_at, checksum_hash, synced, sync_status, client_run_id)
                    VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'PENDING', ?)
                ''', (act_id, phase_reached, rounds_survived, final_score, result, equip_json, played_at, checksum, run_uuid))

                cursor.execute('''
                    UPDATE player_profile 
                    SET total_score = total_score + ? 
                    WHERE profile_id = 1
                ''', (final_score,))

                conn.commit()
            except Exception as e:
                print(f"[Database Error] Failed to save run result: {e}")
                return False
            finally:
                if conn is not None:
                    conn.close()

        # Atomically update High Score in settings.json without overwriting the Sync Thread's JWT
        def _upd_stats(settings):
            prog = settings.setdefault("user_progress", {})
            if final_score > prog.get("high_score", 0):
                prog["high_score"] = final_score
            prog["total_runs"] = prog.get("total_runs", 0) + 1
        self.update_settings(_upd_stats)
        return True

    def get_run_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        history_list = []
        with self._db_lock:
            conn = None
            try:
                conn = self._connect_db()
                cursor = conn.cursor()

                cursor.execute('''
                    SELECT run_id, act_id, phase_reached, rounds_survived, final_score, result, 
                           equipment_snapshot, played_at, checksum_hash, synced, sync_status, client_run_id
                    FROM run_history
                    ORDER BY run_id DESC
                    LIMIT ?
                ''', (limit,))

                rows = cursor.fetchall()
            except Exception as e:
                print(f"[Database Error] Failed to fetch run history: {e}")
                rows = []
            finally:
                if conn is not None:
                    conn.close()

        for row in rows:
            run_id, act_id, phase, rounds, score, result, equip_str, played_at, stored_hash, synced, sync_status, client_run_id = row
            expected_hash = self._generate_checksum(act_id, score, result, played_at)
            is_valid = (stored_hash == expected_hash)

            history_list.append({
                "run_id": run_id,
                "client_run_id": client_run_id or "",
                "act_id": act_id,
                "phase_reached": phase,
                "rounds_survived": rounds,
                "final_score": score,
                "result": result,
                "equipment": json.loads(equip_str) if equip_str else {},
                "played_at": played_at,
                "is_data_valid": is_valid,
                "synced": bool(synced),
                "sync_status": sync_status or "PENDING"
            })

        return history_list

    def get_history_with_active_run(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Return match history with the active in-progress run (Checkpoint) placed first if present."""
        records: List[Dict[str, Any]] = []
        summary = self.get_active_run_summary()
        if summary:
            records.append({
                "run_id": 0,
                "act_id": summary.get("act_id", "ACT_1"),
                "phase_reached": summary.get("phase", 1),
                "rounds_survived": summary.get("current_round", 0),
                "final_score": summary.get("score", 0),
                "result": "IN_PROGRESS",
                "equipment": {},
                "played_at": summary.get("saved_at", ""),
                "is_data_valid": True,
                "synced": False,
                "sync_status": "LOCAL",
                "is_active_run": True
            })
        remaining = max(0, limit - len(records))
        if remaining > 0:
            records.extend(self.get_run_history(limit=remaining))
        return records

    # ==================== 3. SYNC QUEUE MANAGEMENT (THREAD-SAFE & CLOCK-SKEW SAFE) ====================

    def get_pending_sync_records(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Fetch PENDING/FAILED records ordered monotonically by run_id (immune to device clock skew)."""
        pending_records = []
        with self._db_lock:
            conn = None
            try:
                conn = self._connect_db()
                cursor = conn.cursor()

                cursor.execute('''
                    SELECT run_id, profile_id, act_id, phase_reached, rounds_survived, final_score, 
                           result, played_at, checksum_hash, sync_attempts, last_sync_at, client_run_id
                    FROM run_history
                    WHERE (sync_status = 'PENDING' OR sync_status = 'FAILED')
                      AND sync_attempts < 10
                    ORDER BY run_id ASC
                    LIMIT ?
                ''', (limit,))

                rows = cursor.fetchall()
                for row in rows:
                    run_id, profile_id, act_id, phase, rounds, score, result, played_at, checksum, attempts, last_sync_at, client_run_id = row
                    if not client_run_id:
                        client_run_id = str(uuid.uuid4())
                        cursor.execute("UPDATE run_history SET client_run_id = ? WHERE run_id = ?", (client_run_id, run_id))
                        conn.commit()

                    pending_records.append({
                        "run_id": run_id,
                        "client_run_id": client_run_id,
                        "profile_id": profile_id,
                        "act_id": act_id,
                        "phase_reached": phase,
                        "rounds_survived": rounds,
                        "final_score": score,
                        "result": result,
                        "played_at": played_at,
                        "checksum_hash": checksum,
                        "sync_attempts": attempts,
                        "last_sync_at": last_sync_at
                    })
            except Exception as e:
                print(f"[StorageService Error] Failed to get pending sync records: {e}")
            finally:
                if conn is not None:
                    conn.close()

        return pending_records

    def mark_records_syncing(self, run_ids: List[int]) -> bool:
        """Mark a batch of records as in-progress inside a SQLite transaction."""
        if not run_ids:
            return True
        with self._db_lock:
            conn = None
            try:
                conn = self._connect_db()
                cursor = conn.cursor()

                placeholders = ','.join(['?' for _ in run_ids])
                cursor.execute(f'''
                    UPDATE run_history
                    SET sync_status = 'SYNCING'
                    WHERE run_id IN ({placeholders})
                      AND (sync_status = 'PENDING' OR sync_status = 'FAILED')
                ''', run_ids)

                conn.commit()
                return True
            except Exception as e:
                print(f"[StorageService Error] Failed to mark records syncing: {e}")
                return False
            finally:
                if conn is not None:
                    conn.close()

    def mark_records_synced(self, run_id: int, cloud_run_id: int) -> bool:
        """Update synced=1, sync_status='SYNCED', and cloud_run_id."""
        with self._db_lock:
            conn = None
            try:
                now = self._utc_now_iso()
                conn = self._connect_db()
                cursor = conn.cursor()

                cursor.execute('''
                    UPDATE run_history
                    SET synced = 1, sync_status = 'SYNCED', cloud_run_id = ?, last_sync_at = ?
                    WHERE run_id = ?
                ''', (str(cloud_run_id), now, run_id))

                conn.commit()
                return True
            except Exception as e:
                print(f"[StorageService Error] Failed to mark record synced: {e}")
                return False
            finally:
                if conn is not None:
                    conn.close()

    def reset_records_to_pending(self, run_ids: List[int], note: str = "") -> bool:
        """Return records to PENDING without consuming sync_attempts (used on 401 Token Expired)."""
        if not run_ids:
            return True
        with self._db_lock:
            conn = None
            try:
                conn = self._connect_db()
                cursor = conn.cursor()
                placeholders = ','.join(['?' for _ in run_ids])
                cursor.execute(f'''
                    UPDATE run_history
                    SET sync_status = 'PENDING', last_sync_error = ?
                    WHERE run_id IN ({placeholders}) AND synced = 0
                ''', [str(note)[:500]] + list(run_ids))
                conn.commit()
                return True
            except Exception as e:
                print(f"[StorageService Error] Failed to reset records to pending: {e}")
                return False
            finally:
                if conn is not None:
                    conn.close()

    def reset_retryable_failed_records(self) -> int:
        """
        Restore FAILED records caused by transient offline/Docker/5xx outages back to PENDING
        with sync_attempts = 0, while permanently keeping anti-cheat rejections
        (INVALID_CHECKSUM / INVALID_DATA) blocked from retry.
        """
        with self._db_lock:
            conn = None
            try:
                conn = self._connect_db()
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE run_history
                    SET sync_status = 'PENDING', sync_attempts = 0
                    WHERE synced = 0
                      AND sync_status = 'FAILED'
                      AND COALESCE(last_sync_error, '') NOT LIKE 'INVALID_CHECKSUM%'
                      AND COALESCE(last_sync_error, '') NOT LIKE 'INVALID_DATA%'
                ''')
                recovered = cursor.rowcount
                conn.commit()
                return recovered
            except Exception as e:
                print(f"[StorageService Error] Failed to reset retryable failed records: {e}")
                return 0
            finally:
                if conn is not None:
                    conn.close()

    def mark_record_sync_failed(self, run_id: int, error: str) -> bool:
        """Increment sync_attempts, store last_sync_error, and mark FAILED."""
        with self._db_lock:
            conn = None
            try:
                conn = self._connect_db()
                cursor = conn.cursor()

                cursor.execute('''
                    UPDATE run_history
                    SET sync_status = 'FAILED', sync_attempts = sync_attempts + 1, last_sync_error = ?
                    WHERE run_id = ?
                ''', (str(error)[:500], run_id))

                conn.commit()
                return True
            except Exception as e:
                print(f"[StorageService Error] Failed to mark record sync failed: {e}")
                return False
            finally:
                if conn is not None:
                    conn.close()

    def get_sync_status(self) -> Dict[str, Any]:
        """Return counts of PENDING/SYNCING/SYNCED/FAILED records."""
        status = {
            "pending": 0,
            "syncing": 0,
            "synced": 0,
            "failed": 0,
            "total": 0
        }
        with self._db_lock:
            conn = None
            try:
                conn = self._connect_db()
                cursor = conn.cursor()

                cursor.execute('SELECT COUNT(*) FROM run_history')
                status["total"] = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM run_history WHERE sync_status = 'PENDING'")
                status["pending"] = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM run_history WHERE sync_status = 'SYNCING'")
                status["syncing"] = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM run_history WHERE sync_status = 'SYNCED'")
                status["synced"] = cursor.fetchone()[0]

                cursor.execute("SELECT COUNT(*) FROM run_history WHERE sync_status = 'FAILED'")
                status["failed"] = cursor.fetchone()[0]
            except Exception as e:
                print(f"[StorageService Error] Failed to get sync status: {e}")
            finally:
                if conn is not None:
                    conn.close()

        return status

    def enforce_fifo_limit(self, limit: int = 50) -> int:
        """
        Delete the oldest SYNCED records ordered by run_id (clock-skew safe) when exceeding
        the FIFO limit, while strictly preserving PENDING/FAILED/SYNCING records.
        """
        deleted_count = 0
        with self._db_lock:
            conn = None
            try:
                conn = self._connect_db()
                cursor = conn.cursor()

                cursor.execute('SELECT COUNT(*) FROM run_history')
                total = cursor.fetchone()[0]

                if total > limit:
                    excess = total - limit
                    cursor.execute('''
                        DELETE FROM run_history
                        WHERE run_id IN (
                            SELECT run_id FROM run_history
                            WHERE sync_status = 'SYNCED'
                            ORDER BY run_id ASC
                            LIMIT ?
                        )
                    ''', (excess,))

                    deleted_count = cursor.rowcount
                    conn.commit()
            except Exception as e:
                print(f"[StorageService Error] Failed to enforce FIFO limit: {e}")
            finally:
                if conn is not None:
                    conn.close()

        return deleted_count

    def merge_cloud_runs(self, cloud_runs: List[Dict[str, Any]]) -> int:
        """
        Two-way sync (Cloud -> Local Pull): Restore valid records from the Cloud to local SQLite
        when the player reinstalls the game or clears saves/, deduplicating by client_run_id.
        """
        if not cloud_runs:
            return 0
        inserted = 0
        max_cloud_score = 0
        with self._db_lock:
            conn = None
            try:
                conn = self._connect_db()
                cursor = conn.cursor()
                cursor.execute("SELECT client_run_id FROM run_history WHERE client_run_id IS NOT NULL")
                existing_uuids = {r[0] for r in cursor.fetchall()}

                now_iso = self._utc_now_iso()
                for item in cloud_runs:
                    cid = str(item.get("client_run_id") or "").strip()
                    if not cid or cid in existing_uuids:
                        continue
                    act_id = str(item.get("act_id") or "ACT_1")
                    phase = int(item.get("phase_reached") or 1)
                    rounds = int(item.get("rounds_survived") or 0)
                    score = int(item.get("final_score") or 0)
                    res_str = str(item.get("result") or "LOSE")
                    played_at = str(item.get("played_at") or now_iso)
                    chk = str(item.get("checksum_hash") or self._generate_checksum(act_id, score, res_str, played_at))
                    cloud_id = str(item.get("cloud_run_id") or item.get("id") or "")

                    cursor.execute('''
                        INSERT INTO run_history
                        (profile_id, act_id, phase_reached, rounds_survived, final_score, result,
                         equipment_snapshot, played_at, checksum_hash, synced, sync_status,
                         cloud_run_id, last_sync_at, client_run_id)
                        VALUES (1, ?, ?, ?, ?, ?, '{}', ?, ?, 1, 'SYNCED', ?, ?, ?)
                    ''', (act_id, phase, rounds, score, res_str, played_at, chk, cloud_id, now_iso, cid))
                    existing_uuids.add(cid)
                    inserted += 1
                    if score > max_cloud_score:
                        max_cloud_score = score

                conn.commit()
            except Exception as e:
                print(f"[StorageService Error] Failed to merge cloud runs: {e}")
            finally:
                if conn is not None:
                    conn.close()

        if inserted > 0 and max_cloud_score > 0:
            def _upd_high(settings):
                prog = settings.setdefault("user_progress", {})
                if max_cloud_score > prog.get("high_score", 0):
                    prog["high_score"] = max_cloud_score
            self.update_settings(_upd_high)
        return inserted

    # ==================== 4. ACTIVE RUN SNAPSHOT (SAVE/LOAD RUN) ====================

    def _get_active_run_path(self) -> str:
        """File path for the in-progress run snapshot."""
        return os.path.join(self.saves_dir, "active_run.json")

    def _get_active_run_tmp_path(self) -> str:
        """Temporary file path used for atomic writes."""
        return os.path.join(self.saves_dir, "active_run.json.tmp")

    def has_active_run(self) -> bool:
        """Check whether an unfinished active run snapshot exists and is valid."""
        path = self._get_active_run_path()
        if not os.path.exists(path):
            return False
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            # Verify checksum to ensure data integrity
            if self._verify_snapshot_checksum(data):
                return True
            else:
                # Invalid checksum: file is corrupted, clear it
                print("[StorageService Warning] Active run snapshot checksum invalid, clearing.")
                self.clear_active_run()
                return False
        except Exception as e:
            print(f"[StorageService Error] Failed to read active run snapshot: {e}")
            return False

    def _generate_snapshot_checksum(self, data: Dict[str, Any]) -> str:
        """
        Compute a comprehensive SHA-256 checksum for active_run.json:
        Locks all critical stats (HP, Shield, Round, Score, ATK, Equipment Energy, Enemy HP)
        to prevent manual JSON tampering while playing offline.
        """
        equip_energy = data.get("equipment_energy") or {}
        equip_sig = json.dumps(equip_energy, sort_keys=True, separators=(",", ":"))
        enemies = data.get("enemies") or []
        enemies_sig = "|".join(
            f"{e.get('type', '')}:{e.get('hp', 0)}:{int(bool(e.get('is_dead', False)))}"
            for e in enemies if isinstance(e, dict)
        )
        raw_payload = (
            f"{data.get('run_id', '')}_{data.get('act_id', 'ACT_1')}_{data.get('phase', 0)}_"
            f"{data.get('current_round', 0)}_{data.get('rounds_survived', 0)}_{data.get('score', 0)}_"
            f"{data.get('giong_hp', 0)}_{data.get('giong_max_hp', 0)}_{data.get('giong_shield', 0)}_"
            f"{data.get('energy', 0)}_{data.get('atk_bonus', 0)}_{equip_sig}_{enemies_sig}_{self.SECRET_SALT}"
        )
        return hashlib.sha256(raw_payload.encode('utf-8')).hexdigest()

    def _verify_snapshot_checksum(self, data: Dict[str, Any]) -> bool:
        """Verify the snapshot checksum."""
        stored_checksum = data.get("checksum", "")
        if not stored_checksum:
            return False
        expected = self._generate_snapshot_checksum(data)
        return stored_checksum == expected

    def _safe_replace_file(self, src: str, dst: str) -> bool:
        """Safely replace a file on Windows with retry and fallback handling for [WinError 5] Access is denied."""
        import stat
        import time
        # 1. Try os.replace first with up to 5 short retries (handles transient locks from Windows Indexer/Antivirus)
        for attempt in range(5):
            try:
                if os.path.exists(dst):
                    try:
                        os.chmod(dst, stat.S_IWRITE)
                    except Exception:
                        pass
                os.replace(src, dst)
                return True
            except OSError:
                time.sleep(0.02 * (attempt + 1))

        # 2. If os.replace is still denied (due to NTFS file handle delete lock), fall back to in-place overwrite
        try:
            if os.path.exists(dst):
                try:
                    os.chmod(dst, stat.S_IWRITE)
                except Exception:
                    pass
            import shutil
            shutil.copyfile(src, dst)
            try:
                os.remove(src)
            except Exception:
                pass
            return True
        except Exception:
            # 3. Final fallback: read from tmp and overwrite the target file directly
            try:
                with open(src, 'r', encoding='utf-8') as f_in:
                    data_str = f_in.read()
                with open(dst, 'w', encoding='utf-8') as f_out:
                    f_out.write(data_str)
                    f_out.flush()
                    os.fsync(f_out.fileno())
                try:
                    os.remove(src)
                except Exception:
                    pass
                return True
            except Exception as err:
                raise err

    def save_active_run_snapshot(self, snapshot_data: Dict[str, Any]) -> bool:
        """
        Save the in-progress run snapshot to a JSON file (Atomic Write).

        Parameters:
            snapshot_data: Dict containing BattleState fields to save, including:
                - run_id: Unique match ID
                - phase: Current phase (1, 2, 3)
                - score: Current score
                - giong_hp: Current HP
                - giong_max_hp: Max HP
                - giong_shield: Current shield
                - energy: Current energy
                - max_energy: Max energy
                - equipment_energy: Energy per equipment item
                - current_round: Current round
                - max_rounds: Max rounds
                - rounds_survived: Rounds survived
                - atk_bonus: Damage bonus
                - crit_rate: Critical hit rate
                - board: 2D board (list of list of dict)
                - enemies: Enemy list (list of dict)
                - act_id: Act ID
        """
        os.makedirs(self.saves_dir, exist_ok=True)
        try:
            # Add checksum to protect data integrity
            snapshot_data["checksum"] = self._generate_snapshot_checksum(snapshot_data)
            snapshot_data["saved_at"] = self._utc_now_iso()

            # Atomic Write: write to .tmp -> fsync -> replace
            tmp_path = self._get_active_run_tmp_path()
            with open(tmp_path, 'w', encoding='utf-8') as f:
                json.dump(snapshot_data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())

            # Safely replace target file (handles WinError 5 on Windows)
            return self._safe_replace_file(tmp_path, self._get_active_run_path())
        except Exception as e:
            print(f"[StorageService Error] Failed to save active run snapshot: {e}")
            # Remove temporary file if present
            try:
                tmp_path = self._get_active_run_tmp_path()
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass
            return False

    def load_active_run_snapshot(self) -> Optional[Dict[str, Any]]:
        """
        Load the in-progress run snapshot from the JSON file.

        Returns:
            Dict containing BattleState data on success, or None if missing or corrupted.
        """
        path = self._get_active_run_path()
        if not os.path.exists(path):
            return None
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            # Verify checksum
            if self._verify_snapshot_checksum(data):
                return data
            else:
                print("[StorageService Warning] Active run snapshot checksum invalid!")
                return None
        except Exception as e:
            print(f"[StorageService Error] Failed to load active run snapshot: {e}")
            return None

    def clear_active_run(self) -> bool:
        """Delete the in-progress run snapshot after completion or abandonment."""
        import stat
        import time
        path = self._get_active_run_path()
        tmp_path = self._get_active_run_tmp_path()
        
        # Remove leftover .tmp file if it exists
        try:
            if os.path.exists(tmp_path):
                try: os.chmod(tmp_path, stat.S_IWRITE)
                except Exception: pass
                os.remove(tmp_path)
        except Exception:
            pass

        # Remove main snapshot file with retry and truncate fallback
        if not os.path.exists(path):
            return True

        for attempt in range(4):
            try:
                try: os.chmod(path, stat.S_IWRITE)
                except Exception: pass
                os.remove(path)
                return True
            except OSError:
                time.sleep(0.03 * (attempt + 1))
        
        # Fallback: If Windows still holds a file lock (concurrent process / indexer), clear file contents
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write('{}')
            return True
        except Exception as e:
            print(f"[StorageService Error] Failed to clear active run snapshot: {e}")
            return False

    def get_active_run_summary(self) -> Optional[Dict[str, Any]]:
        """
        Get summary metadata for the in-progress run (excluding board details).

        Returns:
            Dict with summary fields: phase, score, giong_hp, giong_max_hp, current_round, act_id.
        """
        snapshot = self.load_active_run_snapshot()
        if snapshot is None:
            return None
        return {
            "run_id": snapshot.get("run_id", ""),
            "act_id": snapshot.get("act_id", "ACT_1"),
            "phase": snapshot.get("phase", 1),
            "score": snapshot.get("score", 0),
            "giong_hp": snapshot.get("giong_hp", 0),
            "giong_max_hp": snapshot.get("giong_max_hp", 0),
            "current_round": snapshot.get("current_round", 1),
            "max_rounds": snapshot.get("max_rounds", 0),
            "saved_at": snapshot.get("saved_at", "")
        }

    def abandon_active_run(self) -> bool:
        """
        Abandon the in-progress run, save an ABANDONED result to SQLite, and delete the snapshot.

        Returns:
            True on success, False if no snapshot exists.
        """
        snapshot = self.load_active_run_snapshot()
        if snapshot is None:
            return False

        try:
            # Save ABANDONED result to SQLite while preserving the snapshot's UUIDv4 run_id
            self.save_run_result(
                act_id=snapshot.get("act_id", "ACT_1"),
                phase_reached=snapshot.get("phase", 1),
                rounds_survived=snapshot.get("rounds_survived", 0),
                final_score=snapshot.get("score", 0),
                result="ABANDONED",
                equipment_used=snapshot.get("equipment_energy", {}),
                client_run_id=snapshot.get("run_id") or None
            )
        except Exception as e:
            print(f"[StorageService Error] Failed to save abandoned run: {e}")

        # Delete snapshot
        return self.clear_active_run()
