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


class ChoiceOptionButton:
    """可點擊的劇情選項按鍵（白色粗體字）"""

    def __init__(
        self,
        rect: pygame.Rect,
        text: str,
        font: pygame.font.Font,
    ) -> None:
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
        fill = (60, 100, 140, alpha) if self.hovered else (24, 42, 66, alpha)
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


class LevelOneScreen:
    """第一關：獨眼巨人（13 個背景槽位、分歧劇情、可點擊選項按鍵與結算黑屏卡其三框）"""

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height

        self.title_font = get_font(64, bold=True)
        self.main_font = get_font(36, bold=True)
        self.choice_font = get_font(26, bold=True)
        self.summary_box_font = get_font(34, bold=True)
        self.summary_delta_font = get_font(20, bold=True)
        self.footer_font = get_font(18, bold=True)

        bg_keys = [
            "cyclops_desert_shore",
            "cyclops_cave_food",
            "cyclops_crew_food",
            "cyclops_forest_outside",
            "cyclops_crew_forest",
            "cyclops_cave_giant_backlit",
            "cyclops_fight_charge",
            "cyclops_fight_chaos",
            "cyclops_fight_ship_wave",
            "cyclops_trick_wine",
            "cyclops_trick_asleep",
            "cyclops_trick_blinded",
            "cyclops_sheep_escape",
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
        self.active_buttons: list[ChoiceOptionButton] = []
        self.last_deltas: dict[str, int] = {"crew": 0, "leadership": 0, "supplies": 0}
        self.applied_stats = False

    def _build_story_nodes(self) -> dict[str, dict]:
        """建立第一關完整分歧劇情節點"""
        return {
            "START": {
                "pages": [
                    (None, "第一關：獨眼巨人", "BLACK_WHITE", True),
                    ("cyclops_desert_shore", "又航行數日，你和船員們來到一座看似無人居住的島嶼。", "BG", False),
                    ("cyclops_desert_shore", "為了尋找食物與補給，你決定帶領部分船員上岸探索。", "BG", False),
                    ("cyclops_cave_food", "遠處，一座巨大的洞穴映入眼簾。", "BG", False),
                    ("cyclops_cave_food", "走進洞穴，你們看到成堆的乳酪和肥壯的羊群。", "BG", False),
                    ("cyclops_cave_food", "洞穴中央有一座已經熄滅的火堆。", "BG", False),
                    ("cyclops_cave_food", "你注意到地上散落的器具不像是常人可以使用的尺寸。", "BG", False),
                    ("cyclops_crew_food", "船員：「船長！這裡有好多食物，我們可以補充物資了！」", "BG", False),
                ],
                "choices": [
                    {
                        "label": "「先別急著拿取，這裡看起來不像是無人看守，先撤到洞外觀察情況……」",
                        "next": "BRANCH_A",
                        "deltas": {"crew": 0, "leadership": 3, "supplies": -10},
                    },
                    {
                        "label": "「來吧！朋友們！抓緊時間，能拿多少是多少！」",
                        "next": "BRANCH_B_INTRO",
                        "deltas": {"crew": 0, "leadership": 0, "supplies": 0},
                    },
                ],
                "next": None,
            },
            "BRANCH_A": {
                "pages": [
                    ("cyclops_forest_outside", "你帶著船員在洞外的樹林裡隱蔽身形。", "BG", False),
                    ("cyclops_forest_outside", "你們目睹一個容貌可怖的獨眼巨人走入洞穴。", "BG", False),
                    ("cyclops_crew_forest", "船員：「船長，你是對的，那個怪物看上去可不好惹！我們現在該怎麼辦？」", "BG", False),
                    ("cyclops_crew_forest", "「走吧，看來物資只能到下一個島再補充了……」", "BG", False),
                ],
                "choices": [],
                "next": "SUMMARY",
            },
            "BRANCH_B_INTRO": {
                "pages": [
                    ("cyclops_cave_giant_backlit", "突然，洞穴外傳來沉重的腳步聲，地面隨之震動。", "BG", False),
                    ("cyclops_cave_giant_backlit", "下一秒，一道龐大的身影擋住了洞口的光線。", "BG", False),
                    ("cyclops_cave_giant_backlit", "一名身形高大的巨人緩緩走進洞穴，四肢如原木般粗壯。", "BG", False),
                    ("cyclops_cave_giant_backlit", "他的皮膚粗糙，鬍鬚凌亂，而額頭中央那顆巨大的獨眼，正掃視著洞穴內的一切。", "BG", False),
                    ("cyclops_cave_giant_backlit", "獨眼巨人：「是誰？竟敢擅自闖入我的洞穴！」", "BG", False),
                    ("cyclops_cave_giant_backlit", "獨眼巨人：「你們這些渺小的人類，竟敢偷走我的食物？說！你們是誰？」", "BG", False),
                    ("cyclops_cave_giant_backlit", "「我們只是迷失方向的旅人，希望能得到一些食物與休息的地方。」", "BG", False),
                    ("cyclops_cave_giant_backlit", "獨眼巨人：「哈哈哈哈！既然來到了我的洞穴，就別想輕易離開！」", "BG", False),
                ],
                "choices": [
                    {
                        "label": "「大家一起上！不能讓他把我們困在這裡！」",
                        "next": "BRANCH_B_FIGHT",
                        "deltas": {"crew": -8, "leadership": -15, "supplies": -5},
                    },
                    {
                        "label": "「大家不要冒進，我有個想法。」",
                        "next": "BRANCH_B_TRICK",
                        "deltas": {"crew": -3, "leadership": 10, "supplies": 10},
                    },
                ],
                "next": None,
            },
            "BRANCH_B_FIGHT": {
                "pages": [
                    ("cyclops_fight_charge", "你決定利用人數優勢壓制獨眼巨人。", "BG", False),
                    ("cyclops_fight_charge", "你帶領船員拔刀衝向巨人。", "BG", False),
                    ("cyclops_fight_charge", "然而，獨眼巨人的力量超乎你們的想像。", "BG", False),
                    ("cyclops_fight_charge", "獨眼巨人：「愚蠢的人類！你們以為這點力量就能打敗我嗎？」", "BG", False),
                    ("cyclops_fight_charge", "魯莽的決定讓情勢更加危急，你們將要付出慘痛的代價。", "BG", False),
                    ("cyclops_fight_chaos", "距離巨人最近的幾名船員遭到攻擊倒地。", "BG", False),
                    ("cyclops_fight_chaos", "看著倒下的船員，你意識到情況不妙。", "BG", False),
                    ("cyclops_fight_chaos", "情急之下，你大吼讓船員散開，轉移巨人的注意力。", "BG", False),
                    ("cyclops_fight_chaos", "巨人被四散逃跑的船員吸引，不斷轉向不同方向。", "BG", False),
                    ("cyclops_fight_chaos", "趁著這片混亂，你和一部分船員終於突破他的阻擋，逃出洞穴。", "BG", False),
                    ("cyclops_fight_ship_wave", "當最後一名船員登上船隻，你立刻下令啟航。", "BG", False),
                    ("cyclops_fight_ship_wave", "雖然這次逃脫付出了沉重的代價，但至少你成功保住了剩餘船員的性命。", "BG", False),
                ],
                "choices": [],
                "next": "SUMMARY",
            },
            "BRANCH_B_TRICK": {
                "pages": [
                    ("cyclops_trick_wine", "你決定假裝服從，利用你的計謀尋找逃脫的機會。", "BG", False),
                    ("cyclops_trick_wine", "你用手勢示意同伴放下武器。", "BG", False),
                    ("cyclops_trick_wine", "「請息怒，我們願意獻上美酒，作為打擾你的賠禮。」", "BG", False),
                    ("cyclops_trick_wine", "獨眼巨人：「美酒？拿來！如果夠好喝，我或許會考慮放過你們。」", "BG", False),
                    ("cyclops_trick_wine", "獨眼巨人：「告訴我，你叫什麼名字？」", "BG", False),
                    ("cyclops_trick_wine", "巨人似乎對你們的服從感到滿意，逐漸放下戒心，一場逃脫計畫即將展開。", "BG", False),
                    ("cyclops_trick_wine", "「我的名字叫……沒有人。」", "BG", False),
                    ("cyclops_trick_asleep", "巨人很快不勝酒力沉沉睡去。", "BG", False),
                    ("cyclops_trick_asleep", "你看著倒下的巨人，意識到這或許是你們唯一的機會。", "BG", False),
                    ("cyclops_trick_asleep", "你們必須趁巨人尚未清醒，讓他失去視力，才有機會逃離這座洞穴。", "BG", False),
                    ("cyclops_trick_asleep", "在你的指揮下，船員們鼓起勇氣，按照計畫展開行動。", "BG", False),
                    ("cyclops_trick_blinded", "巨人淒厲的慘叫劃破洞穴的寂靜。", "BG", False),
                    ("cyclops_trick_blinded", "巨人痛苦地捂住額頭，瘋狂揮動雙臂，並大聲呼喊其他獨眼巨人前來幫忙。", "BG", False),
                    ("cyclops_trick_blinded", "一陣震動後，洞穴外傳來巨人的詢問聲。", "BG", False),
                    ("cyclops_trick_blinded", "獨眼巨人的同伴：「是誰傷害了你，波呂斐摩斯？」", "BG", False),
                    ("cyclops_trick_blinded", "獨眼巨人（波呂斐摩斯）：「沒有人！沒有人正在傷害我！」", "BG", False),
                    ("cyclops_trick_blinded", "聽見這個回答，其他巨人感到十分困惑。", "BG", False),
                    ("cyclops_trick_blinded", "他們沒有進入洞穴查看便離開了。", "BG", False),
                    ("cyclops_trick_blinded", "你明白自己的計謀已經成功。", "BG", False),
                    ("cyclops_trick_blinded", "但危機仍未結束，驚魂未定的船員催促你盡快帶他們逃離這個洞穴。", "BG", False),
                    ("cyclops_trick_blinded", "你仔細觀察四周，看著羊群，你想到了一個計畫。", "BG", False),
                    (None, "你們在不安中度過漫長的一夜。", "BLACK_WHITE", False),
                    ("cyclops_sheep_escape", "清晨，波呂斐摩斯的鼾聲漸止，你知道他即將醒來。", "BG", False),
                    ("cyclops_sheep_escape", "你命令船員們模仿你的樣子藏在羊群腹部下方，並再三叮囑所有人保持安靜。", "BG", False),
                    ("cyclops_sheep_escape", "波呂斐摩斯打開洞穴的入口，讓羊群外出。", "BG", False),
                    ("cyclops_sheep_escape", "他沒有察覺到羊群腹部下方的異樣。", "BG", False),
                    ("cyclops_sheep_escape", "就這樣，你們成功離開了洞穴。", "BG", False),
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
        """進入或重新開始第一關"""
        self.current_node = "START"
        self.step_index = 0
        self.active_buttons = []
        self.last_deltas = {"crew": 0, "leadership": 0, "supplies": 0}
        self.applied_stats = False
        self._sync_choices_if_needed()

    def _sync_choices_if_needed(self) -> None:
        """若目前節點已走完所有句子且有選項，建立可點擊按鍵"""
        node = self.nodes[self.current_node]
        pages = node["pages"]
        choices = node["choices"]

        if self.step_index >= len(pages) and choices:
            btn_w = int(self.width * 0.78)
            btn_h = 84
            gap = 24
            total_h = btn_h * len(choices) + gap * (len(choices) - 1)
            start_y = (self.height - total_h) // 2
            start_x = (self.width - btn_w) // 2

            self.active_buttons = []
            for idx, ch in enumerate(choices):
                rect = pygame.Rect(start_x, start_y + idx * (btn_h + gap), btn_w, btn_h)
                self.active_buttons.append(ChoiceOptionButton(rect, ch["label"], self.choice_font))
        else:
            self.active_buttons = []

    def _enter_node(self, node_key: str, stats: GameStats, deltas: dict[str, int] | None = None) -> None:
        """切換到指定劇情節點，並於進入結算時套用數值變化"""
        if deltas is not None:
            self.last_deltas = {
                "crew": deltas.get("crew", 0),
                "leadership": deltas.get("leadership", 0),
                "supplies": deltas.get("supplies", 0),
            }

        self.current_node = node_key
        self.step_index = 0
        self.active_buttons = []

        if node_key == "SUMMARY" and not self.applied_stats:
            stats.modify(
                crew=self.last_deltas["crew"],
                leadership=self.last_deltas["leadership"],
                supplies=self.last_deltas["supplies"],
            )
            self.applied_stats = True
        else:
            self._sync_choices_if_needed()

    def _is_space_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
            return True
        if event.type == pygame.TEXTINPUT and event.text == " ":
            return True
        return False

    def handle_event(self, event: pygame.event.Event, stats: GameStats) -> str | None:
        """處理第一關事件；結算頁點擊『下一關』按鍵回傳 'LEVEL_1_DONE'"""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "MENU"

        if self.current_node == "SUMMARY":
            if self.next_level_button.clicked(event):
                return "LEVEL_1_DONE"
            return None

        node = self.nodes[self.current_node]
        pages = node["pages"]

        if self.active_buttons:
            for idx, btn in enumerate(self.active_buttons):
                if btn.clicked(event):
                    chosen = node["choices"][idx]
                    self._enter_node(chosen["next"], stats, chosen["deltas"])
                    return None
            return None

        if self._is_space_event(event):
            if self.step_index < len(pages) - 1:
                self.step_index += 1
            else:
                self.step_index += 1
                if node["choices"]:
                    self._sync_choices_if_needed()
                elif node["next"]:
                    self._enter_node(node["next"], stats)
            return None

        return None

    def update(self, mouse_pos: tuple[int, int]) -> None:
        if self.current_node == "SUMMARY":
            self.next_level_button.update(mouse_pos)
            return
        for btn in self.active_buttons:
            btn.update(mouse_pos)

    def _draw_text_line(
        self,
        surface: pygame.Surface,
        text: str,
        font: pygame.font.Font,
        center_pos: tuple[int, int],
        text_color: tuple[int, int, int],
        shadow_color: tuple[int, int, int] | None,
    ) -> None:
        if shadow_color is not None:
            shadow = font.render(text, True, shadow_color)
            surface.blit(shadow, shadow.get_rect(center=(center_pos[0] + 3, center_pos[1] + 3)))

        surf = font.render(text, True, text_color)
        surface.blit(surf, surf.get_rect(center=center_pos))

    def _draw_footer_hint(
        self,
        surface: pygame.Surface,
        hint_text: str,
        text_color: tuple[int, int, int] = (255, 255, 255),
        badge_color: tuple[int, int, int, int] | None = None,
    ) -> None:
        hint_surf = self.footer_font.render(hint_text, True, text_color)
        hint_rect = hint_surf.get_rect(center=(self.width // 2, self.height - 26))

        if badge_color is not None:
            pad_x, pad_y = 14, 5
            badge = pygame.Surface(
                (hint_rect.width + pad_x * 2, hint_rect.height + pad_y * 2),
                pygame.SRCALPHA,
            )
            badge.fill(badge_color)
            surface.blit(badge, (hint_rect.x - pad_x, hint_rect.y - pad_y))

        surface.blit(hint_surf, hint_rect)

    def _format_delta_tags(self) -> list[str]:
        c_d = self.last_deltas["crew"]
        l_d = self.last_deltas["leadership"]
        s_d = self.last_deltas["supplies"]

        c_str = f"({c_d:+d}人)" if c_d != 0 else "(0人)"
        l_str = f"({l_d:+d})" if l_d != 0 else "(0)"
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
        self._draw_footer_hint(surface, "請點擊『下一關』按鍵繼續", text_color=white, badge_color=None)

    def draw(self, surface: pygame.Surface, stats: GameStats) -> None:
        if self.current_node == "SUMMARY":
            self._draw_summary(surface, stats)
            return

        node = self.nodes[self.current_node]
        pages = node["pages"]

        if self.active_buttons:
            last_bg_key = pages[-1][0] if pages else "cyclops_cave_food"
            bg_surf = self.backgrounds.get(last_bg_key) if last_bg_key else None
            has_image = bg_surf is not None
            if has_image:
                surface.blit(bg_surf, (0, 0))
                surface.blit(self.text_overlay, (0, 0))
            else:
                surface.fill((12, 18, 28))

            for btn in self.active_buttons:
                btn.draw(surface)

            self._draw_footer_hint(
                surface,
                "請點擊上方選項按鍵做出選擇",
                text_color=(255, 255, 255),
                badge_color=(0, 0, 0, 130) if has_image else None,
            )
            return

        bg_key, text, mode, is_title = pages[self.step_index]
        bg_surf = self.backgrounds.get(bg_key) if bg_key else None

        if mode == "WHITE_BLACK":
            surface.fill((255, 255, 255))
            text_color = (0, 0, 0)
            shadow_color = None
            hint_color = (0, 0, 0)
            badge_color = None
        elif mode == "BLACK_WHITE" or bg_surf is None:
            surface.fill((0, 0, 0))
            text_color = (255, 255, 255)
            shadow_color = None
            hint_color = (255, 255, 255)
            badge_color = None
        else:
            surface.blit(bg_surf, (0, 0))
            surface.blit(self.text_overlay, (0, 0))
            text_color = (255, 255, 255)
            shadow_color = (0, 0, 0)
            hint_color = (255, 255, 255)
            badge_color = (0, 0, 0, 130)

        active_font = self.title_font if is_title else self.main_font
        max_text_width = int(self.width * 0.82)
        lines = wrap_text_lines(text, active_font, max_text_width)

        line_height = active_font.get_linesize() + 14
        total_height = line_height * len(lines)
        start_y = (self.height - total_height) // 2 + line_height // 2

        for idx, line in enumerate(lines):
            self._draw_text_line(
                surface=surface,
                text=line,
                font=active_font,
                center_pos=(self.width // 2, start_y + idx * line_height),
                text_color=text_color,
                shadow_color=shadow_color,
            )

        self._draw_footer_hint(
            surface,
            "按空白鍵繼續，然後跳轉下一頁",
            text_color=hint_color,
            badge_color=badge_color,
        )