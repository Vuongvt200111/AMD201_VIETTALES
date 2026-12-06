# -*- coding: utf-8 -*-
"""
Microservice: Gateway & Service Orchestrator (Games Unified Edition)
Acts as the API Gateway / Service Orchestrator (Facade + Circuit Breaker Pattern),
connecting all 6 independent microservices with runtime fault isolation:
1. Auth & Profile Service (AuthProfileService)
2. Battle Engine Service (BattleEngineService)
3. Inventory & Equipment Service (InventoryService)
4. Local Storage, Anti-Cheat & Checkpoint Service (StorageService)
5. Hybrid Cloud Sync Service (SyncService + NetworkSyncWorker + SyncApiClient)
6. Gateway Orchestrator (Single Point of Contact for the MVC Presentation layer)
"""

from typing import Dict, Any, Iterable, List, Optional, Set, Tuple
import sys
import os
import uuid
import logging
import threading

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import EquipmentKind, SYNC_API_BASE_URL, SYNC_POLL_INTERVAL_SEC
from microservices.auth_profile_service import AuthProfileService, PlayerProfile
from microservices.battle_engine_service import BattleEngineService, BattleState, Tile
from microservices.inventory_service import InventoryService, EquipmentItem
from microservices.storage_service import StorageService

logger = logging.getLogger(__name__)

# Canonical microservice keys and convenient CLI aliases for fault injection
SERVICE_ALIASES: Dict[str, str] = {
    "auth": "auth_profile",
    "auth_profile": "auth_profile",
    "auth_profile_service": "auth_profile",
    "profile": "auth_profile",
    "s1": "auth_profile",
    "battle": "battle_engine",
    "battle_engine": "battle_engine",
    "battle_engine_service": "battle_engine",
    "s2": "battle_engine",
    "inventory": "inventory",
    "inventory_service": "inventory",
    "equipment": "inventory",
    "s3": "inventory",
    "storage": "storage",
    "storage_service": "storage",
    "db": "storage",
    "s4": "storage",
    "sync": "sync",
    "sync_service": "sync",
    "cloud": "sync",
    "s6": "sync",
}

ALL_CLIENT_SERVICES: Tuple[str, ...] = (
    "auth_profile",
    "battle_engine",
    "inventory",
    "storage",
    "sync",
)


class ServiceUnavailableError(RuntimeError):
    """Raised by GatewayOrchestrator Circuit Breaker when a disabled microservice is invoked."""

    def __init__(self, service_name: str, message: Optional[str] = None):
        self.service_name = service_name
        super().__init__(
            message or f"Service [{service_name}] is currently disabled or unavailable."
        )


def _normalize_disabled_services(disabled_services: Optional[Iterable[str]]) -> Set[str]:
    """Normalize service names and comma-separated aliases into canonical keys."""
    result: Set[str] = set()
    if not disabled_services:
        return result
    for raw in disabled_services:
        if not raw:
            continue
        for token in str(raw).split(","):
            key = token.strip().lower()
            if not key:
                continue
            canonical = SERVICE_ALIASES.get(key)
            if canonical:
                result.add(canonical)
            else:
                logger.warning(f"[GatewayOrchestrator] Unknown service name in --disable-service: {token}")
    return result


