# -*- coding: utf-8 -*-
"""
MVC Presentation Layer: UI Components & Asset Manager
Manages GIF animation loading (Baby Giong eating rice, Stretching transformation, Warrior riding steed,
Fallen enemies, Rainbow cloud ascent), volume-adjustable SFX audio,
and Dong Son Bronze Frame buttons following the Dong Son color palette.
"""

import os
import threading
import pygame
from PIL import Image
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    np = None
    HAS_NUMPY = False
from typing import Dict, List, Tuple, Optional, Callable
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import (
    COLOR_BRONZE_DARK, COLOR_BRONZE_LIGHT, COLOR_GOLD_RICE,
    COLOR_AMBER_ORANGE, COLOR_BAMBOO_GREEN, COLOR_RED_GAC,
    COLOR_SLATE_DARK, COLOR_CREAM_WHITE, COLOR_WOOD_DARK,
    FoodKind, EquipmentKind, QUALITY_COLORS
)

class CrispFont:
    """
    100% pygame.font.Font-compatible wrapper keeping Times New Roman text and numbers crisp,
    well-weighted, and high-contrast against dark backgrounds / color bars at all small sizes.
    """
    def __init__(self, font: pygame.font.Font, orig_size: int, add_shadow: bool = True):
        self._font = font
        self._orig_size = orig_size
        self._add_shadow = add_shadow
        self._render_cache: Dict[Tuple, pygame.Surface] = {}

    def _pad(self) -> int:
        return 1 if self._add_shadow else 0

    def size(self, text: str) -> Tuple[int, int]:
        w, h = self._font.size(text)
        p = self._pad()
        return (w + p, h + p)

    def get_linesize(self) -> int:
        return self._font.get_linesize()

    def get_height(self) -> int:
        return self._font.get_height()

    def get_ascent(self) -> int:
        return self._font.get_ascent()

    def get_descent(self) -> int:
        return self._font.get_descent()

    def render(self, text: str, antialias: bool, color, background=None) -> pygame.Surface:
        col_rgb = tuple(color[:3]) if hasattr(color, "__len__") else (255, 255, 255)
        lum = 0.299 * col_rgb[0] + 0.587 * col_rgb[1] + 0.114 * col_rgb[2]
        use_shadow = self._add_shadow and (background is None) and (lum > 85.0)
        bg_key = tuple(background[:3]) if (background is not None and hasattr(background, "__len__")) else None
        cache_key = (text, bool(antialias), col_rgb, bg_key, use_shadow)

        cached = self._render_cache.get(cache_key)
        if cached is not None:
            return cached.copy()

        if not use_shadow:
            surf = self._font.render(text, True, col_rgb) if background is None else self._font.render(text, True, col_rgb, background)
        else:
            fg = self._font.render(text, True, col_rgb)
            sh = self._font.render(text, True, (10, 8, 6))
            w, h = fg.get_size()
            surf = pygame.Surface((w + 1, h + 1), pygame.SRCALPHA)
            surf.blit(sh, (1, 1))
            surf.blit(fg, (0, 0))

        if len(self._render_cache) >= 512:
            self._render_cache.clear()
        self._render_cache[cache_key] = surf
        return surf.copy()


