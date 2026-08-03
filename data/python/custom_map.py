import pygame as pg
import random
import os

from .window import terminate, present, get_events, design_size
from .draw import create_sprite, put_sprite, content_rect, BoardLayout
from .assets import get_font

display_width = 0
display_height = 0

all_sprites_cell = pg.sprite.Group()
all_sprites = pg.sprite.Group()

pos_all = []

if_yes_rect_map = []  # позиция корабля на поле

list_pos_if_yes = []  # позиции которые попадают в клетки

if_downloads = False  # можно ли ставить корабль на данную позицию

test_007 = 0  # тест все ли корабли установлены

board = [[0] * 10 for _ in range(10)]  # игровое поле


def up_per():
    global if_downloads, if_yes_rect_map, list_pos_if_yes, board, test_007, pos_all
    if_yes_rect_map = []  # позиция корабля на поле

    list_pos_if_yes = []  # позиции которые попадают в клетки

    if_downloads = False  # можно ли ставить корабль на данную позицыю

    pos_all = []

    test_007 = 0

    for i in all_sprites:
        i.kill()

    for i in all_sprites_cell:
        i.kill()

    board = [[0] * 10 for _ in range(10)]  # игровое поле


def test_board(list_009, hh=0):
    opa = []
    if len(list_009) == 0:
        return

    for tt in list_009:
        i = tt[1]
        g = tt[0]

        if i == 0 and g == 0:
            spi = list(map(lambda x: x[g:g + 2], board[i:i + 2]))
        elif g == 0:
            spi = list(map(lambda x: x[g:g + 2], board[i - 1:i + 2]))
        elif i == 0:
            spi = list(map(lambda x: x[g - 1:g + 2], board[i:i + 2]))
        else:
            spi = list(map(lambda x: x[g - 1:g + 2], board[i - 1:i + 2]))

        for h in spi:
            opa.extend(h)

    if 1 not in opa and hh == 1:
        return True

    return False


def downloads_tic_tac(list_008):
    for i in list_008:
        board[i[1]][i[0]] = 1


#: Длины кораблей: один четырёхпалубный, два трёх-, три двух-, четыре одно-
FLEET = (4, 3, 3, 2, 2, 2, 1, 1, 1, 1)


def _is_free(grid, column, row):
    """Свободна ли клетка вместе со всеми восемью соседями"""
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            x, y = column + dx, row + dy
            if 0 <= x <= 9 and 0 <= y <= 9 and grid[y][x]:
                return False

    return True


def random_layout(attempts=100):
    """Случайная расстановка всего флота по правилам.

    Корабли не касаются друг друга даже углами. Изредка последним кораблям
    не хватает места — тогда раскладываем заново, а не втискиваем силой.
    """
    for _ in range(attempts):
        grid = [[0] * 10 for _ in range(10)]
        ships = []

        for length in FLEET:
            for _ in range(200):
                vertical = random.random() < 0.5
                column = random.randint(0, 9 - (0 if vertical else length - 1))
                row = random.randint(0, 9 - (length - 1 if vertical else 0))
                cells = [(column, row + i) if vertical else (column + i, row)
                         for i in range(length)]

                if all(_is_free(grid, *cell) for cell in cells):
                    for cell in cells:
                        grid[cell[1]][cell[0]] = 1
                    ships.append(cells)
                    break
            else:
                break  # этот корабль не влез, начинаем расстановку сначала

        if len(ships) == len(FLEET):
            return ships

    return None


def columns(size):
    """Колонки экрана расстановки: слева поле, справа корабли и подсказки.

    Обе считаются от холста, поэтому вёрстка одинаково держится на 768 и
    на 1080. Между колонками зазор: без него панель кораблей упиралась
    прямо в рамку поля.
    """
    width, height = size
    margin = gutter = int(height * 0.06)
    title, footer = int(height * 0.1), int(height * 0.14)

    band = content_rect(size)
    content = pg.Rect(band.x + margin, title, band.width - margin * 2, height - title - footer)
    column = (content.width - gutter) // 2

    return (pg.Rect(content.x, content.y, column, content.height),
            pg.Rect(content.right - column, content.y, column, content.height))


def flip_image(image):
    return pg.transform.rotate(image, 90)


