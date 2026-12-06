# -*- coding: utf-8 -*-
"""
VIETTALES - Vietnamese Folklore (Act 1: Saint Giong - Becoming a Hero)
Configuration Standards, Dong Son Color Palette & Internationalization (i18n)
"""

from enum import Enum, auto
from typing import Dict, Tuple, List, Any, Optional

# 1. ERGONOMIC SCREEN DIMENSIONS (LAPTOP & MOBILE STANDARD)
# Height of 720 px fits comfortably on 14-15 inch laptops (1366x768 & 1080p at 125%/150% DPI)
# Ensures Tier 5 is never obscured by the Windows Taskbar.
SCREEN_WIDTH: int = 420
SCREEN_HEIGHT: int = 720
FPS: int = 60

# 5-Tier Functional Layout Allocation (Total height = 720 px)
TIER1_Y: int = 0
TIER1_HEIGHT: int = 80
HUD_RECT: Tuple[int, int, int, int] = (0, 0, 420, 80)

TIER2_Y: int = 80
TIER2_HEIGHT: int = 420
SCENE_RECT: Tuple[int, int, int, int] = (0, 80, 420, 420)

TIER3_Y: int = 82
TIER3_HEIGHT: int = 68
TRAY_Y: int = 82
TRAY_SLOT_W: int = 96
TRAY_SLOT_H: int = 52
TRAY_GAP: int = 6
ENERGY_RECT: Tuple[int, int, int, int] = (14, 138, 392, 12)
STATUS_Y: int = 502

# 7x7 Match-3 Board (Covers the battlefield while matching tiles)
TIER4_Y: int = 150
TIER4_HEIGHT: int = 345
GRID_ROWS: int = 7
GRID_COLS: int = 7
CELL_SIZE: int = 48       # 48x48 px per tile cell (7 * 48 = 336 px)
TILE_PX: int = 44         # Tile sprite render size
GRID_MARGIN_X: int = (SCREEN_WIDTH - (GRID_COLS * CELL_SIZE)) // 2  # = 42 px
GRID_MARGIN_Y: int = 154                                            # = 154 px (fully covers battlefield during matching)
BOARD_RECT: Tuple[int, int, int, int] = (GRID_MARGIN_X, GRID_MARGIN_Y, GRID_COLS * CELL_SIZE, GRID_ROWS * CELL_SIZE)

# Tier 5: Bottom Action Button Bar
TIER5_Y: int = 672
TIER5_HEIGHT: int = 48
BOTTOM_Y: int = 674
BOTTOM_H: int = 40
BTN_PAUSE_RECT: Tuple[int, int, int, int] = (10, BOTTOM_Y, 96, BOTTOM_H)
BTN_HINT_RECT: Tuple[int, int, int, int] = (114, BOTTOM_Y, 96, BOTTOM_H)
BTN_CAST_RECT: Tuple[int, int, int, int] = (218, BOTTOM_Y, 192, BOTTOM_H)

# UI Layout constants
AUTO_POP_BATTLE_PHASES = (2, 3)     # phases that auto-expand the battlefield strip after each turn
COLLAPSE_MAX_WAIT_SEC = 0.8         # max wait time for tile explosion effects before collapsing
BATTLE_STRIP_RECT = (8, 514, 404, 154)   # x, y, w, h: battlefield strip
BATTLE_STRIP_SPRITE_SCALE = 0.6
ENEMY_DEATH_ANIM_SEC = 0.6          # enemy death animation duration

# Hybrid Cloud Sync defaults (ASP.NET Core 8 Server)
SYNC_API_BASE_URL: str = "http://localhost:5000/api/v1"
SYNC_POLL_INTERVAL_SEC: float = 30.0

# 2. DONG SON & FOLK ART COLOR PALETTE
COLOR_BRONZE_DARK: Tuple[int, int, int] = (78, 54, 41)       # #4E3629 Ancient Bronze
COLOR_BRONZE_LIGHT: Tuple[int, int, int] = (141, 91, 35)     # #8D5B23 Bronze Trim
COLOR_GOLD_RICE: Tuple[int, int, int] = (241, 196, 15)       # #F1C40F Ripe Rice Gold / Bronze Drum
COLOR_AMBER_ORANGE: Tuple[int, int, int] = (230, 126, 34)    # #E67E22 Sun Amber
COLOR_BAMBOO_GREEN: Tuple[int, int, int] = (39, 174, 96)     # #27AE60 Bamboo Green
COLOR_RED_GAC: Tuple[int, int, int] = (192, 57, 43)          # #C0392B Gac Red / Festival Flag
COLOR_SLATE_DARK: Tuple[int, int, int] = (30, 30, 36)        # #1E1E24 Smoke Slate Dark
COLOR_CREAM_WHITE: Tuple[int, int, int] = (250, 248, 239)    # #FAF8EF Cream White
COLOR_WOOD_DARK: Tuple[int, int, int] = (45, 30, 20)         # #2D1E14 Board Dark Wood
COLOR_ENERGY_BLUE: Tuple[int, int, int] = (41, 128, 185)     # #2980B9 Energy Blue
COLOR_ENERGY_EXHAUST: Tuple[int, int, int] = (120, 120, 120) # Exhausted gray

# 5 Relic Quality Tiers
QUALITY_COLORS: Dict[int, Tuple[int, int, int]] = {
    1: (224, 224, 224),   # Tier 1 (White): Silver Border
    2: (46, 204, 113),    # Tier 2 (Green): Jade Border
    3: (52, 152, 219),    # Tier 3 (Blue): Sapphire Border
    4: (230, 126, 34),    # Tier 4 (Orange): Flame Amber Border
    5: (155, 89, 182)     # Tier 5 (Prismatic): Elemental Violet Border
}

# 3. ITEM ENUMS & FOOD SPAWN WEIGHTS
class TileCategory(Enum):
    FOOD = "FOOD"
    EQUIPMENT = "EQUIPMENT"