class FontManager:
    _fonts: Dict[int, CrispFont] = {}
    _raw_fonts: Dict[int, pygame.font.Font] = {}
    _outlined_cache: Dict[Tuple, pygame.Surface] = {}
    _font_path: Optional[str] = None
    _font_bold_path: Optional[str] = None
    _font_family: str = "Times New Roman"
    _initialized: bool = False

    @classmethod
    def reset_cache(cls):
        cls._fonts.clear()
        cls._raw_fonts.clear()
        cls._outlined_cache.clear()
        cls._font_path = None
        cls._font_bold_path = None
        cls._initialized = False

    @classmethod
    def get_font_family(cls) -> str:
        cls._init_paths()
        return cls._font_family

    @classmethod
    def _init_paths(cls):
        if cls._initialized:
            return
        cls._initialized = True
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        fonts_dir = os.path.join(base_dir, "assets", "fonts")

        # Strictly prioritize Times New Roman (applied consistently for both text and numbers)
        regular_candidates = [
            os.path.join(fonts_dir, "TimesNewRoman.ttf"),
            os.path.join(fonts_dir, "times.ttf"),
            r"C:\Windows\Fonts\times.ttf",
        ]
        bold_candidates = [
            os.path.join(fonts_dir, "TimesNewRoman-Bold.ttf"),
            os.path.join(fonts_dir, "timesbd.ttf"),
            r"C:\Windows\Fonts\timesbd.ttf",
        ]

        cls._font_path = next((p for p in regular_candidates if os.path.exists(p)), None)
        cls._font_bold_path = next((p for p in bold_candidates if os.path.exists(p)), None)
        if cls._font_path or cls._font_bold_path:
            cls._font_family = "Times New Roman"
            return

        # Final fallback if Times New Roman files are not found on disk
        f_regular = os.path.join(fonts_dir, "DejaVuSans.ttf")
        f_bold = os.path.join(fonts_dir, "DejaVuSans-Bold.ttf")
        if os.path.exists(f_regular):
            cls._font_path = f_regular
        if os.path.exists(f_bold):
            cls._font_bold_path = f_bold

    @classmethod
    def _compute_render_spec(cls, size: int, bold: bool) -> Tuple[int, bool]:
        """
        Optical compensation for Times New Roman (which has smaller x-height and thinner strokes than sans-serif):
        - Small sizes <= 11: auto-apply Bold + minimum floor 11px (or 10px for micro labels) to prevent broken strokes.
        - Medium & large sizes >= 12: compensate +2px for crisp, legible Vietnamese diacritics and digits.
        """
        if cls._font_family != "Times New Roman":
            return size, bold
        if size <= 8:
            return 10, True
        if size <= 11:
            return max(11, size + 2), True
        return size + 2, bold

    @classmethod
    def _get_raw_font(cls, size: int = 14, bold: bool = False) -> pygame.font.Font:
        cls._init_paths()
        render_size, use_bold = cls._compute_render_spec(size, bold)
        key = render_size * 10 + (1 if use_bold else 0)
        if key not in cls._raw_fonts:
            target_path = cls._font_bold_path if (use_bold and cls._font_bold_path) else cls._font_path
            if target_path and os.path.exists(target_path):
                try:
                    cls._raw_fonts[key] = pygame.font.Font(target_path, render_size)
                    return cls._raw_fonts[key]
                except Exception:
                    pass
            preferred = ['timesnewroman', 'times', 'liberationserif', 'dejavuserif']
            sys_fonts = pygame.font.get_fonts()
            chosen = next((f for f in preferred if f in sys_fonts), None)
            cls._raw_fonts[key] = pygame.font.SysFont(chosen, render_size, bold=use_bold)
        return cls._raw_fonts[key]

    @classmethod
    def get_font(cls, size: int = 14, bold: bool = False) -> CrispFont:
        cls._init_paths()
        key = size * 10 + (1 if bold else 0)
        if key not in cls._fonts:
            raw = cls._get_raw_font(size, bold=bold)
            cls._fonts[key] = CrispFont(raw, orig_size=size, add_shadow=True)
        return cls._fonts[key]

    @classmethod
    def render_outlined(
        cls,
        text: str,
        size: int = 11,
        color: Tuple[int, int, int] = COLOR_CREAM_WHITE,
        bold: bool = True,
        outline_color: Tuple[int, int, int] = (10, 8, 6),
        outline_px: int = 1
    ) -> pygame.Surface:
        """Render Times New Roman text/numbers with a crisp 1px dark outline (for HP bars, scores, HUD)."""
        col_rgb = tuple(color[:3])
        out_rgb = tuple(outline_color[:3])
        cache_key = (text, size, col_rgb, bool(bold), out_rgb, int(outline_px))
        cached = cls._outlined_cache.get(cache_key)
        if cached is not None:
            return cached.copy()

        raw = cls._get_raw_font(size, bold=bold)
        fg = raw.render(text, True, col_rgb)
        out = raw.render(text, True, out_rgb)
        w, h = fg.get_size()
        p = max(1, int(outline_px))
        surf = pygame.Surface((w + p * 2, h + p * 2), pygame.SRCALPHA)
        for dx, dy in ((-p, 0), (p, 0), (0, -p), (0, p), (p, p)):
            surf.blit(out, (p + dx, p + dy))
        surf.blit(fg, (p, p))

        if len(cls._outlined_cache) >= 512:
            cls._outlined_cache.clear()
        cls._outlined_cache[cache_key] = surf
        return surf.copy()


