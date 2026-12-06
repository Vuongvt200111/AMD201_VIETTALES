# -*- coding: utf-8 -*-
"""
MVC Presentation Layer: Story Cutscene & Narrative Immersion View
Displays 12 story cutscenes following the legend of Thanh Giong:
- Group 1: Story opening (Scenes 0, 1, 2) on pressing New Run.
- Group 2: Giong grows rapidly & goes to battle (Scenes 3, 4, 5) after Phase 1.
- Group 3: Fighting the An invaders & bamboo weapon (Scenes 6, 7, 8) after Phase 2.
- Group 4: Great victory & ascending to heaven (Scenes 9, 10, 11) after Phase 3.

Integrates images from assets/Story, smooth scene transitions,
a 4s countdown progress bar, and 2 interactive buttons: [Next >] and [Skip >>].
"""

import os
import pygame
from typing import List, Dict, Optional, Callable, Tuple
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import (
    SCREEN_WIDTH, SCREEN_HEIGHT,
    COLOR_GOLD_RICE, COLOR_RED_GAC, COLOR_BAMBOO_GREEN,
    COLOR_CREAM_WHITE, COLOR_AMBER_ORANGE, COLOR_WOOD_DARK,
    COLOR_SLATE_DARK, I18N
)
from mvc.views.ui_components import Button, FontManager, draw_symmetric_frame

SCENE_DURATION: float = 4.0  # Auto-advance scene duration (seconds)