class GatewayOrchestrator:
    def __init__(
        self,
        base_dir: Optional[str] = None,
        data_dir: Optional[str] = None,
        api_base_url: Optional[str] = None,
        auto_start_sync: bool = False,
        disabled_services: Optional[Iterable[str]] = None
    ):
        self.disabled_services: Set[str] = _normalize_disabled_services(disabled_services)
        self.current_run_id: Optional[str] = None

        # Fallback in-memory settings used only when S4 (storage) is disabled
        self._memory_settings: Dict[str, Any] = {
            "settings": {
                "language": "vi",
                "bgm_volume": 0.8,
                "sfx_volume": 1.0,
                "auto_slide_mode": True,
                "tutorial_completed": False,
            },
            "user_progress": {
                "player_name": "Thánh Gióng",
                "high_score": 0,
                "total_runs": 0,
            },
            "sync": {
                "api_base_url": api_base_url or SYNC_API_BASE_URL,
            },
        }

        # Guarded initialization for S4 (Storage), S1 (Auth), S2 (Battle), S3 (Inventory)
        self.storage_service = (
            None
            if "storage" in self.disabled_services
            else StorageService(base_dir=base_dir, data_dir=data_dir)
        )
        self.auth_service = (
            None
            if "auth_profile" in self.disabled_services
            else AuthProfileService(storage_service=self.storage_service)
        )
        self.battle_service = (
            None
            if "battle_engine" in self.disabled_services
            else BattleEngineService()
        )
        self.inventory_service = (
            None
            if "inventory" in self.disabled_services
            else InventoryService()
        )

        # === Sync Service & Worker (S6: Hybrid Storage) ===
        if "sync" in self.disabled_services or self.storage_service is None:
            self.sync_service = None
            self.sync_worker = None
            self._sync_available = False
            logger.info("[GatewayOrchestrator] SyncService disabled via fault injection or missing storage")
        else:
            try:
                from microservices.sync_service import SyncService, NetworkSyncWorker
                settings = self.storage_service.load_settings()
                resolved_api_url = (
                    api_base_url
                    or settings.get("sync", {}).get("api_base_url")
                    or SYNC_API_BASE_URL
                )
                self.sync_service = SyncService(
                    storage_service=self.storage_service,
                    api_base_url=resolved_api_url
                )
                self.sync_worker = NetworkSyncWorker(
                    sync_service=self.sync_service,
                    poll_interval=SYNC_POLL_INTERVAL_SEC
                )
                self._sync_available = True
                logger.info("[GatewayOrchestrator] SyncService initialized")
                if auto_start_sync:
                    self.start_sync_worker()
            except ImportError as e:
                logger.warning(f"[GatewayOrchestrator] SyncService not available: {e}")
                self.sync_service = None
                self.sync_worker = None
                self._sync_available = False
            except Exception as e:
                logger.error(f"[GatewayOrchestrator] Failed to init SyncService: {e}")
                self.sync_service = None
                self.sync_worker = None
                self._sync_available = False

    # ==================== CIRCUIT BREAKER / SERVICE REGISTRY ====================

    def is_service_enabled(self, service_key: str) -> bool:
        """Return True if the specified client microservice is currently UP."""
        canonical = SERVICE_ALIASES.get(service_key.strip().lower(), service_key.strip().lower())
        if canonical in self.disabled_services:
            return False
        service_map = {
            "auth_profile": self.auth_service,
            "battle_engine": self.battle_service,
            "inventory": self.inventory_service,
            "storage": self.storage_service,
            "sync": self.sync_service if self._sync_available else None,
        }
        return service_map.get(canonical) is not None

    def get_service_health(self) -> Dict[str, str]:
        """Return health status map (UP or DISABLED) for all client microservices."""
        return {
            svc: ("UP" if self.is_service_enabled(svc) else "DISABLED")
            for svc in ALL_CLIENT_SERVICES
        }

    def _require_service(self, service_key: str, instance: Any) -> Any:
        """Circuit Breaker guard: raise ServiceUnavailableError if target service is disabled."""
        if service_key in self.disabled_services or instance is None:
            raise ServiceUnavailableError(service_key)
        return instance

    # ==================== BATTLE ENGINE (S2) & INVENTORY (S3) ====================

    def set_language(self, lang: str) -> None:
        """Propagate active UI language ('vi' or 'en') into BattleEngineService."""
        if self.battle_service is not None and hasattr(self.battle_service, "set_language"):
            self.battle_service.set_language(lang)

    def start_new_run(self, act_id: str = "ACT_1") -> BattleState:
        """Start a new run, generate a global Run UUIDv4, and initialize battle state."""
        battle = self._require_service("battle_engine", self.battle_service)
        self.current_run_id = str(uuid.uuid4())
        return battle.start_new_battle(act_id=act_id)

    def _check_and_save_run_end(self, state: BattleState):
        """Save Run History with SHA-256 hash + UUIDv4, clear snapshot, and trigger Cloud Sync on run end."""
        if state.is_game_over or state.is_victory:
            outcome = "WIN" if state.is_victory else "LOSE"
            equip_snapshot = (
                {
                    item.name: {"quality": item.quality, "durability": item.durability}
                    for item in self.inventory_service.get_all_equipment()
                }
                if self.inventory_service is not None
                else {}
            )
            if self.storage_service is not None:
                self.storage_service.save_run_result(
                    act_id="ACT_1",
                    phase_reached=state.phase,
                    rounds_survived=state.rounds_survived,
                    final_score=state.score,
                    result=outcome,
                    equipment_used=equip_snapshot,
                    client_run_id=self.current_run_id
                )
                self.storage_service.clear_active_run()
            self.current_run_id = None
            if self.auth_service is not None:
                self.auth_service.update_score(state.score)
            if self.inventory_service is not None:
                self.inventory_service.wear_down_after_match()
            if self._sync_available and self.sync_worker is not None and self.sync_worker.is_running:
                self.sync_worker.trigger_sync_now()

    def handle_swap(self, r1: int, c1: int, r2: int, c2: int) -> Dict[str, Any]:
        """Handle a tile swap request from the Controller."""
        battle = self._require_service("battle_engine", self.battle_service)
        result = battle.process_swap(r1, c1, r2, c2)
        state = battle.get_state()
        self._check_and_save_run_end(state)
        return result

    def apply_enemy_action(self, action: Dict[str, Any]) -> Dict[str, Any]:
        """Execute one enemy attack action from the sequential queue."""
        battle = self._require_service("battle_engine", self.battle_service)
        return battle.apply_single_enemy_action(action)

    def finalize_enemy_turn(self) -> Dict[str, Any]:
        """Finalize the enemy turn and safely update battle state."""
        battle = self._require_service("battle_engine", self.battle_service)
        res = battle.finalize_enemy_turn()
        state = battle.get_state()
        self._check_and_save_run_end(state)
        return res

    def handle_skill(self, equip_kind: EquipmentKind) -> Tuple[bool, str, int, str]:
        """Activate an equipment skill (requires both battle_engine and inventory services)."""
        battle = self._require_service("battle_engine", self.battle_service)
        self._require_service("inventory", self.inventory_service)
        res = battle.trigger_active_skill(equip_kind)
        state = battle.get_state()
        self._check_and_save_run_end(state)
        return res

    def advance_to_phase_2(self) -> Tuple[bool, str]:
        """Manually advance to Phase 2 once Giong has enough food score."""
        battle = self._require_service("battle_engine", self.battle_service)
        return battle.manual_advance_to_phase_2()

    def get_battle_state(self) -> BattleState:
        battle = self._require_service("battle_engine", self.battle_service)
        return battle.get_state()

    def get_board(self) -> List[List[Tile]]:
        battle = self._require_service("battle_engine", self.battle_service)
        return battle.get_board()

    def get_equipment_list(self) -> List[EquipmentItem]:
        if "inventory" in self.disabled_services or self.inventory_service is None:
            return []
        return self.inventory_service.get_all_equipment()

    def get_player_profile(self) -> PlayerProfile:
        auth = self._require_service("auth_profile", self.auth_service)
        return auth.get_current_profile()

    # ==================== STORAGE SERVICE (S4) ====================

    def get_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        storage = self._require_service("storage", self.storage_service)
        return storage.get_run_history(limit=limit)

    def get_history_with_active_run(self, limit: int = 10) -> List[Dict[str, Any]]:
        storage = self._require_service("storage", self.storage_service)
        return storage.get_history_with_active_run(limit=limit)

    def get_settings(self) -> Dict[str, Any]:
        if self.storage_service is None:
            return self._memory_settings
        return self.storage_service.load_settings()

    def save_settings(self, settings_data: Dict[str, Any]):
        storage = self._require_service("storage", self.storage_service)
        storage.save_settings(settings_data)

    def is_tutorial_completed(self) -> bool:
        if self.storage_service is None:
            return bool(self._memory_settings.get("settings", {}).get("tutorial_completed", False))
        return self.storage_service.is_tutorial_completed()

    def complete_tutorial(self):
        if self.storage_service is None:
            self._memory_settings.setdefault("settings", {})["tutorial_completed"] = True
            return
        self.storage_service.set_tutorial_completed(True)

    # ==================== HYBRID CLOUD SYNC LIFECYCLE (S6) ====================

    def start_sync_worker(self):
        if self._sync_available and self.sync_worker is not None:
            self.sync_worker.start()
            logger.info("[GatewayOrchestrator] Sync worker started")

    def stop_sync_worker(self):
        if self._sync_available and self.sync_worker is not None:
            self.sync_worker.stop()
            logger.info("[GatewayOrchestrator] Sync worker stopped")

    def trigger_sync_now(self):
        """Trigger non-blocking Cloud sync immediately for the UI and on match end."""
        if "sync" in self.disabled_services:
            raise ServiceUnavailableError("sync")
        if "storage" in self.disabled_services or self.storage_service is None:
            raise ServiceUnavailableError("storage")
        if hasattr(self.storage_service, "reset_retryable_failed_records"):
            self.storage_service.reset_retryable_failed_records()
        if not self._sync_available or self.sync_service is None:
            return
        if self.sync_worker is not None and self.sync_worker.is_running:
            self.sync_worker.trigger_sync_now()
        else:
            threading.Thread(
                target=self.sync_service.sync_pending_batch,
                name="OneShotCloudSync",
                daemon=True
            ).start()

    def get_sync_status(self) -> Dict[str, Any]:
        if self._sync_available and self.sync_service is not None:
            st = self.sync_service.get_sync_status()
            worker_running = bool(self.sync_worker and self.sync_worker.is_running)
            worker_res = self.sync_worker.last_result if self.sync_worker else {}
            st["worker_running"] = worker_running
            st["online"] = worker_res.get("online", False)
            st["disabled"] = False
            return st
        return {
            "pending": 0,
            "syncing": 0,
            "synced": 0,
            "failed": 0,
            "total": 0,
            "worker_running": False,
            "online": False,
            "disabled": ("sync" in self.disabled_services),
        }

    def get_leaderboard(self):
        if "sync" in self.disabled_services:
            raise ServiceUnavailableError("sync")
        if self._sync_available and self.sync_service is not None:
            return self.sync_service.get_leaderboard()
        return None

    def get_my_leaderboard(self):
        if "sync" in self.disabled_services:
            raise ServiceUnavailableError("sync")
        if self._sync_available and self.sync_service is not None:
            return self.sync_service.get_my_leaderboard()
        return None

    def pull_cloud_history(self, limit: int = 50) -> int:
        if "sync" in self.disabled_services:
            raise ServiceUnavailableError("sync")
        if self._sync_available and self.sync_service is not None:
            return self.sync_service.pull_cloud_history(limit=limit)
        return 0

    # ==================== ACTIVE RUN SNAPSHOT (SAVE/LOAD RUN) ====================

    def has_active_run(self) -> bool:
        if self.storage_service is None:
            return False
        return self.storage_service.has_active_run()

    def save_active_run_snapshot(self, snapshot_data: Dict[str, Any]) -> bool:
        storage = self._require_service("storage", self.storage_service)
        if "run_id" not in snapshot_data or not snapshot_data["run_id"]:
            if not self.current_run_id:
                self.current_run_id = str(uuid.uuid4())
            snapshot_data["run_id"] = self.current_run_id
        return storage.save_active_run_snapshot(snapshot_data)

    def load_active_run_snapshot(self) -> Optional[Dict[str, Any]]:
        storage = self._require_service("storage", self.storage_service)
        return storage.load_active_run_snapshot()

    def clear_active_run(self) -> bool:
        if self.storage_service is None:
            return False
        return self.storage_service.clear_active_run()

    def get_active_run_summary(self) -> Optional[Dict[str, Any]]:
        if self.storage_service is None:
            return None
        return self.storage_service.get_active_run_summary()

    def abandon_active_run(self) -> bool:
        storage = self._require_service("storage", self.storage_service)
        ok = storage.abandon_active_run()
        if ok and self._sync_available and self.sync_worker is not None and self.sync_worker.is_running:
            self.sync_worker.trigger_sync_now()
        return ok