def draw_symmetric_frame(
    surface: pygame.Surface,
    rect: pygame.Rect,
    bg_color: Tuple[int, int, int],
    border_color: Tuple[int, int, int],
    border_width: int = 2,
    radius: int = 18
) -> None:
    """
    Draw a diagonally symmetric description frame:
    - Top edge: Square (left) - Round (right)
    - Bottom edge: Round (left) - Square (right)
    """
    corners = dict(
        border_radius=0,
        border_top_left_radius=0,
        border_top_right_radius=radius,
        border_bottom_left_radius=radius,
        border_bottom_right_radius=0,
    )
    pygame.draw.rect(surface, bg_color, rect, **corners)
    pygame.draw.rect(surface, border_color, rect, width=border_width, **corners)

class AssetManager:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(AssetManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, base_dir: Optional[str] = None):
        if getattr(self, '_initialized', False):
            return
        if base_dir is None:
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        self.base_dir = base_dir
        self.items_dir = os.path.join(base_dir, "assets", "items")
        self.chars_dir = os.path.join(base_dir, "assets", "characters")
        self.sfx_dir = os.path.join(base_dir, "assets", "sfx")

        self.gif_frames: Dict[str, List[pygame.Surface]] = {}
        self.bg_frames: Dict[int, List[pygame.Surface]] = {}
        self._bg_scaled_cache: Dict[Tuple[int, int, int], List[pygame.Surface]] = {}
        self._folder_cache: Dict[str, Dict[str, str]] = {}
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self.sfx_volume: float = 1.0
        self.bgm_volume: float = 0.8
        self.frame_ticker: int = 0

        # 1. Load SFX audio immediately (< 0.03s)
        self._load_sounds()

        # 2. Launch background thread to preload all battle assets
        # Ensures the Menu screen and buttons appear IMMEDIATELY (< 0.5s) when the player clicks Run!
        self._load_thread = threading.Thread(target=self._load_all_assets, daemon=True)
        self._load_thread.start()
        self._initialized = True

    def ensure_battle_assets_loaded(self):
        """Ensure battle assets finish loading before entering combat."""
        if hasattr(self, '_load_thread') and self._load_thread.is_alive():
            self._load_thread.join()

    def _load_sounds(self):
        """Load SFX audio rapidly."""
        if pygame.mixer.get_init():
            sfx_names = ['sound_drum_tap', 'sound_match_pop', 'sound_slash', 'sound_fire', 'sound_bamboo', 'sound_win', 'sound_lose']
            for sname in sfx_names:
                wav_path = os.path.join(self.sfx_dir, f"{sname}.wav")
                if os.path.exists(wav_path):
                    try:
                        snd = pygame.mixer.Sound(wav_path)
                        snd.set_volume(self.sfx_volume)
                        self.sounds[sname] = snd
                    except Exception:
                        pass

    def _find_asset_file(self, folder: str, candidates: List[str]) -> Optional[str]:
        """Flexible file lookup: supports both numbered hashes and descriptive names, case-insensitive"""
        for c in candidates:
            p = os.path.join(folder, c)
            if os.path.exists(p):
                return p
        if os.path.exists(folder):
            if folder not in self._folder_cache:
                self._folder_cache[folder] = {f.lower(): f for f in os.listdir(folder)}
            existing = self._folder_cache[folder]
            for c in candidates:
                if c.lower() in existing:
                    return os.path.join(folder, existing[c.lower()])
        return None

    def _load_gif(
        self,
        file_path: str,
        target_size: Tuple[int, int] = (40, 40),
        flip_x: bool = False,
        autocrop: bool = True,
        remove_white_bg: bool = True
    ) -> List[pygame.Surface]:
        if not os.path.exists(file_path):
            return []
        frames = []
        try:
            im = Image.open(file_path)
            raw_frames = []
            n_frames = getattr(im, 'n_frames', 1)
            step = 2 if n_frames > 12 else 1
            for frame_idx in range(0, n_frames, step):
                im.seek(frame_idx)
                frame = im.convert('RGBA')

                # Crop noisy edge artifact (glitch scanline at x=2) of Ultra_Thanh Giong
                if "Ultra_Thanh Giong.gif" in file_path:
                    frame = frame.crop((6, 0, frame.size[0] - 6, frame.size[1]))

                # Auto-remove white background (RGB >= 240) to transparent (supports both Numpy and Pure-Pillow on Android APK)
                if remove_white_bg:
                    if HAS_NUMPY:
                        arr = np.array(frame)
                        if arr.ndim == 3 and arr.shape[2] == 4:
                            mask = (arr[:, :, 0] >= 240) & (arr[:, :, 1] >= 240) & (arr[:, :, 2] >= 240)
                            arr[mask, 3] = 0
                            frame = Image.fromarray(arr)
                    else:
                        datas = frame.getdata()
                        frame.putdata([
                            (r, g, b, 0) if (r >= 240 and g >= 240 and b >= 240) else (r, g, b, a)
                            for (r, g, b, a) in datas
                        ])
                raw_frames.append(frame)

            # Auto-crop excess transparent borders so characters display clearly at proper scale
            if autocrop and raw_frames:
                boxes = [f.getchannel("A").getbbox() for f in raw_frames]
                boxes = [b for b in boxes if b]
                if boxes:
                    crop = (min(b[0] for b in boxes), min(b[1] for b in boxes),
                            max(b[2] for b in boxes), max(b[3] for b in boxes))
                    raw_frames = [f.crop(crop) for f in raw_frames]

            for frame in raw_frames:
                iw, ih = frame.size
                if iw > 0 and ih > 0:
                    k = min(target_size[0] / iw, target_size[1] / ih)
                    scaled_w = max(1, int(iw * k))
                    scaled_h = max(1, int(ih * k))
                else:
                    scaled_w, scaled_h = target_size

                data = frame.tobytes()
                surf = pygame.image.fromstring(data, frame.size, 'RGBA')
                surf_scaled = pygame.transform.smoothscale(surf, (scaled_w, scaled_h))
                if flip_x:
                    surf_scaled = pygame.transform.flip(surf_scaled, True, False)
                frames.append(surf_scaled)
        except Exception as e:
            print(f"[AssetManager] Lỗi nạp GIF {file_path}: {e}")
        return frames

    def _load_gif_cropped(self, file_path: str, crop_box: Tuple[int, int, int, int], target_size: Tuple[int, int], flip_x: bool = False) -> List[pygame.Surface]:
        if not os.path.exists(file_path):
            return []
        frames = []
        try:
            im = Image.open(file_path)
            for frame_idx in range(getattr(im, 'n_frames', 1)):
                im.seek(frame_idx)
                frame = im.convert('RGBA')
                if crop_box:
                    frame = frame.crop(crop_box)
                if HAS_NUMPY:
                    arr = np.array(frame)
                    if arr.ndim == 3 and arr.shape[2] == 4:
                        mask = (arr[:, :, 0] >= 240) & (arr[:, :, 1] >= 240) & (arr[:, :, 2] >= 240)
                        arr[mask, 3] = 0
                        frame = Image.fromarray(arr)
                else:
                    datas = frame.getdata()
                    frame.putdata([
                        (r, g, b, 0) if (r >= 240 and g >= 240 and b >= 240) else (r, g, b, a)
                        for (r, g, b, a) in datas
                    ])
                data = frame.tobytes()
                surf = pygame.image.fromstring(data, frame.size, 'RGBA')
                surf_scaled = pygame.transform.smoothscale(surf, target_size)
                if flip_x:
                    surf_scaled = pygame.transform.flip(surf_scaled, True, False)
                frames.append(surf_scaled)
        except Exception:
            pass
        return frames

    def _load_all_assets(self):
        # 1. Load Food GIFs (5 completely independent, distinct types, no duplicates)
        food_file_map = {
            FoodKind.RICE: "com_ca.gif",
            FoodKind.BANH_CHUNG: "banh_chung.gif",
            FoodKind.CANH_CA: "canh_ca.gif",
            FoodKind.MEAT: "thit.gif",
            FoodKind.XOI_GAC: "xoi_gac.gif"
        }
        for kind, fname in food_file_map.items():
            fp = os.path.join(self.items_dir, fname)
            frames = self._load_gif(fp, (38, 38))
            if frames:
                self.gif_frames[f"FOOD_{kind.value}"] = frames

        # Load basic Treasure GIFs
        equip_file_map = {
            EquipmentKind.IRON_ROD: "roi_sat.gif",
            EquipmentKind.IRON_HORSE: "ngua_sat.gif",
            EquipmentKind.IRON_ARMOR: "ao_giap_sat.gif",
            EquipmentKind.BAMBOO: "bui_tre.gif"
        }
        for kind, fname in equip_file_map.items():
            fp = os.path.join(self.items_dir, fname)
            frames = self._load_gif(fp, (38, 38))
            if frames:
                self.gif_frames[f"EQUIP_{kind.value}"] = frames

        # Load Treasure GIFs across 5 Quality Tiers (White, Green, Blue, Orange, Rainbow)
        quality_suffixes = {1: "trang", 2: "luc", 3: "lam", 4: "cam", 5: "cau_vong"}
        for q, sfx in quality_suffixes.items():
            for eq, base_name in [
                (EquipmentKind.IRON_ROD, "roi_sat"),
                (EquipmentKind.IRON_HORSE, "ngua_sat"),
                (EquipmentKind.IRON_ARMOR, "ao_giap_sat")
            ]:
                fname = f"{base_name}_tile_{sfx}.gif"
                fp = os.path.join(self.items_dir, fname)
                frames = self._load_gif(fp, (38, 38))
                if frames:
                    self.gif_frames[f"EQUIP_{eq.value}_{q}"] = frames

        # 2. Load Thanh Giong story character GIFs per specification
        # Baby Giong eating rice (Phase 1)
        baby_cands = ["giong_an_com.gif", "Gióng Baby.gif", "Giong Baby.gif", "Idle_breathing-idle_south-west.gif"]
        baby_fp = self._find_asset_file(self.items_dir, baby_cands) or self._find_asset_file(self.chars_dir, baby_cands)
        if baby_fp:
            self.gif_frames["GIONG_BABY"] = self._load_gif(baby_fp, (76, 76), flip_x=True, autocrop=True)

        # Giong stretching and transforming into Warrior (Transition)
        transform_fp = self._find_asset_file(self.items_dir, ["giong_vuon_vai_bien_hinh.gif"])
        if transform_fp:
            self.gif_frames["GIONG_TRANSFORM"] = self._load_gif(transform_fp, (110, 110), flip_x=True, autocrop=True)

        # Giong walking along the straight path (Walking Animation)
        walk_cands = ["Idle_walk-2_south-east.gif", "walk.gif", "giong_walk.gif"]
        walk_fp = self._find_asset_file(self.chars_dir, walk_cands)
        if walk_fp:
            self.gif_frames["GIONG_WALK"] = self._load_gif(walk_fp, (90, 90), flip_x=False, autocrop=True)

        # Giong Phase 2: Warrior riding iron steed swinging IRON ROD fiercely (Sub_Thanh Giong.gif - pre-transparent background)
        sub_fp = self._find_asset_file(self.chars_dir, ["Sub_Thanh Giong.gif"])
        if sub_fp:
            self.gif_frames["GIONG_SUB"] = self._load_gif(sub_fp, (120, 105), flip_x=False, autocrop=True, remove_white_bg=False)

        # Giong Phase 3 & Heaven Ascent: Warrior wielding IVORY BAMBOO (Ultra_Thanh Giong.gif - after iron rod breaks)
        ultra_fp = self._find_asset_file(self.chars_dir, ["Ultra_Thanh Giong.gif"])
        if ultra_fp:
            self.gif_frames["GIONG_ULTRA"] = self._load_gif(ultra_fp, (115, 105), flip_x=False, autocrop=True, remove_white_bg=True)

        # Fallback GIONG_ADULT
        self.gif_frames["GIONG_ADULT"] = self.gif_frames.get("GIONG_SUB") or self.gif_frames.get("GIONG_ULTRA") or []

        # Five-colored auspicious cloud (Victory heaven ascent - keep fluffy white cloud body, do not remove white)
        cloud_fp = self._find_asset_file(self.items_dir, ["tuong_van_cloud.gif"])
        if cloud_fp:
            self.gif_frames["CLOUD_ASCEND"] = self._load_gif(
                cloud_fp, target_size=(180, 95), autocrop=True, remove_white_bg=False
            )

        # An invader troops by unit type:
        # PER DIRECTOR NOTE: An general and soldiers FACE TOWARD THE PLAYER (flip_x=False)
        # to look directly at the player down the straight sloped path!
        spear_cands = ["Spearmen.gif", "Spearman.gif", "fc7e99201207919.66707655f0bb6.gif", "linh_giao.gif", "Linh Giao.gif"]
        spear_fp = self._find_asset_file(self.chars_dir, spear_cands)
        if spear_fp:
            self.gif_frames["ENEMY_SPEAR"] = self._load_gif_cropped(
                spear_fp, crop_box=(320, 340, 910, 790), target_size=(38, 38), flip_x=False
            )

        shield_cands = ["Shield-bearers.gif", "Shield-bearer.gif", "Shield.gif", "97868c201207919.66707656ae8f5.gif", "linh_khien.gif", "Linh Khien.gif"]
        shield_fp = self._find_asset_file(self.chars_dir, shield_cands)
        if shield_fp:
            self.gif_frames["ENEMY_SHIELD"] = self._load_gif_cropped(
                shield_fp, crop_box=(350, 300, 920, 920), target_size=(36, 40), flip_x=False
            )

        archer_cands = ["Archer.gif", "Archers.gif", "f77696201207919.6670765362383.gif", "linh_cung.gif", "Linh Cung.gif", "cung_thu.gif", "Cung Thu.gif"]
        archer_fp = self._find_asset_file(self.chars_dir, archer_cands)
        if archer_fp:
            self.gif_frames["ENEMY_ARCHER"] = self._load_gif(
                archer_fp, target_size=(38, 38), flip_x=False, autocrop=True
            )

        # Scale Boss General to match Thanh Giong's size across Phases 2 and 3:
        boss_cands = ["Boss.gif", "f0b9d8201207919.66707657dc166.gif", "tuong_giac.gif", "Tuong Giac.gif", "General.gif"]
        boss_fp = self._find_asset_file(self.chars_dir, boss_cands) or self._find_asset_file(self.items_dir, ["tuong_giac_hit.gif"])
        if boss_fp:
            # Phase 2: An General commanding 3 soldiers facing the player
            b_frames = self._load_gif_cropped(
                boss_fp, crop_box=(230, 90, 640, 650), target_size=(84, 105), flip_x=False
            )
            self.gif_frames["ENEMY_BOSS_P2"] = b_frames
            # Phase 3: Enraged Grand General final duel (fast scale from b_frames instead of re-decoding)
            self.gif_frames["ENEMY_BOSS_P3"] = [pygame.transform.smoothscale(f, (92, 116)) for f in b_frames]
            self.gif_frames["ENEMY_BOSS"] = self.gif_frames["ENEMY_BOSS_P2"]

        # Enemy General facing the player head-on (Black Myth Wukong vertical perspective)
        boss_south_cands = ["Idle_breathing-idle_south.gif", "idle_south.gif", "Boss_South.gif"]
        boss_south_fp = self._find_asset_file(self.chars_dir, boss_south_cands) or self._find_asset_file(self.items_dir, boss_south_cands)
        if boss_south_fp:
            # 1. Far size at the end of the road (Phase 1 / Distant view)
            self.gif_frames["ENEMY_BOSS_SOUTH_FAR"] = self._load_gif(boss_south_fp, (48, 48), flip_x=False, autocrop=True)
            # 2. Mid-close commander size (Phase 2)
            self.gif_frames["ENEMY_BOSS_SOUTH"] = self._load_gif(boss_south_fp, (82, 82), flip_x=False, autocrop=True)
            # 3. Towering giant size (Phase 3 Enraged - Black Myth Wukong)
            self.gif_frames["ENEMY_BOSS_SOUTH_LOOMING"] = self._load_gif(boss_south_fp, (132, 132), flip_x=False, autocrop=True)

        # Fallen enemies
        death_cands = ["Fallen in battle.gif", "Fallen_in_battle.gif", "linh_giao_death.gif", "death.gif"]
        death_fp = self._find_asset_file(self.chars_dir, death_cands) or self._find_asset_file(self.items_dir, death_cands)
        if death_fp:
            self.gif_frames["ENEMY_DEATH"] = self._load_gif(death_fp, (38, 38), flip_x=True, autocrop=True)

        boss_death_fp = self._find_asset_file(self.items_dir, ["tuong_giac_death.gif", "boss_death.gif"])
        if boss_death_fp:
            self.gif_frames["BOSS_DEATH"] = self._load_gif(boss_death_fp, (88, 105), flip_x=True, autocrop=True)

        # 3. Load All Battle VFX (Visual Effects)
        vfx_map = {
            "FX_POP": ("match_pop.gif", (56, 56)),
            "FX_SLASH": ("hit_slash.gif", (84, 84)),
            "FX_HEAL": ("heal_plus.gif", (46, 70)),
            "FX_ROD": ("roi_sat_smash_3x3.gif", (130, 130)),
            "FX_ROD_BROKEN": ("roi_sat_broken_strike.gif", (130, 130)),
            "FX_FIRE": ("ngua_sat_fire_sweep.gif", (260, 44)),
            "FX_BAMBOO": ("bui_tre_cross_burst.gif", (140, 140)),
            "FX_SHIELD": ("ao_giap_shield_block.gif", (110, 110)),
            "FX_SHIELD_IDLE": ("ao_giap_shield_idle.gif", (110, 95)),
        }
        for vfx_key, (fname, sz) in vfx_map.items():
            fp = os.path.join(self.items_dir, fname)
            if os.path.exists(fp):
                self.gif_frames[vfx_key] = self._load_gif(fp, sz)

    def _ensure_background_loaded(self, phase: int):
        """Load animated background GIFs on demand (Lazy Loading per Phase) to optimize startup time."""
        if phase in self.bg_frames:
            return
        bg_files = {
            1: "background_village.gif",
            2: "background_battlefield.gif",
            3: "background_final.gif"
        }
        fname = bg_files.get(phase)
        if not fname:
            return
        p = os.path.join(self.base_dir, "assets", "backgrounds", fname)
        if os.path.exists(p):
            loaded = self._load_bg_gif(p)
            if loaded:
                self.bg_frames[phase] = loaded

    def _load_bg_gif(self, file_path: str) -> List[pygame.Surface]:
        if not os.path.exists(file_path):
            return []
        frames = []
        try:
            im = Image.open(file_path)
            n_frames = getattr(im, 'n_frames', 1)
            # Sample at most 15-20 frames to keep smooth motion while saving 70% decode time and RAM
            step = max(1, n_frames // 20)
            for f_idx in range(0, n_frames, step):
                im.seek(f_idx)
                frame = im.convert('RGB')
                data = frame.tobytes()
                surf = pygame.image.fromstring(data, frame.size, 'RGB')
                frames.append(surf)
        except Exception as e:
            print(f"[AssetManager] Lỗi nạp GIF nền {file_path}: {e}")
        return frames

    def update_ticker(self):
        self.frame_ticker += 1

    def set_sfx_volume(self, volume: float):
        self.sfx_volume = max(0.0, min(1.0, volume))
        for snd in self.sounds.values():
            snd.set_volume(self.sfx_volume)

    def set_bgm_volume(self, volume: float):
        self.bgm_volume = max(0.0, min(1.0, volume))
        if pygame.mixer.get_init():
            try:
                pygame.mixer.music.set_volume(self.bgm_volume)
            except Exception:
                pass

    def play_bgm(self, loop: bool = True):
        if not pygame.mixer.get_init():
            return
        candidates = ["bgm_battle.wav", "sound_drum_tap.wav"]
        for c in candidates:
            p = os.path.join(self.sfx_dir, c)
            if os.path.exists(p):
                try:
                    pygame.mixer.music.load(p)
                    pygame.mixer.music.set_volume(self.bgm_volume)
                    pygame.mixer.music.play(-1 if loop else 0)
                    break
                except Exception as e:
                    print(f"[AssetManager] Play BGM failed: {e}")

    def stop_bgm(self):
        if pygame.mixer.get_init():
            try:
                pygame.mixer.music.stop()
            except Exception:
                pass

    def play_sfx(self, sound_name: str):
        if sound_name in self.sounds:
            self.sounds[sound_name].set_volume(self.sfx_volume)
            self.sounds[sound_name].play()

    def get_tile_surface(self, category_name: str, kind_name: str, quality: int = 1) -> pygame.Surface:
        # 1. Try getting treasure matching quality tier first (silver, green, blue, orange, rainbow borders)
        q_key = f"{category_name}_{kind_name}_{quality}"
        if q_key in self.gif_frames and len(self.gif_frames[q_key]) > 0:
            frames = self.gif_frames[q_key]
            frame_idx = (self.frame_ticker // 8) % len(frames)
            return frames[frame_idx]

        # 2. Get base surface
        key = f"{category_name}_{kind_name}"
        if key in self.gif_frames and len(self.gif_frames[key]) > 0:
            frames = self.gif_frames[key]
            frame_idx = (self.frame_ticker // 8) % len(frames)
            return frames[frame_idx]

        surf = pygame.Surface((38, 38), pygame.SRCALPHA)
        color = QUALITY_COLORS.get(quality, (200, 200, 200))
        pygame.draw.rect(surf, color, (0, 0, 38, 38), border_radius=6)
        return surf

    def get_background_frame(self, phase: int, target_size: Tuple[int, int]) -> Optional[pygame.Surface]:
        self._ensure_background_loaded(phase)
        raw_list = self.bg_frames.get(phase)
        if not raw_list:
            return None
        
        tw, th = target_size
        cache_key = (phase, tw, th)
        if cache_key not in self._bg_scaled_cache:
            scaled_list = []
            for raw_surf in raw_list:
                rw, rh = raw_surf.get_size()
                target_ratio = tw / th
                raw_ratio = rw / rh
                if target_ratio > raw_ratio:
                    crop_h = int(rw / target_ratio)
                    crop_y = int((rh - crop_h) * 0.55)
                    crop_rect = pygame.Rect(0, max(0, min(rh - crop_h, crop_y)), rw, crop_h)
                    sub_surf = raw_surf.subsurface(crop_rect)
                    scaled = pygame.transform.smoothscale(sub_surf, (tw, th))
                else:
                    crop_w = int(rh * target_ratio)
                    crop_x = int((rw - crop_w) * 0.5)
                    crop_rect = pygame.Rect(max(0, min(rw - crop_w, crop_x)), 0, crop_w, rh)
                    sub_surf = raw_surf.subsurface(crop_rect)
                    scaled = pygame.transform.smoothscale(sub_surf, (tw, th))
                scaled_list.append(scaled)
            self._bg_scaled_cache[cache_key] = scaled_list

        cached = self._bg_scaled_cache[cache_key]
        if not cached:
            return None
        idx = (self.frame_ticker // 2) % len(cached)
        return cached[idx]

class Button:
    def __init__(
        self,
        rect: Tuple[int, int, int, int],
        text: str,
        on_click: Optional[Callable] = None,
        bg_color: Tuple[int, int, int] = COLOR_BRONZE_DARK,
        hover_color: Tuple[int, int, int] = COLOR_AMBER_ORANGE,
        text_color: Tuple[int, int, int] = COLOR_CREAM_WHITE,
        font_size: int = 14,
        border_radius: int = 6,
        sfx_name: str = "sound_drum_tap",
        enabled: bool = True
    ):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.on_click = on_click
        self.bg_color = bg_color
        self.hover_color = hover_color
        self.text_color = text_color
        self.font_size = font_size
        self.border_radius = border_radius
        self.sfx_name = sfx_name
        self.is_hovered: bool = False
        self.enabled: bool = enabled

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.enabled:
            return False
        if event.type == pygame.MOUSEMOTION:
            self.is_hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                AssetManager().play_sfx(self.sfx_name)
                if self.on_click:
                    self.on_click()
                return True
        return False

    def render(self, surface: pygame.Surface):
        if not self.enabled:
            color = (55, 55, 60)
            border_c = (80, 80, 85)
            txt_c = (140, 140, 145)
        else:
            color = self.hover_color if self.is_hovered else self.bg_color
            border_c = COLOR_GOLD_RICE
            txt_c = self.text_color

        pygame.draw.rect(surface, color, self.rect, border_radius=self.border_radius)
        pygame.draw.rect(surface, border_c, self.rect, width=1, border_radius=self.border_radius)

        # Auto-shrink font size if label is wider than button interior so Times New Roman always fits cleanly
        f_sz = self.font_size
        font = FontManager.get_font(f_sz, bold=True)
        while f_sz > 9 and font.size(self.text)[0] > self.rect.w - 10:
            f_sz -= 1
            font = FontManager.get_font(f_sz, bold=True)
        txt_surf = font.render(self.text, True, txt_c)
        txt_rect = txt_surf.get_rect(center=self.rect.center)
        surface.blit(txt_surf, txt_rect)

class ProgressBar:
    @staticmethod
    def render(
        surface: pygame.Surface,
        rect: Tuple[int, int, int, int],
        current: float,
        maximum: float,
        fill_color: Tuple[int, int, int],
        bg_color: Tuple[int, int, int] = (40, 40, 40),
        border_color: Tuple[int, int, int] = COLOR_GOLD_RICE,
        text_label: str = ""
    ):
        rx, ry, rw, rh = rect
        pygame.draw.rect(surface, bg_color, (rx, ry, rw, rh), border_radius=4)

        ratio = max(0.0, min(1.0, current / maximum if maximum > 0 else 0))
        fill_w = int(rw * ratio)
        if fill_w > 0:
            pygame.draw.rect(surface, fill_color, (rx, ry, fill_w, rh), border_radius=4)

        pygame.draw.rect(surface, border_color, (rx, ry, rw, rh), width=1, border_radius=4)

        if text_label:
            txt = FontManager.render_outlined(text_label, size=10, color=COLOR_CREAM_WHITE, bold=True)
            t_rect = txt.get_rect(center=(rx + rw // 2, ry + rh // 2))
            surface.blit(txt, t_rect)