# List of standard bilingual (Vietnamese - English) story cutscenes
STORY_SCENES = [
    # Group 1: Story opening (Before Phase 1)
    {
        "index": 0,
        "title_vi": "Dấu Chân Kỳ Lạ",
        "desc_vi": "Một dấu chân khổng lồ xuất hiện tại làng Gióng, người vợ đã ướm thử chân lên đó. Báo hiệu câu chuyện về một nhân vật phi thường bắt đầu.",
        "title_en": "The Mysterious Footprint",
        "desc_en": "A gigantic footprint appears upon the red earth, heralding the dawn of a mythical hero's destiny.",
        "image": "context0.jpg"
    },
    {
        "index": 1,
        "title_vi": "Người Mẹ Ở Làng Quê",
        "desc_vi": "Một thời gian không lâu sau đó, cô mang thai đủ mười hai tháng thì sinh ra một cậu bé khôi ngô, đặt tên là Gióng.",
        "title_en": "Mother in the Countryside",
        "desc_en": "A short time later, she became pregnant, and after carrying the child for a full twelve months, she gave birth to a handsome boy, whom she named Giong.",
        "image": "context1.jpg"
    },
    {
        "index": 2,
        "title_vi": "Sự ra đời kỳ diệu",
        "desc_vi": "Cậu bé lên ba vẫn chưa nói, chưa cười, cứ đặt đâu thì nằm đấy.",
        "title_en": "The Miraculous Birth",
        "desc_en": "Even upon reaching the age of three, the boy had neither spoken nor smiled, remaining strictly where he was placed.",
        "image": "context2.jpg"
    },
    {
        "index": 3,
        "title_vi": "Lời Gọi Cứu Nước",
        "desc_vi": "Nghe sứ giả tìm người tài cứu nước, Gióng cất tiếng nói đầu tiên xin nhà vua chuẩn bị ngựa sắt, roi sắt và áo giáp sắt.",
        "title_en": "Call to Defend the Realm",
        "desc_en": "Hearing the king's herald seeking heroes, Giong breaks his silence, requesting an iron steed, whip, and battle armor.",
        "image": "context3.jpg"
    },
    # Group 2: After Phase 1 (Transition to Phase 2)
    {
        "index": 4,
        "title_vi": "Sứ giả tâu triều",
        "desc_vi": "Cấp báo cho nhà Vua (đời Hùng Vương thứ 6) về câu chuyện và những yêu cầu đến từ một đứa bé kỳ lạ. ",
        "title_en": "The Royal Envoy Reports to the Court",
        "desc_en": "An urgent report was delivered to the King (the 6th Hung King) regarding the story and the extraordinary demands from an unusual child.",
        "image": "context4.jpg"
    },
    {
        "index": 5,
        "title_vi": "Gióng Lớn Nhanh Như Thổi",
        "desc_vi": "Gióng ăn bao nhiêu cũng không no, áo vừa may đã chật. Dân làng chung lòng góp gạo nuôi người anh hùng lớn nhanh như thổi. Gióng vươn vai thành tráng sĩ oai phong.",
        "title_en": "Giong Grows Rapidly",
        "desc_en": "Giong eats ravenously and outgrows his clothes instantly. Wholehearted villagers pool their rice to nourish the hero. Giong stretched his shoulders and transformed into a majestic giant warrior.",
        "image": "context5.jpg"
    },
    {
        "index": 6,
        "title_vi": "Gióng Lên Đường Ra Trận",
        "desc_vi": "Sứ giả vừa mang ngựa, gươm, nón, áo giáp sắt tới. Cậu liền đội nón sắt, mặc giáp sắt, cầm gươm và cưỡi ngựa sắt hí vang trời tiến thẳng ra trận tuyến.",
        "title_en": "The Hero Marches Forth",
        "desc_en": "Upon the arrival of the iron armor and weapons, he donned the helmet and mail, grasped his sword, and mounted the roaring iron steed to charge directly toward the front lines.",
        "image": "context6.jpg"
    },
    # Group 3: After Phase 2 (Transition to Phase 3)
    {
        "index": 7,
        "title_vi": "Đối Đầu Quân Xâm Lược",
        "desc_vi": "Gióng xông thẳng vào trận tuyến quân giặc Ân hung hãn, quất roi sắt như sấm sét làm quân thù khiếp vía bạt hồn.",
        "title_en": "Clashing with the Invaders",
        "desc_en": "Giong charges into the fierce An hordes, lashing his iron whip like lightning and shattering enemy ranks.",
        "image": "context7.jpg"
    },
    {
        "index": 8,
        "title_vi": "Roi Sắt Gãy Giữa Trận",
        "desc_vi": "Trong lúc chiến đấu ác liệt, roi sắt của Gióng bị gãy đôi. Người anh hùng không hề nao núng hay lùi bước.",
        "title_en": "The Iron Whip Breaks",
        "desc_en": "Amidst the violent clash, Giong's iron whip snaps in two. Yet the hero remains resolute and never yields an inch.",
        "image": "context8.jpg"
    },
    {
        "index": 9,
        "title_vi": "Tre Làng Thành Vũ Khí Thần",
        "desc_vi": "Gióng liền nhổ từng bụi tre ngà bên đường làm vũ khí, quất túi bụi quét sạch quân thù xâm lược.",
        "title_en": "Village Bamboo Weapon",
        "desc_en": "Giong uproots clusters of roadside bamboo, swinging them with divine fury to obliterate the remaining invaders.",
        "image": "context9.jpg"
    },
    # Group 4: After Phase 3 (Act 1 Victory)
    {
        "index": 10,
        "title_vi": "Đất Nước Toàn Thắng",
        "desc_vi": "Tướng giặc bị CHÉM ĐẦU, tàn quân giặc Ân giẫm đạp lên nhau tháo chạy. Đất nước hoàn toàn sạch bóng quân thù.",
        "title_en": "Glorious Liberation",
        "desc_en": "The enemy general falls; the broken invaders scatter in panic. Peace and sovereign glory are restored to the motherland.",
        "image": "context10.jpg"
    },
    {
        "index": 11,
        "title_vi": "Gióng bay Về Trời Hóa Bất Tử",
        "desc_vi": "Sau khi dẹp yên giặc nước, Gióng một mình cưỡi ngựa sắt thong dong lên đỉnh núi Sóc Sơn (tên cổ là núi Vệ Linh), cởi bỏ áo giáp sắt lại cho non sông. Người anh hùng cùng ngựa sắt thăng hoa vào mây trời.",
        "title_en": "Giong Ascends to Heaven, Attaining Immortality",
        "desc_en": "Upon crushing the invaders, Giong rode alone to the summit of Mount Soc (anciently known as Mount Ve Linh), leaving his armor behind for the nation. The hero and his iron steed then ascended into the clouds.",
        "image": "context11.jpg"
    },
    {
        "index": 12,
        "title_vi": "Phù Đổng Thiên Vương và lập đền thờ tại quê nhà",
        "desc_vi": "Trở thành vị Phúc Thần bất tử trong tâm thức muôn đời của người dân Việt.",
        "title_en": "Phu Dong Thien Vuong, decreeing the construction of a temple to honor him in his birthplace.",
        "desc_en": "He became an immortal Guardian Deity, forever revered in the hearts of the Vietnamese people.",
        "image": "context12.jpg"
    },
{
        "index": 13,
        "title_vi": "Dân gian truyền miệng",
        "desc_vi": "Người ta truyền tai nhau rằng, những ao hồ liên tiếp ở vùng Gia Lâm, Sóc Sơn ngày nay chính là những dấu chân ngựa sắt để lại, và những rặng tre có màu vàng óng là do bị lửa ngựa phun trúng nên mới biến thành tre ngà.",
        "title_en": "As passed down through folklore...",
        "desc_en": "Tradition holds that the consecutive ponds in Gia Lam and Soc Son today are the footprints left by the iron steed, while the golden bamboo groves were scorched by its fiery breath.",
        "image": "context13.jpg"
    }
]

