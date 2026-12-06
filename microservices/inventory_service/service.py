# -*- coding: utf-8 -*-
"""
Microservice: Inventory & Equipment Service
Responsibilities: Manage the 4 Great Equipment items (Iron Rod, Iron Horse, Iron Armor, Bamboo),
durability, 5 quality tiers (White -> Green -> Blue -> Orange -> Rainbow),
and Combat Energy consumption when activating skills.
"""

from typing import List, Dict, Optional
from .models import EquipmentItem
from config.game_config import EquipmentKind, EQUIPMENT_STATS, pips_required

class InventoryService:
    def __init__(self):
        self._equipment_map: Dict[EquipmentKind, EquipmentItem] = {}
        for kind, stats in EQUIPMENT_STATS.items():
            self._equipment_map[kind] = EquipmentItem(
                kind=kind,
                name=stats["name_vi"],
                quality=1,
                durability=100,
                max_durability=100,
                energy_cost=pips_required(kind),
                skill_name=stats["skill_vi"],
                skill_description=stats["desc_vi"]
            )

    def get_all_equipment(self) -> List[EquipmentItem]:
        return list(self._equipment_map.values())

    def get_equipment(self, kind: EquipmentKind) -> Optional[EquipmentItem]:
        return self._equipment_map.get(kind)

    def upgrade_equipment(self, kind: EquipmentKind) -> bool:
        item = self._equipment_map.get(kind)
        if item:
            return item.upgrade_quality()
        return False

    def wear_down_after_match(self):
        """Reduce durability after each match to simulate an event-driven flow."""
        for item in self._equipment_map.values():
            item.reduce_durability(2)