class Cell(pg.sprite.Sprite):
    def __init__(self, rect, size, x, y, theme, *op):
        super().__init__(*op)
        self.pos = rect
        self.t = theme
        self.image = pg.Surface((size - 1, size - 1))
        self.image.fill(theme)
        self.rect = self.image.get_rect()
        self.rect.x = x + 1
        self.rect.y = y + 1

    def update(self, event, list_007=(), hh=0):
        if hh == 1:
            global if_downloads, if_yes_rect_map
            n = 0
            for i in list_007:
                if self.rect.collidepoint(i):
                    list_pos_if_yes.append(self.pos)
                    if n == 0:
                        # Корабль уже клетки на SHIP_SEGMENT_GAP — сдвигаем
                        # на половину, чтобы он встал по центру
                        if_yes_rect_map = (self.rect.x + SHIP_SEGMENT_GAP // 2,
                                           self.rect.y + SHIP_SEGMENT_GAP // 2)

                n += 1
                if n == len(list_007):
                    break

            if len(list_pos_if_yes) == len(list_007) and test_board(list_pos_if_yes, hh):
                if_downloads = True
                pos_all.append(list_pos_if_yes.copy())
                downloads_tic_tac(list_pos_if_yes)
                del list_pos_if_yes[:]

        self.image.fill(self.t)

        try:
            for i in list_007:
                if self.rect.collidepoint(i):
                    self.image.fill((255, 0, 0))

        except AttributeError:
            pass


#: Зазор между секциями внутри корабля, заложен в размер его картинки
SHIP_SEGMENT_GAP = 10


def ship_width(size, length):
    """Ширина корабля на экране — та же формула, что в Ship"""
    return size * length + SHIP_SEGMENT_GAP * (length - 1)


class Ship(pg.sprite.Sprite):
    def __init__(self, size, n, x, y, *op):
        super().__init__(*op)
        self.n = n
        self.size = size
        self.image = pg.Surface((size * n + ((n * 10) - 10), size))
        self.image.fill((0, 255, 0))
        self.rect = self.image.get_rect()
        self.rect.x = x
        self.rect.y = y

        self.old_x = x
        self.old_y = y

        self.hover_x = 0
        self.hover_y = 0

        self.hover = False
        self.flip = False

        self.installed_map = False
        self.cells = None  # клетки поля, занятые кораблём, пока он стоит

    def unplace(self):
        """Снять корабль с поля, чтобы переставить его заново.

        Раньше поставленный корабль трогать было нельзя, и ошибку в
        расстановке приходилось исправлять сбросом всего поля.
        """
        global test_007

        for column, row in self.cells:
            board[row][column] = 0

        pos_all.remove(self.cells)
        self.cells = None
        self.installed_map = False
        test_007 -= 1

    def update(self, screen, event):
        if event.type == pg.MOUSEBUTTONDOWN and self.rect.collidepoint(event.pos):
            if self.installed_map:
                self.unplace()

            self.hover = True
            self.hover_x = self.rect.x - event.pos[0]
            self.hover_y = self.rect.y - event.pos[1]

        if not self.installed_map:
            if event.type == pg.MOUSEBUTTONUP and self.hover:
                all_sprites_cell.update(0, self.return_pos(), 1)
                del list_pos_if_yes[:]

                global if_downloads, test_007
                if if_downloads:
                    if_downloads = False
                    test_007 += 1

                    self.installed_map = True
                    self.cells = pos_all[-1]  # чтобы потом снять корабль с поля
                    self.rect.x = if_yes_rect_map[0]
                    self.rect.y = if_yes_rect_map[1]

                else:
                    if self.flip:
                        self.image = flip_image(self.image)
                        self.flip = False
                        x_00 = self.rect.x
                        y_00 = self.rect.y
                        self.rect = self.image.get_rect()
                        self.rect.x = x_00
                        self.rect.y = y_00

                    self.rect.x = self.old_x
                    self.rect.y = self.old_y

                self.hover = False

                # Клетки перекрашиваются только при разборе событий, и без
                # этого красная подсветка под кораблём висела на поле, пока
                # игрок не пошевелит мышью
                all_sprites_cell.update(0)

            if self.hover and event.type == pg.KEYDOWN and event.key == pg.K_SPACE:
                self.image = flip_image(self.image)
                x_00 = self.rect.x
                y_00 = self.rect.y
                self.rect = self.image.get_rect()
                self.rect.x = x_00
                self.rect.y = y_00
                if self.flip:
                    self.flip = False
                else:
                    self.flip = True

            try:
                if self.hover:
                    all_sprites_cell.update(0, self.return_pos())
                    self.rect.x = self.hover_x + event.pos[0]
                    self.rect.y = self.hover_y + event.pos[1]

            except AttributeError:
                pass

    def return_pos(self):
        if self.hover:
            list_008 = []
            for i in range(self.n):
                if self.flip:
                    list_008.append(
                        (
                            int(self.rect.x + self.size * 0.5),
                            int(self.rect.y + self.size * 0.5 + self.size * i + i * 10)
                        )
                    )
                else:
                    list_008.append((int(self.rect.x + self.size * 0.5 + self.size * i + i * 10),
                                     int(self.rect.y + self.size * 0.5)))
            return list_008


class Customization:
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path, theme):
        self.sc = screen
        self.fps = fps
        self.path = path

        if theme:
            self.t = (255, 255, 255), (0, 0, 0)
        else:
            self.t = (0, 0, 0), (255, 255, 255)

        self.all_sprite_gg = pg.sprite.Group()

        for i in all_sprites:
            i.kill()
        up_per()
        self.clock = pg.time.Clock()

        self.measure()
        self.add_cells()
        self.add_ship()
        self.map_customization()

    def measure(self):
        """Посчитать вёрстку под текущую ширину холста"""
        global display_width, display_height

        # Берём используемую часть холста, а не всю поверхность: она шире
        # видимой области, и вёрстка по ней уезжала за край экрана.
        display_width, display_height = design_size()

        self.board_area, self.panel_area = columns((display_width, display_height))
        self.title_height = int(display_height * 0.1)
        self.footer_height = int(display_height * 0.14)

        self.layout = BoardLayout(self.board_area)
        self.size = self.layout.cell

        # Секции корабля отстоят друг от друга на SHIP_SEGMENT_GAP, поэтому
        # клетка корабля обязана быть ровно на столько меньше клетки поля:
        # иначе корабль встаёт не по клеткам, подсветка бьёт мимо, а проверка
        # соседства идёт по одним клеткам, пока корабль виден на других.
        self.ship_cell = self.size - SHIP_SEGMENT_GAP
        self.ship_gap = max(6, self.size // 5)
        self.panel_padding = self.size // 2

        widest = max(count * ship_width(self.ship_cell, 5 - count) + self.ship_gap * (count - 1)
                     for count in range(1, 5))
        self.panel_rect = pg.Rect(self.panel_area.x, self.panel_area.y,
                                  widest + self.panel_padding * 2,
                                  int(self.size * 5.6))
        self.font = get_font(self.font_2, int(self.size * 0.7))
        self.title_font = get_font(self.font_2, int(self.title_height * 0.5))
        self.hint_font = get_font(self.font_2, max(14, int(self.size * 0.38)))

    def relayout(self):
        """Пересобрать экран под новую ширину, сохранив расстановку.

        Клетка меняет размер вместе с шириной, поэтому корабли не сдвинуть —
        их приходится собирать заново. Позиции при этом хранятся клетками
        поля, а не пикселями, так что расстановка переживает пересборку.
        """
        placed = [ship.cells for ship in all_sprites if ship.installed_map]

        self.measure()
        up_per()
        self.add_ship()
        self.add_cells()
        self.place_fleet(placed)

    def map_draw(self):
        """Поле, панель кораблей и подсказки"""
        self.layout.draw(self.sc, self.t[1], self.font)

        title = self.title_font.render("Расставьте корабли", True, self.t[1])
        self.sc.blit(title, title.get_rect(midleft=(self.board_area.x,
                                                    self.title_height // 2)))

        left = 10 - test_007
        counter = self.title_font.render(f"Осталось: {left}" if left else "Все на месте",
                                         True, (0, 255, 0) if not left else self.t[1])
        self.sc.blit(counter, counter.get_rect(midleft=(self.panel_area.x,
                                                        self.title_height // 2)))

        pg.draw.rect(self.sc, self.t[1], self.panel_rect, 4, border_radius=20)
        text = self.font.render("Корабли:", True, self.t[1])
        self.sc.blit(text, (self.panel_rect.x + self.size // 2, self.panel_rect.y + self.size // 4))

        # Подсказки одна под другой от низа панели: раньше их позиции
        # считались от высоты экрана по отдельности и на 1080 менялись местами
        y = self.panel_rect.bottom + self.hint_font.get_height()
        for line in ("Перетащите корабль на поле мышью",
                     "Пробел поворачивает корабль в руке",
                     "Кубик или пробел — случайная расстановка",
                     "Если корабль не ставится — там его нельзя поставить"):
            hint = self.hint_font.render(line, True, self.t[1])
            self.sc.blit(hint, (self.panel_rect.x, y))
            y += int(self.hint_font.get_height() * 1.4)

    def map_customization(self):
        running = True

        dark = "_black" if self.t[0] == (255, 255, 255) else ""

        x = pg.sprite.Sprite()
        create_sprite(x, f"x{dark}.png", 0, 0, self.all_sprite_gg)

        # Кнопки прижаты к нижнему краю, «В бой» — правее как основное действие
        reset = pg.sprite.Sprite()
        create_sprite(reset, f"reset{dark}.png", 0, 0, self.all_sprite_gg)

        go = pg.sprite.Sprite()
        create_sprite(go, "go.png", 0, 0, self.all_sprite_gg)

        # Кубик слева от «Сбросить»: рядом с ним по смыслу — тоже про всё поле
        shuffle = pg.sprite.Sprite()
        create_sprite(shuffle, f"shuffle{dark}.png", 0, 0, self.all_sprite_gg)

        def place_buttons():
            """Крестик и кнопки — по краям экрана"""
            footer = display_height - self.footer_height // 2

            put_sprite(x, display_width - 100, 30)
            reset.rect.midright = (display_width // 2 - 20, footer)
            go.rect.midleft = (display_width // 2 + 20, footer)
            shuffle.rect.midright = (reset.rect.left - 20, footer)

        place_buttons()

        while running:
            for event in get_events():
                if event.type == pg.QUIT:
                    terminate()

                if event.type == pg.KEYDOWN:
                    if event.key == pg.K_ESCAPE:
                        pg.mixer.Sound(self.click).play()
                        raise SystemExit

                    elif event.key == pg.K_r:
                        pg.mixer.Sound(self.click).play()
                        up_per()
                        self.add_ship()
                        self.add_cells()

                    elif event.key == pg.K_SPACE and not any(
                            ship.hover for ship in all_sprites):
                        pg.mixer.Sound(self.click).play()
                        self.shuffle()  # пробел свободен, пока корабль не в руке

                    elif event.key == pg.K_RETURN and test_007 == 10:
                        pg.mixer.Sound(self.enter).play()
                        return

                if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
                    if x.rect.collidepoint(event.pos):
                        pg.mixer.Sound(self.click).play()
                        raise SystemExit

                    elif reset.rect.collidepoint(event.pos):
                        pg.mixer.Sound(self.click).play()
                        up_per()
                        self.add_ship()
                        self.add_cells()

                    elif shuffle.rect.collidepoint(event.pos):
                        pg.mixer.Sound(self.click).play()
                        self.shuffle()

                    elif go.rect.collidepoint(event.pos) and test_007 == 10:
                        pg.mixer.Sound(self.enter).play()
                        return

                all_sprites_cell.update(event)
                all_sprites.update(self.sc, event)

            # Пересборку и заливку фона держим после разбора событий: там
            # окно могло измениться, и холст с боков чистится чёрным — всё,
            # что нарисовано до этого, стёрлось бы на кадре растягивания
            if (display_width, display_height) != design_size():
                self.relayout()
                place_buttons()

            self.sc.fill(self.t[0])
            self.map_draw()
            all_sprites_cell.draw(self.sc)
            all_sprites.draw(self.sc)
            self.all_sprite_gg.draw(self.sc)
            self.clock.tick(self.fps)
            present()

    def add_ship(self):
        """Разложить корабли в панели: 1x4, 2x3, 3x2, 4x1 по рядам"""
        x = self.panel_rect.x + self.panel_padding
        y = self.panel_rect.y + int(self.size * 1.1)

        for row, count in enumerate(range(1, 5)):
            length = 5 - count
            step = ship_width(self.ship_cell, length) + self.ship_gap
            for column in range(count):
                Ship(self.ship_cell, length, x + step * column,
                     y + (self.ship_cell + self.ship_gap) * row, all_sprites)

    def add_cells(self):
        for i in range(10):
            for g in range(10):
                cell = self.layout.cell_rect(i, g)
                Cell((i, g), self.size, cell.x, cell.y, self.t[0], all_sprites_cell)

    def shuffle(self):
        """Разложить весь флот случайно"""
        fleet = random_layout()
        if fleet is None:
            return  # расстановка не сложилась, оставляем поле как было

        up_per()
        self.add_ship()
        self.add_cells()
        self.place_fleet(fleet)

    def place_fleet(self, fleet):
        """Поставить корабли на перечисленные клетки поля"""
        global test_007

        # корабли одной длины взаимозаменяемы, разбираем их по длине
        spare = {}
        for ship in all_sprites:
            spare.setdefault(ship.n, []).append(ship)

        for cells in fleet:
            ship = spare[len(cells)].pop()
            head = self.layout.cell_rect(*cells[0])

            if len(cells) > 1 and cells[0][0] == cells[1][0]:  # корабль стоит вертикально
                ship.image = flip_image(ship.image)
                ship.flip = True
                ship.rect = ship.image.get_rect()

            ship.rect.x = head.x + SHIP_SEGMENT_GAP // 2
            ship.rect.y = head.y + SHIP_SEGMENT_GAP // 2
            ship.installed_map = True
            ship.cells = cells

            pos_all.append(cells)
            downloads_tic_tac(cells)
            test_007 += 1

    def bir(self):
        return board, all_sprites, pos_all
