# -*- coding: utf-8 -*-
"""
Microservice: Battle Engine Models
Data structures: Tile (with animation offset), Enemy (with death animation),
and BattleState integrating FSM and phase transition events.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Union, Dict, Any
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import (
    TileCategory, FoodKind, EquipmentKind, EnemyType,
    INITIAL_GIONG_HP, INITIAL_ENERGY, MAX_ENERGY,
    PHASE_1_MAX_ROUNDS, PHASE_1_TARGET_SCORE, PHASE_2_MAX_ROUNDS, PHASE_3_MAX_ROUNDS,
    PIPS_BY_NAME
)

@dataclass
class Tile:
    row: int
    col: int
    category: TileCategory
    kind: Union[FoodKind, EquipmentKind]
    quality: int = 1                     # 1 (White) -> 5 (Rainbow)
    is_matched: bool = False
    anim_offset_y: float = 0.0          # Gravity drop pixel offset from top
    is_popping: bool = False            # Tile pop animation flag
    highlight: bool = False
    power_tier: int = 0                 # Legendary power gem tier (0: normal, 1: Power I, 2: Line, 3: Bomb, 4: Master)
    element: Optional[Any] = None       # Elemental affinity (FIRE, WATER, EARTH, LIGHT, DARK)

    def copy(self):
        return Tile(
            row=self.row,
            col=self.col,
            category=self.category,
            kind=self.kind,
            quality=self.quality,
            is_matched=self.is_matched,
            anim_offset_y=self.anim_offset_y,
            is_popping=self.is_popping,
            highlight=self.highlight,
            power_tier=self.power_tier,
            element=self.element
        )

@dataclass
class Enemy:
    name: str
    type: EnemyType
    hp: int
    max_hp: int
    attack_power: int
    is_boss: bool = False
    is_dead: bool = False
    is_dying: bool = False              # Playing death animation
    death_timer: float = 0.0            # Death animation duration (seconds)
    stun_turns: int = 0                 # Remaining stunned turns (cannot attack)
    shield_cracked: bool = False        # Shield-crack mechanic: first Iron Rod hit cracks shield, second deals 100% DMG
    element: Optional[Any] = None       # Elemental affinity

    def take_damage(self, dmg: int) -> int:
        actual_dmg = min(self.hp, dmg)
        self.hp -= actual_dmg
        if self.hp <= 0:
            self.hp = 0
            self.is_dead = True
            self.is_dying = True
            self.death_timer = 0.6      # Play death animation for 0.6 seconds
        return actual_dmg

@dataclass
class BattleState:
    phase: int = 1                      # 1: Raise Giong, 2: Fight An Invaders, 3: Survival
    current_round: int = 1
    max_rounds: int = PHASE_1_MAX_ROUNDS
    rounds_survived: int = 0
    score: int = 0
    giong_hp: int = INITIAL_GIONG_HP
    giong_max_hp: int = INITIAL_GIONG_HP
    giong_shield: int = 0
    energy: int = INITIAL_ENERGY
    max_energy: int = MAX_ENERGY
    # Segmented Energy Pips per equipment item
    equipment_energy: Dict[str, int] = field(default_factory=lambda: {k.value: 0 for k in EquipmentKind})
    equipment_max_energy: Dict[str, int] = field(default_factory=lambda: dict(PIPS_BY_NAME))
    enemies: List[Enemy] = field(default_factory=list)
    atk_bonus: int = 0                  # Bonus physical ATK stacked from White Rice
    crit_rate: float = 0.0              # Crit chance from Pork
    next_hit_crit: bool = False         # Guarantee crit on next hit
    is_exhausted: bool = False          # Exhausted (-50% ATK when energy == 0)
    is_enraged: bool = False            # Boss enraged state when HP < 40% in Phase 3
    is_game_over: bool = False
    is_victory: bool = False
    status_message: str = "Giai đoạn 1: Hãy gom đủ lương thảo để nuôi Gióng lớn!"
    
    # Phase transition effects & notification banners
    transition_banner: str = ""
    transition_timer: float = 0.0       # Transition banner countdown (seconds)
    reshuffle_banner: str = ""
    reshuffle_timer: float = 0.0       # Reshuffle banner countdown (seconds)
    last_skill_anim: str = ""          # UI reads this key to select the skill GIF

    # ==================== NEW BALANCE MECHANICS (50-55% WIN RATE TARGET) ====================
    is_parrying: bool = False           # Iron Armor: Counter Parry (block 100% & reflect 150% DMG)
    parry_reflected_dmg: int = 0        # Recorded reflected damage from latest parry
    can_advance_phase: bool = False     # Manual advance enabled upon reaching 3600 score in Phase 1
    bonus_starting_energy: int = 0      # Excess Phase 1 energy carried into Phase 2
    is_sudden_death: bool = False       # Phase 3 Sudden Death (both sides lose 15% HP per turn)
    sudden_death_turn: int = 0          # Sudden Death turn counter (max 3 turns)

    # ==================== SEQUENTIAL TURN PHASES (YU-GI-OH STYLE) ====================
    turn_phase: str = "PLAYER_TURN"     # "PLAYER_TURN" | "ENEMY_TURN"
    active_enemy_index: int = -1        # Index of enemy currently acting (-1: none)

    def get_progress_percent(self) -> float:
        if self.phase == 1:
            return min(1.0, self.score / PHASE_1_TARGET_SCORE)
        elif self.phase == 2:
            alive_enemies = [e for e in self.enemies if not e.is_dead]
            if not self.enemies:
                return 1.0
            return 1.0 - (len(alive_enemies) / len(self.enemies))
        else:
            return min(1.0, (PHASE_3_MAX_ROUNDS - self.current_round + 1) / PHASE_3_MAX_ROUNDS)
