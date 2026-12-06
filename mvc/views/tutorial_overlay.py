# -*- coding: utf-8 -*-
"""
MVC Presentation Layer: International Onboarding Tutorial Overlay (International Mobile UX Standard)
Professional 5-Step New Player Tutorial System:
- Step 1: Story goal of raising Giong (Phase 1) & Stretch to Battle button.
- Step 2: 7x7 Match-3 board, Gem swapping mechanics & Cascade combos.
- Step 3: Forging Golden Weapons (Iron Rod, Iron Horse, Ivory Bamboo) & AoE blasts.
- Step 4: Battle Arena (Phases 2 & 3), Enemy intents & 4 Sacred Treasures Ultimates.
- Step 5: Reference Codex [?] & How to reopen the tutorial.
Includes:
- Animated Hand Pointer guiding swipe-swap actions.
- Soft Spotlight Cutout with golden border.
- "SKIP >>", "< PREV", and "NEXT >>" / "TO BATTLE!" buttons.
"""

import pygame
import math
from typing import Callable, Tuple, List, Dict, Any, Optional
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import (
    SCREEN_WIDTH, SCREEN_HEIGHT,
    TIER1_Y, TIER1_HEIGHT,
    TIER3_Y, TIER3_HEIGHT,
    TIER4_Y, TIER4_HEIGHT,
    BATTLE_STRIP_RECT,
    PHASE_1_TARGET_SCORE, PHASE_1_MAX_ROUNDS,
    COLOR_GOLD_RICE, COLOR_CREAM_WHITE, COLOR_BAMBOO_GREEN,
    COLOR_AMBER_ORANGE, COLOR_RED_GAC, COLOR_BRONZE_DARK, I18N
)
from .ui_components import FontManager, Button, draw_symmetric_frame

