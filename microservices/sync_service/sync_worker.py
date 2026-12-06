# -*- coding: utf-8 -*-
"""
NetworkSyncWorker - Background Sync Worker running on a dedicated daemon thread.
- Default cycle: 30s, non-blocking for the Pygame 60 FPS main loop.
- Exponential Backoff + Jitter on network errors (base 5s, max 120s, jitter 0-5s).
- Supports immediate sync wakeups (trigger_sync_now) on match end or manual sync button press.
- Graceful shutdown via threading.Event when exiting the game.
"""

import time
import random
import logging
import threading
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class NetworkSyncWorker:
    BASE_DELAY = 5.0
    MAX_DELAY = 120.0
    CYCLE_INTERVAL = 30.0
    PROBE_INTERVAL = 3.0
    MAX_RETRY_ATTEMPTS = 10

    def __init__(
        self,
        sync_service,
        poll_interval: float = 30.0,
        max_backoff: float = 120.0,
        probe_interval: float = 3.0
    ):
        self.sync_service = sync_service
        self.poll_interval = max(1.0, float(poll_interval))
        self.max_backoff = max(self.BASE_DELAY, float(max_backoff))
        self.probe_interval = max(0.1, float(probe_interval))
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._lock = threading.Lock()
        self._running = False
        self._retry_count = 0
        self._was_offline = False
        self._initial_pull_done = False
        self._last_sync_time = 0.0
        self._last_result: Dict[str, Any] = {
            "synced_count": 0,
            "failed_count": 0,
            "skipped_count": 0,
            "online": False
        }

    @property
    def is_running(self) -> bool:
        return self._running and self._thread is not None and self._thread.is_alive()

    @property
    def last_result(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._last_result)

    def start(self):
        if self.is_running:
            logger.warning("[NetworkSyncWorker] Worker already running")
            return

        logger.info("[NetworkSyncWorker] Starting background sync worker")
        self._running = True
        self._stop_event.clear()
        self._wake_event.clear()
        self._retry_count = 0

        self._thread = threading.Thread(
            target=self._run_loop,
            name="HybridCloudSyncWorker",
            daemon=True
        )
        self._thread.start()

    def stop(self, timeout: float = 3.0):
        if not self._running and self._thread is None:
            return

        logger.info("[NetworkSyncWorker] Stopping background sync worker")
        self._running = False
        self._stop_event.set()
        self._wake_event.set()

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)

        self._running = False
        self._thread = None

    def trigger_sync_now(self):
        """Wake up the sync worker immediately (non-blocking)."""
        self._wake_event.set()

    def _calculate_retry_delay(self, attempt: int) -> float:
        """Exponential backoff + jitter: min(BASE_DELAY * 2^attempt, max_backoff) + random(0, 5)."""
        delay = min(self.BASE_DELAY * (2 ** min(attempt, 6)), self.max_backoff)
        jitter = random.uniform(0.0, 5.0)
        return delay + jitter

    def _run_once(self) -> float:
        if self.sync_service is None or self.sync_service.storage_service is None:
            return self.poll_interval

        sync_status = self.sync_service.get_sync_status()
        pending_count = sync_status.get("pending", 0)
        failed_count = sync_status.get("failed", 0)

        if pending_count == 0 and failed_count == 0:
            self._retry_count = 0
            return self.poll_interval

        result = self.sync_service.sync_pending_batch()
        synced = result.get("synced_count", 0)
        failed = result.get("failed_count", 0)
        skipped = result.get("skipped_count", 0)

        if synced > 0 and failed == 0:
            self._retry_count = 0
            self._was_offline = False
            self._last_sync_time = time.time()
            online = True
            wait_sec = self.poll_interval
            # On the first successful connection, pull Cloud history if not yet done (Two-Way Sync)
            if not self._initial_pull_done and hasattr(self.sync_service, "pull_cloud_history"):
                try:
                    self.sync_service.pull_cloud_history(limit=50)
                    self._initial_pull_done = True
                except Exception:
                    pass
        elif failed > 0 or skipped > 0:
            online = False
            api_client = getattr(self.sync_service, "api_client", None)
            api_reachable = bool(
                api_client is not None
                and hasattr(api_client, "probe_network_reachability")
                and api_client.probe_network_reachability(timeout=0.8)
            )
            if not api_reachable:
                # API server or network is down -> enable 3s fast TCP reconnect probe
                self._was_offline = True
                wait_sec = self._calculate_retry_delay(self._retry_count)
            else:
                # API port is open but returned transient 5xx (e.g. SQL Server stopped) -> gentle capped retry (5s..15s)
                self._was_offline = False
                wait_sec = min(self.BASE_DELAY * (2 ** min(self._retry_count, 2)), 15.0)
            self._retry_count = min(self._retry_count + 1, self.MAX_RETRY_ATTEMPTS)
        else:
            online = bool(getattr(self.sync_service, "_authenticated", False))
            wait_sec = self.poll_interval

        with self._lock:
            self._last_result = {**result, "online": online}

        return wait_sec

    def _wait_with_reconnect_probe(self, wait_sec: float):
        """
        Proactively detect network/Wi-Fi reconnection (Offline -> Online Transition Probe):
        While offline and sleeping through long backoff (up to 120s), run a lightweight TCP check
        every probe_interval (3s) and wake up sync immediately once connectivity returns.
        """
        deadline = time.monotonic() + max(0.0, wait_sec)
        api_client = getattr(self.sync_service, "api_client", None)
        can_probe = bool(self._was_offline and api_client is not None and hasattr(api_client, "probe_network_reachability"))

        while not self._stop_event.is_set():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            slice_sec = min(remaining, self.probe_interval) if can_probe else remaining
            woken = self._wake_event.wait(timeout=slice_sec)
            if woken or self._stop_event.is_set():
                break
            if can_probe and api_client.probe_network_reachability(timeout=1.2):
                logger.info("[NetworkSyncWorker] Network reconnected! Resetting backoff and syncing immediately.")
                if hasattr(self.sync_service.storage_service, "reset_retryable_failed_records"):
                    self.sync_service.storage_service.reset_retryable_failed_records()
                self._retry_count = 0
                self._was_offline = False
                break

    def _run_loop(self):
        # Short startup delay to avoid CPU contention during asset loading (can be woken early via trigger_sync_now)
        self._wake_event.wait(timeout=0.8)

        while self._running and not self._stop_event.is_set():
            self._wake_event.clear()
            try:
                wait_sec = self._run_once()
            except Exception as e:
                logger.error(f"[NetworkSyncWorker] Error in sync loop: {e}")
                self._was_offline = True
                wait_sec = self._calculate_retry_delay(self._retry_count)
                self._retry_count = min(self._retry_count + 1, self.MAX_RETRY_ATTEMPTS)
                with self._lock:
                    self._last_result["online"] = False

            if self._stop_event.is_set():
                break
            self._wait_with_reconnect_probe(wait_sec)
