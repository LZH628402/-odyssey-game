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


class LevelTwoButton:
    """可點擊的劇情／選項按鍵（白色粗體字）"""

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


class LevelTwoScreen:
    """第二關：女巫喀耳刻（含開頭黑底白字、單一選項按鈕、分歧路線與結算黑屏卡其三框）"""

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
            "circe_island_palace",
            "k_fo",
            "circe_island_crew",
            "circe_palace_feast",
            "circe_standing_solo",
            "circe_crew_pigs",
            "odysseus_ship_watch",
            "circe_forest",
            "circe_hermes_forest",
            "circe_moly_plant",
            "circe_palace_yard_tame",
            "circe_crew_hug_cry",
            "circe_depart_ship",
            "circe_pigs_fallen",
            "circe_beasts_approach",
            "circe_return_disappointed",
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
        self.active_buttons: list[LevelTwoButton] = []
        self.single_option_mode = False
        self.last_deltas: dict[str, int] = {"crew": 0, "leadership": 0, "supplies": 0}
        self.applied_stats = False

    def _build_story_nodes(self) -> dict[str, dict]:
        """建立第二關完整分歧劇情節點"""
        return {
            "START": {
                "pages": [
                    (None, "第二關：女巫喀耳刻", "BLACK_WHITE", True, False),
                    ("circe_island_palace", "與獨眼巨人居住的荒涼島嶼不同，這座島嶼景色優美。", "BG", False, False),
                    ("circe_island_palace", "陽光穿過茂密的森林，在地面灑下斑駁的光影。", "BG", False, False),
                    ("circe_island_palace", "遠處傳來鳥鳴與溪水流動的聲音，空氣中飄著淡淡的花香。", "BG", False, False),
                    ("circe_island_palace", "然而，這份寧靜之中似乎隱藏著某種異樣。", "BG", False, False),
                    ("circe_island_palace", "你注意到山坡上有一座宏偉的宮殿，周圍徘徊著各種野獸。", "BG", False, False),
                    ("circe_island_palace", "奇怪的是，牠們並不像一般的野獸那樣具有攻擊性，只是靜靜地注視著你們。", "BG", False, False),
                    ("circe_island_crew", "船員：「船長，這座島看起來還算安全。或許我們可以在這裡尋找食物與水源。」", "BG", False, False),
                    ("circe_island_crew", "保險起見，你決定先派遣部分船員前往宮殿探查，你和其餘船員留在船上等待。", "BG", False, False),
                    ("k_fo", "神秘女子：「歡迎來到我的島嶼，遠道而來的旅人們，你們可以稱呼我為喀耳刻。瞧瞧你們，累壞了吧？進來休息一下，我這裡有充足的食物。」", "BG", False, False),
                    ("circe_palace_feast", "長桌上擺滿了豐盛的餐食：油脂金黃的肉、新鮮的水果、剛出爐的麵包，以及盛滿美酒的金色酒杯。", "BG", False, False),
                    ("circe_palace_feast", "飢餓的船員們看著滿桌佳餚，頓時忘記了旅途中的疲憊，毫不猶豫地大快朵頤起來。", "BG", False, False),
                    ("circe_crew_pigs", "然而，沒過多久，異變發生。", "BG", False, False),
                    ("circe_crew_pigs", "一名船員突然感到頭暈目眩，手中的酒杯也隨之掉落。", "BG", False, False),
                    ("circe_crew_pigs", "其他人還來不及詢問，便接連感到身體異樣。", "BG", False, False),
                    ("circe_crew_pigs", "眾人驚恐地發現自己的雙手逐漸變成蹄子，想開口說話卻發出豬叫。", "BG", False, False),
                    ("circe_crew_pigs", "恐慌迅速籠罩整座大廳。", "BG", False, False),
                    ("circe_crew_pigs", "船員們試圖逃跑，卻發現自己已經無法像人類一樣行動。", "BG", False, False),
                    ("circe_crew_pigs", "轉眼間，所有前來探查的船員都變成了豬。", "BG", False, False),
                    ("odysseus_ship_watch", "此時，留在船上的你仍在等待先遣隊的消息。", "BG", False, False),
                    ("odysseus_ship_watch", "時間一分一秒過去，卻始終不見任何船員歸來。", "BG", False, False),
                    ("odysseus_ship_watch", "一股不安湧上心頭。", "BG", False, False),
                    ("odysseus_ship_watch", "你決定不再等待，親自前往那座神秘的宮殿一探究竟。", "BG", False, False),
                    ("circe_hermes_forest", "前往宮殿的途中，一名陌生男子攔住你的去路。", "BG", False, False),
                    ("circe_hermes_forest", "他身形輕盈，戴著生有雙翼的頭盔，手中握著一根有翼的權杖。", "BG", False, False),
                    ("circe_hermes_forest", "「你是誰？為什麼會出現在這裡？」", "BG", False, True),
                    ("circe_hermes_forest", "神秘男子：「不必緊張，奧德修斯。我是眾神的使者，赫爾墨斯。我來是要告訴你：你的船員中了喀耳刻的魔法，如今已被變成了豬。若你就這樣闖入宮殿，恐怕也會落得相同的下場。」", "BG", False, False),
                    ("circe_hermes_forest", "「那我該如何救回他們？」", "BG", False, True),
                    ("circe_moly_plant", "", "BG", False, False),
                    ("circe_hermes_forest", "赫爾墨斯取出一株奇特的植物，交到你的手中。", "BG", False, False),
                    ("circe_hermes_forest", "赫爾墨斯：「這株植物能抵擋喀耳刻的魔法。記住，不要輕易相信她。」", "BG", False, False),
                    ("circe_hermes_forest", "「我明白了。感謝你的幫助，赫爾墨斯。」", "BG", False, True),
                    ("circe_hermes_forest", "赫爾墨斯消失。", "BG", False, False),
                    ("circe_forest", "你握緊手中的植物，繼續朝宮殿前進。", "BG", False, False),
                    ("k_fo", "你遠遠地看見一位美麗的神秘女子站在宮殿外。", "BG", False, False),
                    ("k_fo", "喀耳刻：「又有一位客人，你也想進來享用宴席嗎？」", "BG", False, False),
                ],
                "choices": [
                    {
                        "label": "「好的，感謝您的好意，美麗的女士。」",
                        "next": "BRANCH_A",
                        "deltas": {"crew": 0, "leadership": 10, "supplies": 10},
                    },
                    {
                        "label": "拒絕可疑邀請",
                        "next": "BRANCH_B",
                        "deltas": {"crew": -8, "leadership": -15, "supplies": -10},
                    },
                ],
                "next": None,
            },
            "BRANCH_A": {
                "pages": [
                    ("k_fo", "你決定假裝相信她，接受邀請，試圖找出解除魔法的方法。", "BG", False, False),
                    ("circe_palace_feast", "喀耳刻：「你可以叫我喀耳刻，很高興認識你。來吧，請品嘗我的美酒。」", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻微笑著，將一杯酒遞到你面前。", "BG", False, False),
                    ("circe_standing_solo", "你接過酒杯，在她的注視下一飲而盡。", "BG", False, False),
                    ("circe_standing_solo", "你感覺到赫爾墨斯給你的植物在你的手中發燙。", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻預想中的變化並沒有發生。", "BG", False, False),
                    ("circe_standing_solo", "你依然維持著人類的模樣。", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻：「怎麼可能？我的魔法竟然對你無效？」", "BG", False, False),
                    ("circe_standing_solo", "就在她愣神的瞬間，你迅速拔出長劍，抵住她的脖子。", "BG", False, False),
                    ("circe_standing_solo", "「我的船員在哪裡？立刻解除他們身上的魔法！」", "BG", False, True),
                    ("circe_standing_solo", "喀耳刻驚恐地答應你的要求。", "BG", False, False),
                    ("circe_standing_solo", "她揮動魔杖，原本變成豬的船員們逐漸恢復了人形。", "BG", False, False),
                    ("circe_crew_hug_cry", "劫後餘生的船員們相擁而泣，但你並沒有因此立刻放下戒心。", "BG", False, False),
                    ("circe_crew_hug_cry", "你始終握著長劍，仔細觀察著喀耳刻的一舉一動。", "BG", False, False),
                    ("circe_crew_hug_cry", "直到確認她沒有進一步為難你們的打算，你才稍稍放鬆了緊繃的神經。", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻：「好了，你的同伴已經恢復原狀。你們要怎麼樣才肯離開我的島嶼？」", "BG", False, False),
                    ("circe_standing_solo", "你注意到她似乎急於結束這場衝突，於是決定趁這個機會替自己和船員爭取更多條件。", "BG", False, False),
                    ("circe_standing_solo", "「我們需要食物和飲水。只要你願意提供足夠的補給，讓我們能夠繼續航行，我們便會立刻離開。」", "BG", False, True),
                    ("circe_standing_solo", "「此外，我還需要知道，離開這座島之後，我們應該如何繼續航行，才能平安回到故鄉伊薩卡？」", "BG", False, True),
                    ("circe_standing_solo", "喀耳刻沉默片刻，似乎不太情願，但無奈只能答應你的要求。", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻：「我可以為你們準備足夠的食物與飲水。至於你的歸途……離開這裡後，你們將會經過一片危險的海域。那裡居住著一群賽壬女妖，她們會用美妙的歌聲引誘過往的水手，使他們走向滅亡。」", "BG", False, False),
                    ("circe_standing_solo", "「那麼，我們該如何避開她們？」", "BG", False, True),
                    ("circe_standing_solo", "喀耳刻：「用蜂蠟封住耳朵，聽不見歌聲就不會有危險。」", "BG", False, False),
                    ("circe_depart_ship", "確認補給已經準備妥當後，你帶領船員離開宮殿。", "BG", False, False),
                    ("circe_depart_ship", "這一次，你不僅救回了所有船員，還成功取得了繼續航行所需的補給，以及通往下一段旅程的重要情報。", "BG", False, False),
                    ("circe_depart_ship", "你們再次揚帆，朝著伊薩卡的方向前進。", "BG", False, False),
                ],
                "choices": [],
                "next": "SUMMARY",
            },
            "BRANCH_B": {
                "pages": [
                    ("circe_palace_feast", "你想起赫爾墨斯的警告，你不敢信任喀耳刻，要求她立刻解除船員身上的魔法，否則絕不離開。", "BG", False, False),
                    ("circe_standing_solo", "「少裝模作樣了！我的船員在哪裡？你對他們做了什麼？」", "BG", False, True),
                    ("circe_standing_solo", "喀耳刻臉上的笑容瞬間消失，她緩緩放下手中的酒杯，眼神變得冰冷。", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻：「看來你已經知道了……既然如此，我也不必再假裝友善。」", "BG", False, False),
                    ("circe_standing_solo", "她舉起魔杖，對你施展魔法。", "BG", False, False),
                    ("circe_standing_solo", "然而，你手中的植物發揮了作用，你絲毫沒有受到影響。", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻露出驚訝的神情，隨即冷笑一聲。", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻：「原來如此……你身上帶著能抵抗我魔法的東西。」", "BG", False, False),
                    ("circe_standing_solo", "她將目光轉向宮殿深處。", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻：「我無法傷害你，但你的同伴呢？你以為我拿他們也沒有辦法嗎？」", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻揮動魔杖。", "BG", False, False),
                    ("circe_pigs_fallen", "你急忙衝向你的船員，但一切都已經來不及了。", "BG", False, False),
                    ("circe_pigs_fallen", "來自眾神的幫助保護了你，卻沒能救回你的同伴。", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻：「現在，離開我的宮殿。」", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻再次揮動魔杖。", "BG", False, False),
                    ("circe_beasts_approach", "宮殿深處傳來陣陣低吼。", "BG", False, False),
                    ("circe_beasts_approach", "目露兇光的虎狼從柱子後現身，朝你步步逼近。", "BG", False, False),
                    ("circe_standing_solo", "喀耳刻：「你或許能抵擋我的魔法，但你手中的植物可不能替你對付牠們。」", "BG", False, False),
                    ("circe_standing_solo", "你握緊長劍，內心不願屈服，但理性告訴你此時撤退才是最好的選擇。", "BG", False, False),
                    ("circe_return_disappointed", "你狼狽地回到船上，面對等待的船員們失望的目光，你心裡清楚，他們對你的信任已不如從前。", "BG", False, False),
                    ("circe_return_disappointed", "你帶著剩餘的船員離開了島嶼。", "BG", False, False),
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
        """進入或重新開始第二關"""
        self.current_node = "START"
        self.step_index = 0
        self.active_buttons = []
        self.single_option_mode = False
        self.last_deltas = {"crew": 0, "leadership": 0, "supplies": 0}
        self.applied_stats = False
        self._sync_page_or_choices()

    def _sync_page_or_choices(self) -> None:
        """同步目前頁面是否為單一選項按鈕，或節點結束後是否顯示 A/B 選項按鍵"""
        node = self.nodes[self.current_node]
        pages = node["pages"]
        choices = node["choices"]

        if self.step_index < len(pages):
            _, text, _, _, is_single_option = pages[self.step_index]
            if is_single_option:
                btn_w = int(self.width * 0.78)
                btn_h = 96
                rect = pygame.Rect((self.width - btn_w) // 2, (self.height - btn_h) // 2, btn_w, btn_h)
                self.active_buttons = [LevelTwoButton(rect, text, self.choice_font)]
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
                self.active_buttons.append(LevelTwoButton(rect, ch["label"], self.choice_font))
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
        """處理第二關事件；結算頁點擊『下一關』按鍵回傳 'LEVEL_2_DONE'"""
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "MENU"

        if self.current_node == "SUMMARY":
            if self.next_level_button.clicked(event):
                return "LEVEL_2_DONE"
            return None

        node = self.nodes[self.current_node]
        pages = node["pages"]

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

    def _format_delta_tags(self) -> list[str]:
        c_d = self.last_deltas["crew"]
        l_d = self.last_deltas["leadership"]
        s_d = self.last_deltas["supplies"]

        c_str = f"({c_d:+d}人)" if c_d != 0 else "(-0人)"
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
                bg_key = pages[-1][0] if pages else "circe_palace_yard_tame"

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

        active_font = self.title_font if is_title else self.main_font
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

        self._draw_footer_hint(surface, "按空白鍵繼續，然後跳轉下一頁", has_image=has_image)