class FoodKind(Enum):
    RICE = "RICE"              # Steamed White Rice (25%)
    BANH_CHUNG = "BANH_CHUNG"  # Chung Cake (20%)
    CANH_CA = "CANH_CA"        # Eggplant Soup (20%)
    MEAT = "MEAT"              # Pork / Meat (18%)
    XOI_GAC = "XOI_GAC"        # Red Gac Sticky Rice (17%)

FOOD_WEIGHTS = {
    FoodKind.RICE: 25,         # Steamed White Rice (25%)
    FoodKind.BANH_CHUNG: 20,   # Green Chung Cake (20%)
    FoodKind.CANH_CA: 20,      # Turmeric Eggplant Soup (20%)
    FoodKind.MEAT: 18,         # Drumstick / Pork (18%)
    FoodKind.XOI_GAC: 17       # Sun-Blessed Red Gac Sticky Rice (17%)
}
CANH_CA_HEAL_PCT: float = 0.06  # HP heal ratio from Eggplant Soup in Phases 2-3

class EquipmentKind(Enum):
    IRON_ROD = "IRON_ROD"      # Iron Rod (Line Clear)
    IRON_HORSE = "IRON_HORSE"  # Iron Horse (3x3 Bomb)
    IRON_ARMOR = "IRON_ARMOR"  # Iron Armor (Shield / L-Shape)
    BAMBOO = "BAMBOO"          # Divine Bamboo (Rainbow Board Wipe)

# Relic Skill Pip Requirements (Single Source of Truth)
EQUIPMENT_PIPS: Dict[EquipmentKind, int] = {
    EquipmentKind.IRON_ROD: 3,     # Iron Rod: 3 pips (requires 3 rods)
    EquipmentKind.IRON_ARMOR: 3,   # Iron Armor: 3 pips (requires 3 armors)
    EquipmentKind.IRON_HORSE: 4,   # Iron Horse: 4 pips (requires 4 horses)
    EquipmentKind.BAMBOO: 5,       # Divine Bamboo: 5 pips (requires 5 bamboos)
}

PIPS_BY_NAME: Dict[str, int] = {k.value: v for k, v in EQUIPMENT_PIPS.items()}

def pips_required(kind) -> int:
    """Number of pips required to cast a skill. Accepts EquipmentKind or string name; raises KeyError on invalid name (no silent default)."""
    key = kind.value if isinstance(kind, EquipmentKind) else str(kind)
    return PIPS_BY_NAME[key]

EQUIPMENT_STATS = {
    EquipmentKind.IRON_ROD: {
        "name_vi": "Roi Sắt",
        "name_en": "Iron Rod",
        "damage": 180,
        "skill_vi": "Lôi Phong Roi Trảm",
        "skill_en": "Thunder Rod Strike",
        "desc_vi": "Tích đủ {pips} khúc NL. Vung roi sắt giáng sấm sét gây 180 sát thương.",
        "desc_en": "Requires {pips} pips. Deals 180 lightning damage.",
        "anim_key": "IRON_ROD",
        "broken_damage_mult": 0.5,
        "skill_vi_broken": "Gãy Roi Tàn Lôi",
        "skill_en_broken": "Broken Rod Strike",
        "desc_vi_broken": "Roi sắt đã gãy nhưng vẫn còn nội lực: sát thương bị suy giảm.",
        "desc_en_broken": "The rod is broken, but still crackles: reduced damage.",
        "anim_key_broken": "IRON_ROD_BROKEN"
    },
    EquipmentKind.IRON_HORSE: {
        "name_vi": "Ngựa Sắt",
        "name_en": "Iron Horse",
        "damage": 160,
        "skill_vi": "Xích Long Phun Lửa",
        "skill_en": "Flame Steed Sweep",
        "desc_vi": "Tích đủ {pips} khúc NL. Ngựa sắt phun lửa nổ diện rộng, gây 160 AoE sát thương.",
        "desc_en": "Requires {pips} pips. Deals 160 AoE fire damage to all enemies.",
        "anim_key": "IRON_HORSE"
    },
    EquipmentKind.IRON_ARMOR: {
        "name_vi": "Áo Giáp",
        "name_en": "Iron Armor",
        "damage": 0,
        "shield": 140,
        "skill_vi": "Hộ Thể Phản Kích",
        "skill_en": "Parry & Counter",
        "desc_vi": "Tích đủ {pips} khúc NL. Tạo +140 Giáp ảo & Bật Hộ Thể Phản Kích phản 150% DMG!",
        "desc_en": "Requires {pips} pips. Grants +140 shield and parries incoming attacks!",
        "anim_key": "IRON_ARMOR"
    },
    EquipmentKind.BAMBOO: {
        "name_vi": "Bụi Tre",
        "name_en": "Divine Bamboo",
        "damage": 320,
        "skill_vi": "Cương Tre Càn Quét",
        "skill_en": "Bamboo Tempest",
        "desc_vi": "Tích đủ {pips} khúc NL. Đòn Thần Bụi Tre gây 320 sát thương cực đại xuyên phá!",
        "desc_en": "Requires {pips} pips. Ultimate strike dealing 320 massive piercing damage.",
        "anim_key": "BAMBOO"
    }
}

class EnemyType(Enum):
    ARCHER = "ARCHER"
    SPEARMAN = "SPEARMAN"
    SHIELDMAN = "SHIELDMAN"
    GENERAL = "GENERAL"

# Enemy action stats: single source of truth for UI
ENEMY_ACTION_STATS = {
    EnemyType.ARCHER:    {"dmg": 25, "energy_drain": 4},
    EnemyType.SPEARMAN:  {"dmg": 35},
    EnemyType.SHIELDMAN: {"guard_heal": 40, "melee_dmg": 20},
    EnemyType.GENERAL:   {2: {"normal": 60, "enraged": 90},
                          3: {"normal": 85, "enraged": 120}},
}
BOSS_ENRAGE_HP_PCT = 0.30
STUN_TURNS = 1

