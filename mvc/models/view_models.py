# -*- coding: utf-8 -*-
"""
MVC Presentation Layer: View Models & UI State
Manage screen states (ScreenState), particle effect lists (Particles),
and floating notifications (Floating Damage Numbers / Notifications).
"""

from enum import Enum, auto
from dataclasses import dataclass, field
from typing import List, Tuple, Optional

class ScreenState(Enum):
    MAIN_MENU = auto()
    ACT_SELECT = auto()
    STORY_SCENE = auto()
    IN_GAME = auto()
    SETTINGS_MODAL = auto()
    RUN_HISTORY_MODAL = auto()
    TUTORIAL_MODAL = auto()
    GAME_OVER_MODAL = auto()
    VICTORY_MODAL = auto()

@dataclass
class FloatingText:
    text: str
    x: float
    y: float
    color: Tuple[int, int, int]
    size: int = 14
    life_time: float = 1.2     # Lifetime duration (seconds)
    elapsed: float = 0.0
    delay: float = 0.0         # Delay before appearing (Zone Stacking)
    velocity_y: float = -35.0  # Float upward

    def update(self, dt: float) -> bool:
        self.elapsed += dt
        if self.elapsed >= self.delay:
            self.y += self.velocity_y * dt
        return self.elapsed < (self.delay + self.life_time)

@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: Tuple[int, int, int]
    radius: float
    life: float
    max_life: float

    def update(self, dt: float) -> bool:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        return self.life > 0
