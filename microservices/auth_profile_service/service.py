# -*- coding: utf-8 -*-
"""
Microservice: Auth & Player Profile Service
Responsibilities: Manage player account info, level, and accumulated score.
Supports soft-delete (is_deleted, deleted_at) per Coursework AMD201 standards.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any

@dataclass
class PlayerProfile:
    profile_id: int = 1
    player_name: str = "Thánh Gióng"
    level: int = 1
    total_score: int = 0
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    is_deleted: bool = False
    deleted_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "player_name": self.player_name,
            "level": self.level,
            "total_score": self.total_score,
            "created_at": self.created_at,
            "is_deleted": self.is_deleted,
            "deleted_at": self.deleted_at
        }

class AuthProfileService:
    def __init__(self, storage_service: Optional[Any] = None, default_name: str = "Thánh Gióng"):
        self.storage_service = storage_service
        self._current_profile = PlayerProfile(player_name=default_name)
        if self.storage_service:
            saved = self.storage_service.get_player_profile()
            self._current_profile.player_name = saved.get("player_name", default_name)
            self._current_profile.total_score = saved.get("total_score", 0)
            self._current_profile.level = max(1, (self._current_profile.total_score // 5000) + 1)

    def get_current_profile(self) -> PlayerProfile:
        return self._current_profile

    def update_score(self, added_score: int) -> int:
        if added_score > 0:
            self._current_profile.total_score += added_score
            # Increase level every 5,000 points
            self._current_profile.level = max(1, (self._current_profile.total_score // 5000) + 1)
        return self._current_profile.total_score

    def soft_delete_profile(self) -> bool:
        self._current_profile.is_deleted = True
        self._current_profile.deleted_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return True

    def restore_profile(self) -> bool:
        self._current_profile.is_deleted = False
        self._current_profile.deleted_at = None
        return True
