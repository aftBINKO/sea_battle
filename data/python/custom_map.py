import pygame as pg
import math
import random
import os

from .window import terminate, present, get_events, design_size, mouse_spot
from .draw import create_sprite, content_rect, green_for, BoardLayout, Button, \
    die_glyph, CELL_POINTED, DIE_SIZE, Glide, Glow, GREEN_ON_DARK, HIGHLIGHT
from .assets import get_font, play_sound
from .screen import Screen


class Placement:
    """Состояние расстановки: поле, поставленный флот и корабль в руке.

    Раньше всё это лежало переменными уровня модуля, а спрайты правили их
    через `global`. Из-за этого экран расстановки существовал в одном
    экземпляре на процесс, а `reset_board()` был нужен только затем, чтобы
    вернуть модуль в исходное состояние перед следующей партией.
    """

    def __init__(self, green=GREEN_ON_DARK):
        #: Цвет корпуса. Держит его расстановка: корабль спрашивает цвет у
        #: неё, а темы сам не знает — заводят его и проверки, которым темы
        #: выбирать не из чего
        self.green = green

        self.cell_group = pg.sprite.Group()
        self.ship_group = pg.sprite.Group()
        self.reset()

    def reset(self):
        """Убрать с поля всё: и корабли, и клетки, и следы расстановки"""
        #: Куда встанет корабль из руки, в пикселях
        self.drop_position = []

        #: Клетки под кораблём, который сейчас держат мышью
        self.hovered_cells = []

        #: Помещается ли корабль туда, где его держат
        self.can_place = False

        #: Клетки под кораблём в руке и что под ним: "пусто" — встанет,
        #: "рядом" — лёг бы вплотную к чужому борту, "занято" — накрыл
        #: корпус, "мимо" — свесился за край поля. Красная тень у всех, кроме
        #: "пусто"; у "занято" тени нет вовсе — краснеет накрытый корабль
        self.aimed = set()
        self.aim = "пусто"

        #: Клетки каждого поставленного корабля, по списку на корабль
        self.placed_cells = []

        #: Сколько кораблей уже на поле; в бой пускаем при десяти
        self.placed_count = 0

        #: Игровое поле: 1 — клетка занята кораблём
        self.board = [[0] * 10 for _ in range(10)]

        for sprite in self.ship_group:
            sprite.kill()

        for sprite in self.cell_group:
            sprite.kill()

    def release(self):
        """Отпустить спрайты, оставив саму расстановку.

        Спрайт держит ссылку на состояние, состояние — группы, группы —
        спрайты: получается кольцо, которое разбирает только сборщик
        циклического мусора. Когда таких колец накапливается тысяча,
        pygame-ce падает на их разборе с access violation. Убиваем спрайты
        сами — тогда они умирают по счётчику ссылок, как и раньше, когда
        группы лежали в модуле и чистились при каждом новом экране.

        Поле и клетки поставленных кораблей остаются: их читают после того,
        как экран закрылся.
        """
        for group in (self.ship_group, self.cell_group):
            for sprite in group.sprites():
                sprite.kill()
            group.empty()

    def free(self, cells):
        """Свободны ли все клетки вместе с соседями — туда ли ставят корабль.

        Раньше соседей набирали срезами доски с отдельной веткой на каждый
        край поля, хотя рядом уже лежал cell_free, делающий ровно то же самое.
        """
        return bool(cells) and all(cell_free(self.board, column, row)
                                   for column, row in cells)

    def occupy(self, cells):
        """Отметить клетки как занятые кораблём"""
        for column, row in cells:
            self.board[row][column] = 1

    def take_aim(self, points):
        """Куда целится корабль в руке — по серединам его секций.

        Разбираем это одним местом на весь кадр: клетка красится сама за
        себя, а знать ей нужно про весь корабль сразу. Накрыл он чужой
        корпус — тени под ним не будет вовсе ни на одной клетке, и говорит
        за него сам накрытый корабль, который краснеет целиком.
        """
        self.aimed = {cell.pos for cell in self.cell_group
                      for point in points or () if cell.field.collidepoint(point)}

        if any(self.board[row][column] for column, row in self.aimed):
            self.aim = "занято"

        # Свесился за край поля — клетки нашлись не под всеми секциями, и
        # поставить его туда нельзя. Тень при этом краснеет, как и в любом
        # другом таком случае: жёлтая обещала бы то, чего не будет.
        elif len(self.aimed) != len(points or ()):
            self.aim = "мимо"

        elif all(cell_free(self.board, column, row) for column, row in self.aimed):
            self.aim = "пусто"
        else:
            self.aim = "рядом"

        # Накрытый корабль краснеет. Решаем здесь, а не в самом корабле:
        # прицел считает тот, что в руке, а спрайты группа обходит в каком
        # придётся порядке — остальные красились бы по вчерашнему прицелу
        for ship in self.ship_group:
            ship.crossed = bool(ship.cells) and self.aim == "занято" \
                and not self.aimed.isdisjoint(ship.cells)