class StoryView:
    def __init__(self, surface: pygame.Surface, base_dir: Optional[str] = None):
        self.surface = surface
        if base_dir is None:
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        self.base_dir = base_dir
        self.story_dir = os.path.join(base_dir, "assets", "Story")

        self.scene_queue: List[int] = []
        self.current_scene_idx: int = 0
        self.on_complete_callback: Optional[Callable[[], None]] = None

        self.elapsed_time: float = 0.0
        self.fade_alpha: float = 0.0
        self.is_active: bool = False

        # Image cache (Lazy load on demand)
        self.cached_surfaces: Dict[int, pygame.Surface] = {}

        # Navigation buttons placed neatly near the bottom to expand description space
        btn_w, btn_h = 175, 42
        btn_y = 656
        self.btn_next = Button(
            (25, btn_y, btn_w, btn_h),
            "TIẾP TỤC >",
            on_click=self.next_scene,
            bg_color=COLOR_BAMBOO_GREEN,
            font_size=12
        )
        self.btn_skip = Button(
            (220, btn_y, btn_w, btn_h),
            "BỎ QUA >>",
            on_click=self.skip_sequence,
            bg_color=COLOR_RED_GAC,
            font_size=12
        )
        self.last_card_rect: pygame.Rect = pygame.Rect(20, 386, 380, 220)
        self.last_text_bottom: int = 386

    def _get_scene_surface(self, idx: int) -> Optional[pygame.Surface]:
        """Load and scale scene image on demand (Lazy Loading)."""
        if idx in self.cached_surfaces:
            return self.cached_surfaces[idx]
        target_w, target_h = 376, 300
        for item in STORY_SCENES:
            if item["index"] == idx:
                img_name = item["image"]
                full_path = os.path.join(self.story_dir, img_name)
                if os.path.exists(full_path):
                    try:
                        orig_surf = (pygame.image.load(full_path))
                        if pygame.display.get_surface() is not None:
                            orig_surf = orig_surf.convert()
                        ow, oh = orig_surf.get_size()
                        # Scale while preserving aspect ratio
                        scale = min(target_w / ow, target_h / oh)
                        nw, nh = max(1, int(ow * scale)), max(1, int(oh * scale))
                        scaled = pygame.transform.smoothscale(orig_surf, (nw, nh))

                        # Create a dark container and center the image
                        container = pygame.Surface((target_w, target_h))
                        container.fill((20, 16, 14))
                        cx = (target_w - nw) // 2
                        cy = (target_h - nh) // 2
                        container.blit(scaled, (cx, cy))
                        self.cached_surfaces[idx] = container
                        return container
                    except Exception as e:
                        print(f"[Warning] Failed loading story image {full_path}: {e}")
        return None

    def play_sequence(self, scene_indices: List[int], on_complete: Callable[[], None]):
        """Start playing a sequence of story cutscenes"""
        if not scene_indices:
            if on_complete:
                on_complete()
            return

        self.scene_queue = list(scene_indices)
        self.on_complete_callback = on_complete
        self.is_active = True
        self._load_next_scene_in_queue()

    def _load_next_scene_in_queue(self):
        if not self.scene_queue:
            self.is_active = False
            if self.on_complete_callback:
                cb = self.on_complete_callback
                self.on_complete_callback = None
                cb()
            return

        self.current_scene_idx = self.scene_queue.pop(0)
        self.elapsed_time = 0.0
        self.fade_alpha = 0.0

    def next_scene(self):
        """Advance to the next cutscene"""
        self._load_next_scene_in_queue()

    def skip_sequence(self):
        """Skip the entire current cutscene sequence"""
        self.scene_queue.clear()
        self.is_active = False
        if self.on_complete_callback:
            cb = self.on_complete_callback
            self.on_complete_callback = None
            cb()

    def handle_event(self, event: pygame.event.Event):
        if not self.is_active:
            return

        # Navigation buttons
        if self.btn_next.handle_event(event):
            return
        if self.btn_skip.handle_event(event):
            return

        # Press Space, Enter, or Right Arrow to advance; ESC to skip
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_RIGHT):
                self.next_scene()
            elif event.key == pygame.K_ESCAPE:
                self.skip_sequence()

        # Clicking anywhere outside the 2 buttons also advances quickly
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            # If clicked inside the content area (missing the buttons)
            if my < self.btn_next.rect.y - 6:
                self.next_scene()

    def update(self, dt: float):
        if not self.is_active:
            return

        self.elapsed_time += dt
        if self.fade_alpha < 255.0:
            self.fade_alpha = min(255.0, self.fade_alpha + dt * 1000.0)  # Fade-in over ~0.25s

        # # Auto-advance scene when timer expires
        # if self.elapsed_time >= SCENE_DURATION:
        #     self.next_scene()

    def render(self, lang: str = "vi"):
        if not self.is_active:
            return

        # 1. Warm dark classic lacquerware screen background
        self.surface.fill((28, 22, 20))

        scene_data = STORY_SCENES[self.current_scene_idx]
        title = scene_data["title_vi"] if lang == "vi" else scene_data["title_en"]
        desc = scene_data["desc_vi"] if lang == "vi" else scene_data["desc_en"]
        scene_num = self.current_scene_idx + 1

        # 2. Header: Scene Tag
        t = I18N.get(lang, I18N["vi"])
        total_scenes = len(STORY_SCENES)
        header_tag = t["story_header_fmt"].format(num=scene_num, total=total_scenes)
        tag_surf = FontManager.get_font(10, bold=True).render(header_tag, True, COLOR_GOLD_RICE)
        self.surface.blit(tag_surf, tag_surf.get_rect(center=(SCREEN_WIDTH // 2, 22)))

        # Scene title (auto-shrink font size if too long)
        f_top_title = FontManager.get_font(16, bold=True)
        title_surf = f_top_title.render(title, True, COLOR_CREAM_WHITE)
        if title_surf.get_width() > SCREEN_WIDTH - 32:
            f_top_title = FontManager.get_font(12, bold=True)
            title_surf = f_top_title.render(title, True, COLOR_CREAM_WHITE)
        self.surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 46)))

        # 3. Illustration Frame (Slightly compact Y: 68..372 to leave ample room for description box)
        frame_rect = pygame.Rect(20, 68, 380, 304)
        pygame.draw.rect(self.surface, (18, 14, 12), frame_rect, border_radius=8)
        pygame.draw.rect(self.surface, COLOR_GOLD_RICE, frame_rect, width=2, border_radius=8)

        # Display image (Lazy load on demand)
        cached_img = self._get_scene_surface(self.current_scene_idx)
        if cached_img:
            self.surface.blit(cached_img, (22, 70))
        else:
            # Fallback if image is missing
            ph_text = FontManager.get_font(14, bold=True).render(
                t["story_placeholder_fmt"].format(num=scene_num), True, COLOR_AMBER_ORANGE
            )
            self.surface.blit(ph_text, ph_text.get_rect(center=frame_rect.center))

        # 4. Narrative Dialog Box: Symmetric Square-Round (top) / Round-Square (bottom) style & auto-fit text
        card_x, card_y, card_w = 20, 386, 380
        pad_x = 16
        max_text_w = card_w - pad_x * 2

        f_card_title = FontManager.get_font(13, bold=True)
        title_lines = self._wrap_lines(f"[ {title} ]", max_text_w, f_card_title)
        if len(title_lines) > 2:
            f_card_title = FontManager.get_font(11, bold=True)
            title_lines = self._wrap_lines(f"[ {title} ]", max_text_w, f_card_title)
        title_lh = f_card_title.get_linesize() + 2

        f_desc = FontManager.get_font(13)
        desc_lines = self._wrap_lines(desc, max_text_w, f_desc)
        desc_lh = f_desc.get_linesize() + 3

        # If text is too long and exceeds space before buttons, reduce font size slightly to fit 100%
        max_avail_h = (self.btn_next.rect.y - 14) - card_y
        needed_h = 14 + len(title_lines) * title_lh + 12 + len(desc_lines) * desc_lh + 18
        if needed_h > max_avail_h:
            f_desc = FontManager.get_font(12)
            desc_lines = self._wrap_lines(desc, max_text_w, f_desc)
            desc_lh = f_desc.get_linesize() + 2
            needed_h = 14 + len(title_lines) * title_lh + 12 + len(desc_lines) * desc_lh + 18
        if needed_h > max_avail_h:
            f_desc = FontManager.get_font(11)
            desc_lines = self._wrap_lines(desc, max_text_w, f_desc)
            desc_lh = f_desc.get_linesize() + 2
            needed_h = 14 + len(title_lines) * title_lh + 12 + len(desc_lines) * desc_lh + 18

        card_h = min(max_avail_h, max(185, needed_h))
        card_rect = pygame.Rect(card_x, card_y, card_w, card_h)
        self.last_card_rect = card_rect
        draw_symmetric_frame(
            self.surface, card_rect,
            bg_color=(42, 32, 28),
            border_color=(210, 160, 75),
            border_width=2,
            radius=18
        )

        # Small title inside card
        cy = card_y + 12
        for tl in title_lines:
            tl_surf = f_card_title.render(tl, True, COLOR_GOLD_RICE)
            self.surface.blit(tl_surf, (card_x + pad_x, cy))
            cy += title_lh
        cy += 4
        pygame.draw.line(self.surface, (95, 72, 52), (card_x + pad_x, cy), (card_x + card_w - pad_x, cy), width=1)
        cy += 10

        # Narrative description text (Fits 100% inside frame)
        for dl in desc_lines:
            dl_surf = f_desc.render(dl, True, COLOR_CREAM_WHITE)
            self.surface.blit(dl_surf, (card_x + pad_x, cy))
            cy += desc_lh
        self.last_text_bottom = cy

        # 5. Navigation buttons
        self.btn_next.text = t["story_next"]
        self.btn_skip.text = t["story_skip"]
        self.btn_next.render(self.surface)
        self.btn_skip.render(self.surface)

    def _wrap_lines(self, text: str, max_width: int, font: pygame.font.Font) -> List[str]:
        words = text.split(" ")
        lines: List[str] = []
        current_line: List[str] = []
        for word in words:
            test_line = " ".join(current_line + [word])
            if font.size(test_line)[0] <= max_width:
                current_line.append(word)
            else:
                if current_line:
                    lines.append(" ".join(current_line))
                current_line = [word]
        if current_line:
            lines.append(" ".join(current_line))
        return lines

    def _render_wrapped_text(self, text: str, pos: Tuple[int, int], max_width: int, font: pygame.font.Font, color: Tuple[int, int, int], line_height: int = 22):
        lines = self._wrap_lines(text, max_width, font)
        x, y = pos
        for line in lines:
            line_surf = font.render(line, True, color)
            self.surface.blit(line_surf, (x, y))
            y += line_height