# 3.5. LEGENDARY-STYLE MATCH-3 RPG LOGIC
# (ELEMENTAL ADVANTAGE, POWER GEMS & HEROIC COMBO)
class Element(Enum):
    FIRE = "FIRE"      # Fire (Red): Fierce attack & burn
    EARTH = "EARTH"    # Earth/Wood (Green): Growth, shielding & vitality
    WATER = "WATER"    # Water (Blue): Flow, freeze & recovery
    LIGHT = "LIGHT"    # Light (Gold/White): Holy armor-piercing damage
    DARK = "DARK"      # Dark (Purple/Black): Shadow sorcery & critical strikes

# Food -> Element mapping
FOOD_ELEMENT_MAP: Dict[FoodKind, Element] = {
    FoodKind.XOI_GAC: Element.FIRE,      # Red Gac Sticky Rice -> Fire
    FoodKind.BANH_CHUNG: Element.EARTH,  # Green Chung Cake -> Earth
    FoodKind.CANH_CA: Element.WATER,     # Eggplant Soup -> Water
    FoodKind.RICE: Element.LIGHT,        # White Rice -> Light
    FoodKind.MEAT: Element.DARK,         # Meat -> Dark
}

# Enemy -> Element mapping
ENEMY_ELEMENT_MAP: Dict[EnemyType, Element] = {
    EnemyType.ARCHER: Element.EARTH,     # Forest Archer -> Earth
    EnemyType.SPEARMAN: Element.FIRE,    # Charging Spearman -> Fire
    EnemyType.SHIELDMAN: Element.WATER,  # Frost Shieldman -> Water
    EnemyType.GENERAL: Element.DARK,     # Dark An General -> Dark
}

# Elemental Matchup Chart
# Fire beats Earth (1.5x) > Earth beats Water (1.5x) > Water beats Fire (1.5x)
# Disadvantaged matchups deal 0.7x damage
# Light <-> Dark: Mutual advantage (1.5x both ways)
ELEMENTAL_CHART: Dict[Tuple[Element, Element], float] = {
    (Element.FIRE, Element.EARTH): 1.5,
    (Element.EARTH, Element.FIRE): 0.7,
    (Element.EARTH, Element.WATER): 1.5,
    (Element.WATER, Element.EARTH): 0.7,
    (Element.WATER, Element.FIRE): 1.5,
    (Element.FIRE, Element.WATER): 0.7,
    (Element.LIGHT, Element.DARK): 1.5,
    (Element.DARK, Element.LIGHT): 1.5,
}

def calculate_elemental_multiplier(attacker_elem: Optional[Element], defender_elem: Optional[Element]) -> Tuple[float, str]:
    """Calculate the elemental matchup multiplier and advantage label."""
    if not attacker_elem or not defender_elem:
        return 1.0, "NEUTRAL"
    mult = ELEMENTAL_CHART.get((attacker_elem, defender_elem), 1.0)
    if mult > 1.0:
        return mult, "ADVANTAGE"
    elif mult < 1.0:
        return mult, "DISADVANTAGE"
    return 1.0, "NEUTRAL"

# Power Gem Tiers
POWER_GEM_STATS: Dict[int, Dict[str, Any]] = {
    0: {"name": "Ngọc Thường", "name_vi": "Ngọc Thường", "name_en": "Normal Gem", "dmg_mult": 1.0, "pip_bonus": 0},
    1: {"name": "Power Gem I (Cấp 1)", "name_vi": "Ngọc Năng Lượng I (Cấp 1)", "name_en": "Power Gem I (Tier 1)", "dmg_mult": 1.5, "pip_bonus": 1},
    2: {"name": "Power Gem II (Line Blast)", "name_vi": "Ngọc Năng Lượng II (Quét Hàng)", "name_en": "Power Gem II (Line Blast)", "dmg_mult": 2.0, "pip_bonus": 2},
    3: {"name": "Power Gem III (Bomb 3x3)", "name_vi": "Ngọc Năng Lượng III (Nổ 3x3)", "name_en": "Power Gem III (Bomb 3x3)", "dmg_mult": 2.5, "pip_bonus": 3},
    4: {"name": "Power Gem IV (Master Gem)", "name_vi": "Ngọc Năng Lượng IV (Thần Ngọc)", "name_en": "Power Gem IV (Master Gem)", "dmg_mult": 3.0, "pip_bonus": 4},
}

def calculate_legendary_combo_multiplier(cascade_level: int) -> float:
    """Legendary-style cascade combo damage multiplier curve."""
    if cascade_level <= 1:
        return 1.0
    elif cascade_level <= 4:
        return 1.0 + (cascade_level - 1) * 0.25
    else:
        # From combo 5 onward: Heroic Rush damage surge (+0.35 per cascade)
        return 1.75 + (cascade_level - 4) * 0.35

# 4. 3-PHASE FSM PARAMETERS
PHASE_1_MAX_ROUNDS: int = 12       # Phase 1: Raising Giong (12 turns)
PHASE_1_TARGET_SCORE: int = 3600   # Target score to grow Giong (balanced for 8-10 turns)
PHASE_2_MAX_ROUNDS: int = 20       # Phase 2: Battle the An Invaders (20 turns)
PHASE_3_MAX_ROUNDS: int = 13       # Phase 3: Enraged General Boss (13 turns)

INITIAL_GIONG_HP: int = 420
INITIAL_ENERGY: int = 50
MAX_ENERGY: int = 60
ENERGY_CONSUME_PER_MOVE: int = 0   # Cyclic Energy: normal moves cost 0 Energy (Energy is only spent on Relic Skills)

