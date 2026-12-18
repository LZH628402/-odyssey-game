from pathlib import Path
import pygame
from game_stats import GameStats, SummaryActionButton


def get_font(size: int, bold: bool = True) -> pygame.font.Font:
    """依序尋找系統內建中文字體，預設使用粗體"""
    font_names = [
        "Microsoft JhengHei",
        "PingFang TC",
        "Noto Sans CJK TC",
        "PMingLiU",
        "Arial Unicode MS",
    ]
    for name in font_names:
        font_path = pygame.font.match_font(name, bold=bold)
        if font_path:
            font = pygame.font.Font(font_path, size)
            if bold:
                font.set_bold(True)
            return font
    return pygame.font.SysFont(None, size, bold=bold)


def load_bg(width: int, height: int, image_base_name: str) -> pygame.Surface | None:
    """依檔名（自動嘗試常見副檔名）載入背景圖並等比例填滿視窗不留白"""
    base_dir = Path(__file__).resolve().parent
    extensions = ["", ".png", ".jpg", ".jpeg", ".webp"]

    target_path: Path | None = None
    for ext in extensions:
        candidate = base_dir / f"{image_base_name}{ext}"
        if candidate.exists() and candidate.is_file():
            target_path = candidate
            break

    if target_path is None:
        return None

    try:
        img = pygame.image.load(str(target_path)).convert()
        img_w, img_h = img.get_size()

        scale = max(width / img_w, height / img_h)
        new_w = round(img_w * scale)
        new_h = round(img_h * scale)
        scaled_img = pygame.transform.smoothscale(img, (new_w, new_h))

        max_x = max(new_w - width, 0)
        max_y = max(new_h - height, 0)
        crop_x = max_x // 2
        crop_y = max_y // 2

        return scaled_img.subsurface(pygame.Rect(crop_x, crop_y, width, height)).copy()
    except Exception:
        return None


