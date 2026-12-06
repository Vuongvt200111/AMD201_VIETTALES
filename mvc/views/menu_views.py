# -*- coding: utf-8 -*-
"""
MVC Presentation Layer: Menu & Modal Dialog Renderers (Games Version 3.2 Unified Edition)
Features:
1. Multilingual support (Vietnamese & English).
2. CONTINUE button (Checkpoint Continue) + Hybrid Cloud Sync status bar on the Main Menu.
3. Settings / Pause Modal: BGM/SFX +/-, VI/EN Language, CLOUD SYNC button, VIEW TUTORIAL button.
4. Run History Modal: Pagination, Active Run Checkpoint, SHA-256 badge & Cloud Sync badge.
"""

import pygame
from typing import List, Dict, Any, Optional, Callable
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from config.game_config import (
    SCREEN_WIDTH, SCREEN_HEIGHT,
    COLOR_BRONZE_DARK, COLOR_BRONZE_LIGHT, COLOR_GOLD_RICE,
    COLOR_AMBER_ORANGE, COLOR_BAMBOO_GREEN, COLOR_RED_GAC,
    COLOR_SLATE_DARK, COLOR_CREAM_WHITE, COLOR_WOOD_DARK, COLOR_ENERGY_BLUE, I18N
)
from .ui_components import FontManager, AssetManager, Button, draw_symmetric_frame


