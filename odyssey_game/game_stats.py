from pathlib import Path
import pygame


class GameStats:
    """貫穿整個遊戲的核心數值：船員、領導力、補給"""

    def __init__(
        self,
        crew: int = 50,
        leadership: int = 70,
        supplies: int = 70,
        max_crew: int = 50,
    ) -> None:
        self.max_crew = max_crew
        self.crew = crew
        self.leadership = leadership
        self.supplies = supplies

    def reset(self) -> None:
        """重新開始遊戲時重設為初始數值"""
        self.crew = self.max_crew
        self.leadership = 70
        self.supplies = 70

    def modify(self, crew: int = 0, leadership: int = 0, supplies: int = 0) -> None:
        """依事件或關卡結果調整數值，並確保數值不越界"""
        self.crew = max(0, min(self.max_crew, self.crew + crew))
        self.leadership = max(0, min(100, self.leadership + leadership))
        self.supplies = max(0, min(100, self.supplies + supplies))

    def get_display_items(self) -> list[str]:
        """取得三個數值的標準顯示文字"""
        return [
            f"船員：{self.crew}人",
            f"領導力：{self.leadership}/100",
            f"補給：{self.supplies}%",
        ]


class SummaryActionButton:
    """結算畫面專用的可點擊按鍵（『開始第一關』／『下一關』／『結局』）"""

    def __init__(self, rect: pygame.Rect, text: str, font: pygame.font.Font) -> None:
        self.rect = rect
        self.text = text
        self.font = font
        self.hovered = False

    def update(self, mouse_pos: tuple[int, int]) -> None:
        self.hovered = self.rect.collidepoint(mouse_pos)

    def clicked(self, event: pygame.event.Event) -> bool:
        return (
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        )

    def draw(self, surface: pygame.Surface) -> None:
        fill_color = (82, 132, 88) if self.hovered else (46, 86, 54)
        border_color = (255, 255, 255) if self.hovered else (215, 235, 215)

        pygame.draw.rect(surface, fill_color, self.rect, border_radius=12)
        pygame.draw.rect(surface, border_color, self.rect, width=3, border_radius=12)

        shadow = self.font.render(self.text, True, (0, 0, 0))
        surface.blit(shadow, shadow.get_rect(center=(self.rect.centerx + 2, self.rect.centery + 2)))

        label = self.font.render(self.text, True, (255, 255, 255))
        surface.blit(label, label.get_rect(center=self.rect.center))


def draw_stats_summary_screen(
    surface: pygame.Surface,
    stats: GameStats,
    box_font: pygame.font.Font,
    hint_font: pygame.font.Font,
    action_button: SummaryActionButton | None = None,
    hint_text: str = "請點擊『開始第一關』按鍵繼續",
) -> None:
    """黑背景 + 三個卡其方框框住數值（白色粗體字）+ 結算操作按鍵"""
    width, height = surface.get_size()

    # 1. 純黑背景
    surface.fill((0, 0, 0))

    # 2. 三個卡其色方框設定
    khaki_fill = (195, 176, 125)     # 卡其底色
    khaki_border = (225, 208, 160)   # 較亮的卡其邊框
    white = (255, 255, 255)          # 白色粗體字

    items = stats.get_display_items()
    box_w = 320
    box_h = 110
    gap = 40
    total_w = box_w * len(items) + gap * (len(items) - 1)
    start_x = (width - total_w) // 2
    box_y = (height - box_h) // 2 - 25 if action_button is not None else (height - box_h) // 2

    for idx, label in enumerate(items):
        bx = start_x + idx * (box_w + gap)
        rect = pygame.Rect(bx, box_y, box_w, box_h)

        # 卡其方框與邊框
        pygame.draw.rect(surface, khaki_fill, rect, border_radius=12)
        pygame.draw.rect(surface, khaki_border, rect, width=3, border_radius=12)

        # 框內白色粗體字（加微弱深色陰影讓白字更跳出來）
        shadow = box_font.render(label, True, (65, 58, 38))
        surface.blit(shadow, shadow.get_rect(center=(rect.centerx + 2, rect.centery + 2)))

        txt_surf = box_font.render(label, True, white)
        surface.blit(txt_surf, txt_surf.get_rect(center=rect.center))

    if action_button is not None:
        action_button.draw(surface)

    # 底端白色粗體提示字
    hint_surf = hint_font.render(hint_text, True, white)
    surface.blit(hint_surf, hint_surf.get_rect(center=(width // 2, height - 32)))