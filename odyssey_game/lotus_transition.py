from pathlib import Path
import pygame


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


def load_transition_bg(width: int, height: int, image_base_name: str) -> pygame.Surface | None:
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

        crop_rect = pygame.Rect(crop_x, crop_y, width, height)
        return scaled_img.subsurface(crop_rect).copy()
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


class ChoiceButton:
    """劇情選項按鍵：支援滑鼠懸停效果與點擊偵測（白色粗體文字）"""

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


class LotusTransitionScreen:
    """背景介紹與關卡一的銜接分頁：蓮花島（共 13 頁，含三幕背景與選項按鍵）"""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height

        self.main_font = get_font(38, bold=True)
        self.option_font = get_font(32, bold=True)
        self.footer_font = get_font(18, bold=True)

        # 載入三張銜接背景圖（支援 .png / .jpg / .jpeg / .webp）
        self.backgrounds: dict[str, pygame.Surface | None] = {
            "lotus1": load_transition_bg(width, height, "lotus1"),
            "lotus2": load_transition_bg(width, height, "lotus2"),
            "lotus3": load_transition_bg(width, height, "lotus3"),
        }

        self.text_overlay = pygame.Surface((width, height), pygame.SRCALPHA)
        self.text_overlay.fill((0, 0, 0, 115))

        # 頁面定義：(背景鍵名, 顯示文字, 是否為選項按鍵頁)
        self.pages: list[tuple[str, str, bool]] = [
            # 第一幕：船上眺望海面 (lotus1)
            ("lotus1", "海風吹起船帆，你帶領著船隊，逐漸將特洛伊城拋在身後。", False),
            ("lotus1", "船員們站在甲板上，望向遙遠的海平線。", False),
            ("lotus1", "你們滿懷對歸鄉的渴盼，但沒有人知道，眾神為你們預備了多少困難險阻……", False),
            # 第二幕：島民捧蓮花、船員吃蓮花、奧德修斯擺手拒絕 (lotus2)
            ("lotus2", "航行數日後，你的船隊抵達了一座寧靜的島嶼。", False),
            ("lotus2", "島上的居民熱情地招待你們，並邀請你們品嚐當地特有的蓮花。", False),
            ("lotus2", "你的謹慎使你婉言拒絕了他們的好意。", False),
            ("lotus2", "“朋友們，是時候繼續踏上旅途了。伊薩卡還在等著我們。”", True),
            # 第三幕：蓮花島背景、船員站在前台帶著詭異幸福微笑 (lotus3)
            ("lotus3", "“伊薩卡是什麼？”", False),
            ("lotus3", "面對你的催促，吃下蓮花的船員露出天真的笑容，但他們的話語令你不寒而栗。", False),
            ("lotus3", "他們忘記了歸鄉的念頭，不願離開。", False),
            ("lotus3", "察覺異狀的你，立即下令全員撤回船上。", False),
            ("lotus3", "你們順利離開了這座充滿誘惑的島嶼，受到影響的船員隨之恢復神智。", False),
            ("lotus3", "你也意識到，歸途上的危險遠比想像中更加難以預測。", False),
        ]

        option_text = self.pages[6][1]
        self.choice_button = ChoiceButton(width, height, option_text, self.option_font)

        self.current_index = 0
        self.space_hint = "按空白鍵繼續，然後跳轉下一頁"
        self.click_hint = "請點擊上方選項按鍵繼續"

    def reset(self) -> None:
        """進入蓮花島銜接劇情時從第 1 頁開始"""
        self.current_index = 0

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """一般頁面按空白鍵前進；選項頁需點擊按鍵；全部結束回傳 'LEVEL_1'"""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "MENU"

        _, _, is_choice_page = self.pages[self.current_index]

        if is_choice_page:
            if self.choice_button.clicked(event):
                self.current_index += 1
            return None

        is_next_page = False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
            is_next_page = True
        elif event.type == pygame.TEXTINPUT and event.text == " ":
            is_next_page = True

        if is_next_page:
            if self.current_index < len(self.pages) - 1:
                self.current_index += 1
                return None
            return "LEVEL_1"

        return None

    def update(self, mouse_pos: tuple[int, int]) -> None:
        _, _, is_choice_page = self.pages[self.current_index]
        if is_choice_page:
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
        bg_key, text, is_choice_page = self.pages[self.current_index]
        bg_surface = self.backgrounds.get(bg_key)
        has_image = bg_surface is not None

        if has_image:
            surface.blit(bg_surface, (0, 0))
            surface.blit(self.text_overlay, (0, 0))
        else:
            surface.fill((12, 22, 36))

        if is_choice_page:
            self.choice_button.draw(surface)
            self._draw_footer_hint(surface, self.click_hint, has_image=has_image)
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

            self._draw_footer_hint(surface, self.space_hint, has_image=has_image)