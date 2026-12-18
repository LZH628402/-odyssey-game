from pathlib import Path
import pygame


def get_font(size: int, bold: bool = False) -> pygame.font.Font:
    """依序尋找系統內建中文字體，並支援加粗設定"""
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


def load_intro_bg(width: int, height: int, image_base_name: str) -> pygame.Surface | None:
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


class IntroScreen:
    """背景介紹分頁（共 16 頁）：全白色粗體字、空白鍵換頁、底端固定小提示"""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height

        self.main_font = get_font(40, bold=True)
        self.name_font = get_font(60, bold=True)
        self.footer_font = get_font(18, bold=True)

        self.backgrounds: dict[str, pygame.Surface | None] = {
            "intro1": load_intro_bg(width, height, "intro1"),
            "intro2": load_intro_bg(width, height, "intro2"),
            "intro3": load_intro_bg(width, height, "intro3"),
        }

        self.text_overlay = pygame.Surface((width, height), pygame.SRCALPHA)
        self.text_overlay.fill((0, 0, 0, 110))

        self.pages: list[tuple[str | None, str, bool]] = [
            (None, "“特洛伊戰爭結束了！我們勝利了！”", False),            
            ("intro2", "你聽到希臘聯軍的狂歡震耳欲聾，勝利者在特洛伊城的斷壁殘垣中高歌豪飲。", False),            
            ("intro2", "你看到特洛伊人屍橫遍野，戰敗者在痛哭哀號中目睹賴以生存的家園被踐踏。", False),            
            ("intro2", "你忽然想起你的家鄉，與闊別十年的妻兒。", False),                
            ("intro2", "在遼闊未知的海洋彼端，伊薩卡正翹首盼望著你的歸來。", False),            
            ("intro2", "然而，眾神似乎另有安排，你的歸途註定是一段坎坷的征程。", False),            
            (None, "奧德修斯", False),            
            (None, "——這是你的名字，", False),           
            (None, "這是屬於你的故事，", False),            
            (None, "但你並非孤身一人。", False),                
            ("intro3", "五十名忠誠的船員與你同行，他們將自己的性命託付於你的智慧與領導。", False),            
            ("intro3", "但請別忘記：每一個決定都伴隨著代價。", False),            
            ("intro3", "一次錯誤的判斷，或許就會讓你失去那些追隨你的人。", False), 
            ("intro3", "你是否有足夠的智慧，克服眾神設下的考驗？", False),
            ("intro3", "你是否能守護那些將性命交付於你的同伴？", False),
        ]

        self.current_index = 0
        self.footer_text = "按空白鍵繼續，然後跳轉下一頁"

    def reset(self) -> None:
        self.current_index = 0

    def handle_event(self, event: pygame.event.Event) -> str | None:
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

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "MENU"

        return None

    def update(self, mouse_pos: tuple[int, int]) -> None:
        pass

    def _draw_bold_white_text(
        self,
        surface: pygame.Surface,
        text: str,
        font: pygame.font.Font,
        center_pos: tuple[int, int],
        with_shadow: bool,
    ) -> None:
        white = (255, 255, 255)
        if with_shadow:
            shadow = font.render(text, True, (0, 0, 0))
            surface.blit(shadow, shadow.get_rect(center=(center_pos[0] + 3, center_pos[1] + 3)))

        surf = font.render(text, True, white)
        surface.blit(surf, surf.get_rect(center=center_pos))

    def _draw_footer_hint(self, surface: pygame.Surface, has_image: bool) -> None:
        hint_surf = self.footer_font.render(self.footer_text, True, (255, 255, 255))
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
        bg_key, text, is_featured = self.pages[self.current_index]
        has_image = False

        if bg_key is None:
            surface.fill((0, 0, 0))
        else:
            bg_surface = self.backgrounds.get(bg_key)
            if bg_surface is not None:
                has_image = True
                surface.blit(bg_surface, (0, 0))
                if text:
                    surface.blit(self.text_overlay, (0, 0))
            else:
                surface.fill((0, 0, 0))

        if text:
            active_font = self.name_font if is_featured else self.main_font
            max_text_width = int(self.width * 0.82)
            lines = wrap_text_lines(text, active_font, max_text_width)

            line_height = active_font.get_linesize() + 14
            total_height = line_height * len(lines)
            start_y = (self.height - total_height) // 2 + line_height // 2

            for idx, line in enumerate(lines):
                self._draw_bold_white_text(
                    surface=surface,
                    text=line,
                    font=active_font,
                    center_pos=(self.width // 2, start_y + idx * line_height),
                    with_shadow=has_image,
                )

        self._draw_footer_hint(surface, has_image=has_image)