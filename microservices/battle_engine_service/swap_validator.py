# -*- coding: utf-8 -*-
"""
Microservice: Swap Validator & Anti-Cheat Logic
Validates tile swap gestures:
1. Manhattan distance (|r1 - r2| + |c1 - c2| == 1).
2. Coordinates within the 7x7 board bounds.
3. Confirms the move creates a Match-3+ or triggers a special Equipment Combo.
"""

from typing import List, Tuple
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import GRID_ROWS, GRID_COLS, TileCategory
from .models import Tile
from .grid_engine import DualPassGridScanner

class SwapValidator:
    @staticmethod
    def is_adjacent(r1: int, c1: int, r2: int, c2: int) -> bool:
        # Manhattan distance = 1
        return abs(r1 - r2) + abs(c1 - c2) == 1

    @staticmethod
    def is_within_bounds(r: int, c: int) -> bool:
        return 0 <= r < GRID_ROWS and 0 <= c < GRID_COLS

    @classmethod
    def validate_swap(cls, r1: int, c1: int, r2: int, c2: int, board: List[List[Tile]], lang: str = "vi") -> Tuple[bool, str]:
        """Validate a move and return a specific reason if invalid for responsive game feel."""
        is_en = (lang == "en")
        if not board or len(board) < GRID_ROWS or len(board[0]) < GRID_COLS:
            return False, "Board is not ready!" if is_en else "Bàn cờ chưa sẵn sàng!"
        if not (cls.is_within_bounds(r1, c1) and cls.is_within_bounds(r2, c2)):
            return False, "Selected tile is outside board bounds!" if is_en else "Ô chọn nằm ngoài ranh giới bàn cờ!"
        if not cls.is_adjacent(r1, c1, r2, c2):
            return False, "Only adjacent tiles can be swapped!" if is_en else "Chỉ được tráo 2 ô đứng liền kề nhau!"

        tile1 = board[r1][c1]
        tile2 = board[r2][c2]

        # Equipment Swaps are always allowed
        if tile1.category == TileCategory.EQUIPMENT or tile2.category == TileCategory.EQUIPMENT:
            return True, "Relic Activated" if is_en else "Kích hoạt Bảo Vật"

        # Temporarily swap on the board to check for a match
        board[r1][c1], board[r2][c2] = board[r2][c2], board[r1][c1]
        matched_cells, _ = DualPassGridScanner.scan_matches(board)
        # Restore original positions
        board[r1][c1], board[r2][c2] = board[r2][c2], board[r1][c1]

        # REQUIRED: A move is valid only if (r1, c1) or (r2, c2) participates in a Match-3+
        if (r1, c1) in matched_cells or (r2, c2) in matched_cells:
            return True, "Valid" if is_en else "Hợp lệ"
        return False, "Must form a Match-3 or larger!" if is_en else "Không tạo thành cụm 3 thức ăn trở lên!"

    @classmethod
    def can_swap(cls, r1: int, c1: int, r2: int, c2: int, board: List[List[Tile]]) -> bool:
        valid, _ = cls.validate_swap(r1, c1, r2, c2, board)
        return valid
