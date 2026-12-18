from pathlib import Path
import pygame
from game_stats import GameStats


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


class TransitionChoiceButton:
    """可點擊的銜接選項按鍵（白色粗體字）"""

    def __init__(self, width: int, height: int, text: str, font: pygame.font.Font) -> None:
        self.text = text
        self.font = font
        self.hovered = False

        max_text_w = int(width * 0.78)
        self.lines = wrap_text_lines(text, font, max_text_w)

        line_h = font.get_linesize() + 10
        text_block_w = max(font.size(line)[0] for line in self.lines)
        text_block_h = line_h * len(self.lines)

        pad_x, pad_y = 38, 22
        btn_w = text_block_w + pad_x * 2
        btn_h = text_block_h + pad_y * 2
        self.rect = pygame.Rect((width - btn_w) // 2, (height - btn_h) // 2, btn_w, btn_h)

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
        bg_alpha = 215 if self.hovered else 175
        fill_color = (55, 95, 135, bg_alpha) if self.hovered else (25, 45, 70, bg_alpha)
        pygame.draw.rect(btn_surf, fill_color, btn_surf.get_rect(), border_radius=16)
        surface.blit(btn_surf, self.rect.topleft)

        border_color = (255, 255, 255) if self.hovered else (210, 225, 240)
        pygame.draw.rect(surface, border_color, self.rect, width=3, border_radius=16)

        line_h = self.font.get_linesize() + 10
        total_h = line_h * len(self.lines)
        start_y = self.rect.centery - total_h // 2 + line_h // 2

        for idx, line in enumerate(self.lines):
            cy = start_y + idx * line_h
            shadow = self.font.render(line, True, (0, 0, 0))
            surface.blit(shadow, shadow.get_rect(center=(self.rect.centerx + 2, cy + 2)))

            txt = self.font.render(line, True, (255, 255, 255))
            surface.blit(txt, txt.get_rect(center=(self.rect.centerx, cy)))


class Level1ToLevel2Transition:
    """第一關與第二關銜接分頁：2 個背景槽位，依第一關是否有拿到補給分流"""

    # 頁面格式：(bg_key, text, is_choice_button)
    # 2 個背景槽位：
    #   "calm_sea_distant_island" -> 【畫面轉到船在平靜一望無垠的海面行駛，很遠處的地方有一座小小的島】
    #   "sea_crew_dialogue"       -> 【背景海面不變，一個船員站到前台和玩家對話】

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height

        self.main_font = get_font(38, bold=True)
        self.option_font = get_font(30, bold=True)
        self.footer_font = get_font(18, bold=True)

        self.backgrounds: dict[str, pygame.Surface | None] = {
            "calm_sea_distant_island": load_bg(width, height, "calm_sea_distant_island"),
            "sea_crew_dialogue": load_bg(width, height, "sea_crew_dialogue"),
        }

        self.text_overlay = pygame.Surface((width, height), pygame.SRCALPHA)
        self.text_overlay.fill((0, 0, 0, 115))

        self.no_supply_pages: list[tuple[str, str, bool]] = [
            ("calm_sea_distant_island", "逃離獨眼巨人的島嶼後，你們繼續航行。", False),
            ("calm_sea_distant_island", "又過去數日，船員們疲憊不堪，你們的物資也在不斷減少。", False),
            ("sea_crew_dialogue", "船員：「船長，我們的食物已經所剩不多，必須要考慮補充了。」", False),
            ("sea_crew_dialogue", "「大家再堅持一下，只要找到下一座島，我們就能補充物資了。」", True),
            ("calm_sea_distant_island", "不久後，遠方終於出現一座島嶼。", False),
            ("calm_sea_distant_island", "「準備登島吧。這次我們也必須小心行動，但至少要獲取物資。」", True),
        ]

        self.has_supply_pages: list[tuple[str, str, bool]] = [
            ("calm_sea_distant_island", "逃離獨眼巨人的島嶼後，你帶領剩餘的船員繼續航行。", False),
            ("calm_sea_distant_island", "這次冒險雖然讓你們付出了代價，但至少成功取得了部分食物，暫時解決了船隊的糧食問題。", False),
            ("calm_sea_distant_island", "「這些補給應該足以支撐一段時間了。」", True),
            ("sea_crew_dialogue", "船員：「船長，我們已經沒有多少力氣繼續航行了。經歷了那場災難，大家都需要好好休息。」", False),
            ("sea_crew_dialogue", "「我明白。我們不能在海上停留太久。只要找到適合停靠的地方，就能讓大家暫時休整。」", True),
            ("calm_sea_distant_island", "不久後，遠方終於出現一座島嶼。", False),
            ("calm_sea_distant_island", "「準備登島吧。但這次我們必須更加小心，不能再讓同伴受到傷害。」", True),
        ]

        self.pages: list[tuple[str, str, bool]] = self.no_supply_pages
        self.current_index = 0
        self.choice_button: TransitionChoiceButton | None = None

    def _refresh_choice_button(self) -> None:
        _, text, is_choice = self.pages[self.current_index]
        if is_choice:
            self.choice_button = TransitionChoiceButton(self.width, self.height, text, self.option_font)
        else:
            self.choice_button = None

    def reset(self, stats: GameStats, level1_supplies_delta: int | None = None) -> None:
        """依第一關補給結果選擇對應銜接線並從第 1 頁開始"""
        if level1_supplies_delta is not None:
            has_supply = level1_supplies_delta > 0
        else:
            has_supply = stats.supplies > 70

        self.pages = self.has_supply_pages if has_supply else self.no_supply_pages
        self.current_index = 0
        self._refresh_choice_button()

    def _is_space_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
            return True
        if event.type == pygame.TEXTINPUT and event.text == " ":
            return True
        return False

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """選項頁需點擊按鍵前進；一般頁按空白鍵前進；結束回傳 'LEVEL_2'"""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "MENU"

        _, _, is_choice = self.pages[self.current_index]

        if is_choice:
            if self.choice_button is not None and self.choice_button.clicked(event):
                if self.current_index < len(self.pages) - 1:
                    self.current_index += 1
                    self._refresh_choice_button()
                    return None
                return "LEVEL_2"
            return None

        if self._is_space_event(event):
            if self.current_index < len(self.pages) - 1:
                self.current_index += 1
                self._refresh_choice_button()
                return None
            return "LEVEL_2"

        return None

    def update(self, mouse_pos: tuple[int, int]) -> None:
        if self.choice_button is not None:
            self.choice_button.update(mouse_pos)

    def _draw_bold_white_text(
        self,
        surface: pygame.Surface,
        text: str,
        font: pygame.font.Font,
        center_pos: tuple[int, int],
        with_shadow: bool,
    ) -> None:
        if with_shadow:
            shadow = font.render(text, True, (0, 0, 0))
            surface.blit(shadow, shadow.get_rect(center=(center_pos[0] + 3, center_pos[1] + 3)))

        surf = font.render(text, True, (255, 255, 255))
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

    def draw(self, surface: pygame.Surface) -> None:
        bg_key, text, is_choice = self.pages[self.current_index]
        bg_surface = self.backgrounds.get(bg_key)
        has_image = bg_surface is not None

        if has_image:
            surface.blit(bg_surface, (0, 0))
            surface.blit(self.text_overlay, (0, 0))
        else:
            surface.fill((12, 22, 36))

        if is_choice and self.choice_button is not None:
            self.choice_button.draw(surface)
            self._draw_footer_hint(surface, "請點擊上方選項按鍵繼續", has_image=has_image)
        else:
            max_text_width = int(self.width * 0.82)
            lines = wrap_text_lines(text, self.main_font, max_text_width)

            line_height = self.main_font.get_linesize() + 14
            total_height = line_height * len(lines)
            start_y = (self.height - total_height) // 2 + line_height // 2

            for idx, line in enumerate(lines):
                self._draw_bold_white_text(
                    surface=surface,
                    text=line,
                    font=self.main_font,
                    center_pos=(self.width // 2, start_y + idx * line_height),
                    with_shadow=has_image,
                )

            self._draw_footer_hint(surface, "按空白鍵繼續，然後跳轉下一頁", has_image=has_image) 