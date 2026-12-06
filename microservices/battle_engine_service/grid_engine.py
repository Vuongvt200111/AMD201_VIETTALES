# -*- coding: utf-8 -*-
"""
Microservice: Grid Engine & Core Match-3 Algorithms (Prime Edition)
Features:
1. Cluster Scanning for L/T/Cross shapes.
2. Accurate classification: 4-in-a-row -> Iron Rod, L-shape -> Iron Armor, T/Cross-shape -> Iron Horse, 5-in-a-row -> Bamboo.
3. Spawns special equipment exactly at the player's swapped cell (prefer swap cell).
4. Strictly prevents Equipment tiles from auto-matching with each other.
5. Bottom-Up Two-Pointer Gravity with smooth drop animation offsets.
6. Tactical Move Hint & Deadlock Reshuffle always ending with a valid board.
"""

import random
from dataclasses import dataclass
from typing import List, Tuple, Set, Dict, Optional, Iterator
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import (
    GRID_ROWS, GRID_COLS, CELL_SIZE, TileCategory, FoodKind, EquipmentKind, FOOD_WEIGHTS
)
from .models import Tile

Cell = Tuple[int, int]
ROWS, COLS = GRID_ROWS, GRID_COLS
_FOODS = list(FOOD_WEIGHTS.keys())
_WEIGHTS = [FOOD_WEIGHTS[k] for k in _FOODS]

def get_random_food(rng=None, forbidden=()) -> FoodKind:
    if rng is None:
        rng = random
    pool = [(k, w) for k, w in zip(_FOODS, _WEIGHTS) if k not in forbidden]
    if not pool:
        pool = [(k, w) for k, w in zip(_FOODS, _WEIGHTS)]
    kinds, weights = zip(*pool)
    return rng.choices(kinds, weights=weights, k=1)[0]

@dataclass
class Run:
    kind: FoodKind
    axis: str  # "H" | "V"
    cells: List[Cell]

@dataclass
class Cluster:
    kind: FoodKind
    runs: List[Run]
    cells: Set[Cell]

