import math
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


def draw_gold_star(
    surface: pygame.Surface,
    center: tuple[int, int],
    outer_radius: int,
    inner_radius: int,
    fill_color: tuple[int, int, int] = (255, 215, 110),
    outline_color: tuple[int, int, int] = (120, 82, 12),
) -> None:
    """在指定中心點繪製五角星"""
    points: list[tuple[float, float]] = []
    cx, cy = center
    for i in range(10):
        angle = -math.pi / 2 + i * (math.pi / 5)
        r = outer_radius if i % 2 == 0 else inner_radius
        px = cx + math.cos(angle) * r
        py = cy + math.sin(angle) * r
        points.append((px, py))

    shadow_points = [(px + 2, py + 3) for px, py in points]
    pygame.draw.polygon(surface, (0, 0, 0), shadow_points)
    pygame.draw.polygon(surface, fill_color, points)
    pygame.draw.polygon(surface, outline_color, points, width=2)


class EndingScreen:
    """結局畫面：支援三星／二星／一星 Happy Ending 與 True Ending"""

    # 頁面格式：(bg_key, text, mode, is_title, star_count)
    # mode: "BG" | "BLACK_WHITE"

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height

        self.title_font = get_font(56, bold=True)
        self.congrats_font = get_font(68, bold=True)
        self.main_font = get_font(36, bold=True)
        self.footer_font = get_font(18, bold=True)

        bg_keys = ["hend3", "hend2", "hend1", "trueend1", "trueend2"]
        self.backgrounds: dict[str, pygame.Surface | None] = {
            key: load_bg(width, height, key) for key in bg_keys
        }

        self.text_overlay = pygame.Surface((width, height), pygame.SRCALPHA)
        self.text_overlay.fill((0, 0, 0, 120))

        self.pages: list[tuple[str | None, str, str, bool, int]] = []
        self.step_index = 0
        self.finished = False

    def _build_happy_ending_pages(self, crew: int) -> list[tuple[str | None, str, str, bool, int]]:
        common_start: list[tuple[str | None, str, str, bool, int]] = [
            (None, "Congrats！", "BLACK_WHITE", True, 0),
        ]

        if crew > 40:
            return common_start + [
                ("hend3", "Happy Ending：榮耀的歸鄉", "BG", True, 3),
                ("hend3", "船員們最終遵守了你的命令，沒有人觸碰島上的牲畜。", "BG", False, 0),
                ("hend3", "經過短暫休整，你帶領船隊再次啟程。", "BG", False, 0),
                ("hend3", "數日後，伊薩卡終於出現在眼前。", "BG", False, 0),
                ("hend3", "船員們望著闊別已久的故鄉，激動地歡呼起來。", "BG", False, 0),
                ("hend3", "這趟旅程雖然奪走了部分同伴，卻沒能擊垮你們。", "BG", False, 0),
                ("hend3", "你成功帶領多數船員平安返鄉，為這場漫長的冒險寫下了最榮耀的結局。", "BG", False, 0),
                (None, "歡迎回家！", "BLACK_WHITE", False, 0),
            ]

        if 30 <= crew <= 40:
            return common_start + [
                ("hend2", " Happy Ending：希望的歸鄉", "BG", True, 2),
                ("hend2", "船員們最終遵守了你的命令，沒有人觸碰島上的牲畜。", "BG", False, 0),
                ("hend2", "儘管一路上已經失去了不少同伴，你仍然帶領剩餘的船員繼續航行。", "BG", False, 0),
                ("hend2", "數日後，伊薩卡終於出現在眼前。", "BG", False, 0),
                ("hend2", "倖存的船員望著闊別已久的故鄉，不禁熱淚盈眶。", "BG", False, 0),
                ("hend2", "這趟旅程充滿了犧牲，但還好，希望沒有被大海吞噬。", "BG", False, 0),
                (None, "歡迎回家！", "BLACK_WHITE", False, 0),
            ]

        return common_start + [
            ("hend1", " Happy Ending：殘缺的歸鄉", "BG", True, 1),
            ("hend1", "船員們最終遵守了你的命令，沒有人觸碰島上的牲畜。", "BG", False, 0),
            ("hend1", "你帶領僅存的同伴離開島嶼，繼續踏上返鄉之路。", "BG", False, 0),
            ("hend1", "當伊薩卡終於出現在海平線上時，船上卻沒有多少歡呼聲。", "BG", False, 0),
            ("hend1", "曾經浩浩蕩蕩的船隊，如今只剩下寥寥數人。", "BG", False, 0),
            ("hend1", "你們終究回到了故鄉，但那些留在旅途中的同伴，再也沒有機會踏上這片土地。", "BG", False, 0),
            (None, "你們回家了，只是這趟旅程的代價太過沉重", "BLACK_WHITE", False, 0),
        ]

    def _build_true_ending_pages(self) -> list[tuple[str | None, str, str, bool, int]]:
        return [
            ("trueend1", "True Ending：最後倖存者", "BG", True, 0),
            ("trueend1", "你的命令最終沒能阻止船員。", "BG", False, 0),
            ("trueend1", "他們趁你分身乏術的時候，宰殺了島上的聖牛。", "BG", False, 0),
            ("trueend1", "太陽神赫利俄斯得知此事後勃然大怒，向宙斯請求懲罰。", "BG", False, 0),
            ("trueend1", "離開島嶼後，宙斯降下雷霆，擊毀了你們的船隻。", "BG", False, 0),
            ("trueend1", "所有船員都在這場災難中喪命，只有你獨自漂流在茫茫大海之上。", "BG", False, 0),
            ("trueend2", "經過漫長的漂泊，你終於再次看見伊薩卡的海岸。", "BG", False, 0),
            ("trueend2", "你回來了，卻再也沒有任何同伴陪伴在你身旁。", "BG", False, 0),
            (None, "你是整支船隊唯一的倖存者。", "BLACK_WHITE", False, 0),
        ]

    def reset(self, stats: GameStats, is_true_ending: bool) -> None:
        """依是否走反抗路線與目前船員數建立結局分頁"""
        if is_true_ending:
            self.pages = self._build_true_ending_pages()
        else:
            self.pages = self._build_happy_ending_pages(stats.crew)
        self.step_index = 0
        self.finished = False

    def _is_space_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
            return True
        if event.type == pygame.TEXTINPUT and event.text == " ":
            return True
        return False

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """處理結局畫面事件；全部播放完畢後按空白鍵或點擊滑鼠回傳 'MENU'"""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "MENU"

        advance = self._is_space_event(event) or (
            event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
        )
        if not advance:
            return None

        if self.finished:
            return "MENU"

        if self.step_index < len(self.pages) - 1:
            self.step_index += 1
        else:
            self.finished = True

        return None

    def update(self, mouse_pos: tuple[int, int]) -> None:
        pass

    def _draw_text_line(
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

    def _draw_stars_above_title(self, surface: pygame.Surface, star_count: int, title_top_y: int) -> None:
        if star_count <= 0:
            return

        outer_r = 22
        inner_r = 10
        spacing = 64
        total_w = spacing * (star_count - 1)
        start_x = self.width // 2 - total_w // 2
        star_y = title_top_y - 36

        for i in range(star_count):
            sx = start_x + i * spacing
            draw_gold_star(
                surface=surface,
                center=(sx, star_y),
                outer_radius=outer_r,
                inner_radius=inner_r,
            )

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
        if not self.pages:
            surface.fill((0, 0, 0))
            return

        bg_key, text, mode, is_title, star_count = self.pages[self.step_index]
        bg_surf = self.backgrounds.get(bg_key) if bg_key else None
        has_image = (bg_surf is not None) and (mode == "BG")

        if has_image:
            surface.blit(bg_surf, (0, 0))
            surface.blit(self.text_overlay, (0, 0))
        else:
            surface.fill((0, 0, 0))

        gold = (255, 215, 110)
        white = (255, 255, 255)

        if text == "Congrats！":
            active_font = self.congrats_font
            text_color = white
        elif is_title:
            active_font = self.title_font
            text_color = gold
        else:
            active_font = self.main_font
            text_color = white

        max_text_width = int(self.width * 0.84)
        lines = wrap_text_lines(text, active_font, max_text_width)

        line_height = active_font.get_linesize() + 14
        total_height = line_height * len(lines)
        start_y = (self.height - total_height) // 2 + line_height // 2

        if is_title and star_count > 0:
            first_line_top = start_y - line_height // 2
            self._draw_stars_above_title(surface, star_count, first_line_top)

        for idx, line in enumerate(lines):
            self._draw_text_line(
                surface=surface,
                text=line,
                font=active_font,
                center_pos=(self.width // 2, start_y + idx * line_height),
                color=text_color,
                with_shadow=has_image,
            )

        if self.finished:
            footer_text = "結局已結束，按空白鍵或點擊畫面回到主選單"
        else:
            footer_text = "按空白鍵或點擊畫面繼續"

        self._draw_footer_hint(surface, footer_text, has_image=has_image)