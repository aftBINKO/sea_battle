from .window import terminate, present, get_events, design_size
from .draw import create_sprite, put_sprite, draw_panel, content_rect, BoardLayout, DIFFICULTIES
from .assets import load_image, add_fon, custom_font, get_font
from .saves import get_values, set_statistic
from .custom_map import Customization
import pygame as pg
import os
import random

display_width = 0
display_height = 0

#: Пауза между выстрелами бота, мс. Ход считается каждый кадр, и без
#: паузы серия попаданий проходила бы за доли секунды — игрок не успевал
#: увидеть, куда именно стрелял противник.
BOT_SHOT_DELAY = 450

open_cell_player = []
open_cell_bot = []

#: Клетки вокруг потопленного корабля игрока: их обводят, но в open_cell_bot
#: не пишут — бот по ним ещё может выстрелить. Помним отдельно, чтобы
#: восстановить отметки, когда поле пересобирают под новую ширину окна.
marked_player = []

list_pos_ship_bot = []
list_pos_ship_player = []

image_popal_bot_group = pg.sprite.Group()

num = 0

n_bot = 0
n_player = 0


def test_bax(n=0):
    opa = []
    if n == 0:
        list_007 = list_pos_ship_bot
        list_008 = open_cell_player

    else:
        list_007 = list_pos_ship_player
        list_008 = open_cell_bot

    # Обходим копию: ниже потопленный корабль вычёркивается из списка, а
    # правка списка на ходу заставляет цикл перескочить через следующий
    for i in list(list_007):
        n = 0
        for g in i:
            if g in list_008:
                n += 1

        if n == len(i):

            for g in i:
                x = g[0]
                y = g[1]
                if x - 1 != -1 and y - 1 != -1 and (x - 1, y - 1) not in list_008:
                    opa.append((x - 1, y - 1))

                if x - 1 != -1 and y + 1 != 10 and (x - 1, y + 1) not in list_008:
                    opa.append((x - 1, y + 1))

                if x - 1 != -1 and (x - 1, y) not in list_008:
                    opa.append((x - 1, y))

                if x + 1 != 10 and y - 1 != -1 and (x + 1, y - 1) not in list_008:
                    opa.append((x + 1, y - 1))

                if x + 1 != 10 and y + 1 != 10 and (x + 1, y + 1) not in list_008:
                    opa.append((x + 1, y + 1))

                if x + 1 != 10 and (x + 1, y) not in list_008:
                    opa.append((x + 1, y))

                if y - 1 != -1 and (x, y - 1) not in list_008:
                    opa.append((x, y - 1))

                if y + 1 != 10 and (x, y + 1) not in list_008:
                    opa.append((x, y + 1))

            del list_007[list_007.index(i)]
    return opa


def all_remove():
    global open_cell_player, open_cell_bot, marked_player, num, list_pos_ship_bot, n_bot, n_player, list_pos_ship_player

    open_cell_player = []
    open_cell_bot = []
    marked_player = []

    list_pos_ship_bot = []
    list_pos_ship_player = []

    num = 0

    n_bot = 0
    n_player = 0

    for i in image_popal_bot_group:
        i.kill()


