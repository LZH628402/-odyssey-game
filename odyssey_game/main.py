from pathlib import Path
import sys
import pygame
from ending_screen import EndingScreen
from game_stats import GameStats, SummaryActionButton, draw_stats_summary_screen
from intro_screen import IntroScreen
from level1_to_level2_transition import Level1ToLevel2Transition
from level_five import LevelFiveScreen
from level_four import LevelFourScreen
from level_one import LevelOneScreen
from level_three import LevelThreeScreen
from level_two import LevelTwoScreen
from lotus_transition import LotusTransitionScreen


class StartButton:
    """開始按鈕類別：負責繪製、滑鼠懸停變色與點擊偵測"""

    def __init__(
        self,
        rect: pygame.Rect,
        text: str,
        font: pygame.font.Font,
        normal_color: tuple[int, int, int],
        hover_color: tuple[int, int, int],
        text_color: tuple[int, int, int] = (255, 255, 255),
    ) -> None:
        self.rect = rect
        self.text = text
        self.font = font
        self.normal_color = normal_color
        self.hover_color = hover_color
        self.text_color = text_color
        self.hovered = False

    def update(self, mouse_pos: tuple[int, int]) -> None:
        self.hovered = self.rect.collidepoint(mouse_pos)

    def draw(self, surface: pygame.Surface) -> None:
        color = self.hover_color if self.hovered else self.normal_color
        pygame.draw.rect(surface, color, self.rect, border_radius=14)
        pygame.draw.rect(surface, (255, 255, 255), self.rect, width=2, border_radius=14)

        text_surface = self.font.render(self.text, True, self.text_color)
        text_rect = text_surface.get_rect(center=self.rect.center)
        surface.blit(text_surface, text_rect)

    def clicked(self, event: pygame.event.Event) -> bool:
        return (
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        )


def make_gradient_background(width: int, height: int) -> pygame.Surface:
    """沒有背景圖時，用純 Python 產生漸層背景"""
    bg = pygame.Surface((width, height))
    top_rgb = (25, 40, 80)
    bottom_rgb = (80, 40, 110)

    for y in range(height):
        t = y / max(height - 1, 1)
        r = int(top_rgb[0] + (bottom_rgb[0] - top_rgb[0]) * t)
        g = int(top_rgb[1] + (bottom_rgb[1] - top_rgb[1]) * t)
        b = int(top_rgb[2] + (bottom_rgb[2] - top_rgb[2]) * t)
        pygame.draw.line(bg, (r, g, b), (0, y), (width, y))
    return bg


def load_game_background(width: int, height: int, image_name: str = "background.png") -> pygame.Surface:
    """等比例放大並填滿視窗不留白（Cover），同時盡量保留畫面主體"""
    base_dir = Path(__file__).resolve().parent
    image_path = base_dir / image_name

    try:
        img = pygame.image.load(str(image_path)).convert()
        img_w, img_h = img.get_size()

        scale = max(width / img_w, height / img_h)
        new_w = round(img_w * scale)
        new_h = round(img_h * scale)
        scaled_img = pygame.transform.smoothscale(img, (new_w, new_h))

        max_x = max(new_w - width, 0)
        max_y = max(new_h - height, 0)
        crop_x = max_x // 2
        crop_y = round(max_y * 0.55)

        crop_rect = pygame.Rect(crop_x, crop_y, width, height)
        return scaled_img.subsurface(crop_rect).copy()
    except Exception:
        return make_gradient_background(width, height)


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


def draw_spaced_text(
    surface: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    center_y: int,
    letter_spacing: int = 14,
    text_color: tuple[int, int, int] = (255, 255, 255),
    shadow_color: tuple[int, int, int] = (0, 0, 0),
    shadow_offset: tuple[int, int] = (4, 4),
) -> None:
    """水平置中繪製可自訂字距與顏色的標題文字（含陰影）"""
    if not text:
        return

    char_surfaces = [font.render(ch, True, text_color) for ch in text]
    shadow_surfaces = [font.render(ch, True, shadow_color) for ch in text]

    total_width = sum(surf.get_width() for surf in char_surfaces) + letter_spacing * (len(char_surfaces) - 1)
    start_x = (surface.get_width() - total_width) // 2

    current_x = start_x
    for idx, surf in enumerate(char_surfaces):
        rect = surf.get_rect(midleft=(current_x, center_y))

        shadow_rect = shadow_surfaces[idx].get_rect(
            midleft=(current_x + shadow_offset[0], center_y + shadow_offset[1])
        )
        surface.blit(shadow_surfaces[idx], shadow_rect)
        surface.blit(surf, rect)

        current_x += surf.get_width() + letter_spacing