#: Длины кораблей: один четырёхпалубный, два трёх-, три двух-, четыре одно-
FLEET = (4, 3, 3, 2, 2, 2, 1, 1, 1, 1)


def cell_free(grid, column, row):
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

                if all(cell_free(grid, *cell) for cell in cells):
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
    def __init__(self, placement, rect, size, x, y, theme, *op):
        super().__init__(*op)
        self.placement = placement
        self.pos = rect
        self.t = theme
        self.image = pg.Surface((size - 1, size - 1))
        self.image.fill(theme)
        self.rect = self.image.get_rect()
        self.rect.x = x + 1
        self.rect.y = y + 1

        #: Клетка целиком — по ней и ищут, что под указателем и под кораблём.
        #: Картинка на пиксель меньше, чтобы между клетками была сетка, и по
        #: ней выходили щели: середина секции корабля, попав в такую, не
        #: находила клетки вовсе — ни тени под кораблём, ни самой постановки.
        #: Ширина корабля кратна клетке, так что попадали туда все секции
        #: разом, и корабль молча возвращался в панель.
        self.field = pg.Rect(x, y, size, size)

        #: Указатель стоит на этой клетке
        self.pointed = False

    def point(self, position):
        """Запомнить, стоит ли на клетке указатель"""
        self.pointed = bool(self.field.collidepoint(position))

    def update(self, event, points=(), placing=0):
        state = self.placement

        if placing == 1:
            n = 0
            for i in points:
                if self.field.collidepoint(i):
                    state.hovered_cells.append(self.pos)
                    if n == 0:
                        # Корабль уже клетки на SHIP_SEGMENT_GAP — сдвигаем
                        # на половину, чтобы он встал по центру
                        state.drop_position = (self.rect.x + SHIP_SEGMENT_GAP // 2,
                                               self.rect.y + SHIP_SEGMENT_GAP // 2)

                n += 1
                if n == len(points):
                    break

            if len(state.hovered_cells) == len(points) and state.free(state.hovered_cells):
                state.can_place = True
                state.placed_cells.append(state.hovered_cells.copy())
                state.occupy(state.hovered_cells)
                del state.hovered_cells[:]

        self.image.fill(self.t)

        # Клетка под указателем серая. Пока корабль в руке, points не пусты,
        # и говорит за него красная подсветка — две сразу были бы шумом
        if getattr(event, "type", None) == pg.MOUSEMOTION:
            self.point(event.pos)

        if self.pointed and not points:
            self.image.fill(CELL_POINTED)

        # Тень корабля в руке: жёлтая — встанет, красная — лёг бы вплотную к
        # чужому борту. Накрыл корпус — тени нет: за это говорит сам корабль
        if self.pos in state.aimed and state.aim != "занято":
            self.image.fill(SHIP_SHADOW if state.aim == "пусто" else SHIP_TOO_CLOSE)


#: Зазор между секциями внутри корабля, заложен в размер его картинки
SHIP_SEGMENT_GAP = 10

#: Толщина обводки корабля под указателем — та же, что у рамки кнопки
SHIP_POINTED = 3

#: Тень обводят по краю тем же цветом вполсилы, и обводят вот зачем: тень
#: заливает клетки целиком, а жёлтая на белом поле от него почти неотличима —
#: по яркости разница в 1.45 раза. Красить саму тень темнее нельзя: она
#: граничит с корпусом, и чем она темнее, тем ближе к нему — лучшее, что
#: выходит при перекраске, это 2.3 в обе стороны. Край снимает вопрос:
#: жёлтый остаётся жёлтым, цветом подсветки всей игры, а его половина
#: отличается от белого поля в 5.33 раза.
#:
#: Одна доля годится на обе тени и обе темы: у красной половина даёт 10.95
#: против белого поля, а на чёрном крае не нужно — там и сама тень видна.
SHADOW_EDGE = 0.5

#: Толщина обводки тени — та же, что у рамки кнопки и обводки корабля
SHADOW_BORDER = SHIP_POINTED


def dimmed(colour, share=SHADOW_EDGE):
    """Тот же цвет вполсилы — им обводят тень"""
    return tuple(round(one * share) for one in colour)

#: На сколько градусов проворачивается кубик от нажатия. Пол-оборота: на
#: полном обороте он читается как дрожание — пять точек стоят так, что через
#: каждые девяносто градусов кубик выглядит прежним.
DIE_TURN = 180

#: Тень корабля в руке на клетках поля. Жёлтая — та же, что под указателем
#: везде в игре: клетки свободны, корабль встанет. Красная — встал бы
#: вплотную к чужому борту, а между кораблями нужна клетка.
SHIP_SHADOW = HIGHLIGHT
SHIP_TOO_CLOSE = (255, 0, 0)

#: Корпус, который накрыл собой корабль в руке
SHIP_CROSSED = (255, 0, 0, 255)



def ship_width(size, length):
    """Ширина корабля на экране — та же формула, что в Ship"""
    return size * length + SHIP_SEGMENT_GAP * (length - 1)


class Ship(pg.sprite.Sprite):
    def __init__(self, placement, size, length, x, y, *op):
        super().__init__(*op)
        self.placement = placement
        self.length = length  # сколько палуб, оно же число клеток под кораблём
        self.size = size
        # Картинка с прозрачностью: на довороте её крутят, и без альфы
        # pg.transform.rotate заливает освободившиеся углы цветом самой
        # картинки — вместо поворота выходило растягивание в квадрат
        self.image = pg.Surface((ship_width(size, length), size), pg.SRCALPHA)
        self.image.fill((*placement.green, 255))
        self.rect = self.image.get_rect()
        self.rect.x = x
        self.rect.y = y

        self.old_x = x
        self.old_y = y

        self.hover_x = 0
        self.hover_y = 0

        self.hover = False

        #: Мышь стоит на корабле, но его не несут: он обводится жёлтым, как
        #: всё, на что показывают. Прежде корабль в панели никак не отзывался
        #: на указатель, и было не понять, за что берёшься.
        self.pointed = False

        #: Корабль в руке накрыл этот корпус собой
        self.crossed = False
        self.flip = False

        #: Где корабль показывают: его голова догоняет голову rect. Сам
        #: rect стоит там, где корабль есть, — по нему считают клетки под ним
        #: и попадание мыши; едет только рисунок.
        self.at_x, self.at_y = Glide(0), Glide(0)
        self.at_x.snap(self.pivot()[0])
        self.at_y.snap(self.pivot()[1])

        #: Сколько поворота осталось, от единицы к нулю, и в какую сторону
        #: доворачивать: против часовой при +1, по часовой при -1
        self.spin = Glide(0)
        self.turn = -1

        self.installed_map = False
        self.cells = None  # клетки поля, занятые кораблём, пока он стоит

    def unplace(self):
        """Снять корабль с поля, чтобы переставить его заново.

        Раньше поставленный корабль трогать было нельзя, и ошибку в
        расстановке приходилось исправлять сбросом всего поля.
        """
        state = self.placement

        for column, row in self.cells:
            state.board[row][column] = 0

        state.placed_cells.remove(self.cells)
        self.cells = None
        self.installed_map = False
        state.placed_count -= 1

    def update(self, screen, event):
        state = self.placement

        if event.type == pg.MOUSEMOTION:
            self.pointed = not self.hover and bool(self.rect.collidepoint(event.pos))

        # Берут корабль только левой кнопкой. Пока проверяли одно нажатие,
        # его снимали с поля и правой, и средней, и колесом мыши: колесо
        # приходит той же MOUSEBUTTONDOWN, только с номером 4 или 5.
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1 \
                and self.rect.collidepoint(event.pos):
            if self.installed_map:
                self.unplace()

            self.hover = True
            self.hover_x = self.rect.x - event.pos[0]
            self.hover_y = self.rect.y - event.pos[1]

        if not self.installed_map:
            if event.type == pg.MOUSEBUTTONUP and event.button == 1 and self.hover:
                state.cell_group.update(0, self.segment_points(), 1)
                del state.hovered_cells[:]

                if state.can_place:
                    state.can_place = False
                    state.placed_count += 1

                    self.installed_map = True
                    # чтобы потом снять корабль с поля
                    self.cells = state.placed_cells[-1]
                    self.rect.x = state.drop_position[0]
                    self.rect.y = state.drop_position[1]

                else:
                    if self.flip:
                        self.rotate()  # вернём в панель тем же боком, каким взяли

                    self.rect.x = self.old_x
                    self.rect.y = self.old_y

                self.hover = False

                # Клетки перекрашиваются только при разборе событий, и без
                # этого подсветка под кораблём висела на поле, пока игрок не
                # пошевелит мышью
                state.take_aim(())
                state.cell_group.update(0)

            if self.hover and event.type == pg.KEYDOWN and event.key == pg.K_SPACE:
                self.rotate()

            if self.hover:
                # Сперва двигаем корабль, потом считаем, что под ним. Прежде
                # порядок был обратный, и тень отставала на событие: её
                # считали по месту, с которого корабль уже ушёл.
                #
                # Событие без места — это пробел: корабль остаётся где был,
                # но повернулся, и тень пересчитать всё равно надо
                spot = getattr(event, "pos", None)
                if spot is not None:
                    self.rect.x = self.hover_x + spot[0]
                    self.rect.y = self.hover_y + spot[1]

                points = self.segment_points()
                state.take_aim(points)
                state.cell_group.update(0, points)

    def rotate(self):
        """Повернуть корабль на месте: картинка меняет стороны, угол остаётся.

        Однопалубный не поворачивается: он квадратный, и поворачивать его
        не во что — стороны у него одни и те же. Пока это разрешалось,
        пробел заставлял его крутиться вокруг себя ни за чем.
        """
        if self.length == 1:
            return

        self.image = flip_image(self.image)
        left, top = self.rect.x, self.rect.y
        self.rect = self.image.get_rect()
        self.rect.x, self.rect.y = left, top
        self.flip = not self.flip

        # Картинка уже повёрнута, а показываем мы её доворачивающейся: на
        # полном остатке она встаёт туда, откуда корабль пошёл.
        #
        # Сторона тут не на выбор. Корабль встаёт на попа, поворачиваясь от
        # своего прежнего тела к новому — из вправо вниз, то есть по часовой,
        # — и ложится обратным ходом. Возьми мы другую, он уходил бы прочь
        # от клеток, которые под ним подсвечены, и возвращался с другой
        # стороны — это и читается как разворот не туда
        self.spin.snap(1)
        self.turn = 1 if self.flip else -1

    def hull(self):
        """Корпус: красный, если корабль в руке накрыл его собой"""
        if not self.crossed:
            return self.image

        hull = pg.Surface(self.rect.size, pg.SRCALPHA)
        hull.fill(SHIP_CROSSED)

        return hull

    def pivot(self):
        """Точка, вокруг которой корабль поворачивается: середина головы.

        Поворот сохраняет левый верхний угол, а первая палуба квадратная —
        значит, что вдоль, что поперёк она занимает одно и то же место, и
        корабль поворачивается именно вокруг неё. Крути мы его вокруг
        середины, она бы прыгала на полкорабля в тот самый миг, когда
        картинка меняет стороны.
        """
        deck = min(self.rect.size)

        return self.rect.x + deck // 2, self.rect.y + deck // 2

    def settle(self):
        """Встать на своё место сразу — без переезда и доворота"""
        head = self.pivot()
        self.at_x.snap(head[0])
        self.at_y.snap(head[1])
        self.spin.snap(0)

    def fly_from(self, head, flip):
        """Показать корабль там, где он был, и пустить на новое место"""
        self.at_x.snap(head[0])
        self.at_y.snap(head[1])

        if flip != self.flip:
            self.spin.snap(1)
            self.turn = 1 if self.flip else -1

    def move(self, passed):
        """Подвинуть и довернуть рисунок за это время — раз в кадр.

        Корабль в руке идёт за мышью без запаздывания: он и так там, где
        указатель, и переезд читался бы как непослушная мышь. Доворот ему
        при этом оставляем — пробел жмут как раз на весу.
        """
        head = self.pivot()

        if self.hover:
            self.at_x.snap(head[0])
            self.at_y.snap(head[1])
        else:
            self.at_x.step(head[0], passed)
            self.at_y.step(head[1], passed)

        self.spin.step(0, passed)

    def drawn(self):
        """Картинка и место, которыми корабль ложится на экран сейчас.

        Пока доворот не кончился, картинку крутим: корабль прямоугольный, и
        повёрнутая на девяносто градусов совпадает с той, что была до
        поворота, — а на нуле остаётся сама собой.

        Крутим rotozoom, а не rotate: та кладёт повёрнутые края по пикселям,
        и наискось корабль выходил лесенкой. Сглаживание здесь ровно за тем
        же, за чем оно у стрелок, — только там его делают уменьшением.

        Повёрнутую картинку pygame отдаёт стоящей на своей середине, а
        корабль вращается вокруг головы. Значит, и вектор от головы до
        середины поворачиваем на тот же угол: тогда голова остаётся на
        месте, а тело обходит её по дуге.
        """
        image, angle = self.hull(), self.turn * 90 * self.spin.at
        head = round(self.at_x.at), round(self.at_y.at)
        arm = (self.rect.centerx - self.pivot()[0],
               self.rect.centery - self.pivot()[1])

        if self.spin.at:
            image = pg.transform.rotozoom(image, angle, 1)

            turn = math.radians(angle)
            arm = (arm[0] * math.cos(turn) + arm[1] * math.sin(turn),
                   -arm[0] * math.sin(turn) + arm[1] * math.cos(turn))

        return image, image.get_rect(center=(round(head[0] + arm[0]),
                                             round(head[1] + arm[1])))

    def segment_points(self):
        """Середины секций корабля в пикселях — по ним ищут клетки под ним"""
        if self.hover:
            points = []
            for i in range(self.length):
                if self.flip:
                    points.append(
                        (
                            int(self.rect.x + self.size * 0.5),
                            int(self.rect.y + self.size * 0.5 + self.size * i + i * 10)
                        )
                    )
                else:
                    points.append((int(self.rect.x + self.size * 0.5 + self.size * i + i * 10),
                                   int(self.rect.y + self.size * 0.5)))
            return points


class Customization(Screen):
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path, theme):
        self.path = path

        if theme:
            self.t = (255, 255, 255), (0, 0, 0)
        else:
            self.t = (0, 0, 0), (255, 255, 255)

        #: Зелёный этого экрана: корпуса, «В бой» и «Все на месте». На белом
        #: фоне он другой — чистый зелёный на нём почти не виден
        self.green = green_for(theme)

        self.placement = Placement(self.green)

        # Крестик берёт цвет темы: белый на тёмной, чёрный на светлой
        self.close_colour = self.t[1]

        #: Ушли ли с расстановки, не доведя флот до боя
        self.left = False

        super().__init__(screen, fps)

        try:
            self.menu()
        finally:
            # Экран закрылся — спрайты больше не нужны, а копить их нельзя
            self.placement.release()

    def measure(self):
        """Посчитать вёрстку под текущую ширину холста"""
        # Берём используемую часть холста, а не всю поверхность: она шире
        # видимой области, и вёрстка по ней уезжала за край экрана.
        self.width, self.height = design_size()

        self.board_area, self.panel_area = columns((self.width, self.height))
        self.title_height = int(self.height * 0.1)
        self.footer_height = int(self.height * 0.14)

        self.layout = BoardLayout(self.board_area)

        # Имя не size: так каркас экрана зовёт размер холста. Пока клетка
        # звалась им, каркас на каждом кадре видел «размер поменялся» и
        # пересобирал экран — вместе с флотом. Корабль в руке при этом
        # пропадал, и мышью нельзя было поставить ни одного: держалась только
        # случайная расстановка, её пересборка переносит.
        self.cell = self.layout.cell

        # Секции корабля отстоят друг от друга на SHIP_SEGMENT_GAP, поэтому
        # клетка корабля обязана быть ровно на столько меньше клетки поля:
        # иначе корабль встаёт не по клеткам, подсветка бьёт мимо, а проверка
        # соседства идёт по одним клеткам, пока корабль виден на других.
        self.ship_cell = self.cell - SHIP_SEGMENT_GAP
        self.ship_gap = max(6, self.cell // 5)
        self.panel_padding = self.cell // 2

        widest = max(count * ship_width(self.ship_cell, 5 - count) + self.ship_gap * (count - 1)
                     for count in range(1, 5))
        self.panel_rect = pg.Rect(self.panel_area.x, self.panel_area.y,
                                  widest + self.panel_padding * 2,
                                  int(self.cell * 5.6))
        self.font = get_font(self.font_2, int(self.cell * 0.7))
        self.title_font = get_font(self.font_2, int(self.title_height * 0.5))
        self.hint_font = get_font(self.font_2, max(14, int(self.cell * 0.38)))

    def build(self):
        """Пересобрать экран под новую ширину, сохранив расстановку.

        Клетка меняет размер вместе с шириной, поэтому корабли не сдвинуть —
        их приходится собирать заново. Позиции при этом хранятся клетками
        поля, а не пикселями, так что расстановка переживает пересборку.
        """
        placed = [ship.cells for ship in self.placement.ship_group if ship.installed_map]

        # Корабль в руке пересборку не переживал: флот собирают заново, и
        # новый его двойник ложится в панель — игрок оставался с пустой
        # рукой, не отпустив кнопки. Мышью такое было не устроить (окно тянут
        # той же мышью, которой держат корабль), а F11 переключает экран
        # одной клавишей, и рука пустеет прямо посреди расстановки.
        in_hand = next((ship for ship in self.placement.ship_group if ship.hover), None)
        held = None if in_hand is None else (in_hand.length, in_hand.flip)

        self.measure()
        self.placement.reset()
        self.add_ship()
        self.add_cells()
        self.place_fleet(placed)

        if held is not None:
            self.take_in_hand(*held)

        if not hasattr(self, "go"):
            self.add_buttons()

        self.place_buttons()

    def take_in_hand(self, length, flip):
        """Вернуть в руку корабль такой же длины — после пересборки экрана.

        Тот же самый корабль отдать нельзя: пересборка заводит флот заново.
        Берём любой не поставленный такой же длины — они неразличимы, — и
        кладём его серединой под указатель. Прежний захват не годится: он
        считан в пикселях старой клетки, а та сменила размер вместе с окном.
        """
        ship = next((one for one in self.placement.ship_group
                     if one.length == length and not one.installed_map), None)
        if ship is None:
            return

        if flip:
            ship.rotate()  # взяли повёрнутым — повёрнутым и держим

        spot = mouse_spot()
        ship.hover = True
        ship.hover_x = -ship.rect.width // 2
        ship.hover_y = -ship.rect.height // 2
        ship.rect.x = spot[0] + ship.hover_x
        ship.rect.y = spot[1] + ship.hover_y

        # Без этого корабль полетел бы к руке из панели: переезд считает, что
        # его туда переложили, а его оттуда и не отпускали
        ship.settle()

        # Клетки под ним перекрашиваются при разборе событий, а событий до
        # первого движения мыши не будет: целимся сами
        self.placement.take_aim(ship.segment_points())
        self.placement.cell_group.update(0)

    def add_buttons(self):
        """Кнопки под полем; крестик каркас поставил сам.

        Кнопки рисуются, а не берутся картинками: тёмной теме хватает цвета,
        а прежде под неё лежал второй набор файлов.
        """
        # Кнопки прижаты к нижнему краю, «В бой» — правее как основное действие
        self.reset = Button("Сброс", self.t[1])
        self.go = Button("В бой", self.green)

        # Кубик слева от «Сбросить»: рядом с ним по смыслу — тоже про всё
        # поле. Он значок, а не подпись, поэтому цвет темы и подсветку под
        # мышью получает прямо при отрисовке — рисованному хватает цвета
        self.shuffle_button = pg.Rect(0, 0, DIE_SIZE, DIE_SIZE)
        self.shuffle_lit = False

        #: Насколько разгорелся кубик: он такая же подсветка под мышью,
        #: как вкладка или стрелка, и перетекает так же
        self.shuffle_glow = Glow()

        #: Сколько оборота осталось кубику. Нажатый, он проворачивается: это
        #: кубик, и бросок его — единственное, что тут просится в движение
        self.shuffle_spin = Glide(0)

    def place_buttons(self):
        """Кнопки — по нижнему краю экрана"""
        footer = self.height - self.footer_height // 2

        self.reset.rect.midright = (self.width // 2 - 20, footer)
        self.go.rect.midleft = (self.width // 2 + 20, footer)
        self.shuffle_button.midright = (self.reset.rect.left - 20, footer)

    def close_sound(self):
        """С расстановки уходят своим щелчком, а не общим"""
        return self.click

    def on_close(self, event):
        """Крестик уводит с расстановки, а флот остаётся нерасставленным.

        Раньше отсюда бросали SystemExit, и он же прилетал из terminate(),
        когда игрок закрывал само окно, — а ловил их один и тот же except.
        Из-за этого закрытое окно не закрывало игру: управление возвращалось
        в главный цикл. Уход отмечаем полем, а SystemExit оставляем выходу.
        """
        super().on_close(event)
        self.left = True

    def start_battle(self, sound=True):
        """В бой пускаем только с полным флотом.

        Молча — когда подтверждение уже прозвучало: мышью его играют на
        нажатии кнопки, а в бой уходят по отпусканию.
        """
        if self.placement.placed_count == 10:
            if sound:
                play_sound(self.enter)

            self.close()
            return True

        return False

    def fleet_places(self):
        """Где какой корабль стоит сейчас — по длине.

        Спрашивают перед пересборкой: спрайты соберут заново, и спросить их
        об этом будет уже некого.
        """
        places = {}
        for ship in self.placement.ship_group:
            places.setdefault(ship.length, []).append((ship.pivot(), ship.flip))

        return places

    def rebuild_fleet(self):
        """Сбросить поле и разложить корабли по панели заново"""
        was = self.fleet_places()

        self.placement.reset()
        self.add_ship()
        self.add_cells()

        # Корабли возвращаются в панель своим ходом: с поля они уходили бы
        # разом, а на поле их и ставили не разом
        self.fly_fleet(was)

    def handle(self, event):
        """Кнопки, горячие клавиши и перетаскивание кораблей"""
        if event.type == pg.KEYDOWN:
            if event.key == pg.K_r:
                play_sound(self.click)
                self.rebuild_fleet()

            elif event.key == pg.K_SPACE and not any(
                    ship.hover for ship in self.placement.ship_group):
                play_sound(self.click)
                self.shuffle()  # пробел свободен, пока корабль не в руке

            elif event.key == pg.K_RETURN and self.start_battle():
                return

        elif event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP) \
                and event.button == 1:
            # Кнопки срабатывают по отпусканию: нажатие только заряжает их и
            # щёлкает
            if self.clicked(event, self.reset, sound=self.click):
                self.rebuild_fleet()
                return

            if self.clicked(event, self.shuffle_button, sound=self.click):
                self.shuffle()
                return

            if self.clicked(event, self.go, sound=self.enter
                            if self.placement.placed_count == 10 else None):
                self.start_battle(sound=False)
                return

            # Нажатие по кнопке дальше не идёт: оно перекладывало флот и им
            # же попадало в корабль под курсором. Сегодня кнопки с кораблями
            # не пересекаются, но держится это на одной вёрстке.
            #
            # Отпускание пропускаем всегда: им ставят корабль, и проглоти мы
            # его над кнопкой — корабль остался бы висеть на курсоре
            if event.type == pg.MOUSEBUTTONDOWN and any(
                    self.spot_hit(spot, event.pos)
                    for spot in (self.reset, self.shuffle_button, self.go)):
                return

        if event.type == pg.MOUSEMOTION:
            for button in (self.reset, self.go):
                button.track(event.pos)

            self.shuffle_lit = bool(self.shuffle_button.collidepoint(event.pos))

        self.placement.cell_group.update(event)
        self.placement.ship_group.update(self.screen, event)

    def move_lit(self, passed):
        """Крестик, кнопки, кубик — и корабли, которые едут к своим местам.

        Корабли двигаем здесь, после разбора событий: корабль в руке идёт за
        мышью, и подвинь мы его до — он отставал бы от указателя на кадр.
        """
        super().move_lit(passed)
        self.shuffle_glow.step({"die"} if self.shuffle_lit else set(), passed)
        self.shuffle_spin.step(0, passed)

        for ship in self.placement.ship_group:
            ship.move(passed)

    def draw_shadow(self):
        """Обвести тень корабля в руке по её краю.

        Обводим всю тень разом, а не каждую клетку: тень корабля — всегда
        прямоугольник, а по клеткам выходила бы решётка из отрезков поверх
        и без того нарисованной сетки поля.

        Клетки заливает сама клетка, а край рисуем здесь: она о соседях не
        знает и обвела бы себя со всех сторон.
        """
        aimed = self.placement.aimed
        if not aimed or self.placement.aim == "занято":
            return  # накрыли корпус — тени нет, за неё говорит сам корабль

        room = None
        for column, row in aimed:
            cell = self.layout.cell_rect(column, row)
            room = cell if room is None else room.union(cell)

        shadow = SHIP_SHADOW if self.placement.aim == "пусто" else SHIP_TOO_CLOSE
        pg.draw.rect(self.screen, dimmed(shadow), room, SHADOW_BORDER)

    def paint(self):
        """Поле, панель кораблей и подсказки"""
        self.screen.fill(self.t[0])
        self.map_draw()

        self.placement.cell_group.draw(self.screen)
        self.draw_shadow()

        # Не group.draw: тот кладёт корабль по его rect, а показываем мы его
        # там, куда он доехал, и повёрнутым на столько, сколько доворота
        # осталось
        shown = [ship.drawn() for ship in self.placement.ship_group]
        for image, spot in shown:
            self.screen.blit(image, spot)

        # Корабль под указателем обведён: пока его несут, за него говорит
        # подсветка клеток под ним, а стоящий в панели молчал
        for ship, (_image, spot) in zip(self.placement.ship_group, shown):
            if ship.pointed:
                pg.draw.rect(self.screen, HIGHLIGHT, spot, SHIP_POINTED)
        self.sprites.draw(self.screen)

        die = die_glyph(self.shuffle_glow.colour("die", self.t[1]))
        if self.shuffle_spin.at:
            die = pg.transform.rotozoom(die, -DIE_TURN * self.shuffle_spin.at, 1)

        self.screen.blit(die, die.get_rect(center=self.shuffle_button.center))

        # «В бой» гаснет, пока флот не расставлен: нажатие вхолостую молча
        # ничего не делало, и по кнопке этого было не понять. Считаем в
        # отрисовке — корабли ставят, не пересобирая экран
        self.go.active = self.placement.placed_count == 10

        for button in (self.reset, self.go):
            button.paint(self.screen)

    def map_draw(self):
        """Поле, панель кораблей и подсказки"""
        self.layout.draw(self.screen, self.t[1], self.font)

        title = self.title_font.render("Расставьте корабли", True, self.t[1])
        self.screen.blit(title, title.get_rect(midleft=(self.board_area.x,
                                                    self.title_height // 2)))

        left = 10 - self.placement.placed_count
        counter = self.title_font.render(f"Осталось: {left}" if left else "Все на месте",
                                         True, self.t[1] if left else self.green)
        self.screen.blit(counter, counter.get_rect(midleft=(self.panel_area.x,
                                                        self.title_height // 2)))

        pg.draw.rect(self.screen, self.t[1], self.panel_rect, 4, border_radius=20)
        text = self.font.render("Корабли:", True, self.t[1])
        self.screen.blit(text, (self.panel_rect.x + self.cell // 2, self.panel_rect.y + self.cell // 4))

        # Подсказки одна под другой от низа панели: раньше их позиции
        # считались от высоты экрана по отдельности и на 1080 менялись местами
        y = self.panel_rect.bottom + self.hint_font.get_height()
        for line in ("Перетащите корабль на поле мышью",
                     "Пробел поворачивает корабль в руке",
                     "Кубик или пробел — случайная расстановка",
                     "Если корабль не ставится — там его нельзя поставить"):
            hint = self.hint_font.render(line, True, self.t[1])
            self.screen.blit(hint, (self.panel_rect.x, y))
            y += int(self.hint_font.get_height() * 1.4)


    def add_ship(self):
        """Разложить корабли в панели: 1x4, 2x3, 3x2, 4x1 по рядам"""
        x = self.panel_rect.x + self.panel_padding
        y = self.panel_rect.y + int(self.cell * 1.1)

        for row, count in enumerate(range(1, 5)):
            length = 5 - count
            step = ship_width(self.ship_cell, length) + self.ship_gap
            for column in range(count):
                Ship(self.placement, self.ship_cell, length, x + step * column,
                     y + (self.ship_cell + self.ship_gap) * row, self.placement.ship_group)

    def add_cells(self):
        for i in range(10):
            for g in range(10):
                cell = self.layout.cell_rect(i, g)
                Cell(self.placement, (i, g), self.cell, cell.x, cell.y,
                     self.t[0], self.placement.cell_group)

        # Клетки собраны заново, а мышь не двигалась: события, по которому
        # курсор находит себя, не будет до первого её движения. Спрашиваем
        # указатель сами — иначе серая клетка осталась бы там, где поле
        # стояло до растягивания окна.
        spot = mouse_spot()
        for cell in self.placement.cell_group:
            cell.point(spot)

    def shuffle(self):
        """Разложить весь флот случайно"""
        self.shuffle_spin.snap(1)

        fleet = random_layout()
        if fleet is None:
            return  # расстановка не сложилась, оставляем поле как было

        was = self.fleet_places()

        self.placement.reset()
        self.add_ship()
        self.add_cells()
        self.place_fleet(fleet)
        self.fly_fleet(was)

    def fly_fleet(self, was):
        """Пустить корабли к новым местам от старых, а не поставить разом.

        Корабли одной длины взаимозаменяемы, и какой из них куда поедет —
        наш выбор. Отдаём каждому ближайшее из старых мест: так флот
        расходится по полю, а не пролетает его наискось.
        """
        for ship in self.placement.ship_group:
            spare = was.get(ship.length)
            if not spare:
                continue  # корабля такой длины на поле не было — ехать неоткуда

            goal = ship.pivot()
            nearest = min(spare, key=lambda place: (place[0][0] - goal[0]) ** 2
                          + (place[0][1] - goal[1]) ** 2)
            spare.remove(nearest)
            ship.fly_from(*nearest)

    def place_fleet(self, fleet):
        """Поставить корабли на перечисленные клетки поля"""
        # корабли одной длины взаимозаменяемы, разбираем их по длине
        spare = {}
        for ship in self.placement.ship_group:
            spare.setdefault(ship.length, []).append(ship)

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

            # Показываем корабль сразу на месте: сюда приходят и пересборка
            # после растягивания окна, и загрузка расстановки — ехать там
            # неоткуда. Перетасовка отправит его в путь сама, следом
            ship.settle()

            self.placement.placed_cells.append(cells)
            self.placement.occupy(cells)
            self.placement.placed_count += 1

    def result(self):
        """Что игрок расставил: поле и клетки кораблей.

        Спрайты кораблей отсюда убраны: экран уже закрыт и свои спрайты
        отпустил, а бой всё равно строил свои заново по клеткам.
        """
        return self.placement.board, self.placement.placed_cells
