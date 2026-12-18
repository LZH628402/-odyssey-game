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


class LevelFourButton:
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


class LevelFourScreen:
    """第四關：海怪（斯庫拉與卡律布狄斯分歧、Bad Ending 與結算畫面）"""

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
            "charybdis_scylla_strait",
            "charybdis_scylla_crew_talk",
            "scylla_attack_dark",
            "scylla_aftermath_bright",
            "charybdis_whirlpool_wreck",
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
        self.current_node = "START"
        self.step_index = 0
        self.active_buttons: list[LevelFourButton] = []
        self.single_option_mode = False
        self.last_deltas: dict[str, int] = {"crew": 0, "leadership": 0, "supplies": 0}
        self.applied_stats = False

    def _build_story_nodes(self) -> dict[str, dict]:
        return {
            "START": {
                "pages": [
                    (None, "第四關：海怪", "BLACK_WHITE", True, False),
                    (
                        "charybdis_scylla_strait",
                        "穿越塞壬之海後，前方的海面逐漸變得狹窄，兩側是高聳的岩壁。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_scylla_strait",
                        "你望向海峽的右側，只見海面中央出現一個巨大的漩渦，海水不斷向下旋轉，彷彿有什麼東西正試圖將周圍的一切吞噬。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_scylla_strait",
                        "即使距離尚遠，你仍能感受到海流的強大力量。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_scylla_strait",
                        "然而，左側的岩壁也同樣令人不安。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_scylla_strait",
                        "陡峭的峭壁上籠罩著一層濃厚的陰影，偶爾傳來令人不寒而慄的低吼聲，卻看不清其中究竟藏著什麼。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_scylla_strait",
                        "船員們望著眼前的景象，神情逐漸緊張起來。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_scylla_crew_talk",
                        "「船長，前面似乎沒有其他航道了……我們該怎麼辦？」",
                        "BG",
                        False,
                        True,
                    ),
                ],
                "choices": [
                    {
                        "label": "走左側",
                        "next": "BRANCH_LEFT",
                        "deltas": {"crew": -6, "leadership": -5, "supplies": -10},
                    },
                    {
                        "label": "走右側",
                        "next": "BRANCH_RIGHT",
                        "deltas": {"crew": 0, "leadership": 0, "supplies": 0},
                    },
                ],
                "next": None,
            },
            "BRANCH_LEFT": {
                "pages": [
                    (
                        "charybdis_scylla_strait",
                        "你望向海峽中央不斷旋轉的巨大漩渦，心中明白，一旦船隻被捲入其中，恐怕連逃脫的機會都沒有。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_scylla_strait",
                        "相較之下，靠近岩壁航行或許能避開強烈的海流。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_scylla_strait",
                        "雖然那片陰暗的峭壁深處似乎藏著某種未知的生物，但眼下也沒有更好的選擇。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_scylla_strait",
                        "「所有人注意！我們靠近左側岩壁航行，盡可能避開漩渦！」",
                        "BG",
                        False,
                        True,
                    ),
                    (
                        "charybdis_scylla_strait",
                        "你下令調整船隻方向，帶領船隊緩緩靠近峭壁。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "scylla_attack_dark",
                        "然而，就在船隻進入海峽的瞬間，岩壁深處突然傳來一陣震耳欲聾的吼聲。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "scylla_attack_dark",
                        "你還來不及反應，數道巨大的身影便從峭壁間竄出。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "scylla_attack_dark",
                        "那竟是一頭擁有多個頭顱的可怕海怪——斯庫拉！",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "scylla_attack_dark",
                        "船員們驚慌失措，甲板頓時陷入混亂。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "scylla_attack_dark",
                        "海怪不斷朝船隻襲來，幾名來不及躲避的船員就此被牠帶離船隊。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "scylla_attack_dark",
                        "然而，你明白此刻絕不能讓恐慌支配所有人。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "scylla_attack_dark",
                        "你強迫自己保持冷靜，緊握船舵，大聲向船員下達命令。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "scylla_attack_dark",
                        "「所有人回到自己的位置！不要慌張！只要衝出這片海域就能脫離危險！」",
                        "BG",
                        False,
                        True,
                    ),
                    (
                        "scylla_attack_dark",
                        "在你的指揮下，剩餘的船員終於重新振作，努力維持船隻的航向。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "scylla_attack_dark",
                        "你抓準海怪暫時停止攻擊的空隙，帶領船隊加快速度。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "scylla_attack_dark",
                        "直到前方的海域逐漸開闊，岩壁與那可怕的身影終於消失在視線之外，你才終於確定船隊已經逃離了危險。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "scylla_aftermath_bright",
                        "船員們癱坐在甲板上，久久無法平復心中的恐懼。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "scylla_aftermath_bright",
                        "你想到失去的同伴，心情也十分沉重，但至少剩餘的人還能繼續踏上歸途。",
                        "BG",
                        False,
                        False,
                    ),
                ],
                "choices": [],
                "next": "SUMMARY",
            },
            "BRANCH_RIGHT": {
                "pages": [
                    (
                        "charybdis_whirlpool_wreck",
                        "你望向海面中央不斷旋轉的巨大漩渦，心中充滿不安。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_whirlpool_wreck",
                        "那股強大的水流似乎能將周圍的一切吞噬，若是船隻不慎被捲入其中，後果恐怕不堪設想。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_whirlpool_wreck",
                        "然而，左側的岩壁深處似乎藏著某種未知的怪物，你不敢貿然靠近。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_whirlpool_wreck",
                        "你選擇相信自己的航海經驗以及你的船員，你們或許有機會穿越這片海域。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_whirlpool_wreck",
                        "「所有人注意！我們直接穿越漩渦！只要掌握好船隻的方向與速度，就有機會成功通過！」",
                        "BG",
                        False,
                        True,
                    ),
                    (
                        "charybdis_whirlpool_wreck",
                        "你下令調整船隻方向，準備迎向那股強大的水流。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_whirlpool_wreck",
                        "船隊接近漩渦時，海面突然劇烈翻湧。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_whirlpool_wreck",
                        "巨大的水流開始向中央聚集，船隻也隨之猛烈搖晃。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_whirlpool_wreck",
                        "「抓緊船身！穩住方向！」",
                        "BG",
                        False,
                        True,
                    ),
                    (
                        "charybdis_whirlpool_wreck",
                        "你緊握船舵，試圖控制船隻的方向，卻發現一切都是徒勞。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_whirlpool_wreck",
                        "無論你如何調整航向，都無法抵抗那股強大的力量。",
                        "BG",
                        False,
                        False,
                    ),
                    (
                        "charybdis_whirlpool_wreck",
                        "你甚至來不及做出最後的決定，整支船隊便消失在洶湧的海水之中。",
                        "BG",
                        False,
                        False,
                    ),
                    (None, "Bad Ending：被漩渦吞噬", "BAD_ENDING", True, False),
                ],
                "choices": [],
                "next": "GAME_OVER",
            },
            "SUMMARY": {
                "pages": [],
                "choices": [],
                "next": None,
            },
        }

    def reset(self) -> None:
        """進入或重新開始第四關"""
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
                self.active_buttons = [LevelFourButton(rect, text, self.choice_font)]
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
                self.active_buttons.append(LevelFourButton(rect, ch["label"], self.choice_font))
        else:
            self.active_buttons = []

    def _enter_node(self, node_key: str, stats: GameStats, deltas: dict[str, int] | None = None) -> None:
        if deltas is not None:
            self.last_deltas = {
                "crew": deltas.get("crew", 0),
                "leadership": deltas.get("leadership", 0),
                "supplies": deltas.get("supplies", 0),
            }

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
        """處理第四關事件；結算頁點擊『下一關』按鍵回傳 'LEVEL_4_DONE'"""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "MENU"

        if self.current_node == "SUMMARY":
            if self.next_level_button.clicked(event):
                return "LEVEL_4_DONE"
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
                bg_key = "charybdis_scylla_strait"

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