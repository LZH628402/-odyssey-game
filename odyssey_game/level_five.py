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


class LevelFiveButton:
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


class LevelFiveScreen:
    """第五關：太陽神島（同時判定領導力與補給，處理服從與反抗路線）"""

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
            "helios_sun_island",
            "helios_island_crew_talk",
            "helios_crew_hunt_cattle",
        ]
        self.backgrounds: dict[str, pygame.Surface | None] = {
            key: load_bg(width, height, key) for key in bg_keys
        }

        self.text_overlay = pygame.Surface((width, height), pygame.SRCALPHA)
        self.text_overlay.fill((0, 0, 0, 120))

        btn_w, btn_h = 220, 62
        self.ending_button = SummaryActionButton(
            rect=pygame.Rect((width - btn_w) // 2, height - 135, btn_w, btn_h),
            text="結局",
            font=self.choice_font,
        )

        self.nodes = self._build_story_nodes()
        self.current_node = "START"
        self.step_index = 0
        self.active_buttons: list[LevelFiveButton] = []
        self.single_option_mode = False
        self.last_deltas: dict[str, int] = {"crew": 0, "leadership": 0, "supplies": 0}
        self.applied_stats = False
        self.is_true_ending = False

    def _build_story_nodes(self) -> dict[str, dict]:
        return {
            "START": {
                "pages": [
                    (None, "第五關：太陽神島", "BLACK_WHITE", True, False),
                    (
                        "helios_sun_island",
                        "經歷了漫長而艱辛的航行，你們終於看見遠方出現一座島嶼。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "那是一座被金色陽光籠罩的島嶼。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "翠綠的山丘沿著海岸起伏，大片草原從沙灘一路延伸至山腳，海風吹過，草葉隨風搖曳，泛起層層金綠色的波浪。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "與你們一路經歷的險惡海域不同，這裡的海面平靜得近乎不可思議。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "陽光灑落在海面上，映出細碎的金色光芒，甚至讓人一時忘記了旅途中的疲憊與恐懼。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "隨著船隻逐漸靠近，你看見成群的牛羊正悠閒地在草原上吃草，牠們的毛色潔白而整齊，在陽光下泛著光澤。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "看著這些肥美的牲畜，饑餓的船員們忍不住露出欣喜的神情，甚至開始討論登島後要捕捉幾頭牛羊，好好飽餐一頓。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "然而，你卻沒有因此感到高興。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "仔細觀察後，你發現島上看不見任何牧人的身影，也沒有村落或圍欄。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "這些牛羊數量眾多，卻彷彿不需要任何人照料，便能安然地生活在這片草原上。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "先前的旅途中，你經歷過太多看似無害，最後卻帶來災難的事物。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "眼前的景象越是美好，你便越不敢輕易放下戒心。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "「聽著，這座島嶼有些古怪。在弄清楚這裡究竟是什麼地方之前，誰都不准擅自捕捉島上的牲畜。」",
                        "BG",
                        False,
                        True,
                    ),
                ],
                "choices": [],
                "next": "CHECK_STATS",
            },
            "OBEY_HIGH_SUPPLIES": {
                "pages": [
                    (
                        "helios_sun_island",
                        "你的命令在人群中傳開。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "雖然連日的航行早已讓船員們疲憊不堪，但經歷過這一路上的種種危機，他們也明白，你的每一個決定都有自己的考量。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "幾名原本已經打算走向草地的船員停下腳步，最後還是收起了工具。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "你望著散去的人群，鬆了一口氣。",
                        "BG",
                        False,
                        False,
                    ),
                ],
                "choices": [],
                "next": "SUMMARY",
            },
            "OBEY_LOW_SUPPLIES": {
                "pages": [
                    (
                        "helios_sun_island",
                        "你的命令並沒有立刻得到回應。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "船員們望著草地上的牛羊，有人忍不住吞了吞口水。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "船員：「可是……我們已經好幾天沒吃上一頓像樣的飯了。」",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "一名船員終於忍不住抱怨，周圍也隨即響起幾聲附和。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "船員：「難道我們就只能眼睜睜看著這些牲畜，繼續餓下去嗎？」",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "你沒有退讓，再次向眾人強調不准捕捉牛羊的命令。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "人群沉默了，雖然仍有人露出不滿的神情，卻沒有人敢再提出反對。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "你看著眼前疲憊的船員，明白單靠命令無法解決他們的飢餓。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "於是，你向眾人承諾，會重新安排船上的配給，確保每個人都能分到足夠的食物，撐過接下來的航程。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "聽見你這麼說，船員們的情緒總算稍稍平復。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "儘管對眼前的牛羊仍有些不甘，他們最後還是收起工具，回到岸邊休息。",
                        "BG",
                        False,
                        False,
                    ),
                ],
                "choices": [],
                "next": "SUMMARY",
            },
            "OBEY_LOW_LEADERSHIP_HIGH_SUPPLIES": {
                "pages": [
                    (
                        "helios_sun_island",
                        "你的命令在人群中引起一陣低語，雖然船上仍有充足的補給，但部分船員對你的威信已不如以往。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_sun_island",
                        "在你的堅持與目光注視下，眾人猶豫片刻後，最終還是收起了手中的工具。",
                        "BG",
                        False,
                        False,
                    ),
                ],
                "choices": [],
                "next": "SUMMARY",
            },
            "REBEL_LOW_STATS": {
                "pages": [
                    (
                        "helios_sun_island",
                        "你的命令在人群中引起一陣騷動，這一次，沒有人願意乖乖聽從。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "船員：「不准捕捉？那我們究竟還要餓到什麼時候？」",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "一名船員終於忍不住站了出來。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "他的聲音很快引起其他人的附和，長久以來累積的疲憊與不滿，此刻全都化作了對你的質疑。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "船員：「我們已經跟著你經歷了這麼多危險，難道現在連眼前的食物都不能碰嗎？」",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_island_crew_talk",
                        "你試圖制止他們，卻發現自己的話語已經失去了原有的分量。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_crew_hunt_cattle",
                        "幾名船員拿起工具，朝草地上的牛羊走去。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_crew_hunt_cattle",
                        "其他人見狀，也紛紛跟了上去。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_crew_hunt_cattle",
                        "「住手！我說過不准碰那些牲畜！」",
                        "BG",
                        False,
                        True,
                    ),
                    (
                        "helios_crew_hunt_cattle",
                        "然而，沒有人回頭。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_crew_hunt_cattle",
                        "你只能眼睜睜看著船員們違抗命令，開始捕捉島上的牛羊。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "helios_crew_hunt_cattle",
                        "望著眼前失控的場面，你心中隱約升起一股不祥的預感。",
                        "BG",
                        False,
                        False,
                    ),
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

    def reset(self) -> None:
        """進入或重新開始第五關"""
        self.current_node = "START"
        self.step_index = 0
        self.active_buttons = []
        self.single_option_mode = False
        self.last_deltas = {"crew": 0, "leadership": 0, "supplies": 0}
        self.applied_stats = False
        self.is_true_ending = False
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
                self.active_buttons = [LevelFiveButton(rect, text, self.choice_font)]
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
                self.active_buttons.append(LevelFiveButton(rect, ch["label"], self.choice_font))
        else:
            self.active_buttons = []

    def _enter_node(
        self,
        node_key: str,
        stats: GameStats,
        deltas: dict[str, int] | None = None,
    ) -> None:
        if deltas is not None:
            self.last_deltas = {
                "crew": deltas.get("crew", 0),
                "leadership": deltas.get("leadership", 0),
                "supplies": deltas.get("supplies", 0),
            }

        if node_key == "CHECK_STATS":
            if stats.leadership >= 60 and stats.supplies > 50:
                self.is_true_ending = False
                self._enter_node("OBEY_HIGH_SUPPLIES", stats)
                return
            if stats.leadership >= 60 and stats.supplies <= 50:
                self.is_true_ending = False
                self._enter_node("OBEY_LOW_SUPPLIES", stats)
                return
            if stats.leadership < 60 and stats.supplies <= 50:
                self.is_true_ending = True
                self._enter_node("REBEL_LOW_STATS", stats)
                return
            self.is_true_ending = False
            self._enter_node("OBEY_LOW_LEADERSHIP_HIGH_SUPPLIES", stats)
            return

        if node_key == "GAME_OVER":
            return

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

    def _is_space_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
            return True
        if event.type == pygame.TEXTINPUT and event.text == " ":
            return True
        return False

    def handle_event(self, event: pygame.event.Event, stats: GameStats) -> str | None:
        """處理第五關事件；結算頁點擊『結局』按鍵回傳 'LEVEL_5_DONE'"""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "MENU"

        if self.current_node == "SUMMARY":
            if self.ending_button.clicked(event):
                return "LEVEL_5_DONE"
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
                                self._enter_node(node["next"], stats)
                    else:
                        chosen = node["choices"][idx]
                        self._enter_node(chosen["next"], stats, chosen["deltas"])
                    return None
            return None

        if self._is_space_event(event):
            if self.step_index < len(pages) - 1:
                self.step_index += 1
                self._sync_page_or_choices()
            else:
                self.step_index += 1
                self._sync_page_or_choices()
                if not self.active_buttons and node["next"]:
                    self._enter_node(node["next"], stats)
            return None

        return None

    def update(self, mouse_pos: tuple[int, int]) -> None:
        if self.current_node == "SUMMARY":
            self.ending_button.update(mouse_pos)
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
        """黑底 + 三個卡其方框顯示當前數值（白字）+ 方框下方小字變動提示 + 『結局』按鍵"""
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

        self.ending_button.draw(surface)
        self._draw_footer_hint(surface, "請點擊『結局』按鍵繼續", has_image=False)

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
                bg_key = "helios_sun_island"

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