class TutorialOverlay:
    def __init__(self, surface: pygame.Surface, on_finish_tutorial: Callable):
        self.surface = surface
        self.on_finish = on_finish_tutorial
        self.step: int = 1
        self.max_steps: int = 5
        self.current_lang: str = "vi"
        self.last_guide_box: pygame.Rect = pygame.Rect(18, 100, SCREEN_WIDTH - 36, 175)
        self.last_text_bottom: int = 100

        # Place all 3 navigation buttons cleanly inside the 420x720 screen frame (avoid bottom clipping)
        btn_y = SCREEN_HEIGHT - 46
        self.btn_bar_y = btn_y
        self.btn_prev = Button((18, btn_y, 92, 38), "< TRƯỚC", on_click=self._prev_step, bg_color=(45, 35, 28), font_size=11)
        self.btn_skip = Button((118, btn_y, 114, 38), "BỎ QUA >>", on_click=self._skip_tutorial, bg_color=COLOR_RED_GAC, font_size=11)
        self.btn_next = Button((240, btn_y, 162, 38), "TIẾP THEO >>", on_click=self._next_step, bg_color=COLOR_BAMBOO_GREEN, font_size=12)

    def reset(self):
        self.step = 1
        self._update_buttons()

    def _update_buttons(self, lang: Optional[str] = None):
        if lang:
            self.current_lang = lang
        t = I18N.get(self.current_lang, I18N["vi"])
        self.btn_prev.enabled = (self.step > 1)
        self.btn_prev.text = t["tut_prev"]
        self.btn_skip.text = t["tut_skip"]
        if self.step == self.max_steps:
            self.btn_next.text = t["tut_start"]
            self.btn_next.bg_color = COLOR_GOLD_RICE
        else:
            self.btn_next.text = t["tut_next"]
            self.btn_next.bg_color = COLOR_BAMBOO_GREEN

    def _next_step(self):
        if self.step < self.max_steps:
            self.step += 1
            self._update_buttons()
        else:
            if self.on_finish:
                self.on_finish()

    def _prev_step(self):
        if self.step > 1:
            self.step -= 1
            self._update_buttons()

    def _skip_tutorial(self):
        if self.on_finish:
            self.on_finish()

    def handle_event(self, event: pygame.event.Event):
        if self.btn_prev.handle_event(event):
            return
        if self.btn_skip.handle_event(event):
            return
        if self.btn_next.handle_event(event):
            return

    def _draw_hand_pointer(self, target_pos: Tuple[int, int], angle_deg: float = 0.0):
        """Draw an animated golden hand pointer icon with smooth pulsing motion."""
        tx, ty = target_pos
        t_ms = pygame.time.get_ticks()
        bob = math.sin(t_ms * 0.007) * 8
        px = tx + int(bob)
        py = ty + int(bob * 0.5)

        # Pulsing aura ring at the target point
        pulse = int(120 + 80 * math.sin(t_ms * 0.009))
        glow_surf = pygame.Surface((36, 36), pygame.SRCALPHA)
        pygame.draw.circle(glow_surf, (*COLOR_GOLD_RICE, pulse), (18, 18), 16, width=2)
        pygame.draw.circle(glow_surf, (*COLOR_AMBER_ORANGE, pulse // 2), (18, 18), 8)
        self.surface.blit(glow_surf, glow_surf.get_rect(center=(tx, ty)))

        # Hand / Finger Pointer shape
        hand_surf = pygame.Surface((44, 44), pygame.SRCALPHA)
        # Wrist & back of hand
        pygame.draw.rect(hand_surf, (220, 180, 80), (14, 18, 22, 18), border_radius=6)
        pygame.draw.rect(hand_surf, (255, 235, 160), (14, 18, 22, 18), width=2, border_radius=6)
        # Index finger pointing toward (0, 0)
        pygame.draw.polygon(hand_surf, (240, 200, 90), [(16, 20), (4, 4), (8, 2), (20, 16)])
        pygame.draw.polygon(hand_surf, (255, 255, 255), [(16, 20), (4, 4), (8, 2), (20, 16)], width=2)
        self.surface.blit(hand_surf, (px - 6, py - 6))

    def render(self, lang: str = "vi"):
        self._update_buttons(lang)
        t = I18N.get(lang, I18N["vi"])
        is_en = (lang == "en")

        # Semi-transparent dark overlay to preserve visibility
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 8, 6, 220))

        spotlight_rect = pygame.Rect(0, 0, 0, 0)
        pointer_pos = None
        box_y = 120
        title_text = ""
        badge_text = ""
        bullet_lines: List[str] = []

        if self.step == 1:
            # Spotlight Tier 1: Raising Giong progress
            spotlight_rect = pygame.Rect(6, TIER1_Y + 2, SCREEN_WIDTH - 12, TIER1_HEIGHT)
            if is_en:
                title_text = "1. GOAL & RAISING GIONG (PHASE 1)"
                badge_text = "FOLKLORE ORIGIN"
                bullet_lines = [
                    "• The village is peaceful; young Giong rests in his cradle before war breaks out.",
                    f"• Match folk foods to gather {PHASE_1_TARGET_SCORE:,} points within {PHASE_1_MAX_ROUNDS} turns.",
                    "• Every food match builds Attack, Shield, and Energy ahead of battle.",
                    "• Once full, click [RISE & MARCH TO WAR!] to enter Phase 2 anytime!"
                ]
            else:
                title_text = "1. MỤC TIÊU & NUÔI GIÓNG (GIAI ĐOẠN 1)"
                badge_text = "CỐT TRUYỆN DÂN GIAN"
                bullet_lines = [
                    "• Làng quê bình yên, Gióng nằm nôi chưa có giặc ngoại xâm.",
                    f"• Tráo thức ăn gom đủ {PHASE_1_TARGET_SCORE:,} điểm trong {PHASE_1_MAX_ROUNDS} lượt để nuôi Gióng lớn.",
                    "• Mỗi món ăn tích lũy Lực Công, Giáp và Năng Lượng trước trận đấu.",
                    "• Khi đầy thanh, bấm [VƯƠN VAI NGHÊNH CHIẾN!] để sang Giai đoạn 2 bất cứ lúc nào!"
                ]
            box_y = 100
            pointer_pos = (SCREEN_WIDTH - 55, TIER1_Y + 45)

        elif self.step == 2:
            # Spotlight Tier 4: Match-3 board
            spotlight_rect = pygame.Rect(10, TIER4_Y + 2, SCREEN_WIDTH - 20, TIER4_HEIGHT - 6)
            if is_en:
                title_text = "2. MATCH-3 BOARD & CASCADE COMBOS"
                badge_text = "SWAPPING RULES"
                bullet_lines = [
                    "• Tap or drag to swap 2 adjacent tiles and match 3 identical folk foods.",
                    "• Gravity pulls tiles down, triggering automatic chain COMBOS!",
                    "• Each Cascade multiplies your score and charges spiritual power.",
                    "• The board automatically reshuffles whenever no valid moves remain."
                ]
            else:
                title_text = "2. BÀN CỜ MATCH-3 & CHUỖI RƠI COMBO"
                badge_text = "QUY TẮC TRÁO NGỌC"
                bullet_lines = [
                    "• Chạm hoặc kéo vuốt để tráo 2 ô liền kề tạo hàng 3 thức ăn giống nhau.",
                    "• Trọng lực kéo các hàng trên rơi xuống, ngẫu nhiên tạo chuỗi COMBO liên hoàn!",
                    "• Mỗi tầng Cascade rơi ngọc sẽ nổ tuần tự, nhân bội điểm số và truyền linh lực.",
                    "• Bàn cờ tự động đổi thế nếu rơi vào tình thế hết nước đi."
                ]
            box_y = 190
            pointer_pos = (SCREEN_WIDTH // 2, TIER4_Y + 110)

        elif self.step == 3:
            # Spotlight center of board: Weapons & Sacred Bamboo
            spotlight_rect = pygame.Rect(35, TIER4_Y + 30, SCREEN_WIDTH - 70, 240)
            if is_en:
                title_text = "3. FORGING SACRED RELICS & BAMBOO"
                badge_text = "DEVASTATING POWER"
                bullet_lines = [
                    "• Match-4: Forges Golden Relics (Iron Rod cross blast, Iron Horse 3x3).",
                    "• Match-5 / L-Shape: Spawns Divine Bamboo that sweeps all foods of one kind!",
                    "• Chain Detonation: Blasts touching another relic trigger massive combos!",
                    "• Detonating relics channels energy pips to unlock Ultimate Skills."
                ]
            else:
                title_text = "3. ĐÚC KHÍ GIỚI & TRE NGÀ HUYỀN THOẠI"
                badge_text = "SỨC MẠNH CÔNG PHÁ"
                bullet_lines = [
                    "• Ghép 4 ô: Đúc Khí Giới Hoàng Kim (Roi Sắt nổ chữ thập, Ngựa Sắt nổ 3x3).",
                    "• Ghép 5 ô / chữ L: Tạo Bụi Tre Thần quét sạch toàn bộ thức ăn cùng loại!",
                    "• Kích nổ dây chuyền: Vụ nổ chạm vào bảo vật khác sẽ kích hoạt đại địa chấn!",
                    "• Kích nổ khí giới truyền lượng lớn năng lượng để nạp Tuyệt Kỹ."
                ]
            box_y = 120
            pointer_pos = (SCREEN_WIDTH // 2, TIER4_Y + 140)

        elif self.step == 4:
            # Spotlight Tiers 2 & 3: Battlefield and 4 Sacred Treasures
            spotlight_rect = pygame.Rect(6, BATTLE_STRIP_RECT[1] - 4, SCREEN_WIDTH - 12, BATTLE_STRIP_RECT[3] + 8)
            if is_en:
                title_text = "4. BATTLEFIELD COMBAT (PHASE 2 & 3)"
                badge_text = "OFFENSE & DEFENSE"
                bullet_lines = [
                    "• Every match charges Giong's strike to slash the front-line invader!",
                    "• Sequential Enemy Turns: Watch the Intent badge above each enemy to defend.",
                    "• Invader troops lunge forward in order to strike Saint Giong.",
                    "• Once a relic bar is full (Tier 3), tap SELECT RELIC to unleash its Ultimate!"
                ]
            else:
                title_text = "4. CHIẾN TRƯỜNG ĐÁNH GIẶC (GIAI ĐOẠN 2 & 3)"
                badge_text = "CƠ CHẾ TẤN CÔNG & PHÒNG THỦ"
                bullet_lines = [
                    "• Mỗi nước match ngọc: Gióng tích tụ linh lực rồi lao lên trảm giặc phía trước!",
                    "• Giặc phản công tuần tự: Quan sát huy hiệu Ý Định trên đầu giặc để kịp thủ thế.",
                    "• Tướng giặc sẽ lần lượt bổ nhào xuống tấn công Thánh Gióng.",
                    "• Khi thanh bảo vật đầy khúc (Tầng 3), bấm CHỌN BẢO VẬT để tung Tuyệt Kỹ!"
                ]
            box_y = 225
            pointer_pos = (SCREEN_WIDTH // 2, BATTLE_STRIP_RECT[1] + 60)

        elif self.step == 5:
            # Spotlight [?] Codex Button & Menu
            spotlight_rect = pygame.Rect(SCREEN_WIDTH - 130, 8, 122, 36)
            if is_en:
                title_text = "5. TACTICAL CODEX [?] & READY FOR WAR"
                badge_text = "ANYTIME REFERENCE"
                bullet_lines = [
                    "• Tap the [?] button anytime to check food effects and enemy intent tactics.",
                    "• You can replay this entire onboarding guide from the Settings menu.",
                    "• Giong can survive heavy blows by stacking Shield with Chung Cake & Armor!",
                    "• Lead Saint Giong to victory, defend the homeland, and forge a legend!"
                ]
            else:
                title_text = "5. CẨM NANG TRA CỨU [?] & SẴN SÀNG"
                badge_text = "HỖ TRỢ MỌI LÚC"
                bullet_lines = [
                    "• Bấm nút [?] bất kỳ lúc nào để tra cứu công dụng món ăn và chiến thuật giặc.",
                    "• Có thể xem lại toàn bộ hướng dẫn này trong Menu Cài Đặt.",
                    "• Gióng có thể chịu tối đa 5 đòn đánh - Hãy gom nhiều Giáp để bảo toàn sinh mạng!",
                    "• Chúc Tráng sĩ đại phá giặc Ân, cứu nước giúp đời, lưu danh thiên cổ!"
                ]
            box_y = 135
            pointer_pos = (SCREEN_WIDTH - 70, 36)

        # Cut out spotlight area
        overlay.fill((0, 0, 0, 0), spotlight_rect)
        self.surface.blit(overlay, (0, 0))

        # Dong Son golden border around the spotlight area
        pygame.draw.rect(self.surface, COLOR_GOLD_RICE, spotlight_rect, width=2, border_radius=8)
        glow_rect = spotlight_rect.inflate(4, 4)
        pygame.draw.rect(self.surface, (*COLOR_AMBER_ORANGE, 120), glow_rect, width=1, border_radius=10)

        # Draw hand pointer if present
        if pointer_pos:
            self._draw_hand_pointer(pointer_pos)

        # Auto-compute box height to wrap 100% of text by actual pixel width
        box_x = 18
        box_w = SCREEN_WIDTH - 36
        pad_x = 16
        max_text_w = box_w - pad_x * 2

        f_badge = FontManager.get_font(9, bold=True)
        f_step = FontManager.get_font(10, bold=True)
        f_title = FontManager.get_font(13, bold=True)
        f_line = FontManager.get_font(12)

        # Slightly shrink title font if too wide
        t_title = f_title.render(title_text, True, COLOR_GOLD_RICE)
        if t_title.get_width() > max_text_w:
            f_title = FontManager.get_font(11, bold=True)
            t_title = f_title.render(title_text, True, COLOR_GOLD_RICE)

        # Wrap lines accurately by Times New Roman pixel width (preserving wrapped line indentation)
        wrapped_rows: List[Tuple[str, bool]] = []
        for bullet in bullet_lines:
            words = bullet.split(' ')
            cur_line = ""
            is_first_line = True
            for w in words:
                candidate = f"{cur_line} {w}" if cur_line else w
                if f_line.size(candidate)[0] <= max_text_w:
                    cur_line = candidate
                else:
                    if cur_line:
                        wrapped_rows.append((cur_line, is_first_line))
                        is_first_line = False
                    cur_line = "   " + w
            if cur_line:
                wrapped_rows.append((cur_line, is_first_line))

        line_h = f_line.get_linesize() + 3
        header_h = 66
        content_h = 0
        for idx_r, (_, is_first) in enumerate(wrapped_rows):
            if idx_r > 0 and is_first:
                content_h += 4
            content_h += line_h
        bottom_pad = 16
        box_h = header_h + content_h + bottom_pad

        # Clamp vertical position so the box stays cleanly above the bottom button bar (no overlap or clipping)
        max_box_y = self.btn_bar_y - 12 - box_h
        box_y = max(10, min(box_y, max_box_y))

        # Symmetric tutorial dialog box: Square-Round (top) / Round-Square (bottom)
        guide_box = pygame.Rect(box_x, box_y, box_w, box_h)
        self.last_guide_box = guide_box
        draw_symmetric_frame(
            self.surface, guide_box,
            bg_color=(26, 20, 16),
            border_color=COLOR_GOLD_RICE,
            border_width=2,
            radius=18
        )

        # Top corner badge
        t_badge = f_badge.render(badge_text, True, (255, 230, 150))
        b_w = t_badge.get_width() + 14
        b_rect = pygame.Rect(guide_box.x + pad_x, guide_box.y + 10, b_w, 19)
        pygame.draw.rect(self.surface, (70, 48, 20), b_rect, border_radius=4)
        pygame.draw.rect(self.surface, COLOR_AMBER_ORANGE, b_rect, width=1, border_radius=4)
        self.surface.blit(t_badge, t_badge.get_rect(center=b_rect.center))

        # Step counter: STEP X / 5
        t_step = f_step.render(t["tut_step_fmt"].format(step=self.step, max=self.max_steps), True, COLOR_GOLD_RICE)
        self.surface.blit(t_step, (guide_box.right - t_step.get_width() - 18, guide_box.y + 12))

        # Step title
        self.surface.blit(t_title, (guide_box.x + pad_x, guide_box.y + 35))

        # Bronze-gold divider line
        pygame.draw.line(self.surface, (120, 90, 50), (guide_box.x + pad_x, guide_box.y + 57),
                         (guide_box.right - pad_x, guide_box.y + 57), 1)

        # Detailed bullet lines fitting 100% inside the frame
        cur_y = guide_box.y + header_h
        for idx_r, (row_str, is_first) in enumerate(wrapped_rows):
            if idx_r > 0 and is_first:
                cur_y += 4
            txt_surf = f_line.render(row_str, True, COLOR_CREAM_WHITE)
            self.surface.blit(txt_surf, (guide_box.x + pad_x, cur_y))
            cur_y += line_h
        self.last_text_bottom = cur_y

        # Clean dark background bar behind the 3 bottom navigation buttons
        bar_bg = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT - self.btn_bar_y + 8), pygame.SRCALPHA)
        bar_bg.fill((14, 11, 9, 235))
        self.surface.blit(bar_bg, (0, self.btn_bar_y - 8))
        pygame.draw.line(self.surface, (95, 72, 42), (0, self.btn_bar_y - 8), (SCREEN_WIDTH, self.btn_bar_y - 8), 1)

        # Render the 3 bottom navigation buttons
        self.btn_prev.render(self.surface)
        self.btn_skip.render(self.surface)
        self.btn_next.render(self.surface)
