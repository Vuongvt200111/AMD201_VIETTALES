# -*- coding: utf-8 -*-
"""
Microservice: Inventory Models
"""

from dataclasses import dataclass
from typing import Optional
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import EquipmentKind

@dataclass
class EquipmentItem:
    kind: EquipmentKind
    name: str
    quality: int = 1                   # 1 (White) -> 5 (Rainbow)
    durability: int = 100              # Current durability
    max_durability: int = 100          # Max durability by quality tier
    energy_cost: int = 10              # Energy required to activate skill
    skill_name: str = ""
    skill_description: str = ""
    unlocked: bool = True

    def get_quality_name(self, lang: str = "vi") -> str:
        if lang == "en":
            names = {1: "Common (White)", 2: "Uncommon (Green)", 3: "Rare (Blue)", 4: "Epic (Orange)", 5: "Mythic (Rainbow)"}
            return names.get(self.quality, "Common")
        names = {1: "Trắng (Cơ Bản)", 2: "Lục (Tinh Tế)", 3: "Lam (Hiếm)", 4: "Cam (Sử Thi)", 5: "Cầu Vồng (Thần Khí)"}
        return names.get(self.quality, "Trắng")

    def upgrade_quality(self) -> bool:
        if self.quality < 5:
            self.quality += 1
            self.max_durability += 50
            self.durability = self.max_durability
            return True
        return False

    def reduce_durability(self, amount: int = 1) -> bool:
        self.durability = max(0, self.durability - amount)
        return self.durability > 0
