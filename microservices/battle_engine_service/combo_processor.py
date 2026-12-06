# -*- coding: utf-8 -*-
"""
Microservice: Equipment & Combo AoE Processor (Prime Edition)
Handles special mechanics:
1. AoE detonation matrix for Equipment Swaps.
2. Chain reactions: equipment caught in a blast triggers recursively.
3. Fair scoring: points scale by destroyed cell count.
"""

from typing import List, Tuple, Set, Dict, Optional
from collections import Counter
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import GRID_ROWS, GRID_COLS, TileCategory, EquipmentKind
from .models import Tile

Cell = Tuple[int, int]
ROWS, COLS = GRID_ROWS, GRID_COLS

class ComboProcessor:
    @staticmethod
    def line_cells(axis: str, r: int, c: int) -> Set[Cell]:
        return {(r, x) for x in range(COLS)} if axis == "H" else {(x, c) for x in range(ROWS)}

    @staticmethod
    def box_cells(r: int, c: int, radius: int) -> Set[Cell]:
        return {
            (rr, cc) for rr in range(max(0, r - radius), min(ROWS, r + radius + 1))
            for cc in range(max(0, c - radius), min(COLS, c + radius + 1))
        }

    @classmethod
    def expand_chain(cls, board: List[List[Tile]], cells: Set[Cell]) -> Set[Cell]:
        """Trigger chain reactions if any equipment lies inside the blast zone."""
        result = set(cells)
        queue = list(cells)
        visited_specials = set()

        while queue:
            r, c = queue.pop()
            if (r, c) in visited_specials:
                continue
            t = board[r][c]
            if t.category == TileCategory.EQUIPMENT:
                visited_specials.add((r, c))
                sub_cells = set()
                if t.kind == EquipmentKind.IRON_ROD:
                    sub_cells = cls.line_cells("H", r, c) | cls.line_cells("V", r, c)
                elif t.kind == EquipmentKind.IRON_HORSE:
                    sub_cells = cls.box_cells(r, c, 1)
                elif t.kind == EquipmentKind.IRON_ARMOR:
                    sub_cells = cls.box_cells(r, c, 1)
                elif t.kind == EquipmentKind.BAMBOO:
                    # Bamboo caught in chain blast: 3x3 explosion + clear most frequent food type
                    counts = Counter(
                        board[rr][cc].kind for rr in range(ROWS) for cc in range(COLS)
                        if board[rr][cc].category == TileCategory.FOOD
                    )
                    most_food = counts.most_common(1)[0][0] if counts else None
                    sub_cells = cls.box_cells(r, c, 1)
                    if most_food is not None:
                        sub_cells |= {
                            (rr, cc) for rr in range(ROWS) for cc in range(COLS)
                            if board[rr][cc].category == TileCategory.FOOD and board[rr][cc].kind == most_food
                        }

                for sc in sub_cells:
                    if sc not in result:
                        result.add(sc)
                        queue.append(sc)

        return result

    @classmethod
    def process_equipment_swap(
        cls, r1: int, c1: int, r2: int, c2: int, board: List[List[Tile]], lang: str = "vi"
    ) -> Tuple[Set[Cell], str, int, bool]:
        """
        Trigger AoE effects when an Equipment tile is swapped.
        Returns: (destroyed cells, combo name, damage, stun boss flag)
        """
        from config.game_config import localize_equipment_name, localize_food_name
        is_en = (lang == "en")
        destroyed_cells: Set[Cell] = set()
        t1 = board[r1][c1]
        t2 = board[r2][c2]
        s1 = (t1.category == TileCategory.EQUIPMENT)
        s2 = (t2.category == TileCategory.EQUIPMENT)
        combo_name = "Relic Activation" if is_en else "Thao Tác Bảo Vật"
        damage = 250
        stun_boss = False

        # --- CASE 1: SWAP 2 EQUIPMENT TILES ---
        if s1 and s2:
            kinds = {t1.kind, t2.kind}

            # 1. Bamboo + Bamboo: Clear 100% of the board
            if t1.kind == EquipmentKind.BAMBOO and t2.kind == EquipmentKind.BAMBOO:
                combo_name = "Divine Bamboo Storm (Full Board Wipe!)" if is_en else "Vạn Cương Thần Trúc (Quét Toàn Bàn Cờ!)"
                damage = 2000
                destroyed_cells = {(r, c) for r in range(ROWS) for c in range(COLS)}
                stun_boss = True

            # 2. Bamboo + Other Equipment: Detonate most frequent food with that equipment effect
            elif EquipmentKind.BAMBOO in kinds:
                other_kind = t1.kind if t2.kind == EquipmentKind.BAMBOO else t2.kind
                other_lbl = localize_equipment_name(other_kind, lang)
                combo_name = (
                    f"Sacred Convergence ({other_lbl} Triggered!)"
                    if is_en else
                    f"Bách Thần Quy Tông ({other_lbl} Kích Hoạt!)"
                )
                damage = 1500
                # Find the most frequent food kind
                counts = Counter(board[r][c].kind for r in range(ROWS) for c in range(COLS) 
                                 if board[r][c].category == TileCategory.FOOD)
                most_food = counts.most_common(1)[0][0] if counts else None
                destroyed_cells = { (r1, c1), (r2, c2) }
                for r in range(ROWS):
                    for c in range(COLS):
                        if board[r][c].category == TileCategory.FOOD and board[r][c].kind == most_food:
                            if other_kind == EquipmentKind.IRON_ROD:
                                destroyed_cells |= cls.line_cells("H" if (r + c) % 2 == 0 else "V", r, c)
                            else:
                                destroyed_cells |= cls.box_cells(r, c, 1)

            # 3. Iron Rod + Iron Horse: Mega Cross (3 rows x 3 cols)
            elif kinds == {EquipmentKind.IRON_ROD, EquipmentKind.IRON_HORSE}:
                combo_name = "Flame Dragon Sweep (Mega Cross)" if is_en else "Hỏa Long Càn Quét (Chữ Thập Lớn)"
                damage = 1100
                destroyed_cells = { (r1, c1), (r2, c2) }
                for dr in (-1, 0, 1):
                    if 0 <= r2 + dr < ROWS:
                        destroyed_cells |= cls.line_cells("H", r2 + dr, c2)
                for dc in (-1, 0, 1):
                    if 0 <= c2 + dc < COLS:
                        destroyed_cells |= cls.line_cells("V", r2, c2 + dc)

            # 4. Iron Rod + Iron Rod: Cross Strike (1 row & 1 col)
            elif kinds == {EquipmentKind.IRON_ROD}:
                combo_name = "Twin Thunder Cross (Storm Slash)" if is_en else "Song Lôi Phá Trảm (Chữ Thập Bão Tố)"
                damage = 800
                destroyed_cells = cls.line_cells("H", r2, c2) | cls.line_cells("V", r2, c2) | {(r1, c1), (r2, c2)}

            # 5. Iron Horse + Iron Horse: 5x5 Earthquake Blast
            elif kinds == {EquipmentKind.IRON_HORSE}:
                combo_name = "Twin Steed Quake (5x5 Blast)" if is_en else "Song Mã Bộc Phá (Khối Địa Chấn 5x5)"
                damage = 950
                stun_boss = True
                destroyed_cells = cls.box_cells(r2, c2, 2) | {(r1, c1), (r2, c2)}

            # 6. Involving Iron Armor: 3x3 Blast + 500 Shield
            else:
                combo_name = "Iron Aegis Blast (Shield & 3x3)" if is_en else "Kim Cang Bộc Phá (Tạo Giáp & Nổ 3x3)"
                damage = 700
                destroyed_cells = cls.box_cells(r2, c2, 1) | {(r1, c1), (r2, c2)}

        # --- CASE 2: SWAP 1 EQUIPMENT TILE WITH 1 FOOD TILE ---
        else:
            sp_pos, sp_tile = ((r1, c1), t1) if s1 else ((r2, c2), t2)
            fd_pos, fd_tile = ((r2, c2), t2) if s1 else ((r1, c1), t1)
            sr, sc = fd_pos # Trigger at the destination cell of the equipment

            if sp_tile.kind == EquipmentKind.BAMBOO:
                # Bamboo + Food -> Clear all food of that kind across the board
                fd_lbl = localize_food_name(fd_tile.kind, lang)
                combo_name = (
                    f"Divine Bamboo Sweep (Cleared {fd_lbl}!)"
                    if is_en else
                    f"Cương Tre Thần Lực (Quét Sạch {fd_lbl}!)"
                )
                damage = 600
                destroyed_cells = {
                    (r, c) for r in range(ROWS) for c in range(COLS)
                    if board[r][c].category == TileCategory.FOOD and board[r][c].kind == fd_tile.kind
                } | {sp_pos, fd_pos}

            elif sp_tile.kind == EquipmentKind.IRON_ROD:
                combo_name = "Iron Rod Thunder (Row/Col Clear)" if is_en else "Roi Sắt Trảm Lôi (Quét Hàng/Cột)"
                damage = 450
                destroyed_cells = cls.line_cells("H", sr, sc) | cls.line_cells("V", sr, sc) | {sp_pos, fd_pos}

            elif sp_tile.kind == EquipmentKind.IRON_HORSE:
                combo_name = "Iron Horse Flame (3x3 Blast)" if is_en else "Ngựa Sắt Phun Lửa (Nổ 3x3)"
                damage = 400
                destroyed_cells = cls.box_cells(sr, sc, 1) | {sp_pos, fd_pos}

            elif sp_tile.kind == EquipmentKind.IRON_ARMOR:
                combo_name = "Iron Armor Burst (Area & Shield)" if is_en else "Thiết Giáp Phá Kích (Nổ Vùng & Giáp)"
                damage = 350
                destroyed_cells = cls.box_cells(sr, sc, 1) | {sp_pos, fd_pos}

        # Chain-detonate equipment caught inside the blast area
        final_destroyed = cls.expand_chain(board, destroyed_cells)
        return final_destroyed, combo_name, damage, stun_boss