def wrap_text_lines(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    """當單句文字較長時自動按視窗寬度換行，避免超出畫面邊緣"""
    if not text:
        return []

    lines: list[str] = []
    current_line = ""
    for ch in text:
        test_line = current_line + ch
        if font.size(test_line)[0] <= max_width:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = ch
    if current_line:
        lines.append(current_line)
    return lines


class LevelThreeButton:
    """可點擊的劇情／選項按鍵（白色粗體字）"""

    def __init__(self, rect: pygame.Rect, text: str, font: pygame.font.Font) -> None:
        self.rect = rect
        self.text = text
        self.font = font
        self.hovered = False

        max_text_w = self.rect.width - 56
        self.lines = wrap_text_lines(text, font, max_text_w)

    def update(self, mouse_pos: tuple[int, int]) -> None:
        self.hovered = self.rect.collidepoint(mouse_pos)

    def clicked(self, event: pygame.event.Event) -> bool:
        return (
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        )

    def draw(self, surface: pygame.Surface) -> None:
        btn_surf = pygame.Surface(self.rect.size, pygame.SRCALPHA)
        alpha = 220 if self.hovered else 175
        fill = (65, 95, 135, alpha) if self.hovered else (26, 42, 66, alpha)
        pygame.draw.rect(btn_surf, fill, btn_surf.get_rect(), border_radius=14)
        surface.blit(btn_surf, self.rect.topleft)

        border_col = (255, 255, 255) if self.hovered else (205, 222, 238)
        pygame.draw.rect(surface, border_col, self.rect, width=3, border_radius=14)

        line_h = self.font.get_linesize() + 8
        total_h = line_h * len(self.lines)
        start_y = self.rect.centery - total_h // 2 + line_h // 2

        for idx, line in enumerate(self.lines):
            cy = start_y + idx * line_h
            shadow = self.font.render(line, True, (0, 0, 0))
            surface.blit(shadow, shadow.get_rect(center=(self.rect.centerx + 2, cy + 2)))

            txt = self.font.render(line, True, (255, 255, 255))
            surface.blit(txt, txt.get_rect(center=(self.rect.centerx, cy)))


class LevelThreeScreen:
    """第三關：塞壬（依第二關是否取得情報分流，並支援領導力判定、Bad Ending 與結算畫面）"""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height

        self.title_font = get_font(64, bold=True)
        self.bad_end_font = get_font(56, bold=True)
        self.main_font = get_font(36, bold=True)
        self.choice_font = get_font(26, bold=True)
        self.summary_box_font = get_font(34, bold=True)
        self.summary_delta_font = get_font(20, bold=True)
        self.footer_font = get_font(18, bold=True)

        bg_keys = [
            "siren_misty_sea",
            "siren_island_mist",
            "siren_calm_clear_sea",
            "siren_crew_walk_mist",
            "siren_crew_jump_reach",
            "siren_crew_panic_ears",
        ]
        self.backgrounds: dict[str, pygame.Surface | None] = {
            key: load_bg(width, height, key) for key in bg_keys
        }

        self.text_overlay = pygame.Surface((width, height), pygame.SRCALPHA)
        self.text_overlay.fill((0, 0, 0, 120))

        btn_w, btn_h = 220, 62
        self.next_level_button = SummaryActionButton(
            rect=pygame.Rect((width - btn_w) // 2, height - 135, btn_w, btn_h),
            text="下一關",
            font=self.choice_font,
        )

        self.nodes = self._build_story_nodes()
        self.has_siren_info = True
        self.current_node = "START"
        self.step_index = 0
        self.active_buttons: list[LevelThreeButton] = []
        self.single_option_mode = False
        self.last_deltas: dict[str, int] = {"crew": 0, "leadership": 0, "supplies": 0}
        self.applied_stats = False

    def _build_story_nodes(self) -> dict[str, dict]:
        return {
            "START": {
                "pages": [
                    (None, "第三關：塞壬", "BLACK_WHITE", True, False),
                    ("siren_misty_sea", "離開喀耳刻的島嶼後，你們再次航行於茫茫大海之上。", "BG", False, False),
                    ("siren_misty_sea", "海面平靜，四周的風浪也慢慢平息。", "BG", False, False),
                    ("siren_misty_sea", "忽然，一陣若有似無的歌聲從遠方的迷霧中傳來。", "BG", False, False),
                    ("siren_misty_sea", "那歌聲輕柔而優美，彷彿能直接傳入每個人的心中。", "BG", False, False),
                ],
                "choices": [],
                "next": "AUTO_CIRCE_CHECK",
            },
            "FROM_CIRCE_A": {
                "pages": [
                    ("siren_misty_sea", "你立即想起喀耳刻曾經給予的警告。", "BG", False, False),
                    ("siren_misty_sea", "聽見這陣歌聲，你忽然想起喀耳刻曾經給予的警告。", "BG", False, False),
                    ("siren_misty_sea", "「不好！這就是她所說的賽壬海妖！」", "BG", False, True),
                    ("siren_misty_sea", "「所有人聽令！立刻用蜂蠟封住自己的耳朵！無論聽見什麼聲音，都不准取下來！」", "BG", False, True),
                ],
                "choices": [],
                "next": "CHECK_LEADERSHIP",
            },
            "LEADERSHIP_HIGH": {
                "pages": [
                    ("siren_misty_sea", "船員們停下手頭的工作，依照你的指令封住耳朵。", "BG", False, False),
                    ("siren_misty_sea", "儘管那陣歌聲依然動人，他們仍然堅守崗位，沒有一個人違抗你的命令。", "BG", False, False),
                    ("siren_island_mist", "你們逐漸接近海妖所在的島嶼。", "BG", False, False),
                    ("siren_island_mist", "透過重重迷霧，你隱約看見岩石上的倩影，牠們的歌聲依然在海面迴盪，卻再也無法影響你的船員。", "BG", False, False),
                    ("siren_island_mist", "你們順利穿越這片危險的海域。", "BG", False, False),
                    ("siren_calm_clear_sea", "直到歌聲完全消失，你才終於鬆了一口氣。", "BG", False, False),
                    ("siren_calm_clear_sea", "「做得好！我們終於甩開牠們了！」", "BG", False, True),
                    ("siren_calm_clear_sea", "船員們對你的指揮更加信服，你們繼續朝著伊薩卡前進。", "BG", False, False),
                ],
                "choices": [],
                "next": "SUMMARY",
            },
            "LEADERSHIP_LOW": {
                "pages": [
                    ("siren_crew_walk_mist", "然而，並非所有船員都願意服從你的命令。", "BG", False, False),
                    ("siren_crew_walk_mist", "幾名船員似乎完全被歌聲吸引，他們放下手中的工作，朝船舷靠近。", "BG", False, False),
                    ("siren_crew_walk_mist", "「快回來！那是海妖的陷阱！」", "BG", False, True),
                    ("siren_crew_walk_mist", "但你的呼喊已經無法阻止他們。", "BG", False, False),
                    ("siren_crew_walk_mist", "他們縱身躍入大海，消失在迷霧中。", "BG", False, False),
                    ("siren_crew_walk_mist", "你的心中充滿懊悔。", "BG", False, False),
                    ("siren_crew_walk_mist", "即使你聽從了喀耳刻的建議，也沒能保住所有人的性命。", "BG", False, False),
                    ("siren_crew_walk_mist", "你們在悲傷的氛圍中繼續踏上歸途。", "BG", False, False),
                ],
                "choices": [],
                "next": "SUMMARY",
            },
            "FROM_CIRCE_B": {
                "pages": [],
                "choices": [
                    {
                        "label": "夜長夢多，盡快離開這片詭異的海域",
                        "next": "CIRCE_B_OPTION_A",
                        "deltas": {"crew": 0, "leadership": 0, "supplies": 0},
                    },
                    {
                        "label": "警惕異常，謹慎前進",
                        "next": "CIRCE_B_OPTION_B",
                        "deltas": {"crew": -6, "leadership": 0, "supplies": -10},
                    },
                ],
                "next": None,
            },
            "CIRCE_B_OPTION_A": {
                "pages": [
                    ("siren_misty_sea", "你注意到船員們似乎受到神秘歌聲的影響，認為此地不宜久留。", "BG", False, False),
                    ("siren_misty_sea", "「所有人回到自己的位置！我們必須盡快通過這片海域！」", "BG", False, True),
                    ("siren_misty_sea", "你下令加快航行速度，試圖在情況進一步惡化之前離開這裡。", "BG", False, False),
                    ("siren_island_mist", "然而，你們越接近島嶼，那陣歌聲越清晰。", "BG", False, False),
                    ("siren_island_mist", "你感到一股無法抗拒的吸引力。", "BG", False, False),
                    ("siren_island_mist", "你忘了堅持追尋的故鄉。", "BG", False, False),
                    ("siren_island_mist", "你忘了苦苦守候你的家人。", "BG", False, False),
                    ("siren_island_mist", "你忘了自己是誰。", "BG", False, False),
                    ("siren_island_mist", "不知不覺間，你也離開了自己的位置，朝著海面走去。", "BG", False, False),
                    ("siren_island_mist", "此時，已經沒有人能夠阻止船隊繼續駛向危險。", "BG", False, False),
                    ("siren_island_mist", "最終，整支船隊消失在迷霧之中。", "BG", False, False),
                    (None, "Bad Ending：迷失於歌聲", "BAD_ENDING", True, False),
                ],
                "choices": [],
                "next": "GAME_OVER",
            },
            "CIRCE_B_OPTION_B": {
                "pages": [
                    ("siren_misty_sea", "你一邊留意著船員的動向，一邊觀察遠方的小島。", "BG", False, False),
                    ("siren_crew_jump_reach", "突然，一名船員毫無預警地越過船舷，朝著歌聲傳來的方向跳入海中。", "BG", False, False),
                    ("siren_crew_jump_reach", "「等等！你在做什麼？！」", "BG", False, True),
                    ("siren_crew_jump_reach", "你立刻衝向船舷，然而那名船員已經消失在海面之下。", "BG", False, False),
                    ("siren_crew_jump_reach", "眼前的景象令你震驚不已。", "BG", False, False),
                    ("siren_crew_jump_reach", "你終於明白，那陣看似美妙的歌聲絕不尋常。", "BG", False, False),
                    ("siren_crew_jump_reach", "它似乎正在控制船員的心智，使他們失去理智。", "BG", False, False),
                    ("siren_crew_panic_ears", "「所有人立刻堵住耳朵！不准再聽那個聲音！」", "BG", False, True),
                    ("siren_crew_panic_ears", "你命令船員們盡可能堵住耳朵，並立刻調整船隻的方向，遠離那座島嶼。", "BG", False, False),
                    ("siren_crew_panic_ears", "船員們在慌亂中尋找手邊的材料。", "BG", False, False),
                    ("siren_crew_panic_ears", "然而，臨時找到的材料並不可靠，仍有部分歌聲透過縫隙傳入船員耳中。", "BG", False, False),
                    ("siren_crew_panic_ears", "儘管你不斷催促船員遠離島嶼，仍有幾名船員逐漸受到歌聲的誘惑，失去理智，接連跳入海中。", "BG", False, False),
                    ("siren_crew_panic_ears", "你加快航行速度，衝出這片危險的海域。", "BG", False, False),
                    ("siren_calm_clear_sea", "隨著船隊越駛越遠，那陣歌聲逐漸減弱，直到完全消失在海風之中。", "BG", False, False),
                    ("siren_calm_clear_sea", "你終於鬆了一口氣。", "BG", False, False),
                    ("siren_calm_clear_sea", "雖然失去了幾名忠誠的船員，但至少你及時察覺了危險，拯救了大部分人的生命。", "BG", False, False),
                    ("siren_calm_clear_sea", "你們重新調整航向，帶著失去同伴的悲傷，繼續朝著伊薩卡前進。", "BG", False, False),
                ],
                "choices": [],
                "next": "SUMMARY",
            },
            "SUMMARY": {
                "pages": [],
                "choices": [],
                "next": None,
            },
        }

    def reset(self, has_siren_info: bool = True) -> None:
        """進入或重新開始第三關；has_siren_info=True 表示第二關走 A 線拿到情報"""
        self.has_siren_info = has_siren_info
        self.current_node = "START"
        self.step_index = 0
        self.active_buttons = []
        self.single_option_mode = False
        self.last_deltas = {"crew": 0, "leadership": 0, "supplies": 0}
        self.applied_stats = False
        self._sync_page_or_choices()

    def _sync_page_or_choices(self) -> None:
        node = self.nodes[self.current_node]
        pages = node["pages"]
        choices = node["choices"]

        if self.step_index < len(pages):
            _, text, _, _, is_single_option = pages[self.step_index]
            if is_single_option:
                btn_w = int(self.width * 0.78)
                btn_h = 96
                rect = pygame.Rect((self.width - btn_w) // 2, (self.height - btn_h) // 2, btn_w, btn_h)
                self.active_buttons = [LevelThreeButton(rect, text, self.choice_font)]
                self.single_option_mode = True
                return

        self.single_option_mode = False

        if self.step_index >= len(pages) and choices:
            btn_w = int(self.width * 0.78)
            btn_h = 86
            gap = 28
            total_h = btn_h * len(choices) + gap * (len(choices) - 1)
            start_y = (self.height - total_h) // 2
            start_x = (self.width - btn_w) // 2

            self.active_buttons = []
            for idx, ch in enumerate(choices):
                rect = pygame.Rect(start_x, start_y + idx * (btn_h + gap), btn_w, btn_h)
                self.active_buttons.append(LevelThreeButton(rect, ch["label"], self.choice_font))
        else:
            self.active_buttons = []

    def _enter_node(self, node_key: str, stats: GameStats, deltas: dict[str, int] | None = None) -> str | None:
        if deltas is not None:
            self.last_deltas = {
                "crew": deltas.get("crew", 0),
                "leadership": deltas.get("leadership", 0),
                "supplies": deltas.get("supplies", 0),
            }

        if node_key == "AUTO_CIRCE_CHECK":
            target = "FROM_CIRCE_A" if self.has_siren_info else "FROM_CIRCE_B"
            return self._enter_node(target, stats)

        if node_key == "CHECK_LEADERSHIP":
            if stats.leadership > 60:
                return self._enter_node(
                    "LEADERSHIP_HIGH",
                    stats,
                    {"crew": 0, "leadership": 10, "supplies": -10},
                )
            return self._enter_node(
                "LEADERSHIP_LOW",
                stats,
                {"crew": -3, "leadership": 0, "supplies": -10},
            )

        if node_key == "GAME_OVER":
            return None

        self.current_node = node_key
        self.step_index = 0
        self.active_buttons = []
        self.single_option_mode = False

        if node_key == "SUMMARY" and not self.applied_stats:
            stats.modify(
                crew=self.last_deltas["crew"],
                leadership=self.last_deltas["leadership"],
                supplies=self.last_deltas["supplies"],
            )
            self.applied_stats = True
        else:
            self._sync_page_or_choices()

        return None

    def _is_space_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
            return True
        if event.type == pygame.TEXTINPUT and event.text == " ":
            return True
        return False

    def handle_event(self, event: pygame.event.Event, stats: GameStats) -> str | None:
        """處理第三關事件；結算頁點擊『下一關』按鍵回傳 'LEVEL_3_DONE'"""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "MENU"

        if self.current_node == "SUMMARY":
            if self.next_level_button.clicked(event):
                return "LEVEL_3_DONE"
            return None

        node = self.nodes[self.current_node]
        pages = node["pages"]

        if not self.active_buttons and self.step_index < len(pages):
            _, _, mode, _, _ = pages[self.step_index]
            if mode == "BAD_ENDING":
                return None

        if self.active_buttons:
            for idx, btn in enumerate(self.active_buttons):
                if btn.clicked(event):
                    if self.single_option_mode:
                        if self.step_index < len(pages) - 1:
                            self.step_index += 1
                            self._sync_page_or_choices()
                        else:
                            self.step_index += 1
                            self._sync_page_or_choices()
                            if not self.active_buttons and node["next"]:
                                return self._enter_node(node["next"], stats)
                    else:
                        chosen = node["choices"][idx]
                        return self._enter_node(chosen["next"], stats, chosen["deltas"])
            return None

        if self._is_space_event(event):
            if self.step_index < len(pages) - 1:
                self.step_index += 1
                self._sync_page_or_choices()
            else:
                self.step_index += 1
                self._sync_page_or_choices()
                if not self.active_buttons and node["next"]:
                    return self._enter_node(node["next"], stats)
            return None

        return None

    def update(self, mouse_pos: tuple[int, int]) -> None:
        if self.current_node == "SUMMARY":
            self.next_level_button.update(mouse_pos)
            return
        for btn in self.active_buttons:
            btn.update(mouse_pos)

    def _draw_bold_text(
        self,
        surface: pygame.Surface,
        text: str,
        font: pygame.font.Font,
        center_pos: tuple[int, int],
        color: tuple[int, int, int],
        with_shadow: bool,
    ) -> None:
        if with_shadow:
            shadow = font.render(text, True, (0, 0, 0))
            surface.blit(shadow, shadow.get_rect(center=(center_pos[0] + 3, center_pos[1] + 3)))

        surf = font.render(text, True, color)
        surface.blit(surf, surf.get_rect(center=center_pos))

    def _draw_footer_hint(self, surface: pygame.Surface, hint_text: str, has_image: bool) -> None:
        hint_surf = self.footer_font.render(hint_text, True, (255, 255, 255))
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - 26))

        if has_image:
            pad_x, pad_y = 14, 5
            badge = pygame.Surface(
                (hint_rect.width + pad_x * 2, hint_rect.height + pad_y * 2),
                pygame.SRCALPHA,
            )
            badge.fill((0, 0, 0, 130))
            surface.blit(badge, (hint_rect.x - pad_x, hint_rect.y - pad_y))

        surface.blit(hint_surf, hint_rect)

    def _format_delta_tags(self) -> list[str]:
        c_d = self.last_deltas["crew"]
        l_d = self.last_deltas["leadership"]
        s_d = self.last_deltas["supplies"]

        c_str = f"({c_d:+d}人)" if c_d != 0 else "(-0人)"
        l_str = f"({l_d:+d})" if l_d != 0 else "(+0)"
        s_str = f"({s_d:+d}%)" if s_d != 0 else "(0%)"
        return [c_str, l_str, s_str]

    def _draw_summary(self, surface: pygame.Surface, stats: GameStats) -> None:
        """黑底 + 三個卡其方框顯示當前數值（白字）+ 方框下方小字變動提示 + 『下一關』按鍵"""
        surface.fill((0, 0, 0))

        khaki_fill = (195, 176, 125)
        khaki_border = (225, 208, 160)
        white = (255, 255, 255)

        items = stats.get_display_items()
        delta_tags = self._format_delta_tags()

        box_w = 320
        box_h = 110
        gap = 40
        total_w = box_w * len(items) + gap * (len(items) - 1)
        start_x = (self.width - total_w) // 2
        box_y = (self.height - box_h) // 2 - 25

        for idx, label in enumerate(items):
            bx = start_x + idx * (box_w + gap)
            rect = pygame.Rect(bx, box_y, box_w, box_h)

            pygame.draw.rect(surface, khaki_fill, rect, border_radius=12)
            pygame.draw.rect(surface, khaki_border, rect, width=3, border_radius=12)

            shadow = self.summary_box_font.render(label, True, (65, 58, 38))
            surface.blit(shadow, shadow.get_rect(center=(rect.centerx + 2, rect.centery + 2)))

            txt_surf = self.summary_box_font.render(label, True, white)
            surface.blit(txt_surf, txt_surf.get_rect(center=rect.center))

            delta_surf = self.summary_delta_font.render(delta_tags[idx], True, white)
            surface.blit(delta_surf, delta_surf.get_rect(center=(rect.centerx, rect.bottom + 24)))

        self.next_level_button.draw(surface)
        self._draw_footer_hint(surface, "請點擊『下一關』按鍵繼續", has_image=False)

    def draw(self, surface: pygame.Surface, stats: GameStats) -> None:
        if self.current_node == "SUMMARY":
            self._draw_summary(surface, stats)
            return

        node = self.nodes[self.current_node]
        pages = node["pages"]

        if self.active_buttons:
            if self.single_option_mode and self.step_index < len(pages):
                bg_key = pages[self.step_index][0]
            else:
                bg_key = "siren_misty_sea"

            bg_surf = self.backgrounds.get(bg_key) if bg_key else None
            has_image = bg_surf is not None
            if has_image:
                surface.blit(bg_surf, (0, 0))
                surface.blit(self.text_overlay, (0, 0))
            else:
                surface.fill((12, 18, 28))

            for btn in self.active_buttons:
                btn.draw(surface)

            hint = "請點擊選項按鍵繼續" if self.single_option_mode else "請點擊上方選項按鍵做出選擇"
            self._draw_footer_hint(surface, hint, has_image=has_image)
            return

        bg_key, text, mode, is_title, _ = pages[self.step_index]
        bg_surf = self.backgrounds.get(bg_key) if bg_key else None
        has_image = (bg_surf is not None) and (mode == "BG")

        if has_image:
            surface.blit(bg_surf, (0, 0))
            surface.blit(self.text_overlay, (0, 0))
        else:
            surface.fill((0, 0, 0))

        if mode == "BAD_ENDING":
            active_font = self.bad_end_font
            text_color = (235, 50, 50)
            footer_text = "已達 Bad Ending（按 ESC 鍵回主選單）"
        elif is_title:
            active_font = self.title_font
            text_color = (255, 255, 255)
            footer_text = "按空白鍵繼續，然後跳轉下一頁"
        else:
            active_font = self.main_font
            text_color = (255, 255, 255)
            footer_text = "按空白鍵繼續，然後跳轉下一頁"

        max_text_width = int(self.width * 0.82)
        lines = wrap_text_lines(text, active_font, max_text_width)

        line_height = active_font.get_linesize() + 14
        total_height = line_height * len(lines)
        start_y = (self.height - total_height) // 2 + line_height // 2

        for idx, line in enumerate(lines):
            self._draw_bold_text(
                surface=surface,
                text=line,
                font=active_font,
                center_pos=(self.width // 2, start_y + idx * line_height),
                color=text_color,
                with_shadow=has_image,
            )

        self._draw_footer_hint(surface, footer_text, has_image=has_image)