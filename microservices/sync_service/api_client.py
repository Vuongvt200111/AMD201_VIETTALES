# -*- coding: utf-8 -*-
"""
API Client for HTTP communication with the ASP.NET Core 8 Backend.
Flexibly normalizes both snake_case and camelCase/PascalCase JSON for full compatibility with the server.
"""

import logging
import re
import socket
from urllib.parse import urlparse
from typing import Dict, Any, Optional, List

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    requests = None
    HAS_REQUESTS = False

logger = logging.getLogger(__name__)

DEFAULT_API_BASE_URL = "http://localhost:5000/api/v1"

_CAMEL_RE = re.compile(r"(?<!^)(?=[A-Z])")


def _to_snake(name: str) -> str:
    return _CAMEL_RE.sub("_", name).lower()


def _normalize_keys(obj: Any) -> Any:
    """Normalize JSON response keys (camelCase / PascalCase -> snake_case)."""
    if isinstance(obj, dict):
        return {_to_snake(str(k)): _normalize_keys(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_normalize_keys(item) for item in obj]
    return obj


class SyncApiClient:
    """
    API Client for the ASP.NET Core 8 Backend Sync endpoints.
    - POST /api/v1/auth/register (Auto-Register -> JWT Token)
    - POST /api/v1/auth/login
    - POST /api/v1/sync/batch (Batch Sync with Bearer JWT)
    - GET  /api/v1/leaderboard/top100
    - GET  /api/v1/leaderboard/me
    """

    def __init__(self, base_url: str = DEFAULT_API_BASE_URL, jwt_token: Optional[str] = None, timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.jwt_token = jwt_token
        self.session = requests.Session() if HAS_REQUESTS else None
        self._update_headers()

    def _update_headers(self):
        if self.session:
            self.session.headers.update({
                "Content-Type": "application/json",
                "Accept": "application/json",
                "ngrok-skip-browser-warning": "true"
            })
            if self.jwt_token:
                self.session.headers["Authorization"] = f"Bearer {self.jwt_token}"
            else:
                self.session.headers.pop("Authorization", None)

    def set_jwt_token(self, token: Optional[str]):
        self.jwt_token = token
        self._update_headers()

    def is_available(self) -> bool:
        return HAS_REQUESTS and self.session is not None

    def probe_network_reachability(self, timeout: float = 1.5) -> bool:
        """
        Perform a lightweight TCP connectivity check to the API server host/port without HTTP overhead.
        Used to immediately detect network/Wi-Fi reconnection (offline -> online transition).
        """
        try:
            parsed = urlparse(self.base_url)
            host = parsed.hostname or "localhost"
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except Exception:
            return False

    def check_connectivity(self, timeout: int = 5) -> bool:
        if not self.is_available():
            return False
        try:
            response = self.session.get(
                f"{self.base_url}/leaderboard/top100",
                timeout=timeout,
                allow_redirects=True
            )
            return response.status_code < 500
        except Exception:
            return False

    def register(self, player_name: str, device_id: Optional[str] = None, timeout: int = 10) -> Optional[Dict[str, Any]]:
        if not self.is_available():
            logger.warning("[SyncApiClient] requests library not available")
            return None

        url = f"{self.base_url}/auth/register"
        payload: Dict[str, Any] = {"player_name": player_name}
        if device_id:
            payload["device_id"] = device_id

        try:
            response = self.session.post(url, json=payload, timeout=timeout)
            response.raise_for_status()
            data = _normalize_keys(response.json())
            if isinstance(data, dict) and "token" in data:
                self.set_jwt_token(data["token"])
            return data
        except Exception as e:
            logger.debug(f"[SyncApiClient] Register error: {e}")
            return None

    def login(self, username: str, password: str, timeout: int = 10) -> Optional[Dict[str, Any]]:
        if not self.is_available():
            return None

        url = f"{self.base_url}/auth/login"
        payload = {"user_name": username, "password": password}

        try:
            response = self.session.post(url, json=payload, timeout=timeout)
            response.raise_for_status()
            data = _normalize_keys(response.json())
            if isinstance(data, dict) and "token" in data:
                self.set_jwt_token(data["token"])
            return data
        except Exception as e:
            logger.debug(f"[SyncApiClient] Login error: {e}")
            return None

    def sync_batch(self, batch_request: Dict[str, Any], timeout: int = 10) -> Optional[Dict[str, Any]]:
        if not self.is_available():
            logger.warning("[SyncApiClient] requests library not available")
            return None

        url = f"{self.base_url}/sync/batch"

        try:
            response = self.session.post(url, json=batch_request, timeout=timeout)
            if response.status_code == 200:
                return _normalize_keys(response.json())
            return {
                "error": True,
                "status_code": response.status_code,
                "message": response.text[:300]
            }
        except Exception as e:
            logger.debug(f"[SyncApiClient] Sync batch network error: {e}")
            return None

    def get_leaderboard(self, timeout: int = 10) -> Optional[List[Dict[str, Any]]]:
        if not self.is_available():
            return None

        url = f"{self.base_url}/leaderboard/top100"

        try:
            response = self.session.get(url, timeout=timeout)
            response.raise_for_status()
            data = _normalize_keys(response.json())
            return data if isinstance(data, list) else []
        except Exception as e:
            logger.debug(f"[SyncApiClient] Leaderboard error: {e}")
            return None

    def get_my_leaderboard(self, timeout: int = 10) -> Optional[Dict[str, Any]]:
        if not self.is_available():
            return None

        url = f"{self.base_url}/leaderboard/me"

        try:
            response = self.session.get(url, timeout=timeout)
            response.raise_for_status()
            data = _normalize_keys(response.json())
            return data if isinstance(data, dict) else None
        except Exception as e:
            logger.debug(f"[SyncApiClient] My leaderboard error: {e}")
            return None

    def get_my_runs(self, limit: int = 50, timeout: int = 10) -> Optional[List[Dict[str, Any]]]:
        """Pull valid match history from the Cloud to the Client (Two-Way Sync / Restore)."""
        if not self.is_available():
            return None

        url = f"{self.base_url}/sync/my-runs"

        try:
            response = self.session.get(url, params={"limit": limit}, timeout=timeout)
            response.raise_for_status()
            data = _normalize_keys(response.json())
            return data if isinstance(data, list) else []
        except Exception as e:
            logger.debug(f"[SyncApiClient] Get my runs error: {e}")
            return None