class MainMenuView:
    def __init__(
        self,
        surface: pygame.Surface,
        on_new_run: Callable,
        on_continue: Callable,
        on_history: Callable,
        on_settings: Callable,
        on_quit: Callable
    ):
        self.surface = surface
        self.asset_mgr = AssetManager()
        self.has_active_run = False
        self.sync_status: Dict[str, Any] = {"pending": 0, "synced": 0, "failed": 0, "online": False}

        btn_w = 230
        btn_h = 44
        start_y = 376
        spacing = 54
        cx = (SCREEN_WIDTH - btn_w) // 2

        self.btn_new_run = Button(
            (cx, start_y, btn_w, btn_h), "XUẤT TRẬN",
            on_click=on_new_run, bg_color=COLOR_AMBER_ORANGE, font_size=13
        )
        self.btn_continue = Button(
            (cx, start_y + spacing, btn_w, btn_h), "CHƠI TIẾP",
            on_click=on_continue, bg_color=COLOR_BAMBOO_GREEN, font_size=13, enabled=False
        )
        self.btn_history = Button(
            (cx, start_y + spacing * 2, btn_w, btn_h), "LỊCH SỬ ĐẤU",
            on_click=on_history, font_size=13
        )
        self.btn_settings = Button(
            (cx, start_y + spacing * 3, btn_w, btn_h), "CÀI ĐẶT",
            on_click=on_settings, font_size=13
        )
        self.btn_quit = Button(
            (cx, start_y + spacing * 4, btn_w, btn_h), "THOÁT",
            on_click=on_quit, bg_color=COLOR_RED_GAC, font_size=13
        )

    def set_continue_enabled(self, enabled: bool):
        """Set the enabled state of the CONTINUE button (enabled=active run exists, disabled=none)."""
        self.has_active_run = bool(enabled)
        self.btn_continue.enabled = bool(enabled)

    def set_sync_status(self, sync_status: Dict[str, Any]):
        self.sync_status = dict(sync_status or {})

    def handle_event(self, event: pygame.event.Event):
        self.btn_new_run.handle_event(event)
        self.btn_continue.handle_event(event)
        self.btn_history.handle_event(event)
        self.btn_settings.handle_event(event)
        self.btn_quit.handle_event(event)

    def render(self, lang: str = "vi"):
        self.surface.fill((25, 20, 22))
        t = I18N.get(lang, I18N["vi"])

        self.btn_new_run.text = t["btn_new_run"]
        self.btn_continue.text = t["btn_continue"]
        self.btn_history.text = t["btn_history"]
        self.btn_settings.text = t["btn_settings"]
        self.btn_quit.text = t["btn_quit"]

        f_title = FontManager.get_font(20, bold=True)
        txt1 = f_title.render(t["app_title"], True, COLOR_GOLD_RICE)
        self.surface.blit(txt1, txt1.get_rect(center=(SCREEN_WIDTH // 2, 54)))

        f_tag = FontManager.get_font(11, bold=True)
        txt_tag = f_tag.render(t.get("app_tagline", "Discover the Magic of Vietnamese Folklore"), True, COLOR_CREAM_WHITE)
        self.surface.blit(txt_tag, txt_tag.get_rect(center=(SCREEN_WIDTH // 2, 80)))

        f_sub = FontManager.get_font(12, bold=True)
        txt2 = f_sub.render(t["act1_title"], True, COLOR_AMBER_ORANGE)
        self.surface.blit(txt2, txt2.get_rect(center=(SCREEN_WIDTH // 2, 104)))

        # Center illustration (Thanh Giong warrior riding the iron steed wielding the iron rod)
        g_frames = self.asset_mgr.gif_frames.get("GIONG_SUB") or self.asset_mgr.gif_frames.get("GIONG_ADULT", [])
        if g_frames:
            f = g_frames[(self.asset_mgr.frame_ticker // 8) % len(g_frames)]
            target_w, target_h = 220, 232
            f_large = pygame.transform.smoothscale(f, (target_w, target_h))
            self.surface.blit(f_large, ((SCREEN_WIDTH - target_w) // 2, 128))
        else:
            pygame.draw.circle(self.surface, COLOR_GOLD_RICE, (SCREEN_WIDTH // 2, 240), 62, width=3)

        self.btn_new_run.render(self.surface)
        self.btn_continue.render(self.surface)
        self.btn_history.render(self.surface)
        self.btn_settings.render(self.surface)
        self.btn_quit.render(self.surface)

        # Hybrid Storage & Cloud Sync status bar at the bottom of the screen
        pending = self.sync_status.get("pending", 0)
        synced = self.sync_status.get("synced", 0)
        failed = self.sync_status.get("failed", 0)
        if failed > 0:
            sync_txt = t["sync_bar_failed"].format(failed=failed)
            sync_col = COLOR_AMBER_ORANGE
        elif pending > 0:
            sync_txt = t["sync_bar_pending"].format(pending=pending, synced=synced)
            sync_col = COLOR_GOLD_RICE
        else:
            sync_txt = t["sync_bar_clean"].format(synced=synced)
            sync_col = (145, 200, 165)

        f_ver = FontManager.get_font(10)
        txt_ver = f_ver.render(sync_txt, True, sync_col)
        self.surface.blit(txt_ver, txt_ver.get_rect(center=(SCREEN_WIDTH // 2, 696)))


class ActSelectView:
    def __init__(self, surface: pygame.Surface, on_select_act1: Callable, on_back: Callable):
        self.surface = surface
        self.on_select_act1 = on_select_act1
        self.on_back = on_back
        self.show_confirm_modal: bool = False

        self.btn_card_act1 = Button((30, 118, 360, 106), "", on_click=self._open_confirm, bg_color=COLOR_BRONZE_DARK)
        self.btn_back = Button((30, 636, 360, 42), "QUAY LẠI MENU CHÍNH", on_click=on_back, font_size=13)

        self.btn_confirm = Button((50, 430, 150, 42), "XUẤT TRẬN!", on_click=self._confirm_start, bg_color=COLOR_BAMBOO_GREEN, font_size=13)
        self.btn_cancel = Button((220, 430, 150, 42), "HỦY", on_click=self._cancel_modal, bg_color=COLOR_RED_GAC, font_size=13)

    def _open_confirm(self):
        self.show_confirm_modal = True

    def _cancel_modal(self):
        self.show_confirm_modal = False

    def _confirm_start(self):
        self.show_confirm_modal = False
        if self.on_select_act1:
            self.on_select_act1()

    def handle_event(self, event: pygame.event.Event):
        if self.show_confirm_modal:
            self.btn_confirm.handle_event(event)
            self.btn_cancel.handle_event(event)
        else:
            self.btn_card_act1.handle_event(event)
            self.btn_back.handle_event(event)

    def render(self, lang: str = "vi"):
        self.surface.fill((25, 25, 30))
        t = I18N.get(lang, I18N["vi"])
        self.btn_back.text = t["btn_back"]
        self.btn_confirm.text = t["btn_confirm"]
        self.btn_cancel.text = t["btn_cancel"]

        title = FontManager.get_font(17, bold=True).render(t["act_select_title"], True, COLOR_GOLD_RICE)
        self.surface.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 48)))

        sub_tag = FontManager.get_font(11, bold=True).render(t["app_tagline"], True, COLOR_AMBER_ORANGE)
        self.surface.blit(sub_tag, sub_tag.get_rect(center=(SCREEN_WIDTH // 2, 76)))

        # Act 1 Card: Thanh Giong (Unlocked)
        self.btn_card_act1.render(self.surface)
        f_act = FontManager.get_font(13, bold=True)
        txt_a1 = f_act.render(t["act1_title"], True, COLOR_GOLD_RICE)
        self.surface.blit(txt_a1, (45, 130))

        f_desc = FontManager.get_font(11)
        txt_d1 = f_desc.render(t["act1_desc"], True, COLOR_CREAM_WHITE)
        self.surface.blit(txt_d1, (45, 158))

        txt_tag = FontManager.get_font(11, bold=True).render(t["act_unlocked_tag"], True, COLOR_BAMBOO_GREEN)
        self.surface.blit(txt_tag, (45, 190))

        # Upcoming folklore chapters in the VIETTALES universe (Act 2: Thach Sanh, Act 3: Tam Cam, Act 4: Son Tinh - Thuy Tinh)
        upcoming_acts = [
            (240, t["act2_title"], t["act2_desc"]),
            (366, t["act3_title"], t["act3_desc"]),
            (492, t["act4_title"], t["act4_desc"]),
        ]
        f_up_desc = FontManager.get_font(10)
        f_up_tag = FontManager.get_font(10, bold=True)
        for cy, act_name, act_desc in upcoming_acts:
            c_rect = pygame.Rect(30, cy, 360, 112)
            pygame.draw.rect(self.surface, (36, 34, 38), c_rect, border_radius=6)
            pygame.draw.rect(self.surface, (85, 78, 70), c_rect, width=1, border_radius=6)
            self.surface.blit(f_act.render(act_name, True, (175, 170, 160)), (45, cy + 12))
            self.surface.blit(f_up_desc.render(act_desc, True, (140, 136, 130)), (45, cy + 42))
            self.surface.blit(f_up_tag.render(t["act_coming_soon_tag"], True, (130, 125, 115)), (45, cy + 76))

        self.btn_back.render(self.surface)

        if self.show_confirm_modal:
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 200))
            self.surface.blit(overlay, (0, 0))

            box_rect = pygame.Rect(30, 240, 360, 260)
            draw_symmetric_frame(
                self.surface, box_rect,
                bg_color=COLOR_BRONZE_DARK,
                border_color=COLOR_GOLD_RICE,
                border_width=2,
                radius=18
            )

            t_modal = FontManager.get_font(16, bold=True).render(t["confirm_start_title"], True, COLOR_GOLD_RICE)
            self.surface.blit(t_modal, t_modal.get_rect(center=(SCREEN_WIDTH // 2, 275)))

            t_info = FontManager.get_font(12).render(t["confirm_start_msg"], True, COLOR_CREAM_WHITE)
            self.surface.blit(t_info, t_info.get_rect(center=(SCREEN_WIDTH // 2, 320)))

            t_sub = FontManager.get_font(11, bold=True).render(t["confirm_start_sub"], True, COLOR_AMBER_ORANGE)
            self.surface.blit(t_sub, t_sub.get_rect(center=(SCREEN_WIDTH // 2, 355)))

            self.btn_confirm.render(self.surface)
            self.btn_cancel.render(self.surface)


class SettingsModalView:
    """Pause / Settings Modal: BGM/SFX, VI/EN Bilingual, Cinematic Mode (Auto-Slide), Cloud Sync & Tutorial."""
    def __init__(
        self,
        surface: pygame.Surface,
        settings_data: Dict[str, Any],
        on_close: Callable,
        on_change_volume: Callable,
        on_toggle_lang: Callable,
        on_quit: Optional[Callable] = None,
        on_show_tutorial: Optional[Callable] = None,
        on_sync_now: Optional[Callable] = None,
        on_toggle_auto_slide: Optional[Callable] = None
    ):
        self.surface = surface
        self.settings = settings_data
        self.on_close = on_close
        self.on_change_volume = on_change_volume
        self.on_toggle_lang = on_toggle_lang
        self.on_quit = on_quit
        self.on_show_tutorial = on_show_tutorial
        self.on_sync_now = on_sync_now
        self.on_toggle_auto_slide = on_toggle_auto_slide
        self.sync_status: Dict[str, Any] = {"pending": 0, "synced": 0, "failed": 0, "total": 0}

        # BGM volume controls
        self.btn_bgm_minus = Button((250, 140, 42, 34), "-", on_click=lambda: self._adj_bgm(-0.1), font_size=15)
        self.btn_bgm_plus = Button((335, 140, 42, 34), "+", on_click=lambda: self._adj_bgm(0.1), font_size=15)

        # SFX volume controls
        self.btn_sfx_minus = Button((250, 194, 42, 34), "-", on_click=lambda: self._adj_sfx(-0.1), font_size=15)
        self.btn_sfx_plus = Button((335, 194, 42, 34), "+", on_click=lambda: self._adj_sfx(0.1), font_size=15)

        # Language toggle button
        self.btn_lang = Button((240, 248, 135, 36), "Tiếng Việt", on_click=self._toggle_lang, bg_color=COLOR_BAMBOO_GREEN, font_size=12)

        # Cinematic Auto-Slide Mode toggle (ON: 2.5D with Board-Lock / OFF: Arcade Split-View)
        self.btn_auto_slide = Button((240, 302, 135, 36), "BẬT (2.5D)", on_click=self._toggle_auto_slide, bg_color=COLOR_BAMBOO_GREEN, font_size=11)

        # Manual Cloud Sync button (Hybrid Storage)
        self.btn_sync = Button((240, 356, 135, 36), "ĐỒNG BỘ CLOUD", on_click=self._handle_sync, bg_color=COLOR_ENERGY_BLUE, font_size=11)

        # Reopen New Player Tutorial button
        self.btn_tutorial = Button((45, 412, 330, 38), "XEM LẠI HƯỚNG DẪN", on_click=self._handle_tutorial, bg_color=(60, 48, 36), font_size=12)

        # 2 action buttons: RESUME & MAIN MENU
        self.btn_resume = Button((45, 466, 155, 44), "TIẾP TỤC", on_click=on_close, bg_color=COLOR_BAMBOO_GREEN, font_size=13)
        self.btn_quit = Button((220, 466, 155, 44), "VỀ MENU", on_click=self._handle_quit, bg_color=COLOR_RED_GAC, font_size=13)
        self.btn_close = self.btn_resume

    def _handle_tutorial(self):
        if self.on_show_tutorial:
            self.on_show_tutorial()

    def _handle_sync(self):
        if self.on_sync_now:
            self.on_sync_now()

    def _toggle_auto_slide(self):
        cur_val = bool(self.settings.get("settings", {}).get("auto_slide_mode", True))
        new_val = not cur_val
        self.settings.setdefault("settings", {})["auto_slide_mode"] = new_val
        if self.on_toggle_auto_slide:
            self.on_toggle_auto_slide(new_val)

    def _handle_quit(self):
        if self.on_quit:
            self.on_quit()
        elif self.on_close:
            self.on_close()

    def _adj_bgm(self, delta: float):
        cur = self.settings.get("settings", {}).get("bgm_volume", 0.8)
        new_val = max(0.0, min(1.0, round(cur + delta, 1)))
        self.settings.setdefault("settings", {})["bgm_volume"] = new_val
        if self.on_change_volume:
            self.on_change_volume("bgm", new_val)

    def _adj_sfx(self, delta: float):
        cur = self.settings.get("settings", {}).get("sfx_volume", 1.0)
        new_val = max(0.0, min(1.0, round(cur + delta, 1)))
        self.settings.setdefault("settings", {})["sfx_volume"] = new_val
        if self.on_change_volume:
            self.on_change_volume("sfx", new_val)

    def _toggle_lang(self):
        cur_lang = self.settings.get("settings", {}).get("language", "vi")
        new_lang = "en" if cur_lang == "vi" else "vi"
        self.settings.setdefault("settings", {})["language"] = new_lang
        self.btn_lang.text = "English" if new_lang == "en" else "Tiếng Việt"
        if self.on_toggle_lang:
            self.on_toggle_lang(new_lang)

    def handle_event(self, event: pygame.event.Event) -> bool:
        self.btn_bgm_minus.handle_event(event)
        self.btn_bgm_plus.handle_event(event)
        self.btn_sfx_minus.handle_event(event)
        self.btn_sfx_plus.handle_event(event)
        self.btn_lang.handle_event(event)
        self.btn_auto_slide.handle_event(event)
        self.btn_sync.handle_event(event)
        self.btn_tutorial.handle_event(event)
        self.btn_resume.handle_event(event)
        self.btn_quit.handle_event(event)
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            return True
        return False

    def render(self, lang: str = "vi", is_modal: bool = True):
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 225))
        self.surface.blit(overlay, (0, 0))

        t = I18N.get(lang, I18N["vi"])
        self.btn_resume.text = t["btn_resume"]
        self.btn_quit.text = t["btn_menu"]
        self.btn_lang.text = "English" if lang == "en" else "Tiếng Việt"
        self.btn_sync.text = t["btn_sync_now"]
        self.btn_tutorial.text = t["btn_tutorial_replay"]

        auto_slide_on = bool(self.settings.get("settings", {}).get("auto_slide_mode", True))
        self.btn_auto_slide.text = t["auto_slide_on"] if auto_slide_on else t["auto_slide_off"]
        self.btn_auto_slide.bg_color = COLOR_BAMBOO_GREEN if auto_slide_on else COLOR_AMBER_ORANGE

        box_rect = pygame.Rect(25, 68, 370, 464)
        pygame.draw.rect(self.surface, (28, 22, 18), box_rect, border_radius=12)
        pygame.draw.rect(self.surface, COLOR_GOLD_RICE, box_rect, width=2, border_radius=12)

        title = FontManager.get_font(17, bold=True).render(t["settings_pause_title"], True, COLOR_GOLD_RICE)
        self.surface.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 102)))

        f_item = FontManager.get_font(12, bold=True)

        # 1. BGM
        bgm_val = int(self.settings.get("settings", {}).get("bgm_volume", 0.8) * 100)
        self.surface.blit(f_item.render(f"{t['bgm_label']} {bgm_val}%", True, COLOR_CREAM_WHITE), (45, 147))
        self.btn_bgm_minus.render(self.surface)
        self.btn_bgm_plus.render(self.surface)

        # 2. SFX
        sfx_val = int(self.settings.get("settings", {}).get("sfx_volume", 1.0) * 100)
        self.surface.blit(f_item.render(f"{t['sfx_label']} {sfx_val}%", True, COLOR_CREAM_WHITE), (45, 201))
        self.btn_sfx_minus.render(self.surface)
        self.btn_sfx_plus.render(self.surface)

        # 3. Language
        self.surface.blit(f_item.render(t["lang_label"], True, COLOR_CREAM_WHITE), (45, 257))
        self.btn_lang.render(self.surface)

        # 4. Cinematic Mode (Auto-Slide ON/OFF)
        self.surface.blit(f_item.render(t["auto_slide_label"], True, COLOR_CREAM_WHITE), (45, 311))
        self.btn_auto_slide.render(self.surface)

        # 5. Hybrid Cloud Sync
        pending = self.sync_status.get("pending", 0)
        synced = self.sync_status.get("synced", 0)
        sync_lbl = t["sync_cloud_status_fmt"].format(synced=synced, pending=pending)
        self.surface.blit(f_item.render(sync_lbl, True, COLOR_GOLD_RICE), (45, 365))
        self.btn_sync.render(self.surface)

        # 6. Tutorial & Navigation
        self.btn_tutorial.render(self.surface)
        self.btn_resume.render(self.surface)
        self.btn_quit.render(self.surface)


class RunHistoryModalView:
    def __init__(self, surface: pygame.Surface, history_list: List[Dict[str, Any]], on_close: Callable):
        self.surface = surface
        self.history = history_list
        self.on_close = on_close
        self.page: int = 0
        self.per_page: int = 4
        self.btn_prev = Button((30, 642, 95, 36), "< TRƯỚC", on_click=self._prev_page, font_size=11)
        self.btn_next = Button((295, 642, 95, 36), "SAU >", on_click=self._next_page, font_size=11)
        self.btn_close = Button((145, 642, 130, 36), "ĐÓNG", on_click=on_close, font_size=12)

    def _prev_page(self):
        if self.page > 0:
            self.page -= 1

    def _next_page(self):
        max_page = max(0, (len(self.history) - 1) // self.per_page)
        if self.page < max_page:
            self.page += 1

    def handle_event(self, event: pygame.event.Event):
        self.btn_prev.handle_event(event)
        self.btn_next.handle_event(event)
        self.btn_close.handle_event(event)

    def render(self, lang: str = "vi", is_modal: bool = False):
        if is_modal:
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 195))
            self.surface.blit(overlay, (0, 0))
        else:
            self.surface.fill((20, 20, 25))
        t = I18N.get(lang, I18N["vi"])
        self.btn_prev.text = t["btn_prev_page"]
        self.btn_next.text = t["btn_next_page"]
        self.btn_close.text = t["btn_close"]

        title = FontManager.get_font(17, bold=True).render(t["history_title"], True, COLOR_GOLD_RICE)
        self.surface.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 42)))

        total_pages = max(1, (len(self.history) + self.per_page - 1) // self.per_page)
        self.page = min(self.page, total_pages - 1)
        start_idx = self.page * self.per_page
        current_records = self.history[start_idx:start_idx + self.per_page]

        if not self.history:
            empty_txt = FontManager.get_font(13).render(t["history_empty"], True, (160, 160, 160))
            self.surface.blit(empty_txt, empty_txt.get_rect(center=(SCREEN_WIDTH // 2, 320)))
        else:
            sync_badge_map = {
                "SYNCED": t["sync_badge_synced"],
                "PENDING": t["sync_badge_pending"],
                "LOCAL": t["sync_badge_local"],
                "FAILED": t["sync_badge_failed"],
                "SYNCING": t["sync_badge_syncing"],
            }
            y = 72
            for record in current_records:
                is_active = record.get("is_active_run", False)
                card_rect = pygame.Rect(20, y, 380, 120)
                pygame.draw.rect(self.surface, COLOR_BRONZE_DARK, card_rect, border_radius=6)
                border_color = COLOR_BAMBOO_GREEN if is_active else COLOR_GOLD_RICE
                pygame.draw.rect(self.surface, border_color, card_rect, width=1, border_radius=6)

                result_value = record.get("result", "")
                if is_active:
                    result_color = COLOR_AMBER_ORANGE
                    result_display = t["result_in_progress"]
                elif result_value == "WIN":
                    result_color = COLOR_BAMBOO_GREEN
                    result_display = t["result_win"]
                elif result_value == "ABANDONED":
                    result_color = COLOR_AMBER_ORANGE
                    result_display = t["result_abandoned"]
                else:
                    result_color = COLOR_RED_GAC
                    result_display = t["result_lose"] if result_value in ("LOSE", "GAME_OVER", "") else result_value

                res_txt = FontManager.get_font(14, bold=True).render(
                    t["history_result_fmt"].format(result=result_display), True, result_color
                )
                self.surface.blit(res_txt, (35, y + 10))

                # Cloud Sync status badge on the right side of the card
                sync_st = record.get("sync_status", "LOCAL" if is_active else "PENDING")
                sync_col = COLOR_BAMBOO_GREEN if sync_st == "SYNCED" else (COLOR_ENERGY_BLUE if sync_st == "LOCAL" else COLOR_AMBER_ORANGE)
                sync_label = sync_badge_map.get(sync_st, sync_st)
                lbl_sync = FontManager.get_font(9, bold=True).render(f"[{sync_label}]", True, sync_col)
                self.surface.blit(lbl_sync, lbl_sync.get_rect(midright=(388, y + 18)))

                f_info = FontManager.get_font(11)
                score_txt = f_info.render(
                    t["history_stats_fmt"].format(
                        score=record.get("final_score", 0),
                        phase=record.get("phase_reached", 1),
                        rounds=record.get("rounds_survived", 0)
                    ),
                    True, COLOR_CREAM_WHITE
                )
                self.surface.blit(score_txt, (35, y + 38))
                time_txt = f_info.render(
                    t["history_time_fmt"].format(time=record.get("played_at", "")), True, (180, 180, 180)
                )
                self.surface.blit(time_txt, (35, y + 60))

                if is_active:
                    active_tag = FontManager.get_font(10, bold=True).render(t["history_active_tag"], True, COLOR_AMBER_ORANGE)
                    self.surface.blit(active_tag, (35, y + 86))
                else:
                    is_valid = record.get("is_data_valid", True)
                    chk_txt = t["valid_hash"] if is_valid else t["invalid_hash"]
                    chk_c = COLOR_BAMBOO_GREEN if is_valid else COLOR_RED_GAC
                    self.surface.blit(FontManager.get_font(10, bold=True).render(chk_txt, True, chk_c), (35, y + 86))

                y += 135

            f_pg = FontManager.get_font(11, bold=True)
            txt_pg = f_pg.render(t["history_page_fmt"].format(page=self.page + 1, total=total_pages), True, COLOR_GOLD_RICE)
            self.surface.blit(txt_pg, txt_pg.get_rect(center=(SCREEN_WIDTH // 2, 622)))

        self.btn_prev.render(self.surface)
        self.btn_close.render(self.surface)
        self.btn_next.render(self.surface)