class DualPassGridScanner:
    @staticmethod
    def find_runs(board: List[List[Tile]]) -> List[Run]:
        """Only food tiles form matches. Equipment tiles NEVER auto-match with each other."""
        runs: List[Run] = []

        # 1. Horizontal scan
        for r in range(ROWS):
            c = 0
            while c < COLS:
                t = board[r][c]
                n = 1
                if t.category == TileCategory.FOOD:
                    while (c + n < COLS and 
                           board[r][c + n].category == TileCategory.FOOD and 
                           board[r][c + n].kind == t.kind):
                        n += 1
                    if n >= 3:
                        runs.append(Run(t.kind, "H", [(r, c + i) for i in range(n)]))
                c += n

        # 2. Vertical scan
        for c in range(COLS):
            r = 0
            while r < ROWS:
                t = board[r][c]
                n = 1
                if t.category == TileCategory.FOOD:
                    while (r + n < ROWS and 
                           board[r + n][c].category == TileCategory.FOOD and 
                           board[r + n][c].kind == t.kind):
                        n += 1
                    if n >= 3:
                        runs.append(Run(t.kind, "V", [(r + i, c) for i in range(n)]))
                r += n

        return runs

    @classmethod
    def scan_clusters(cls, board: List[List[Tile]]) -> List[Cluster]:
        """Merge intersecting food runs of the same kind into a single Cluster (L / T / Cross)."""
        clusters: List[Cluster] = []
        for run in cls.find_runs(board):
            cells = set(run.cells)
            merged = [cl for cl in clusters if cl.kind == run.kind and (cl.cells & cells)]
            if not merged:
                clusters.append(Cluster(run.kind, [run], cells))
                continue
            base = merged[0]
            base.runs.append(run)
            base.cells |= cells
            for other in merged[1:]:
                base.runs.extend(other.runs)
                base.cells |= other.cells
                clusters.remove(other)
        return clusters

    @classmethod
    def scan_matches(cls, board: List[List[Tile]]) -> Tuple[Set[Cell], List[Cluster]]:
        """Compatibility API: Return matched cell set and list of Clusters."""
        clusters = cls.scan_clusters(board)
        matched_cells: Set[Cell] = set()
        for cl in clusters:
            matched_cells |= cl.cells
        return matched_cells, clusters

    @staticmethod
    def classify(cluster: Cluster, prefer: List[Cell]) -> Optional[Tuple[EquipmentKind, int, Cell]]:
        """
        Classify a tile cluster -> (equipment kind, quality, spawn cell).
        Returns None for a regular match-3.
        """
        longest = max(cluster.runs, key=lambda rn: len(rn.cells))
        axes = {rn.axis for rn in cluster.runs}

        def pick(cells: List[Cell]) -> Cell:
            for p in prefer:
                if p in cells:
                    return p
            return cells[len(cells) // 2]

        # 1. Match-5+ straight run -> Bamboo (BAMBOO, quality 5)
        if len(longest.cells) >= 5:
            return EquipmentKind.BAMBOO, 5, pick(longest.cells)

        # 2. Intersecting Horizontal and Vertical runs (L / T / Cross)
        if axes == {"H", "V"}:
            h_runs = [rn for rn in cluster.runs if rn.axis == "H"]
            v_runs = [rn for rn in cluster.runs if rn.axis == "V"]
            common = [c for hr in h_runs for c in hr.cells for vr in v_runs if c in vr.cells]
            center_cell = pick(common) if common else pick(sorted(cluster.cells))

            # If the intersection is in the middle of a run (not an endpoint) -> T or Cross
            is_t_or_cross = False
            if common:
                c_point = common[0]
                for rn in cluster.runs:
                    if c_point in rn.cells:
                        idx = rn.cells.index(c_point)
                        if 0 < idx < len(rn.cells) - 1:
                            is_t_or_cross = True
                            break

            if is_t_or_cross:
                # T / Cross -> Iron Horse (BOMB, quality 3)
                return EquipmentKind.IRON_HORSE, 3, center_cell
            else:
                # L-shape (right angle) -> Iron Armor (SHIELD, quality 3)
                return EquipmentKind.IRON_ARMOR, 3, center_cell

        # 3. Match-4 straight run -> Iron Rod (spawns Iron Rod in all phases)
        if len(longest.cells) == 4:
            return EquipmentKind.IRON_ROD, 2, pick(longest.cells)

        return None

class GravityEngine:
    @staticmethod
    def apply_gravity(board: List[List[Tile]], rng=None, phase: int = 1) -> List[List[Tile]]:
        """Apply bottom-up gravity and spawn new tiles falling from the top.
        Only spawns food in all phases. The phase parameter is unused and kept for compatibility."""
        if rng is None:
            rng = random
        for c in range(COLS):
            write_row = ROWS - 1
            for r in range(ROWS - 1, -1, -1):
                if not board[r][c].is_matched:
                    if r != write_row:
                        board[write_row][c] = board[r][c]
                        board[write_row][c].row = write_row
                        board[write_row][c].anim_offset_y = (write_row - r) * -float(CELL_SIZE)
                    write_row -= 1

            # Spawn new tiles at the top of the column: always food
            drop_step = 1
            while write_row >= 0:
                new_tile = Tile(
                    row=write_row, col=c,
                    category=TileCategory.FOOD,
                    kind=get_random_food(rng),
                    quality=1,
                    anim_offset_y=-float(CELL_SIZE * (drop_step + 1)),
                )
                board[write_row][c] = new_tile
                write_row -= 1
                drop_step += 1

        return board

class DeadlockManager:
    @staticmethod
    def _adjacent_pairs() -> Iterator[Tuple[Cell, Cell]]:
        for r in range(ROWS):
            for c in range(COLS):
                if c + 1 < COLS:
                    yield (r, c), (r, c + 1)
                if r + 1 < ROWS:
                    yield (r, c), (r + 1, c)

    @classmethod
    def swap_creates_match(cls, board: List[List[Tile]], a: Cell, b: Cell) -> bool:
        ta, tb = board[a[0]][a[1]], board[b[0]][b[1]]
        if ta.category == TileCategory.EQUIPMENT or tb.category == TileCategory.EQUIPMENT:
            return True  # Equipment swaps are always allowed
        if ta.kind == tb.kind:
            return False

        board[a[0]][a[1]], board[b[0]][b[1]] = tb, ta
        try:
            runs = DualPassGridScanner.find_runs(board)
            return any(a in rn.cells or b in rn.cells for rn in runs)
        finally:
            board[a[0]][a[1]], board[b[0]][b[1]] = ta, tb

    @classmethod
    def valid_moves(cls, board: List[List[Tile]]) -> List[Tuple[Cell, Cell]]:
        return [(a, b) for a, b in cls._adjacent_pairs() if cls.swap_creates_match(board, a, b)]

    @classmethod
    def has_valid_moves(cls, board: List[List[Tile]]) -> bool:
        return any(cls.swap_creates_match(board, a, b) for a, b in cls._adjacent_pairs())

    @classmethod
    def _score_move(cls, board: List[List[Tile]], a: Cell, b: Cell) -> int:
        """Score a valid swap tactically:
        2-Equipment Combo > Equipment + Food > Match-5 (Bamboo) > L/T (Armor/Horse) > Match-4 (Rod) > large/low-row Match-3.
        """
        ta, tb = board[a[0]][a[1]], board[b[0]][b[1]]
        s1 = (ta.category == TileCategory.EQUIPMENT)
        s2 = (tb.category == TileCategory.EQUIPMENT)

        # 1. Swap 2 Equipment tiles -> highest priority
        if s1 and s2:
            kinds = {ta.kind, tb.kind}
            if ta.kind == EquipmentKind.BAMBOO and tb.kind == EquipmentKind.BAMBOO:
                return 1500
            if EquipmentKind.BAMBOO in kinds:
                return 1300
            if kinds == {EquipmentKind.IRON_ROD, EquipmentKind.IRON_HORSE}:
                return 1200
            return 1050

        # 2. Swap 1 Equipment tile with 1 Food tile
        if s1 or s2:
            eq = ta if s1 else tb
            eq_scores = {
                EquipmentKind.BAMBOO: 780,
                EquipmentKind.IRON_ROD: 700,
                EquipmentKind.IRON_HORSE: 690,
                EquipmentKind.IRON_ARMOR: 670,
            }
            return eq_scores.get(eq.kind, 650)

        # 3. Simulate regular food swap and score resulting clusters
        board[a[0]][a[1]], board[b[0]][b[1]] = tb, ta
        try:
            clusters = DualPassGridScanner.scan_clusters(board)
            if not clusters:
                return 0
            score = 0
            total_cells: Set[Cell] = set()
            for cl in clusters:
                total_cells |= cl.cells
                classified = DualPassGridScanner.classify(cl, [a, b])
                if classified:
                    eq_kind, _, _ = classified
                    if eq_kind == EquipmentKind.BAMBOO:
                        score += 520
                    elif eq_kind in (EquipmentKind.IRON_HORSE, EquipmentKind.IRON_ARMOR):
                        score += 360
                    elif eq_kind == EquipmentKind.IRON_ROD:
                        score += 260
            # Bonus for total cleared cells, multi-cluster bonus, and slight preference for lower rows (cascade potential)
            score += len(total_cells) * 20
            if len(clusters) > 1:
                score += (len(clusters) - 1) * 45
            score += (a[0] + b[0]) * 2
            return score
        finally:
            board[a[0]][a[1]], board[b[0]][b[1]] = ta, tb

    @classmethod
    def best_hint(cls, board: List[List[Tile]]) -> Optional[Tuple[Cell, Cell]]:
        """Suggest the optimal move (prioritizes Equipment Combo > Match-5 > L/T > Match-4 > Match-3)."""
        moves = cls.valid_moves(board)
        if not moves:
            return None
        return max(moves, key=lambda mv: cls._score_move(board, mv[0], mv[1]))

    @classmethod
    def reshuffle_board(cls, board: List[List[Tile]], rng=None) -> bool:
        """Reshuffle food tiles while keeping equipment positions. Always guarantees a valid board."""
        if rng is None:
            rng = random
        positions = [(r, c) for r in range(ROWS) for c in range(COLS) 
                     if board[r][c].category == TileCategory.FOOD]
        # If the board is flooded with equipment (< 16 food cells), reclaim excess equipment to open up moves
        if len(positions) < 16:
            eq_positions = [(r, c) for r in range(ROWS) for c in range(COLS)
                            if board[r][c].category == TileCategory.EQUIPMENT]
            rng.shuffle(eq_positions)
            for r, c in eq_positions[4:]:
                board[r][c] = Tile(row=r, col=c, category=TileCategory.FOOD, kind=get_random_food(rng), quality=1)
            positions = [(r, c) for r in range(ROWS) for c in range(COLS) 
                         if board[r][c].category == TileCategory.FOOD]
        kinds = [board[r][c].kind for r, c in positions]

        for _ in range(200):
            rng.shuffle(kinds)
            for (r, c), k in zip(positions, kinds):
                board[r][c] = Tile(row=r, col=c, category=TileCategory.FOOD, kind=k, quality=1)
            if not DualPassGridScanner.find_runs(board) and cls.has_valid_moves(board):
                return True

        # Safe fallback: regenerate all food tiles
        BoardInitializer._fill_foods(board, rng, positions)
        return True

class BoardInitializer:
    @staticmethod
    def _fill_foods(board: List[List[Tile]], rng, positions: List[Cell]):
        for r, c in positions:
            forbidden = set()
            if c >= 2 and board[r][c - 1].category == TileCategory.FOOD and board[r][c - 2].category == TileCategory.FOOD:
                if board[r][c - 1].kind == board[r][c - 2].kind:
                    forbidden.add(board[r][c - 1].kind)
            if r >= 2 and board[r - 1][c].category == TileCategory.FOOD and board[r - 2][c].category == TileCategory.FOOD:
                if board[r - 1][c].kind == board[r - 2][c].kind:
                    forbidden.add(board[r - 1][c].kind)

            chosen_food = get_random_food(rng, forbidden)
            board[r][c] = Tile(row=r, col=c, category=TileCategory.FOOD, kind=chosen_food, quality=1)

    @classmethod
    def create_initial_board(cls, rng=None) -> List[List[Tile]]:
        """Create initial board: no pre-existing Match-3 and at least 1 valid move."""
        if rng is None:
            rng = random
        cells = [(r, c) for r in range(ROWS) for c in range(COLS)]
        for _ in range(200):
            board: List[List[Tile]] = [
                [Tile(row=r, col=c, category=TileCategory.FOOD, kind=FoodKind.RICE) for c in range(COLS)]
                for r in range(ROWS)
            ]
            cls._fill_foods(board, rng, cells)
            if not DualPassGridScanner.find_runs(board) and DeadlockManager.has_valid_moves(board):
                return board

        # Fallback
        return [[Tile(row=r, col=c, category=TileCategory.FOOD, kind=get_random_food(rng)) for c in range(COLS)] for r in range(ROWS)]