# 5. INTERNATIONALIZATION DICTIONARY (i18n: VIETNAMESE & ENGLISH)
I18N: Dict[str, Dict[str, Any]] = {
    "vi": {
        "window_caption": "VIETTALES: Khám Phá Huyền Thoại Cổ Tích Việt - Hồi 1: Thánh Gióng",
        "app_title": "CỔ TÍCH VIỆT",
        "app_tagline": "Khám Phá Huyền Thoại Cổ Tích Việt",
        "act_select_title": "VIETTALES - CHỌN MÀN CỔ TÍCH",
        "act1_title": "Hồi 1: Thánh Gióng - Trở Thành Anh Hùng",
        "act1_desc": "Nuôi lớn Gióng, rèn ngựa sắt roi sắt dẹp tan giặc Ân.",
        "act_unlocked_tag": "[ ĐÃ MỞ KHÓA - SẴN SÀNG ]",
        "act2_title": "Hồi 2: Thạch Sanh - Diệt Chằn Tinh & Đàn Thần",
        "act2_desc": "Giương cung vàng diệt Chằn Tinh, gảy đàn thần lui quân.",
        "act3_title": "Hồi 3: Tấm Cám - Phép Màu Quả Thị Hoàng Cung",
        "act3_desc": "Hóa chim Vàng Anh, bước ra từ quả thị về ngôi Hoàng Hậu.",
        "act4_title": "Hồi 4: Sơn Tinh - Thủy Tinh - Đại Chiến Dâng Nước",
        "act4_desc": "Dời non lấp bể trên đỉnh Tản Viên chống lại lũ cuốn.",
        "act_coming_soon_tag": "[ SẮP RA MẮT ]",
        "confirm_start_title": "XÁC NHẬN XUẤT TRẬN",
        "confirm_start_msg": "Tráng sĩ đã sẵn sàng bước vào trận chiến Hồi 1?",
        "confirm_start_sub": "3 giai đoạn: Nuôi Gióng -> Diệt Giặc -> Sinh Tồn",
        "btn_new_run": "XUẤT TRẬN",
        "btn_continue": "CHƠI TIẾP",
        "btn_history": "LỊCH SỬ ĐẤU",
        "btn_settings": "CÀI ĐẶT",
        "btn_quit": "THOÁT",
        "btn_back": "QUAY LẠI MENU CHÍNH",
        "btn_confirm": "XUẤT TRẬN!",
        "btn_cancel": "HỦY",
        "btn_bag": "Túi",
        "btn_skill": "Kỹ Năng",
        "btn_pause": "Tạm Dừng",
        "btn_pause_upper": "TẠM DỪNG",
        "btn_hint_upper": "GỢI Ý",
        "btn_select_relic": "CHỌN BẢO VẬT",
        "btn_strike": "XUẤT CHIÊU!",
        "btn_save_close": "LƯU & ĐÓNG",
        "btn_retry": "CHƠI LẠI",
        "btn_menu": "VỀ MENU",
        "btn_resume": "TIẾP TỤC",
        "btn_tutorial_replay": "XEM LẠI HƯỚNG DẪN",
        "btn_next": "TIẾP THEO",
        "btn_start_combat": "BẮT ĐẦU!",
        "btn_prev_page": "TRƯỚC",
        "btn_next_page": "SAU",
        "btn_close": "ĐÓNG",
        "phase1_name": "Nuôi Gióng",
        "phase2_name": "Đấu Giặc Ân",
        "phase3_name": "Sinh Tồn",
        "phase1_sub": "Giai đoạn 1: Mở đầu",
        "phase2_sub": "Giai đoạn 2: Sóc Sơn",
        "phase3_sub": "Giai đoạn 3: Quyết chiến",
        "turn_left": "Lượt còn:",
        "round_fmt": "Lượt {cur}/{max}",
        "score": "Điểm:",
        "score_fmt": "Điểm {score:,}",
        "energy": "Năng Lượng:",
        "hp": "HP:",
        "shield": "Giáp",
        "hero_name": "Gióng",
        "shield_badge_fmt": "GIÁP: {shield}",
        "parry_badge": "PHẢN KÍCH",
        "stun_badge": "CHOÁNG",
        "stun_boss_badge": "★ CHOÁNG ★",
        "stun_small_badge": "★ CHOÁNG",
        "shield_broken_badge": "VỠ KHIÊN",
        "boss_enraged_title": "ĐẠI TƯỚNG GIẶC ÂN (CUỒNG NỘ)",
        "growth_pct_fmt": "Trưởng thành {pct}%",
        "battle_pct_fmt": "Tiến độ trận đánh {pct}%",
        "survival_left_fmt": "Sinh tồn: {left} lượt",
        "hint_p1": "Ghép thức ăn để Gióng lớn nhanh!",
        "hint_p2": "Dùng bảo vật và đòn đánh diệt giặc Ân!",
        "hint_p3": "Tướng giặc cuồng nộ! Hãy hạ gục Tướng!",
        "march_default": "THÁNH GIÓNG HÀNH QUÂN VƯỢT NÚI!",
        "march_start": "TIẾN BƯỚC HÀNH QUÂN!",
        "enemy_turn_banner": "[!] LƯỢT QUÂN GIẶC TẤN CÔNG!",
        "player_turn_banner_fmt": " LƯỢT CỦA BẠN (LƯỢT {cur}/{max})",
        "player_turn_tip": "LƯỢT BẠN: Rê chuột vào giặc xem Ý Đồ | Bấm ? xem Mẹo",
        "board_locked_banner": "[KHOÁ] LƯỢT QUÂN GIẶC...",
        "sudden_death_banner": "HIỆP PHỤ: -15% MÁU MỖI LƯỢT!",
        "broken_rod_label": "ROI GÃY",
        "cast_prefix_fmt": "XUẤT: {name}!",
        "btn_stretch_battle": "VƯƠN VAI NGHÊNH CHIẾN!",
        "btn_grow_giong": "NUÔI LỚN GIÓNG",
        "btn_gather_tokens": "TÍCH TOKEN BẢO VẬT",
        "phase3_cutscene_l1": "TUYỆT CHIÊU: BÃO ĐAO CUỒNG SÁT - XÉ NÁT BÀN CỜ!",
        "phase3_cutscene_l2": "ROI SẮT ĐÃ GÃY! THÁNH GIÓNG NHỔ BỤI TRE NGÀ QUYẾT ĐẤU!",
        "crit_dmg_fmt": "-{dmg} CHÍ MẠNG!",
        "reshuffle_msg": "BÀN CỜ ĐỔI THẾ! (XÁO TRỘN)",
        "exhausted_msg": "KIỆT SỨC! Cần xếp thức ăn nạp Năng Lượng!",
        "victory_title": "CHIẾN THẮNG HUY HOÀNG!",
        "victory_desc": "Thánh Gióng dẹp tan giặc Ân, cởi giáp bay về trời!",
        "game_over_title": "TRẬN ĐÁNH THẤT BẠI",
        "game_over_desc": "Thánh Gióng đã kiệt sức trước đòn thù hung hãn.",
        "stat_total_score_fmt": "Tổng Điểm: {score:,}",
        "stat_phase_reached_fmt": "Giai Đoạn Đạt Đến: Giai đoạn {phase}",
        "stat_rounds_survived_fmt": "Số Lượt Sống Sót: {rounds} lượt",
        "stat_saved_sqlite": "",
        "settings_title": "CÀI ĐẶT HỆ THỐNG",
        "settings_pause_title": "CÀI ĐẶT & TẠM DỪNG",
        "bgm_label": "Nhạc Nền (BGM):",
        "sfx_label": "Hiệu Ứng (SFX):",
        "lang_label": "Ngôn Ngữ:",
        "history_title": "LỊCH SỬ TRẬN ĐẤU (SQLITE)",
        "history_empty": "Chưa có ván đấu nào được ghi lại.",
        "history_result_fmt": "KẾT QUẢ: {result}",
        "result_win": "CHIẾN THẮNG",
        "result_lose": "THẤT BẠI",
        "result_in_progress": "ĐANG CHƠI",
        "result_abandoned": "BỎ DỞ",
        "history_stats_fmt": "Điểm: {score:,} | Giai đoạn {phase} | Sống sót: {rounds} lượt",
        "history_time_fmt": "Thời gian: {time}",
        "history_active_tag": "[ VÁN ĐANG LƯU CHECKPOINT - BẤM CHƠI TIẾP ]",
        "history_page_fmt": "Trang {page}/{total}",
        "valid_hash": "[SHA-256 HỢP LỆ]",
        "invalid_hash": "[DỮ LIỆU BỊ SỬA ĐỔI]",
        "food_codex_title": "SÁCH MẸO CHIẾN THUẬT & BÍ KÍP DÂN GIAN",
        "codex_tab_food": "1. THỨC ĂN DÂN GIAN",
        "codex_tab_intent": "2. Ý ĐỊNH QUÂN GIẶC",
        "codex_close_tip": "[ BẤM VÀO ĐÂY HOẶC NÚT ? ĐỂ ĐÓNG ]",
        "food_rice_desc": "Cơm Trắng: +HP Tối Đa & +Sát Thương Vật Lý cơ bản",
        "food_chung_desc": "Bánh Chưng: Tạo Giáp Ảo kiên cố chống đỡ đòn đánh",
        "food_canh_desc": "Canh Cà: Hồi phục HP khi chiến đấu (Giai đoạn 2-3)",
        "food_meat_desc": "Thịt Lợn: Tăng Tỷ Lệ Đòn Đánh Bạo Kích x1.5",
        "food_gac_desc": "Xôi Gấc: Hồi phục +10 Năng Lượng Chiến Đấu",
        "hint_msg": "Gợi ý: Hãy thử tráo cặp ngọc phát sáng!",
        "enemy_intent_attack": "Sắp tấn công!",
        "enemy_intent_rest": "Phòng thủ",
        "skill_locked_p1": "Gióng còn nhỏ, chưa thể dùng bảo vật!",
        "btn_open_board": "MỞ BÀN CỜ",
        "btn_view_battle": "PHÓNG TO",
        "strip_title": "CHIẾN TRƯỜNG",
        "story_header_fmt": "HUYỀN THOẠI CỔ TÍCH VIỆT  •  CẢNH {num:02d}/{total:02d}",
        "story_placeholder_fmt": "[ Tranh Minh Họa {num:02d} ]",
        "story_next": "TIẾP TỤC",
        "story_skip": "BỎ QUA",
        "tut_prev": "TRƯỚC",
        "tut_skip": "BỎ QUA",
        "tut_next": "TIẾP THEO",
        "tut_start": "VÀO TRẬN!",
        "tut_step_fmt": "BƯỚC {step} / {max}",
        "sync_online": "Đã kết nối",
        "sync_offline": "Ngoại tuyến",
        "sync_pending": "Chờ đồng bộ",
        "syncing": "Đang đồng bộ...",
        "sync_failed": "Đồng bộ thất bại",
        "synced": "Đã đồng bộ",
        "sync_badge_synced": "ĐÃ ĐỒNG BỘ",
        "sync_badge_pending": "CHỜ ĐỒNG BỘ",
        "sync_badge_local": "CỤC BỘ",
        "sync_badge_failed": "LỖI ĐỒNG BỘ",
        "sync_badge_syncing": "ĐANG ĐỒNG BỘ",
        "sync_bar_failed": "Đồng Bộ Cloud: {failed} chờ thử lại | Lưu cục bộ SQLite",
        "sync_bar_pending": "Đồng Bộ Cloud: {pending} ván chờ đồng bộ | {synced} đã lên Cloud",
        "sync_bar_clean": "VIETTALES | Đồng Bộ Cloud Lai ({synced} đã đồng bộ)",
        "sync_cloud_status_fmt": "Cloud ({synced} OK / {pending} chờ)",
        "btn_sync_now": "ĐỒNG BỘ CLOUD",
        "auto_slide_label": "Điện Ảnh (Slide)",
        "auto_slide_on": "BẬT",
        "auto_slide_off": "TẮT",
        "svc_disabled_fmt": "[{svc}] Đang bị vô hiệu hóa / không thể truy cập!",
        "svc_offline_badge_fmt": "DỊCH VỤ TẮT: {svcs}",
        "syncing_cloud_toast": "Đang đồng bộ dữ liệu lên Cloud...",
        "no_active_run_toast": "Không có màn chơi nào để tiếp tục!",
        "restore_failed_toast": "Không thể khôi phục màn chơi!",
        "hint_cooldown_fmt": "Hãy tự suy nghĩ thêm {sec}s nhé!",
        "wait_turn_toast": "Chờ lượt của bạn rồi hãy mở bàn cờ!",
        "hint_shown_toast": "Gợi ý nước đi khả dụng!",
        "deadlock_toast": "Bàn cờ không còn nước đi, chuẩn bị đổi thế!",
        "p1_target_toast": "Giai đoạn 1: Gom đủ 3,600 điểm để Vươn Vai!",
        "no_relic_ready_toast": "Chưa có bảo vật nào tích đủ khúc năng lượng!",
        "p1_relic_locked_toast": "Bảo vật sẽ kích hoạt khi Gióng xuất trận đánh giặc!",
        "relic_selected_fmt": "Đã chọn {name} ({curr}/{req} khúc). Tráo hoặc kích nổ để tích đủ {req} khúc!",
        "dmg_relic_fmt": "-{dmg} THẦN BINH!",
        "score_gain_fmt": "+{score} ĐIỂM",
        "board_reshuffle_toast": "BÀN CỜ ĐỔI THẾ!",
        "invalid_move_toast": "Nước đi không hợp lệ!",
        "dmg_attack_fmt": "-{dmg} SÁT THƯƠNG!",
        "parry_reflect_fmt": "PHẢN KÍCH! -{dmg}",
        "dmg_hp_fmt": "-{dmg} MÁU",
        "gain_shield_fmt": "+{shield} GIÁP",
        "sudden_death_decay_fmt": "QUYẾT TỬ: -{dmg} HP",
        "status_p1_resume": "Giai đoạn 1: Hãy gom đủ lương thảo để nuôi Gióng lớn!",
        "status_p2_resume": "Giai đoạn 2: Đấu giặc Ân! Tráo ngọc để tấn công!",
        "status_p3_resume": "Giai đoạn 3: Đại tướng cuồng nộ! Sinh tồn đến cuối!",
        "intent_reflected": "BỊ PHẢN",
        "intent_snipe_fmt": "BẮN {dmg} -{drain}NL",
        "intent_pierce_fmt": "ĐÂM {dmg}",
        "intent_guard_fmt": "HỒI +{heal}",
        "intent_melee_fmt": "CẬN {dmg}",
        "intent_slash_fmt": "CHÉM {dmg}",
        "intent_enrage_fmt": "CUỒNG NỘ {dmg}",
        "enemy_names": {
            "ARCHER": "Lính Cung",
            "SPEARMAN": "Lính Giáo",
            "SHIELDMAN": "Lính Khiên",
            "GENERAL": "Tướng Giặc Ân",
            "GENERAL_P3": "Đại Tướng Giặc Ân (Khổng Lồ)",
        },
        "food_names": {
            "RICE": "Cơm Cà",
            "BANH_CHUNG": "Bánh Chưng",
            "CANH_CA": "Canh Cà",
            "MEAT": "Thịt Lợn",
            "XOI_GAC": "Xôi Gấc",
        },
        "equip_names": {
            "IRON_ROD": "Roi Sắt",
            "IRON_HORSE": "Ngựa Sắt",
            "IRON_ARMOR": "Áo Giáp",
            "BAMBOO": "Bụi Tre",
        },
        "codex_foods": [
            ("Cơm Cà", "GĐ 1: Nuôi Gióng +18 HP & +6 Sức Công", "GĐ 2-3: Hồi phục +8 Năng Lượng mỗi match"),
            ("Bánh Chưng", "GĐ 1: Nuôi Gióng +25 Giáp & +4% Hồi Máu", "GĐ 2-3: Tạo +25 Giáp Ảo bảo hộ trước đòn giặc"),
            ("Canh Cà", "GĐ 1: +130 Điểm Nuôi Lớn Nhanh", "GĐ 2-3: Hồi trực tiếp +6% Máu Tối Đa"),
            ("Thịt Lợn", "GĐ 1: +10% Bạo Kích & +12 Sinh Lực", "GĐ 2-3: Đòn đánh tiếp theo chắc chắn Bạo Kích (x1.75)"),
            ("Xôi Gấc", "GĐ 1: +180 Điểm Nuôi Tinh Hoa", "GĐ 2-3: Gây sát thương trực tiếp (Khắc Mộc +25%)"),
        ],
    },
    "en": {
        "window_caption": "VIETTALES: Discover the Magic of Vietnamese Folklore - Act 1: Saint Giong",
        "app_title": "VIETTALES",
        "app_tagline": "Discover the Magic of Vietnamese Folklore",
        "act_select_title": "VIETTALES - SELECT FOLKLORE ACT",
        "act1_title": "Act 1: Saint Giong - Becoming a Hero",
        "act1_desc": "Raise Giong, forge iron relics, and defeat the An invaders.",
        "act_unlocked_tag": "[ UNLOCKED - READY TO PLAY ]",
        "act2_title": "Act 2: Thach Sanh - Ogre Slayer & Magic Lute",
        "act2_desc": "Draw the golden bow against the Ogre and play the lute of peace.",
        "act3_title": "Act 3: Tam Cam - Royal Golden Persimmon",
        "act3_desc": "Rise as the Golden Oriole and reclaim the royal throne.",
        "act4_title": "Act 4: Son Tinh & Thuy Tinh - Clash of the Flood",
        "act4_desc": "Raise Mount Tan Vien against the raging Flood God.",
        "act_coming_soon_tag": "[ COMING SOON ]",
        "confirm_start_title": "CONFIRM EXPEDITION",
        "confirm_start_msg": "Are you ready to enter the legend of Act 1?",
        "confirm_start_sub": "3 Phases: Growth -> Battlefield -> Final Stand",
        "btn_new_run": "NEW RUN",
        "btn_continue": "CONTINUE",
        "btn_history": "RUN HISTORY",
        "btn_settings": "SETTINGS",
        "btn_quit": "QUIT",
        "btn_back": "BACK TO MAIN MENU",
        "btn_confirm": "LET'S GO!",
        "btn_cancel": "CANCEL",
        "btn_bag": "Bag",
        "btn_skill": "Skill",
        "btn_pause": "Pause",
        "btn_pause_upper": "PAUSE",
        "btn_hint_upper": "HINT",
        "btn_select_relic": "SELECT RELIC",
        "btn_strike": "STRIKE!",
        "btn_save_close": "SAVE & CLOSE",
        "btn_retry": "PLAY AGAIN",
        "btn_menu": "MAIN MENU",
        "btn_resume": "RESUME",
        "btn_tutorial_replay": "VIEW TUTORIAL",
        "btn_next": "NEXT",
        "btn_start_combat": "START FIGHT!",
        "btn_prev_page": "PREV",
        "btn_next_page": "NEXT",
        "btn_close": "CLOSE",
        "phase1_name": "Growth Phase",
        "phase2_name": "Combat Phase",
        "phase3_name": "Survival Phase",
        "phase1_sub": "Phase 1: Village",
        "phase2_sub": "Phase 2: Soc Son",
        "phase3_sub": "Phase 3: Final Clash",
        "turn_left": "Turns left:",
        "round_fmt": "Turn {cur}/{max}",
        "score": "Score:",
        "score_fmt": "Score {score:,}",
        "energy": "Energy:",
        "hp": "HP:",
        "shield": "Shield",
        "hero_name": "Giong",
        "shield_badge_fmt": "SHIELD: {shield}",
        "parry_badge": "PARRY",
        "stun_badge": "STUN",
        "stun_boss_badge": "* STUNNED *",
        "stun_small_badge": "* STUN",
        "shield_broken_badge": "SHIELD BROKEN",
        "boss_enraged_title": "AN WARLORD GENERAL (ENRAGED)",
        "growth_pct_fmt": "Growth {pct}%",
        "battle_pct_fmt": "Battle Progress {pct}%",
        "survival_left_fmt": "Survive: {left} turns",
        "hint_p1": "Match folk foods to raise Giong!",
        "hint_p2": "Use relics & combos vs invaders!",
        "hint_p3": "Enraged Warlord! Defeat the Boss!",
        "march_default": "SAINT GIONG MARCHES ACROSS THE MOUNTAINS!",
        "march_start": "MARCHING FORWARD!",
        "enemy_turn_banner": "[!] ENEMY COUNTERATTACK TURN!",
        "player_turn_banner_fmt": " YOUR TURN (TURN {cur}/{max})",
        "player_turn_tip": "YOUR TURN: Hover enemies for Intents | Click ? for Codex",
        "board_locked_banner": "[LOCKED] ENEMY TURN...",
        "sudden_death_banner": "SUDDEN DEATH: -15% HP PER TURN!",
        "broken_rod_label": "BROKEN ROD",
        "cast_prefix_fmt": "CAST: {name}!",
        "btn_stretch_battle": "RISE & MARCH TO WAR!",
        "btn_grow_giong": "NOURISH GIONG",
        "btn_gather_tokens": "GATHER TOKENS",
        "phase3_cutscene_l1": "BOSS ULTIMATE: FURIOUS BLADE STORM - SHATTERING THE BOARD!",
        "phase3_cutscene_l2": "IRON ROD BROKEN! SAINT GIONG UPROOTS SACRED BAMBOO!",
        "crit_dmg_fmt": "-{dmg} CRIT!",
        "reshuffle_msg": "BOARD RESHUFFLED!",
        "exhausted_msg": "EXHAUSTED! Match food to recover energy!",
        "victory_title": "GLORIOUS VICTORY!",
        "victory_desc": "Saint Giong vanquished the invaders and ascended to heaven!",
        "game_over_title": "DEFEAT",
        "game_over_desc": "Saint Giong fell in battle against overwhelming forces.",
        "stat_total_score_fmt": "Total Score: {score:,}",
        "stat_phase_reached_fmt": "Phase Reached: Phase {phase}",
        "stat_rounds_survived_fmt": "Turns Survived: {rounds} turns",
        "stat_saved_sqlite": "",
        "settings_title": "SYSTEM SETTINGS",
        "settings_pause_title": "SETTINGS & PAUSE",
        "bgm_label": "Music (BGM):",
        "sfx_label": "Sound Effects (SFX):",
        "lang_label": "Language:",
        "history_title": "RUN HISTORY (SQLITE)",
        "history_empty": "No battle runs recorded yet.",
        "history_result_fmt": "RESULT: {result}",
        "result_win": "VICTORY",
        "result_lose": "DEFEAT",
        "result_in_progress": "IN PROGRESS",
        "result_abandoned": "ABANDONED",
        "history_stats_fmt": "Score: {score:,} | Phase {phase} | Survived: {rounds} turns",
        "history_time_fmt": "Played at: {time}",
        "history_active_tag": "[ ACTIVE CHECKPOINT - CLICK CONTINUE ]",
        "history_page_fmt": "Page {page}/{total}",
        "valid_hash": "[SHA-256 VALID]",
        "invalid_hash": "[TAMPERED DATA]",
        "food_codex_title": "TACTICAL CODEX & FOLKLORE GUIDE",
        "codex_tab_food": "1. FOLK FOODS",
        "codex_tab_intent": "2. ENEMY INTENTS",
        "codex_close_tip": "[ CLICK HERE OR ? BUTTON TO CLOSE ]",
        "food_rice_desc": "Rice: Increases Max HP & Base Attack Power",
        "food_chung_desc": "Chung Cake: Forges solid Shield to block strikes",
        "food_canh_desc": "Eggplant Soup: Restores HP during combat (Phase 2-3)",
        "food_meat_desc": "Meat: Increases Critical Strike Chance (x1.5 DMG)",
        "food_gac_desc": "Gac Rice: Restores +10 Combat Energy",
        "hint_msg": "Hint: Try swapping the glowing pair!",
        "enemy_intent_attack": "Incoming Attack!",
        "enemy_intent_rest": "Defending",
        "skill_locked_p1": "Giong is too young to wield weapons!",
        "btn_open_board": "OPEN BOARD",
        "btn_view_battle": "ENLARGE",
        "strip_title": "BATTLEFIELD",
        "story_header_fmt": "VIETNAMESE FOLKLORE  •  SCENE {num:02d}/{total:02d}",
        "story_placeholder_fmt": "[ Illustration {num:02d} ]",
        "story_next": "NEXT",
        "story_skip": "SKIP",
        "tut_prev": "PREV",
        "tut_skip": "SKIP",
        "tut_next": "NEXT",
        "tut_start": "TO BATTLE!",
        "tut_step_fmt": "STEP {step} / {max}",
        "sync_online": "Connected",
        "sync_offline": "Offline",
        "sync_pending": "Pending sync",
        "syncing": "Syncing...",
        "sync_failed": "Sync failed",
        "synced": "Synced",
        "sync_badge_synced": "SYNCED",
        "sync_badge_pending": "PENDING",
        "sync_badge_local": "LOCAL",
        "sync_badge_failed": "FAILED",
        "sync_badge_syncing": "SYNCING",
        "sync_bar_failed": "Cloud Sync: {failed} retry queued | Offline-First SQLite",
        "sync_bar_pending": "Cloud Sync: {pending} pending | {synced} synced to Cloud",
        "sync_bar_clean": "VIETTALES | Hybrid Cloud Sync ({synced} synced)",
        "sync_cloud_status_fmt": "Cloud ({synced} OK / {pending} wait)",
        "btn_sync_now": "SYNC CLOUD",
        "auto_slide_label": "Cinematic Slide",
        "auto_slide_on": "ON",
        "auto_slide_off": "OFF",
        "svc_disabled_fmt": "[{svc}] Disabled / Unavailable!",
        "svc_offline_badge_fmt": "OFFLINE SVC: {svcs}",
        "syncing_cloud_toast": "Syncing battle records to Cloud...",
        "no_active_run_toast": "No saved run available to continue!",
        "restore_failed_toast": "Failed to restore saved run!",
        "hint_cooldown_fmt": "Think for {sec}s more before requesting a hint!",
        "wait_turn_toast": "Wait for your turn to open the board!",
        "hint_shown_toast": "Highlighting best available move!",
        "deadlock_toast": "No valid moves left, preparing reshuffle!",
        "p1_target_toast": "Phase 1: Gather 3,600 points to Rise to War!",
        "no_relic_ready_toast": "No relic has enough energy pips yet!",
        "p1_relic_locked_toast": "Relics unlock once Giong enters the battlefield!",
        "relic_selected_fmt": "Selected {name} ({curr}/{req} pips). Match or trigger it to reach {req} pips!",
        "dmg_relic_fmt": "-{dmg} RELIC!",
        "score_gain_fmt": "+{score} PTS",
        "board_reshuffle_toast": "BOARD RESHUFFLED!",
        "invalid_move_toast": "Invalid move!",
        "dmg_attack_fmt": "-{dmg} DMG!",
        "parry_reflect_fmt": "PARRY! -{dmg}",
        "dmg_hp_fmt": "-{dmg} HP",
        "gain_shield_fmt": "+{shield} SHIELD",
        "sudden_death_decay_fmt": "SUDDEN DEATH: -{dmg} HP",
        "status_p1_resume": "Phase 1: Gather enough food provisions to raise Giong!",
        "status_p2_resume": "Phase 2: Fight the An invaders! Match tiles to strike!",
        "status_p3_resume": "Phase 3: Enraged Warlord! Survive and defeat the Boss!",
        "intent_reflected": "PARRIED",
        "intent_snipe_fmt": "SNIPE {dmg} -{drain}EN",
        "intent_pierce_fmt": "THRUST {dmg}",
        "intent_guard_fmt": "HEAL +{heal}",
        "intent_melee_fmt": "MELEE {dmg}",
        "intent_slash_fmt": "SLASH {dmg}",
        "intent_enrage_fmt": "RAGE {dmg}",
        "enemy_names": {
            "ARCHER": "An Archer",
            "SPEARMAN": "An Spearman",
            "SHIELDMAN": "An Shieldbearer",
            "GENERAL": "An General",
            "GENERAL_P3": "Colossal An Warlord",
        },
        "food_names": {
            "RICE": "White Rice",
            "BANH_CHUNG": "Chung Cake",
            "CANH_CA": "Eggplant Soup",
            "MEAT": "Pork Meat",
            "XOI_GAC": "Gac Sticky Rice",
        },
        "equip_names": {
            "IRON_ROD": "Iron Rod",
            "IRON_HORSE": "Iron Horse",
            "IRON_ARMOR": "Iron Armor",
            "BAMBOO": "Bamboo",
        },
        "codex_foods": [
            ("White Rice", "P1: Grows Giong +18 HP & +6 Attack Power", "P2-3: Restores +8 Energy per match"),
            ("Chung Cake", "P1: Grants +25 Shield & +4% Max HP Heal", "P2-3: Forges +25 Shield to absorb strikes"),
            ("Eggplant Soup", "P1: +130 Fast Growth Points", "P2-3: Directly heals +6% of Max HP"),
            ("Pork Meat", "P1: +10% Crit Chance & +12 HP", "P2-3: Guarantees Critical Strike (x1.75) next"),
            ("Gac Sticky Rice", "P1: +180 Essence Growth Points", "P2-3: Direct Fire Damage (+25% vs Wood)"),
        ],
    }
}


def get_i18n(lang: str = "vi") -> Dict[str, Any]:
    """Return the localization dictionary for the active language ('vi' or 'en')."""
    return I18N.get(lang, I18N["vi"])


def localize_enemy_name(enemy_type_val: str, is_phase3_boss: bool = False, lang: str = "vi") -> str:
    """Return the localized display name for an enemy type."""
    t = get_i18n(lang)
    names = t["enemy_names"]
    if enemy_type_val == "GENERAL" and is_phase3_boss:
        return names["GENERAL_P3"]
    return names.get(enemy_type_val, enemy_type_val)


def localize_equipment_name(kind: Any, lang: str = "vi") -> str:
    """Return the localized display name for an EquipmentKind or string value."""
    key = kind.value if isinstance(kind, EquipmentKind) else str(kind)
    return get_i18n(lang)["equip_names"].get(key, key)


def localize_food_name(kind: Any, lang: str = "vi") -> str:
    """Return the localized display name for a FoodKind or string value."""
    key = kind.value if isinstance(kind, FoodKind) else str(kind)
    return get_i18n(lang)["food_names"].get(key, key)