class Bot:
    def __init__(self, n, board):
        self.board_player = []
        for i in board:
            self.board_player.extend(i)
        self.list_as_xod = [1] + [0] * (5 - n)
        self.pos = []
        self.level = n
        self.p = [[0] * 10 for _ in range(10)]

        for x1 in range(1, 5):
            for _ in range(x1):
                vv = self.test(5 - x1)
                self.pos.append(vv)
                for tt in vv:
                    self.p[tt[1]][tt[0]] = 1

    def test(self, n):
        coords = []
        rect = (random.randint(0, 9), random.randint(0, 9))
        nap = random.randint(0, 3)
        coords.append(rect)

        x_007 = rect[0]
        y_007 = rect[1]
        if nap == 0:
            for i in range(1, n):
                coords.append((x_007 + i, y_007))

        elif nap == 1:
            for i in range(1, n):
                coords.append((x_007, y_007 + i))

        elif nap == 2:
            for i in range(1, n):
                coords.append((x_007 - i, y_007))

        elif nap == 3:
            for i in range(1, n):
                coords.append((x_007, y_007 - i))

        ref = True

        for i in coords:
            if 0 <= i[0] <= 9 and 0 <= i[1] <= 9:
                pass
            else:
                ref = False
                break

        if ref:
            opa = []
            for tt in coords:

                i = tt[1]
                g = tt[0]
                if i == 0 and g == 0:
                    spi = list(map(lambda x: x[g:g + 2], self.p[i:i + 2]))
                elif g == 0:
                    spi = list(map(lambda x: x[g:g + 2], self.p[i - 1:i + 2]))
                elif i == 0:
                    spi = list(map(lambda x: x[g - 1:g + 2], self.p[i:i + 2]))
                else:
                    spi = list(map(lambda x: x[g - 1:g + 2], self.p[i - 1:i + 2]))

                for h in spi:
                    opa.extend(h)

            if 1 not in opa:
                return coords
            else:
                return self.test(n)
        else:
            return self.test(n)

    def bir(self):
        return self.p, self.pos

    def xod_008(self):
        # Клетки, по которым уже стреляли, из подсказки выбрасываем: в них
        # мог попасть случайный выстрел. Раньше следующая строка брала
        # board_player[0] у опустевшего списка и роняла игру по IndexError.
        while self.board_player and self.board_player[0] in open_cell_bot:
            del self.board_player[0]

        if self.board_player and random.choice(self.list_as_xod) == 1:
            rect = self.board_player[0]
        else:
            # Перебор наугад крутился бы вечно, когда свободных клеток нет
            free = [(x, y) for x in range(10) for y in range(10)
                    if (x, y) not in open_cell_bot]
            if not free:
                return None

            rect = random.choice(free)

        open_cell_bot.append(rect)
        return rect


class Image_popal(pg.sprite.Sprite):
    image_popal = load_image("bot_popal.png")

    def __init__(self, rect, size, x, y, *op):
        super().__init__(*op)

        self.pos = rect
        self.size = size
        self.image = pg.transform.scale(Image_popal.image_popal, (self.size - 11, self.size - 11))
        self.rect = self.image.get_rect()
        self.rect.x = x + 6
        self.rect.y = y + 6


class Cell(pg.sprite.Sprite):
    image_popal = load_image("popal.png")
    image_ne_popal = load_image("nepopal.png")

    def __init__(self, rect, size, x, y, theme, *op):
        super().__init__(*op)
        self.color = theme
        self.pos = rect
        self.size = size
        self.image = pg.Surface((size - 1, size - 1))
        self.image.fill(theme)
        self.rect = self.image.get_rect()
        self.rect.x = x + 1
        self.rect.y = y + 1

    def update(self, board, event, n=0):
        global num, n_bot, n_player
        if n == 1:
            if self.pos == event:
                if board[event[1]][event[0]] == 1:
                    Image_popal(self.pos, self.size, self.rect.x, self.rect.y, image_popal_bot_group)
                    n_bot += 1

                else:
                    self.image = pg.transform.scale(Cell.image_ne_popal,
                                                    (self.size - 1, self.size - 1))
                    num += 1

        elif n == 20:
            for hh in event:
                if self.pos == hh:
                    self.image = pg.transform.scale(Cell.image_ne_popal,
                                                    (self.size - 1, self.size - 1))
                    marked_player.append(self.pos)

        elif n == 30:
            for hh in event:
                if self.pos == hh:
                    self.image = pg.transform.scale(Cell.image_ne_popal,
                                                    (self.size - 1, self.size - 1))
                    open_cell_player.append(self.pos)

        else:
            if event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(
                    event.pos) and self.pos not in open_cell_player:
                if board[self.pos[1]][self.pos[0]] == 1:
                    self.image = pg.transform.scale(Cell.image_popal, (self.size - 1, self.size - 1))
                    n_player += 1
                else:
                    self.image = pg.transform.scale(Cell.image_ne_popal,
                                                    (self.size - 1, self.size - 1))
                    num += 1
                open_cell_player.append(self.pos)