def run_game() -> None:
    pygame.init()
    width, height = 1280, 720
    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("奧德賽：漫漫歸途")
    clock = pygame.time.Clock()

    title_font = get_font(66, bold=True)
    button_font = get_font(38, bold=True)
    summary_btn_font = get_font(26, bold=True)
    stats_box_font = get_font(34, bold=True)
    stats_hint_font = get_font(22, bold=True)

    background = load_game_background(width, height, "background.png")
    btn_w, btn_h = 260, 74
    start_button = StartButton(
        rect=pygame.Rect((width - btn_w) // 2, int(height * 0.70), btn_w, btn_h),
        text="開始遊戲",
        font=button_font,
        normal_color=(35, 145, 55),
        hover_color=(55, 195, 80),
    )

    l1_btn_w, l1_btn_h = 240, 62
    start_level_one_button = SummaryActionButton(
        rect=pygame.Rect((width - l1_btn_w) // 2, height - 135, l1_btn_w, l1_btn_h),
        text="開始第一關",
        font=summary_btn_font,
    )

    stats = GameStats(crew=50, leadership=80, supplies=80)
    intro_screen = IntroScreen(width, height)
    lotus_screen = LotusTransitionScreen(width, height)
    level_one_screen = LevelOneScreen(width, height)
    l1_l2_transition = Level1ToLevel2Transition(width, height)
    level_two_screen = LevelTwoScreen(width, height)
    level_three_screen = LevelThreeScreen(width, height)
    level_four_screen = LevelFourScreen(width, height)
    level_five_screen = LevelFiveScreen(width, height)
    ending_screen = EndingScreen(width, height)
    state = "MENU"

    while True:
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if state == "MENU":
                if start_button.clicked(event):
                    stats.reset()
                    intro_screen.reset()
                    state = "INTRO"
            elif state == "INTRO":
                next_state = intro_screen.handle_event(event)
                if next_state == "LEVEL_1":
                    lotus_screen.reset()
                    state = "LOTUS_TRANSITION"
                elif next_state == "MENU":
                    state = "MENU"
            elif state == "LOTUS_TRANSITION":
                next_state = lotus_screen.handle_event(event)
                if next_state == "LEVEL_1":
                    state = "STATS_SUMMARY"
                elif next_state == "MENU":
                    state = "MENU"
            elif state == "STATS_SUMMARY":
                if start_level_one_button.clicked(event):
                    level_one_screen.reset()
                    state = "LEVEL_1"
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    state = "MENU"
            elif state == "LEVEL_1":
                next_state = level_one_screen.handle_event(event, stats)
                if next_state == "LEVEL_1_DONE":
                    l1_l2_transition.reset(
                        stats=stats,
                        level1_supplies_delta=level_one_screen.last_deltas.get("supplies"),
                    )
                    state = "L1_L2_TRANSITION"
                elif next_state == "MENU":
                    state = "MENU"
            elif state == "L1_L2_TRANSITION":
                next_state = l1_l2_transition.handle_event(event)
                if next_state == "LEVEL_2":
                    level_two_screen.reset()
                    state = "LEVEL_2"
                elif next_state == "MENU":
                    state = "MENU"
            elif state == "LEVEL_2":
                next_state = level_two_screen.handle_event(event, stats)
                if next_state == "LEVEL_2_DONE":
                    got_siren_info = level_two_screen.last_deltas.get("leadership", 0) > 0
                    level_three_screen.reset(has_siren_info=got_siren_info)
                    state = "LEVEL_3"
                elif next_state == "MENU":
                    state = "MENU"
            elif state == "LEVEL_3":
                next_state = level_three_screen.handle_event(event, stats)
                if next_state == "LEVEL_3_DONE":
                    level_four_screen.reset()
                    state = "LEVEL_4"
                elif next_state == "MENU":
                    state = "MENU"
            elif state == "LEVEL_4":
                next_state = level_four_screen.handle_event(event, stats)
                if next_state == "LEVEL_4_DONE":
                    level_five_screen.reset()
                    state = "LEVEL_5"
                elif next_state == "MENU":
                    state = "MENU"
            elif state == "LEVEL_5":
                next_state = level_five_screen.handle_event(event, stats)
                if next_state == "LEVEL_5_DONE":
                    ending_screen.reset(stats=stats, is_true_ending=level_five_screen.is_true_ending)
                    state = "ENDING"
                elif next_state == "MENU":
                    state = "MENU"
            elif state == "ENDING":
                next_state = ending_screen.handle_event(event)
                if next_state == "MENU":
                    state = "MENU"

        if state == "MENU":
            start_button.update(mouse_pos)
            screen.blit(background, (0, 0))

            dark_layer = pygame.Surface((width, height), pygame.SRCALPHA)
            dark_layer.fill((0, 0, 0, 70))
            screen.blit(dark_layer, (0, 0))

            draw_spaced_text(
                surface=screen,
                text="奧德賽：漫漫歸途",
                font=title_font,
                center_y=int(height * 0.32),
                letter_spacing=14,
                text_color=(255, 215, 110),
                shadow_color=(0, 0, 0),
                shadow_offset=(4, 4),
            )

            start_button.draw(screen)

        elif state == "INTRO":
            intro_screen.update(mouse_pos)
            intro_screen.draw(screen)

        elif state == "LOTUS_TRANSITION":
            lotus_screen.update(mouse_pos)
            lotus_screen.draw(screen)

        elif state == "STATS_SUMMARY":
            start_level_one_button.update(mouse_pos)
            draw_stats_summary_screen(
                screen,
                stats,
                stats_box_font,
                stats_hint_font,
                action_button=start_level_one_button,
                hint_text="請點擊『開始第一關』按鍵繼續",
            )

        elif state == "LEVEL_1":
            level_one_screen.update(mouse_pos)
            level_one_screen.draw(screen, stats)

        elif state == "L1_L2_TRANSITION":
            l1_l2_transition.update(mouse_pos)
            l1_l2_transition.draw(screen)

        elif state == "LEVEL_2":
            level_two_screen.update(mouse_pos)
            level_two_screen.draw(screen, stats)

        elif state == "LEVEL_3":
            level_three_screen.update(mouse_pos)
            level_three_screen.draw(screen, stats)

        elif state == "LEVEL_4":
            level_four_screen.update(mouse_pos)
            level_four_screen.draw(screen, stats)

        elif state == "LEVEL_5":
            level_five_screen.update(mouse_pos)
            level_five_screen.draw(screen, stats)

        elif state == "ENDING":
            ending_screen.update(mouse_pos)
            ending_screen.draw(screen)

        pygame.display.flip()
        clock.tick(60)


if __name__ == "__main__":
    run_game()