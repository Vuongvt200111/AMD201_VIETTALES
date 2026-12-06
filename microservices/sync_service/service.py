# -*- coding: utf-8 -*-
"""
SyncService - Microservice managing Cloud synchronization.
- Auto-Register with the Cloud using the local player_name.
- Manage JWT Tokens (load/save from settings.json).
- Build batch requests and send sync payloads.
- Process responses and update local sync state.
"""

import os
import json
import uuid
import logging
from typing import Dict, Any, Optional, List

from .api_client import SyncApiClient

logger = logging.getLogger(__name__)


class SyncService:
    """
    SyncService microservice:
    - Manage auto-register and JWT tokens.
    - Build batch requests from pending records.
    - Call the API and process responses.
    """

    def __init__(self, storage_service=None, api_base_url: str = "http://localhost:5000/api/v1"):
        self.storage_service = storage_service
        self.api_client = SyncApiClient(base_url=api_base_url)
        self._jwt_token: Optional[str] = None
        self._player_name: str = "Thánh Gióng"
        self._authenticated = False

        # Load JWT token from settings.json if available
        if storage_service:
            self._load_jwt_token()
            self._load_player_name()

    def _load_jwt_token(self):
        """Read JWT token from settings.json."""
        try:
            settings = self.storage_service.load_settings()
            token = settings.get("sync", {}).get("jwt_token")
            if token:
                self._jwt_token = token
                self.api_client.set_jwt_token(token)
                self._authenticated = True
                logger.info("[SyncService] JWT token loaded from settings")
            else:
                logger.info("[SyncService] No JWT token found in settings")
        except Exception as e:
            logger.error(f"[SyncService] Failed to load JWT token: {e}")

    def _save_jwt_token(self, token: str):
        """Atomically save the JWT token to settings.json (thread-safe, avoids overwriting Main Thread changes)."""
        try:
            def _mut(settings):
                settings.setdefault("sync", {})["jwt_token"] = token
            if hasattr(self.storage_service, "update_settings"):
                self.storage_service.update_settings(_mut)
            else:
                settings = self.storage_service.load_settings()
                _mut(settings)
                self.storage_service.save_settings(settings)
            self._jwt_token = token
            self.api_client.set_jwt_token(token)
            self._authenticated = True
            logger.info("[SyncService] JWT token saved to settings")
        except Exception as e:
            logger.error(f"[SyncService] Failed to save JWT token: {e}")

    def _clear_jwt_token(self):
        """Clear expired or orphaned JWT token from memory and settings.json so client auto-re-registers cleanly."""
        self._authenticated = False
        self._jwt_token = None
        self.api_client.set_jwt_token(None)
        if self.storage_service is None:
            return
        try:
            def _mut(settings):
                sync_sec = settings.get("sync")
                if isinstance(sync_sec, dict):
                    sync_sec.pop("jwt_token", None)
            if hasattr(self.storage_service, "update_settings"):
                self.storage_service.update_settings(_mut)
            else:
                settings = self.storage_service.load_settings()
                _mut(settings)
                self.storage_service.save_settings(settings)
        except Exception as e:
            logger.error(f"[SyncService] Failed to clear JWT token: {e}")

    def _load_player_name(self):
        """Read player_name from settings.json."""
        try:
            settings = self.storage_service.load_settings()
            self._player_name = settings.get("user_progress", {}).get("player_name", "Thánh Gióng")
        except Exception as e:
            logger.error(f"[SyncService] Failed to load player name: {e}")

    def ensure_authenticated(self) -> bool:
        """
        Auto-register using the unique device_id if no token is present.
        Returns True if authenticated.
        """
        if self._authenticated and self._jwt_token:
            return True

        if self.storage_service is None:
            logger.warning("[SyncService] No storage service available")
            return False

        # Attempt auto-register with device_id (prevents account collisions across devices sharing "Thanh Giong")
        self._load_player_name()
        device_id = (
            self.storage_service.get_or_create_device_id()
            if hasattr(self.storage_service, "get_or_create_device_id")
            else None
        )
        logger.info(f"[SyncService] Attempting auto-register for: {self._player_name} (device={device_id})")

        result = self.api_client.register(self._player_name, device_id=device_id)
        if result and 'token' in result:
            self._save_jwt_token(result['token'])
            logger.info(f"[SyncService] Auto-register successful, user_id: {result.get('user_id')}")
            return True
        else:
            logger.warning("[SyncService] Auto-register failed, will retry later")
            return False

    def sync_pending_batch(self, _retry_after_reauth: bool = False) -> Dict[str, Any]:
        """
        Fetch pending records, build a batch request, send it to the API, and process the response.
        Returns a dict with 'synced_count', 'failed_count', and 'skipped_count'.
        """
        result = {
            "synced_count": 0,
            "failed_count": 0,
            "skipped_count": 0,
            "batch_id": None
        }

        if self.storage_service is None:
            logger.warning("[SyncService] No storage service available")
            return result

        # Ensure client is authenticated
        if not self.ensure_authenticated():
            logger.warning("[SyncService] Not authenticated, skipping sync")
            result["skipped_count"] = 1
            return result

        # Fetch pending records
        pending_records = self.storage_service.get_pending_sync_records(limit=20)
        if not pending_records:
            logger.debug("[SyncService] No pending records to sync")
            return result

        # Generate batch_id
        batch_id = str(uuid.uuid4())
        result["batch_id"] = batch_id

        # Extract run_ids list
        run_ids = [record["run_id"] for record in pending_records]

        # Mark records as SYNCING
        if not self.storage_service.mark_records_syncing(run_ids):
            logger.error("[SyncService] Failed to mark records as SYNCING")
            return result

        # Build batch request
        runs = []
        for record in pending_records:
            run_data = {
                "client_run_id": record["client_run_id"],
                "act_id": record["act_id"],
                "phase_reached": record["phase_reached"],
                "rounds_survived": record["rounds_survived"],
                "final_score": record["final_score"],
                "result": record["result"],
                "played_at": record["played_at"],
                "checksum_hash": record["checksum_hash"]
            }
            runs.append(run_data)

        batch_request = {
            "batch_id": batch_id,
            "client_version": "0.0.1",
            "runs": runs
        }

        # Send batch request
        logger.info(f"[SyncService] Sending batch {batch_id} with {len(runs)} records")
        response = self.api_client.sync_batch(batch_request)

        if response is None:
            # Transient network / stopped API outage: keep PENDING without burning sync_attempts
            logger.warning("[SyncService] Sync batch deferred - network or API server unreachable")
            if hasattr(self.storage_service, "reset_records_to_pending"):
                self.storage_service.reset_records_to_pending(run_ids, "Network error")
            else:
                for run_id in run_ids:
                    self.storage_service.mark_record_sync_failed(run_id, "Network error")
            result["failed_count"] = len(run_ids)
            return result

        # Process response
        if "error" in response and response["error"]:
            # HTTP error
            status_code = response.get("status_code", 0)
            if status_code == 401:
                # Token expired or orphaned user after DB reset - wipe cached JWT, re-register, and retry once immediately
                logger.warning("[SyncService] HTTP 401 Unauthorized - clearing stale JWT and re-authenticating")
                self._clear_jwt_token()
                if hasattr(self.storage_service, "reset_records_to_pending"):
                    self.storage_service.reset_records_to_pending(run_ids, "Token expired (401)")
                else:
                    for run_id in run_ids:
                        self.storage_service.mark_record_sync_failed(run_id, "Token expired")
                if not _retry_after_reauth and self.ensure_authenticated():
                    logger.info("[SyncService] Re-authenticated successfully; retrying sync batch immediately")
                    return self.sync_pending_batch(_retry_after_reauth=True)
                result["failed_count"] = len(run_ids)
            elif status_code >= 500 or status_code == 0:
                # Transient server / SQL Server outage (e.g. docker stop amd201-sqlserver): keep PENDING for auto-recovery
                logger.warning(f"[SyncService] Transient server error HTTP {status_code}; keeping records PENDING for retry")
                if hasattr(self.storage_service, "reset_records_to_pending"):
                    self.storage_service.reset_records_to_pending(run_ids, f"HTTP {status_code}")
                else:
                    for run_id in run_ids:
                        self.storage_service.mark_record_sync_failed(run_id, f"HTTP {status_code}")
                result["failed_count"] = len(run_ids)
            else:
                logger.error(f"[SyncService] Sync batch HTTP error: {status_code}")
                for run_id in run_ids:
                    self.storage_service.mark_record_sync_failed(run_id, f"HTTP {status_code}")
                result["failed_count"] = len(run_ids)
            return result

        # Process per-record results
        results_list = response.get("results", [])
        for item in results_list:
            client_run_id = item.get("client_run_id")
            status = item.get("status")
            cloud_run_id = item.get("cloud_run_id")
            message = item.get("message", "")

            # Find matching run_id
            run_id = None
            for record in pending_records:
                if record["client_run_id"] == client_run_id:
                    run_id = record["run_id"]
                    break

            if run_id is None:
                logger.warning(f"[SyncService] Unknown client_run_id: {client_run_id}")
                continue

            if status == "SYNCED":
                # Synced successfully
                self.storage_service.mark_records_synced(run_id, cloud_run_id or 0)
                result["synced_count"] += 1
                logger.debug(f"[SyncService] Record {run_id} synced, cloud_id: {cloud_run_id}")
            elif status == "DUPLICATE":
                # Already exists on Cloud - still mark as SYNCED
                self.storage_service.mark_records_synced(run_id, cloud_run_id or 0)
                result["synced_count"] += 1
                logger.debug(f"[SyncService] Record {run_id} is duplicate, marked as synced")
            elif status in ("INVALID_CHECKSUM", "INVALID_DATA"):
                # Invalid data - do not retry
                logger.warning(f"[SyncService] Record {run_id} invalid: {status} - {message}")
                # Exhaust sync_attempts to prevent infinite retries
                for _ in range(10):
                    self.storage_service.mark_record_sync_failed(run_id, f"{status}: {message}")
                result["failed_count"] += 1
            elif status == "SERVER_ERROR":
                # Transient server-side failure (e.g., SQL Server container restarting): keep PENDING
                logger.warning(f"[SyncService] Record {run_id} deferred due to SERVER_ERROR: {message}")
                if hasattr(self.storage_service, "reset_records_to_pending"):
                    self.storage_service.reset_records_to_pending([run_id], f"SERVER_ERROR: {message}")
                else:
                    self.storage_service.mark_record_sync_failed(run_id, f"SERVER_ERROR: {message}")
                result["failed_count"] += 1
            else:
                # Other status - mark FAILED
                self.storage_service.mark_record_sync_failed(run_id, f"Unknown status: {status}")
                result["failed_count"] += 1

        # Enforce FIFO limit after sync
        try:
            deleted = self.storage_service.enforce_fifo_limit(limit=50)
            if deleted > 0:
                logger.info(f"[SyncService] FIFO limit enforced, deleted {deleted} old SYNCED records")
        except Exception as e:
            logger.error(f"[SyncService] Failed to enforce FIFO limit: {e}")

        logger.info(f"[SyncService] Batch {batch_id} completed: {result['synced_count']} synced, {result['failed_count']} failed")
        return result

    def get_leaderboard(self) -> Optional[list]:
        """Fetch leaderboard from the Cloud."""
        if not self.ensure_authenticated():
            return None
        return self.api_client.get_leaderboard()

    def get_my_leaderboard(self) -> Optional[Dict[str, Any]]:
        """Fetch personal best from the Cloud."""
        if not self.ensure_authenticated():
            return None
        return self.api_client.get_my_leaderboard()

    def pull_cloud_history(self, limit: int = 50) -> int:
        """
        Two-way sync (Cloud -> Local): Pull valid match history from the Cloud into local SQLite
        when the player reinstalls the game or deletes the saves/ directory.
        """
        if self.storage_service is None or not hasattr(self.storage_service, "merge_cloud_runs"):
            return 0
        if not self.ensure_authenticated():
            return 0
        cloud_runs = self.api_client.get_my_runs(limit=limit)
        if not cloud_runs:
            return 0
        return self.storage_service.merge_cloud_runs(cloud_runs)

    def get_sync_status(self) -> Dict[str, Any]:
        """Get a summary of sync statuses."""
        if self.storage_service is None:
            return {"pending": 0, "syncing": 0, "synced": 0, "failed": 0, "total": 0}
        return self.storage_service.get_sync_status()