class GameOver:
    """Завершение игры"""

    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))

    def __init__(self, screen, fps, path, win, score, xp, difficulty, mission=None):
        self.screen = screen
        self.fps = fps

        self.path_config, path_statistic = os.path.join(
            path, "config.json"), os.path.join(path, "statistic.json")

        self.size = design_size(self.path_config)
        self.win = win
        self.score = score
        self.xp = xp

        set_statistic(path_statistic, 1, key="games")
        if win is not None:
            set_statistic(path_statistic, 1, key="victories" if win else "defeats")

        if mission is not None and win:
            if mission not in ["8", "8a", "8b"]:
                set_statistic(path_statistic, 1, key="mission", t=str)
            elif mission == "8":
                set_statistic(path_statistic, "8a", key="mission", add=False)

        set_statistic(path_statistic, xp)

        if difficulty == 5 and win:
            set_statistic(path_statistic, 1, key="impossible_levels")

        self.menu()

    def result_texts(self):
        """Итог партии — надписи по центру экрана"""
        texts = []
        for line in [
            [("Победа" if self.win else ("Игра завершена" if self.win is None else "Поражение")),
             100, 100, 1],
            ["Счёт:", self.size[1] // 2 - 25, 25, 2],
            [f"Награда: {self.xp} XP", self.size[1] // 2 + 25, 25, 2]]:
            text = get_font(custom_font(line[3]), line[2]).render(line[0], True, (255, 255, 255))
            texts.append([text, text.get_rect(center=(self.size[0] // 2, line[1]))])

        return texts

    def menu(self):
        """Меню завершения игры"""
        fon = add_fon(get_values(self.path_config, "theme")[0], self.size)

        clock = pg.time.Clock()

        game_over_sprites = pg.sprite.Group()

        # Подложка рисуется, а не берётся картинкой под конкретную высоту
        panel = pg.Rect(50, 50, self.size[0] - 100, self.size[1] - 100)

        in_main_menu = pg.sprite.Sprite()
        create_sprite(in_main_menu, "in_main_menu.png", self.size[0] // 2 - 125, self.size[1] - 150,
                      game_over_sprites)

        texts = self.result_texts()

        score, n = self.score * 5, 0
        while True:
            # Ширина холста идёт за окном — пересобираем привязанное к краям
            if self.size != design_size():
                self.size = design_size()
                fon = add_fon(get_values(self.path_config, "theme")[0], self.size)
                panel = pg.Rect(50, 50, self.size[0] - 100, self.size[1] - 100)
                put_sprite(in_main_menu, self.size[0] // 2 - 125, self.size[1] - 150)
                texts = self.result_texts()

            for event in get_events():
                if event.type == pg.QUIT:
                    terminate()
                elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1 \
                        and in_main_menu.rect.collidepoint(event.pos):
                    pg.mixer.Sound(self.enter).play()
                    return
                elif event.type == pg.KEYDOWN and event.key == pg.K_RETURN:
                    pg.mixer.Sound(self.enter).play()
                    return

            self.screen.blit(fon, (0, 0))
            draw_panel(self.screen, panel)

            game_over_sprites.draw(self.screen)

            for text in texts:
                self.screen.blit(text[0], text[1])

            if n < score:
                n += 1
            line = [str(n), self.size[1] // 2, 25, 2]
            text = get_font(custom_font(line[3]), line[2]).render(
                line[0], True, (255, 255, 255))
            text = [text, text.get_rect(center=(self.size[0] // 2, line[1]))]
            self.screen.blit(text[0], text[1])

            present()
            clock.tick(self.fps)


class PlayWithBot:
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path, xp, difficulty, theme, mission=None, name="Игрок"):

        all_remove()
        global list_pos_ship_bot, list_pos_ship_player

        #: Дошла ли партия до конца. Достижения за режим выдаются по нему:
        #: раньше их получали за один заход на расстановку и выход оттуда.
        self.finished = False

        if theme:
            self.t = (255, 255, 255), (0, 0, 0)
        else:
            self.t = (0, 0, 0), (255, 255, 255)

        try:
            self.board, self.ships, list_pos_ship_player = Customization(screen, fps, path,
                                                                         theme).bir()
        except SystemExit:
            return
        self.bot = Bot(difficulty, list_pos_ship_player)
        self.board_bot, list_pos_ship_bot = self.bot.bir()

        self.all_sprites_1 = pg.sprite.Group()
        self.all_sprites_2 = pg.sprite.Group()
        self.all_sprite_gg = pg.sprite.Group()

        self.sc = screen
        self.fps = fps
        self.path = path
        self.xp = xp
        self.difficulty = difficulty
        self.mission = mission
        self.name = name
        self.clock = pg.time.Clock()

        # Свой список клеток кораблей: test_bax по ходу партии вычёркивает из
        # list_pos_ship_player потопленные, а рисовать их надо до конца боя
        self.ship_cells = [list(ship) for ship in list_pos_ship_player]

        self.measure()

        # Свои корабли рисуем заново по клеткам: спрайты с экрана расстановки
        # свёрстаны под другую сетку и в бою оказались бы не на своих местах.
        self.ships = self.build_ships(self.ship_cells)

        self.add_cell()
        self.main()

    def measure(self):
        """Посчитать вёрстку обоих полей под текущую ширину холста"""
        global display_width, display_height

        # Берём используемую часть холста, а не всю поверхность: она шире
        # видимой области, и вёрстка по ней уезжала за край экрана.
        display_width, display_height = design_size()

        # Два поля по половинам содержимого; имена — в своей полосе над
        # полем, иначе они наезжали на номера столбцов.
        margin = int(display_height * 0.05)
        self.title_height = int(display_height * 0.1)

        content = content_rect((display_width, display_height))
        half = content.width // 2

        area = pg.Rect(content.x + margin, self.title_height, half - margin * 2,
                       display_height - self.title_height - margin)
        self.layout = BoardLayout(area)
        self.layout_bot = BoardLayout(area.move(half, 0))

        self.size = self.layout.cell
        self.font = get_font(self.font_2, int(self.size * 0.6))
        self.title_font = get_font(self.font_1, int(self.title_height * 0.55))

    def relayout(self):
        """Пересобрать оба поля под новую ширину и вернуть на них отметки.

        Клетка меняет размер вместе с шириной, поэтому спрайты не сдвинуть.
        Зато весь ход партии хранится клетками: куда стреляли, где корабли —
        по этим спискам поля и восстанавливаются.
        """
        self.measure()

        for sprite in (list(self.all_sprites_1) + list(self.all_sprites_2)
                       + list(image_popal_bot_group) + list(self.ships)):
            sprite.kill()

        self.ships = self.build_ships(self.ship_cells)
        self.add_cell()

        # Своё поле: попадания бота — отдельными значками, промахи — прямо
        # на клетке. Обведённые клетки вокруг потопленного корабля игрока
        # нигде не записаны, поэтому их помнит marked_player.
        for cell in self.all_sprites_1:
            if cell.pos not in open_cell_bot and cell.pos not in marked_player:
                continue

            if self.board[cell.pos[1]][cell.pos[0]] == 1:
                Image_popal(cell.pos, cell.size, cell.rect.x, cell.rect.y,
                            image_popal_bot_group)
            else:
                cell.image = pg.transform.scale(Cell.image_ne_popal,
                                                (cell.size - 1, cell.size - 1))

        # Поле противника: и попадания, и промахи лежат на самой клетке
        for cell in self.all_sprites_2:
            if cell.pos not in open_cell_player:
                continue

            hit = self.board_bot[cell.pos[1]][cell.pos[0]] == 1
            cell.image = pg.transform.scale(Cell.image_popal if hit else Cell.image_ne_popal,
                                            (cell.size - 1, cell.size - 1))

    def build_ships(self, positions):
        """Зелёные клетки на местах кораблей игрока"""
        ships = pg.sprite.Group()

        for ship in positions:
            for column, row in ship:
                cell = self.layout.cell_rect(column, row)
                sprite = pg.sprite.Sprite()
                sprite.image = pg.Surface((cell.width - 1, cell.height - 1))
                sprite.image.fill((0, 255, 0))
                sprite.rect = sprite.image.get_rect(topleft=(cell.x + 1, cell.y + 1))
                ships.add(sprite)

        return ships

    def main(self):
        running = True
        self.last_shot = pg.time.get_ticks()

        x = pg.sprite.Sprite()
        create_sprite(x, "x" + ("_black" if self.t[0] == (255, 255, 255) else "") + ".png",
                      display_width - 75, 30, self.all_sprite_gg)

        while running:
            for event in get_events():
                if event.type == pg.QUIT:
                    terminate()

                a = event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE
                b = event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and x.rect.collidepoint(
                    event.pos)
                if a or b:
                    pg.mixer.Sound(self.click).play()
                    return

                # Выстрел игрока — единственное, что зависит от события
                if num % 2 == 0:
                    self.all_sprites_2.update(self.board_bot, event)
                    self.all_sprites_2.update(self.board, test_bax(), 30)

            # Пересборку и заливку фона держим после разбора событий: там
            # окно могло измениться, и холст с боков чистится чёрным — всё,
            # что нарисовано до этого, стёрлось бы на кадре растягивания
            if (display_width, display_height) != design_size():
                self.relayout()
                put_sprite(x, display_width - 75, 30)

            self.sc.fill(self.t[0])

            # Ход бота и проверка победы вне разбора событий: раньше они
            # стояли внутри, и без движений мыши игра просто замирала.
            # Победу проверяем до хода, чтобы бот не стрелял по решённой партии.
            if n_player < 20 and n_bot < 20 and num % 2 == 1 and (
                    pg.time.get_ticks() - self.last_shot >= BOT_SHOT_DELAY):
                shot = self.bot.xod_008()
                if shot is not None:
                    self.all_sprites_1.update(self.board, shot, 1)
                    self.all_sprites_1.update(self.board, test_bax(1), 20)
                self.last_shot = pg.time.get_ticks()

            if n_player == 20 or n_bot == 20:
                win = n_player == 20
                if self.xp == "Farm":
                    self.xp = n_player * [0, 5, 10, 20, 40, 500][self.difficulty]
                    win = None
                elif not win:
                    self.xp = 0

                self.finished = True
                return GameOver(self.sc, self.fps, self.path, win, n_player, self.xp,
                                self.difficulty, mission=self.mission)

            self.map_draw()

            self.all_sprites_1.draw(self.sc)
            self.all_sprites_2.draw(self.sc)
            self.all_sprite_gg.draw(self.sc)
            self.ships.draw(self.sc)
            image_popal_bot_group.draw(self.sc)

            self.clock.tick(self.fps)
            present()

    def map_draw(self):
        """Оба поля, подписи и разделитель"""
        pg.draw.line(self.sc, self.t[1], (display_width // 2, 0),
                     (display_width // 2, display_height), 4)

        for layout, caption in ((self.layout, self.name), (self.layout_bot, "Противник")):
            layout.draw(self.sc, self.t[1], self.font)

            # Подпись по центру своего поля и выше подписей столбцов
            text = self.title_font.render(caption, True, self.t[1])
            self.sc.blit(text, text.get_rect(
                center=(layout.rect.centerx, self.title_height // 2)))

    def add_cell(self):

        for layout, group in ((self.layout, self.all_sprites_1),
                              (self.layout_bot, self.all_sprites_2)):
            for i in range(10):
                for g in range(10):
                    cell = layout.cell_rect(i, g)
                    Cell((i, g), self.size, cell.x, cell.y, self.t[0], group)


#: Окно с текстом задания вырезано прямо в картинке приборной панели, а
#: картинка тянется за шириной экрана. Поэтому храним доли её сторон:
#: рамка едет вместе с картинкой, и текст должен ехать за рамкой.
MISSION_WINDOW = (49 / 1366, 685 / 1366, 199 / 768, 702 / 768)

#: Отступ текста от рамки окна задания
MISSION_PAD = 6


def mission_window(size):
    """Прямоугольник окна с текстом задания на экране заданного размера"""
    left, right, top, bottom = MISSION_WINDOW

    return pg.Rect(round(size[0] * left), round(size[1] * top),
                   round(size[0] * (right - left)), round(size[1] * (bottom - top)))


class Play:
    """Игра по сюжету"""
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path):
        path_config = os.path.join(path, "config.json")

        self.screen, self.fps, self.size, self.path_statistic = screen, fps, design_size(path_config), os.path.join(
            path, "statistic.json")

    def surrender(self):
        """Действие "Сдаться\""""
        pg.mixer.Sound(self.enter).play()

        set_statistic(self.path_statistic, "8b", key="mission", add=False)

        return "replay"

    def info_texts(self, mission_file):
        """Заголовок и сведения о задании, привязанные к правому краю"""
        return [["Задания", (255, 255, 255), 50, 50, 50, 1],
                ["Награда:", (255, 255, 255), self.size[0] - 300, self.size[1] - 130, 25, 1],
                [f"{get_values(mission_file, 'reward')[0]} XP", (255, 255, 255),
                 self.size[0] - 215,
                 self.size[1] - 130, 25, 1],
                ["Сложность:", (255, 255, 255), self.size[0] - 300, self.size[1] - 155, 25, 1],
                [*DIFFICULTIES[int(get_values(mission_file, "difficulty")[0])],
                 self.size[0] - 190, self.size[1] - 155, 25, 1]]

    def menu(self):
        """Меню игры"""

        clock = pg.time.Clock()

        menu_sprites = pg.sprite.Group()

        # Приборная панель тянется во всю ширину — иначе по краям чёрные поля
        mat = pg.sprite.Sprite()
        mat.image = pg.transform.scale(load_image(f"mat_5_{self.size[1]}.png"), self.size)
        mat.rect = mat.image.get_rect()

        x = pg.sprite.Sprite()
        create_sprite(x, "x.png", self.size[0] - 100, 50, menu_sprites)

        top = 255 if self.size[1] == 768 else 360
        q, n, mission_file = top, 0, os.path.join(
            os.path.join("data", "missions"),
            "mission_" + get_values(self.path_statistic, "mission")[0] + ".json")
        mission = get_values(mission_file, "mission")[0]

        play, surrender = None, None
        if get_values(mission_file, "mode")[0] == "normal":
            play = pg.sprite.Sprite()
            create_sprite(play, "play.png", self.size[0] - 300, self.size[1] - 100, menu_sprites)
        elif get_values(mission_file, "mode")[0] == "choice":
            surrender = pg.sprite.Sprite()
            create_sprite(surrender, "surrender.png", self.size[0] - 300, self.size[1] - 100,
                          menu_sprites)

            play = pg.sprite.Sprite()
            create_sprite(play, "play_mini.png", self.size[0] - 150, self.size[1] - 100,
                          menu_sprites)
        window, t = mission_window(self.size), self.info_texts(mission_file)
        while True:
            # Ширина холста идёт за окном — пересобираем привязанное к краям
            if self.size != design_size():
                self.size = design_size()
                mat.image = pg.transform.scale(load_image(f"mat_5_{self.size[1]}.png"), self.size)
                mat.rect = mat.image.get_rect()
                put_sprite(x, self.size[0] - 100, 50)
                if surrender is not None:
                    put_sprite(surrender, self.size[0] - 300, self.size[1] - 100)
                if play is not None:
                    put_sprite(play, self.size[0] - (150 if surrender is not None else 300),
                               self.size[1] - 100)
                window, t = mission_window(self.size), self.info_texts(mission_file)
                q, n = top, 0  # перенос строк изменился — прокрутку начинаем заново

            self.screen.fill((0, 0, 0))

            # Текст задания переносится по ширине окна, а не по числу букв:
            # ширина окна зависит от ширины экрана, и на узком строки
            # уезжали под приборную панель
            c = 22 if self.size[1] == 768 else 30
            font, limit = get_font(self.font_2, c), window.width - 2 * MISSION_PAD
            texts, words, y, i, running = [], mission.split(), q, 0, True
            while running:
                text = ""

                while True:
                    try:
                        if "\\n" in words[i]:
                            words[i] = words[i].strip("\\n")
                            break

                        if text and font.size(text + words[i])[0] > limit:
                            break

                        text, i = text + words[i] + " ", i + 1
                    except IndexError:
                        running = False
                        break

                texts.append([text, (192, 192, 192), window.x + MISSION_PAD, y, c])
                y += c

            # Сколько строк помещается в окно — от этого зависит прокрутка
            lines = max(1, (window.bottom - MISSION_PAD - top) // c)

            for j in texts:
                self.screen.blit(font.render(j[0], True, j[1]), (j[2], j[3]))

            for event in get_events():
                if event.type == pg.QUIT:
                    terminate()

                elif event.type == pg.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        if x.rect.collidepoint(event.pos):
                            pg.mixer.Sound(self.click).play()
                            return

                        try:
                            if play.rect.collidepoint(event.pos):
                                pg.mixer.Sound(self.enter).play()
                                return tuple(
                                    map(int, get_values(mission_file, "reward", "difficulty")))
                        except AttributeError:
                            pass

                        try:
                            if surrender.rect.collidepoint(event.pos):
                                return self.surrender()
                        except AttributeError:
                            pass

                    elif event.button == 4:
                        if n - 1 >= 0:
                            q, n = q + c, n - 1

                    elif event.button == 5:
                        if n + 1 <= len(texts) - lines:
                            q, n = q - c, n + 1

                elif event.type == pg.KEYDOWN:
                    if event.key == pg.K_ESCAPE:
                        pg.mixer.Sound(self.click).play()
                        return

                    elif event.key == pg.K_RETURN and get_values(mission_file, "mode")[0] != "text":
                        pg.mixer.Sound(self.enter).play()
                        return tuple(map(int, get_values(mission_file, "reward", "difficulty")))

                    elif event.key == pg.K_BACKSPACE and get_values(
                            mission_file, "mode")[0] == "choice":
                        return self.surrender()

                    elif event.key == pg.K_UP:
                        if n - 1 >= 0:
                            q, n = q + c, n - 1

                    elif event.key == pg.K_DOWN:
                        if n + 1 <= len(texts) - lines:
                            q, n = q - c, n + 1

            self.screen.blit(mat.image, mat.rect)

            # Приборная панель пёстрая, и крестик с кнопками на ней терялись:
            # под каждую кладём тёмную подложку
            for sprite in (x, surrender, play):
                if sprite is not None:
                    draw_panel(self.screen, sprite.rect.inflate(24, 24), radius=12)

            menu_sprites.draw(self.screen)

            if get_values(mission_file, "mode")[0] != "text":
                info = pg.Rect(self.size[0] - 320, self.size[1] - 170, 310, 60)
                draw_panel(self.screen, info, radius=12)

                for j in t:
                    self.screen.blit(
                        get_font(custom_font(j[5]), j[4]).render(j[0], True, j[1]), (j[2], j[3]))

            self.screen.blit(
                get_font(self.font_1, 50).render(
                    get_values(mission_file, "name")[0], True, (255, 255, 255)),
                (window.x + (21 if self.size[1] == 768 else 10),
                 200 if self.size[1] == 768 else 300))

            present()
            clock.tick(self.fps)


class Board:
    def __init__(self, screen, fps):
        global display_width, display_height
        self.sc = screen
        self.fps = fps

        # Берём используемую часть холста, а не всю поверхность: она шире
        # видимой области, и вёрстка по ней уезжала за край экрана.
        display_width, display_height = design_size()

        self.co = int(display_width * 0.02)
        self.size = int(display_width * 0.035)
        self.font = get_font(None, int(self.size * 0.8))
        self.clock = pg.time.Clock()

    def map_draw(self, x, y):

        slo = list("АБВГДЕЁЖЗИ")

        for i in range(10):
            text = self.font.render(str(i), True, (255, 255, 255))
            self.sc.blit(text, (i * self.size + x + 15 + self.co, 3 + y))

        for i, pp in enumerate(slo):
            text = self.font.render(pp, True, (255, 255, 255))
            self.sc.blit(text, (x, i * self.size + y + 10 + self.co))

        for i in range(10):
            for g in range(10):
                pg.draw.rect(self.sc, (255, 255, 255), (i * self.size + x + self.co,
                                                        g * self.size + y + self.co,
                                                        self.size, self.size), 1)
        pg.draw.rect(self.sc, (255, 255, 255), (x + self.co,
                                                y + self.co,
                                                self.size * 10, self.size * 10), 4)
