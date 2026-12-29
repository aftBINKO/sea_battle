import pygame as pg
import math
import random
import os

from .window import terminate, present, get_events, design_size, help_shown, key_held, \
    mouse_spot, MODIFIER_KEYS
from .draw import create_sprite, content_rect, green_for, BoardLayout, Button, \
    die_glyph, CELL_POINTED, DIE_SIZE, Glide, Glow, GREEN_ON_DARK, HIGHLIGHT
from .assets import get_font, play_sound, solid
from .notify import save_change
from .place import on_mac
from .saves import get_setting, set_values
from .screen import Screen, tab_step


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


#: Флот, с которым ушли в прошлую партию, — ключ в statistic.json. Лежит с
#: прогрессом, а не с настройками: это игра, а не её вид, и новая игра
#: стирает его вместе со всем прочим
LAST_FLEET_KEY = "last_fleet"


def last_fleet(path_statistic):
    """Флот прошлой партии — клетками кораблей; None — его нет или он не годится.

    Сохранение правят и руками, а флот из него встаёт на поле без проверки:
    сверяем, что это ровно десять кораблей нужных длин, прямых, на поле и не
    касающихся друг друга
    """
    try:
        fleet = [[tuple(cell) for cell in ship]
                 for ship in get_setting(path_statistic, LAST_FLEET_KEY, None) or ()]
        if sorted(map(len, fleet)) != sorted(FLEET):
            return None

        check = Placement()
        for ship in fleet:
            columns_ = {column for column, _row in ship}
            rows_ = {row for _column, row in ship}
            straight = len(columns_) == 1 or len(rows_) == 1
            solid = max(max(columns_) - min(columns_),
                        max(rows_) - min(rows_)) == len(ship) - 1
            inside = all(0 <= one <= 9 for cell in ship for one in cell)
            if not (straight and solid and inside and check.free(ship)):
                return None
            check.occupy(ship)
    except (TypeError, ValueError):
        return None  # в сохранении не клетки, а что-то другое

    return fleet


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
        self.image = solid((size - 1, size - 1))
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

#: Стрелки по полю — здесь водят корабль, в бою прицел. Встаёт то и другое
#: туда, где мышь, если она над полем, а иначе посередине
AIM_KEYS = {pg.K_LEFT: (-1, 0), pg.K_RIGHT: (1, 0), pg.K_UP: (0, -1), pg.K_DOWN: (0, 1)}
AIM_START = (4, 4)

#: Кнопка мыши, которая поворачивает корабль в руке, — как пробел
TURN_BUTTON = pg.BUTTON_RIGHT

#: Колесо мыши: зубец в любую сторону тоже поворачивает корабль в руке
WHEEL = (pg.BUTTON_WHEELUP, pg.BUTTON_WHEELDOWN)

#: Сколько колесо молчит, чтобы следующий его зубец считался новым жестом, мс.
#: Тачпад Mac шлёт за одно проведение десятки зубцов, и корабль вертелся
#: волчком. Внутри жеста паузы на живом тачпаде — до 86 мс, между — от 600
WHEEL_REST = 150

#: Сколько краснеет корабль, которому не хватило места повернуться, мс:
#: заметить хватит, а мешать следующему действию — нет
REFUSE_FLASH = 300

#: Подсказка под панелью кораблей — одна, про поворот: его одного на экране
#: не найти. Прежде строк было пять, но остальное экран теперь говорит сам:
#: корабль под мышью обводится, тень краснеет там, где его не поставить,
#: кубик читается по рисунку, а клавиши описаны в обучении, как и везде
TURN_HINT = "Пробел или правая кнопка — повернуть корабль"

#: Чем ставят корабль с клавиатуры — тем же, чем в бою стреляют и
#: жмут кнопки. Enter цифрового блока окно переводит в обычный само
PLACE_KEYS = (pg.K_RETURN,)

#: Сброс — клавиша R по её месту на клавиатуре, в любой раскладке
RESET_KEY = pg.KSCAN_R

#: Сколько держать Backspace — на геймпаде Y, — чтобы убрать весь флот, мс.
#: У R кнопки на геймпаде нет, а свободных кнопок почти не осталось
WIPE_HOLD = 700

#: Сколько удержание молчит, прежде чем «Сброс» начнёт наливаться, мс:
#: обычное короткое нажатие не должно мелькать заливкой
WIPE_QUIET = 150

#: Густота налива «Сброса» в конце удержания — гуще заливки под мышью,
#: чтобы читалась как отсчёт, а не как наведение
WIPE_FILL = 110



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

        #: Корабль в руке, но несут его стрелками, а не мышью: мышь его не
        #: двигает и не ставит, а по полю он переезжает, а не прыгает
        self.keyed = False

        #: Мышь стоит на корабле, но его не несут: он обводится жёлтым, как
        #: всё, на что показывают. Прежде корабль в панели никак не отзывался
        #: на указатель, и было не понять, за что берёшься.
        self.pointed = False

        #: Корабль в руке накрыл этот корпус собой
        self.crossed = False

        #: Сколько ещё краснеть, мс: корабль на поле повернуть не дали — там
        #: не хватило места
        self.refused = 0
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

        if self.keyed:
            return  # его ведёт экран: стрелки, Enter, пробел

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

            # Поворачивают пробелом или правой кнопкой: левая занята — ею
            # корабль и держат, а без правой мышью было не повернуть вовсе
            if self.hover and (event.type == pg.KEYDOWN and event.key == pg.K_SPACE
                               or event.type == pg.MOUSEBUTTONDOWN
                               and event.button in (TURN_BUTTON, *WHEEL)):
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
        """Корпус: красный, если корабль в руке накрыл его собой или этот
        корабль только что не дали повернуть"""
        if not self.crossed and not self.refused:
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

        Корабль, который несут стрелками, едет: мыши у него нет, а прыжок на
        клетку читался бы хуже, чем переезд.
        """
        head = self.pivot()

        if self.hover and not self.keyed:
            self.at_x.snap(head[0])
            self.at_y.snap(head[1])
        else:
            self.at_x.step(head[0], passed)
            self.at_y.step(head[1], passed)

        self.spin.step(0, passed)
        self.refused = max(0, self.refused - passed)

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
    """Расстановка"""

    KEYS_HELP = (("Стрелки или Enter", "взять корабль на поле и водить"),
                 ("Shift+стрелки", "корабль или рамку — до края поля"),
                 ("Пробел, правая кнопка, колесо", "повернуть корабль в руке"),
                 ("Правая кнопка по кораблю", "повернуть его на поле"),
                 ("Tab, Shift+Tab", "сменить корабль в руке"),
                 ("Enter", "поставить; поверх стоящего — поднять его; флот готов — в бой"),
                 ("Стрелки, Enter", "весь флот на поле — выбрать корабль и поднять"),
                 ("Пробел", "корабль в рамке — повернуть на месте"),
                 ("Backspace, Ctrl+Z", "снять последний или вернуть прежний флот"),
                 ("Backspace", "удержать — убрать весь флот"),
                 ("Пробел, кубик", "перемешать флот"),
                 ("R", "расставить заново"))
    ESC_HELP = "корабль в панель, без корабля — назад"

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

        #: Корабль, который несут стрелками, и клетка его головы
        self.keyed = None
        self.key_cell = AIM_START

        #: Поперёк ли держат корабли на стрелках. Своё, а не корабля:
        #: однопалубный не поворачивается, и через него Tab терял поворот
        self.key_flip = False

        #: Клетки корабля, поставленного Enter, пока рукой после этого
        #: ничего не делали. Следующий корабль берётся в руку на ту же клетку,
        #: то есть поверх него, и второй Enter подряд иначе поднимал бы его
        #: обратно. Спрайт при смене размера окна создаётся заново.
        self.just_placed = None

        #: Сколько держат Backspace, снявший корабль, мс; None — не держат. И
        #: флот, каким он был до этого нажатия: его и запомнит сброс
        self.wipe_for = None
        self.wipe_fleet = None

        #: Снял ли последний Backspace корабль с поля — только такой,
        #: удержанный, и стирает флот
        self.lifted = False

        #: Стоящий корабль, обведённый рамкой со стрелок, когда весь флот на
        #: поле и брать в руку нечего. Enter поднимает его
        self.picked = None

        #: Флот, стёртый последним сбросом, — клетками кораблей. Backspace,
        #: пока поле пусто, возвращает его; поставили хоть один корабль —
        #: забываем: вернуть его значило бы стереть поставленное.
        #:
        #: Пока сброса не было, здесь флот прошлой партии: кто нашёл удобную
        #: раскладку, не собирает её каждый раз заново — Backspace на пустом
        #: поле ставит её целиком
        self.path_statistic = os.path.join(path, "statistic.json")
        self.before_reset = last_fleet(self.path_statistic)

        #: Расстановка, которую стёр кубик, и та, что он оставил. Backspace
        #: возвращает первую, пока на поле стоит вторая, — ничего не трогали
        self.before_shuffle = None
        self.shuffled = None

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
        # Backspace снимает последний поставленный корабль, а порядок
        # спрайтов в группе зависит от длины, а не от очереди расстановки.
        placed = self.placement.placed_cells[:]
        # F11 заменяет спрайты: рамку переносим на корабль в тех же клетках.
        picked_cells = self.picked.cells if self.picked is not None else None

        # Корабль в руке пересборку не переживал: флот собирают заново, и
        # новый его двойник ложится в панель — игрок оставался с пустой
        # рукой, не отпустив кнопки. Мышью такое было не устроить (окно тянут
        # той же мышью, которой держат корабль), а F11 переключает экран
        # одной клавишей, и рука пустеет прямо посреди расстановки.
        in_hand = next((ship for ship in self.placement.ship_group if ship.hover), None)
        held = None if in_hand is None else (in_hand.length, in_hand.flip)
        keyed = in_hand is not None and in_hand.keyed
        self.keyed = None

        self.measure()
        self.placement.reset()
        self.add_ship()
        self.add_cells()
        self.place_fleet(placed)
        self.picked = next((ship for ship in self.placement.ship_group
                            if ship.installed_map and ship.cells == picked_cells), None)

        # Несённый стрелками встаёт туда же, где был, — по клетке, а не под
        # мышь: мыши у него нет
        if keyed:
            self.key_take(self.spare(held[0]), self.key_cell, self.key_flip)
            self.keyed.settle()
        elif held is not None:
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

    def closes(self, event):
        """Esc с кораблём в руке возвращает его в панель, а не уводит.

        Так же, как отпущенный мимо поля корабль мыши: взял не тот — положил.
        Всё равно, чем взят корабль, — мышью или стрелками: прежде корабль на
        мыши Esc уносил вместе с экраном. Уйти с экрана Esc по-прежнему можно,
        вторым нажатием
        """
        leaving = super().closes(event)
        hand = next((ship for ship in self.placement.ship_group if ship.hover), None)
        if leaving and hand is not None and (event.type == pg.KEYDOWN
                                             or self.backs(event)):
            play_sound(self.click)
            self.key_drop(hand)
            return False

        # И рамку на стоящем корабле Esc сперва гасит, а не уводит с экрана
        if leaving and self.picked is not None and (event.type == pg.KEYDOWN
                                                    or self.backs(event)):
            play_sound(self.click)
            self.picked = None
            return False

        return leaving

    def start_battle(self, sound=True):
        """В бой пускаем только с полным флотом.

        Молча — когда подтверждение уже прозвучало: мышью его играют на
        нажатии кнопки, а в бой уходят по отпусканию.
        """
        if self.placement.placed_count == 10:
            if sound:
                play_sound(self.enter)

            # Флот, с которым уходят в бой, запоминаем: в следующей партии
            # Backspace на пустом поле поставит его снова. Не записалось — в
            # бой всё равно пускаем: потеряна только эта память, а раньше
            # занятый файл ронял игру вместе с готовой расстановкой
            save_change(set_values, self.path_statistic,
                        {LAST_FLEET_KEY: self.placement.placed_cells})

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
        """Сбросить поле и разложить корабли по панели заново.

        Сброс стирает всё разом, а R стоит рядом с WASD — по ней легко
        промахнуться. Поэтому расставленный флот запоминаем: Backspace сразу
        после сброса вернёт его на поле
        """
        # Сброс пустого поля не стирает запомненного: ни флота прошлой партии,
        # ни стёртого прошлым сбросом
        if self.placement.placed_cells:
            self.before_reset = [list(cells) for cells in self.placement.placed_cells]
        was = self.fleet_places()

        self.keyed = None
        self.placement.reset()
        self.add_ship()
        self.add_cells()

        # Корабли возвращаются в панель своим ходом: с поля они уходили бы
        # разом, а на поле их и ставили не разом
        self.fly_fleet(was)

    #: Когда колесо крутили в прошлый раз
    wheeled = None

    def handle(self, event):
        """Кнопки, горячие клавиши и перетаскивание кораблей"""
        if on_mac() and event.type == pg.MOUSEBUTTONDOWN and event.button in WHEEL:
            before, self.wheeled = self.wheeled, pg.time.get_ticks()
            if before is not None and self.wheeled - before < WHEEL_REST:
                return

        # Нажали что-то ещё или отпустили Backspace — удержание прервано
        if event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN) \
                or event.type == pg.KEYUP and event.key == pg.K_BACKSPACE:
            self.wipe_for = None

        # Мышь взялась за дело — рамка со стрелок гаснет, как и корабль со
        # стрелок уходит в панель
        if event.type == pg.MOUSEBUTTONDOWN:
            self.picked = None

        if event.type == pg.KEYDOWN:
            # Ctrl+Z — та же отмена, что Backspace: её пальцы ищут сами. По
            # месту клавиши: в русской раскладке она — «я»
            code, place = event.key, getattr(event, "scancode", None)
            if place == pg.KSCAN_Z and getattr(event, "mod", 0) & pg.KMOD_CTRL:
                code = pg.K_BACKSPACE

            # R — тоже по месту клавиши, как WASD и Q: в русской раскладке она
            # «к» и сбрасывать молчала. А буква R чужой раскладки, стоящая на
            # другой клавише, не сбрасывает
            elif place == RESET_KEY:
                code = pg.K_r
            elif place and code == pg.K_r:
                code = None

            fleet = [list(cells) for cells in self.placement.placed_cells]
            self.lifted = False
            far = bool(getattr(event, "mod", 0) & pg.KMOD_SHIFT)
            if self.on_key(code, tab_step(event), far):
                return

            # Backspace снял корабль — удержанный дальше, он уберёт весь флот.
            # Только сам Backspace: Ctrl+Z держат не за этим. И только когда
            # он снял корабль: вернувший флот — на пустое поле или после
            # кубика — тут же стёр бы его. Спрашиваем сам Backspace, а не
            # считаем корабли: отмена кубика их тоже убавляет
            if event.key == pg.K_BACKSPACE and self.lifted:
                self.wipe_for, self.wipe_fleet = 0, fleet

        # Правая кнопка поворачивает то, по чему кликнули: корабль на поле —
        # его, не поднимая; корабль на стрелках или пустое место — корабль
        # на стрелках, как пробел. Из руки его при этом не выбивает: ничего,
        # кроме поворота, ею не жмут. Корабль на мыши крутит он сам — он и
        # так под указателем
        # Колесо крутит только корабль в руке — стоящие на поле не трогает:
        # прокрутка тачпада катится сама, и флот вертелся бы без спроса
        elif event.type == pg.MOUSEBUTTONDOWN and event.button in WHEEL \
                and self.keyed is not None:
            self.key_turn()

        elif event.type == pg.MOUSEBUTTONDOWN and event.button == TURN_BUTTON \
                and not any(ship.hover and not ship.keyed
                            for ship in self.placement.ship_group):
            if self.keyed is not None and not self.keyed.rect.collidepoint(event.pos) \
                    and self.placed_at(event.pos) is not None:
                self.turn_placed(event.pos)
            elif self.keyed is not None:
                self.key_turn()
            else:
                self.turn_placed(event.pos)

        elif event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP) \
                and event.button == 1:
            # Мышь взялась за дело — корабль со стрелок возвращается в панель:
            # две руки сразу не держат, а мышиная нужнее — ею и нажали
            if event.type == pg.MOUSEBUTTONDOWN and self.keyed is not None:
                self.key_drop()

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

        # Пока корабль на стрелках, серой клетки под мышью нет: говорит его
        # тень, как и у корабля в мышиной руке
        points = () if self.keyed is None else self.keyed.segment_points()
        self.placement.cell_group.update(event, points)
        self.placement.ship_group.update(self.screen, event)

    def on_key(self, key, step=1, far=False):
        """Клавиши расстановки. Правда — если событие на этом разобрано.

        far — стрелку жмут с Shift: корабль в руке едет к краю поля, рамка —
        к последнему кораблю в ту сторону.

        Стрелки или Enter берут в руку самый длинный из нерасставленных
        кораблей и ставят его на поле — туда, где мышь, или посередине.
        Дальше стрелки водят его по клеткам, пробел поворачивает, Tab меняет
        на корабль другой длины, а Enter ставит и сразу берёт следующий:
        так весь флот расставляется, не снимая рук с клавиатуры.
        """
        # Shift приходит отдельным нажатием раньше стрелки, с которой его
        # держат. Сам по себе он ничего не значит, а рамку гасил, и Enter
        # вслед за ним вместо подъёма корабля уводил в бой
        if key in MODIFIER_KEYS:
            return False

        hand = next((ship for ship in self.placement.ship_group if ship.hover), None)
        mouse_hand = hand is not None and not hand.keyed

        # Нажали что-то кроме Enter — поставленный им корабль снова можно
        # поднять: рука сдвинулась, повернулась или сменилась осознанно
        if key not in PLACE_KEYS:
            self.just_placed = None

        # Рамку водят стрелками, снимают с неё Enter, а пробелом поворачивают
        # обведённый корабль — прочие клавиши её гасят
        if key not in AIM_KEYS and key not in PLACE_KEYS and key != pg.K_SPACE:
            self.picked = None

        if key == pg.K_r:
            play_sound(self.click)
            self.rebuild_fleet()

        elif key == pg.K_SPACE and self.keyed is not None:
            self.key_turn()

        # Под рамкой пробел поворачивает обведённый корабль на месте, как
        # правый клик. Прежде он гасил рамку и перемешивал весь флот —
        # расстановку, собранную руками, одним нажатием и без возврата
        elif key == pg.K_SPACE and self.picked is not None:
            self.turn_ship(self.picked)

        elif key == pg.K_SPACE and hand is None:
            play_sound(self.click)
            self.shuffle()  # пробел свободен, пока корабль не в руке

        elif key in AIM_KEYS and self.keyed is not None:
            # До края — шагом во всё поле: key_move сам держит корабль на нём
            dx, dy = AIM_KEYS[key]
            reach = 10 if far else 1
            self.key_move((self.key_cell[0] + dx * reach, self.key_cell[1] + dy * reach))

        elif key == pg.K_TAB and self.keyed is not None:
            self.key_swap(step)

        elif key in PLACE_KEYS and self.keyed is not None:
            self.key_place()

        elif key == pg.K_BACKSPACE and not mouse_hand:
            self.key_lift()

        # Рамка на стоящем корабле — Enter поднимает его, а не ведёт в бой
        elif key in PLACE_KEYS and self.picked is not None:
            self.key_pick(self.picked)

        elif key in PLACE_KEYS and self.start_battle():
            return True

        elif (key in AIM_KEYS or key in PLACE_KEYS) and not mouse_hand:
            ship = self.spare()
            start = next((cell.pos for cell in self.placement.cell_group
                          if cell.pointed), AIM_START)
            if ship is not None:
                play_sound(self.click)
                self.key_take(ship, start, False)

            # Весь флот на поле — брать нечего, и стрелки водят рамку по
            # стоящим кораблям. Прежде они молчали, и поправить корабль можно
            # было лишь крюком: Backspace, навести, Enter
            # Встаёт она у мыши, а без мыши — там, где последний раз была
            # рука на стрелках: поправил корабль в углу — рамка у него, а не
            # у середины поля, откуда до соседа пришлось бы идти заново
            elif key in AIM_KEYS:
                pointed = any(cell.pointed for cell in self.placement.cell_group)
                self.key_frame(AIM_KEYS[key], start if pointed else self.key_cell, far)

        return False

    def key_frame(self, step, start, far=False):
        """Перевести рамку на соседний стоящий корабль в эту сторону; far —
        от соседа к соседу до последнего.

        Рамки ещё нет — встаёт на корабль, ближайший к клетке под мышью или к
        середине поля. Соседа ищем по серединам кораблей: он должен лежать в
        эту сторону, а из таких берём ближний, и уход вбок стоит вдвое дороже
        шага вперёд — иначе стрелка вправо уводила бы в дальний угол. В ту
        сторону никого — рамка стоит молча, как корабль у края поля
        """
        ships = [ship for ship in self.placement.ship_group if ship.installed_map]
        if not ships:
            return

        def middle(ship):
            return (sum(column for column, _row in ship.cells) / ship.length,
                    sum(row for _column, row in ship.cells) / ship.length)

        def next_to(framed):
            """Ближний сосед в эту сторону; None — там никого"""
            here = middle(framed)
            ahead = []
            for ship in ships:
                there = middle(ship)
                forward = (there[0] - here[0]) * step[0] + (there[1] - here[1]) * step[1]
                aside = abs((there[0] - here[0]) * step[1] - (there[1] - here[1]) * step[0])
                if ship is not framed and forward > 0:
                    ahead.append((forward + 2 * aside, ship))

            return min(ahead, key=lambda pair: pair[0])[1] if ahead else None

        if self.picked is None:
            framed = min(ships, key=lambda ship: min(
                abs(column - start[0]) + abs(row - start[1]) for column, row in ship.cells))
        else:
            framed = next_to(self.picked)
            if framed is None:
                return

        # С Shift — дальше, пока есть куда: каждый шаг только вперёд, так что
        # обход кончится у последнего корабля в эту сторону
        while far and next_to(framed) is not None:
            framed = next_to(framed)

        play_sound(self.click)
        self.picked = framed

    def spare(self, length=None):
        """Нерасставленный корабль: этой длины или самый длинный"""
        free = [ship for ship in self.placement.ship_group
                if not ship.installed_map and not ship.hover
                and (length is None or ship.length == length)]

        return max(free, key=lambda ship: ship.length, default=None)

    def key_take(self, ship, cell, flip):
        """Взять корабль на стрелки и поставить на поле головой в клетку"""
        if ship is None:
            return

        self.key_flip = flip
        if ship.flip != flip and ship.length > 1:
            ship.rotate()

        ship.hover = ship.keyed = True
        ship.pointed = False
        self.keyed = ship
        self.picked = None  # корабль в руке — рамке на поле делать нечего

        # Серой клетки мыши под кораблём быть не должно: за него говорит тень
        for one in self.placement.cell_group:
            one.point((-1, -1))

        self.key_move(cell, sound=False)

    def key_move(self, cell, sound=True):
        """Подвинуть корабль на стрелках — голову в клетку, весь корабль на поле.

        Корабль целиком держим на поле: свесить его за край можно только
        мышью, а стрелкам туда незачем. У края он стоит молча, как и прицел
        в бою: щелчок значит, что что-то сдвинулось.
        """
        ship = self.keyed
        wide, tall = (1, ship.length) if ship.flip else (ship.length, 1)
        moved = (min(max(cell[0], 0), 10 - wide), min(max(cell[1], 0), 10 - tall))

        if sound and moved != self.key_cell:
            play_sound(self.click)

        self.key_cell = moved
        head = self.layout.cell_rect(*moved)
        ship.rect.x = head.x + SHIP_SEGMENT_GAP // 2
        ship.rect.y = head.y + SHIP_SEGMENT_GAP // 2

        points = ship.segment_points()
        self.placement.take_aim(points)
        self.placement.cell_group.update(0, points)

    def key_cells(self):
        """Клетки под кораблём на стрелках"""
        column, row = self.key_cell
        return [(column, row + i) if self.keyed.flip else (column + i, row)
                for i in range(self.keyed.length)]

    def key_turn(self):
        """Повернуть корабль на стрелках. Однопалубный не поворачивается"""
        if self.keyed.length == 1:
            return

        # Колесо и правая кнопка крутят руку мимо on_key
        self.just_placed = None

        play_sound(self.click)
        self.keyed.rotate()
        self.key_flip = self.keyed.flip

        # Повернувшись у края, корабль свесился бы за него — возвращаем
        self.key_move(self.key_cell, sound=False)

    def key_swap(self, step=1):
        """Сменить корабль на стрелках на следующий по длине, по кругу:
        Tab — к меньшему, Shift+Tab — к большему.

        Флот обычно ставят от больших к малым, но место под четырёхпалубный
        бывает удобнее оставить на потом
        """
        ship = self.keyed
        lengths = sorted({one.length for one in self.placement.ship_group
                          if not one.installed_map and one.length != ship.length},
                         reverse=True)
        if not lengths:
            return

        if step > 0:
            after = [length for length in lengths if length < ship.length]
            swapped = self.spare(after[0] if after else lengths[0])
        else:
            before = [length for length in lengths if length > ship.length]
            swapped = self.spare(before[-1] if before else lengths[-1])

        play_sound(self.click)
        self.key_back(ship)
        self.key_take(swapped, self.key_cell, self.key_flip)

    def key_place(self):
        """Поставить корабль со стрелок и взять следующий на ту же клетку.

        Не ставится — молчим и держим: щелчка нет, потому что ничего не
        произошло, а тень под кораблём уже красная и говорит почему.

        Накрыл собой ровно один стоящий корабль — он и поднимается в руку, а
        тот, что держали, уходит в панель. Иначе поправить корабль, поставленный
        пятым, можно было лишь сняв Backspace все после него. Накрыл два —
        не угадываем, какой из красных имели в виду, и молчим, как прежде.

        Молчим и над кораблём, который Enter только что поставил, пока рукой
        ничего не делали: лишнее нажатие — дребезг кнопки A или привычка
        подтвердить дважды — не должно снимать его с поля
        """
        ship, cells = self.keyed, self.key_cells()
        state = self.placement
        if not state.free(cells):
            covered = [one for one in state.ship_group if one.installed_map
                       and not set(one.cells).isdisjoint(cells)]
            if len(covered) == 1 and covered[0].cells != self.just_placed:
                self.key_pick(covered[0])
            return

        play_sound(self.click)
        state.placed_cells.append(cells)
        state.occupy(cells)
        state.placed_count += 1

        ship.installed_map = True
        ship.cells = cells
        ship.hover = ship.keyed = False
        self.keyed = None

        state.take_aim(())
        state.cell_group.update(0)

        self.key_take(self.spare(), self.key_cell, self.key_flip)
        self.just_placed = cells

    def turn_placed(self, spot):
        """Повернуть корабль на поле вокруг первой палубы, не снимая его.

        Прежде для этого корабль поднимали, крутили и ставили заново. Не
        влезает — за край поля или вплотную к соседу — корабль стоит как
        стоял и коротко краснеет: щелчка нет, потому что ничего не случилось,
        а красный — тот же, что у накрытого корпуса, — говорит почему.
        Однопалубный не поворачивается: у него нет сторон.
        """
        self.turn_ship(self.placed_at(spot), spot)

    def turn_ship(self, ship, spot=None):
        """Повернуть этот стоящий корабль — правым кликом или пробелом под
        рамкой. spot — где мышь; без него спрашиваем указатель сами"""
        state = self.placement
        if ship is None or ship.length == 1:
            return

        if spot is None:
            spot = mouse_spot()

        # Голова — верхняя левая клетка: с неё корабль растёт вправо или
        # вниз. Берём её наименьшей, а не первой в списке: список собирают
        # по-разному мышь, стрелки и перемешивание
        column, row = min(ship.cells)
        turned = [(column + i, row) if ship.flip else (column, row + i)
                  for i in range(ship.length)]

        # Себе корабль не мешает: его клетки на время проверки свободны
        for one_column, one_row in ship.cells:
            state.board[one_row][one_column] = 0

        fits = all(0 <= one_column <= 9 and 0 <= one_row <= 9
                   for one_column, one_row in turned) and state.free(turned)
        if not fits:
            state.occupy(ship.cells)
            ship.refused = REFUSE_FLASH
            return

        play_sound(self.click)
        state.placed_cells[state.placed_cells.index(ship.cells)] = turned
        ship.cells = turned
        state.occupy(turned)
        ship.rotate()

        # Повернувшись, корабль мог уйти из-под мыши, а обводку ставит её
        # движение — без этого она висела бы на нём, пока мышь не сдвинут
        ship.pointed = bool(ship.rect.collidepoint(spot))

        # Корабль на стрелках, если он есть, смотрит на поле заново: рядом
        # с ним мог встать повёрнутый, и тень его должна покраснеть
        if self.keyed is not None:
            self.key_move(self.key_cell, sound=False)

    def placed_at(self, spot):
        """Корабль на поле под этой точкой; None — там его нет"""
        return next((ship for ship in self.placement.ship_group
                     if ship.installed_map and ship.rect.collidepoint(spot)), None)

    def undo_reset(self):
        """Вернуть на поле флот, стёртый сбросом, — своим ходом из панели"""
        fleet, self.before_reset = self.before_reset, None
        self.restore_fleet(fleet)

    def key_lift(self):
        """Снять с поля последний поставленный корабль — на стрелки.

        Он остаётся там же и тем же боком, только снова в руке: поправить
        ошибку можно, не сбрасывая остальной флот. Корабль, который держали,
        уходит в панель — рука одна. Поле пустое — уходит в панель и корабль
        в руке, а с пустой рукой возвращается запомненный флот, если он есть
        """
        state = self.placement

        # Сразу после кубика — ничего с тех пор не трогали — Backspace
        # возвращает расстановку, которую кубик стёр, а не снимает корабль
        if self.before_shuffle and self.fleet_now() == self.shuffled:
            fleet, self.before_shuffle = self.before_shuffle, None
            self.restore_fleet(fleet)
            return

        # На поле пусто, а в руке корабль — он и уходит, в панель. Рука на
        # стрелках лежит прямо на поле, и снятый последним корабль иначе так
        # на нём и оставался: нажатие за нажатием поле не пустело до конца
        if not state.placed_cells and self.keyed is not None:
            play_sound(self.click)
            self.key_drop()
            return

        # Поле и рука пусты, а флот помнится — после сброса или с прошлой
        # партии: Backspace возвращает весь флот
        if not state.placed_cells and self.before_reset:
            self.undo_reset()
            return

        if not state.placed_cells:
            return

        cells = state.placed_cells[-1]
        self.key_pick(next(one for one in state.ship_group if one.cells == cells))
        self.lifted = True

    def key_pick(self, ship):
        """Поднять стоящий корабль на стрелки — там же и тем же боком.

        Корабль, который держали, уходит в панель: рука одна
        """
        # Голова — наименьшая клетка, а не первая в списке: список собирают
        # по-разному мышь, стрелки и перемешивание
        head = min(ship.cells)

        play_sound(self.click)
        if self.keyed is not None:
            self.key_back(self.keyed)

        ship.unplace()

        # Однопалубный не поворачивается и бока не помнит: держим тот, каким
        # держали прежде
        self.key_take(ship, head, ship.flip if ship.length > 1 else self.key_flip)

    def key_back(self, ship):
        """Вернуть корабль из руки в панель тем боком, каким он там лежал"""
        if ship.flip:
            ship.rotate()

        ship.hover = ship.keyed = False
        ship.rect.x, ship.rect.y = ship.old_x, ship.old_y
        self.keyed = None
        self.just_placed = None  # рука опустела — следующую берут заново

    def key_drop(self, ship=None):
        """Вернуть корабль из руки в панель и погасить его тень. Без
        корабля — тот, что на стрелках"""
        self.key_back(ship or self.keyed)
        self.placement.take_aim(())
        self.placement.cell_group.update(0)

    def move_lit(self, passed):
        """Крестик, кнопки, кубик — и корабли, которые едут к своим местам.

        Корабли двигаем здесь, после разбора событий: корабль в руке идёт за
        мышью, и подвинь мы его до — он отставал бы от указателя на кадр.
        """
        super().move_lit(passed)
        self.shuffle_glow.step({"die"} if self.shuffle_lit else set(), passed)
        self.shuffle_spin.step(0, passed)

        # Корабль на поле встаёт многими путями — мышью, стрелками, кубиком,
        # — и следить за каждым незачем: встал хоть один — сброс не вернуть
        if self.placement.placed_count:
            self.before_reset = None

        # Рамка — только на стоящем корабле этого поля. Флот уходит с поля
        # многими путями — сброс, кубик, мышь, —
        # и следить за каждым незачем
        if self.picked is not None and (not self.picked.installed_map
                                        or not self.picked.alive()):
            self.picked = None

        # Держат ли Backspace — спрашиваем само устройство: отпускания может и
        # не прийти, если геймпад выдернули или окно ушло в фон. Под подсказкой
        # по клавишам флот не стирается: поля за ней не видно
        if self.wipe_for is not None:
            if help_shown() or not key_held(pg.K_BACKSPACE):
                self.wipe_for = None
            else:
                self.wipe_for += passed
                if self.wipe_for >= WIPE_HOLD:
                    self.wipe_held()

        for ship in self.placement.ship_group:
            ship.move(passed)

    def wipe_held(self):
        """Убрать весь флот удержанным Backspace — как R, только с геймпада тоже.

        Первое нажатие уже сняло последний корабль в руку. Запоминаем флот,
        каким он был до нажатия, — целиком: Backspace на опустевшем поле
        вернёт все десять, а не девять
        """
        fleet, self.wipe_for = self.wipe_fleet, None
        play_sound(self.click)
        self.rebuild_fleet()
        self.before_reset = fleet

    def wipe_share(self):
        """Сколько удержания Backspace набрано — от нуля до единицы.

        Первые мгновения — ноль: короткое нажатие не должно мелькать
        """
        if self.wipe_for is None:
            return 0

        return min(1, max(0, (self.wipe_for - WIPE_QUIET) / (WIPE_HOLD - WIPE_QUIET)))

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
        # Рамка со стрелок — та же обводка: выбор с клавиатуры в игре везде
        # выглядит как наведение мышью
        #
        # Пока горит рамка, обводки под мышью нет: два одинаковых выделения
        # не говорили бы, какой корабль поднимет Enter
        for ship, (_image, spot) in zip(self.placement.ship_group, shown):
            if ship is self.picked or ship.pointed and self.picked is None:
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

        # Удержанный Backspace наливает «Сброс» слева направо: видно, что
        # держат не зря и сколько ещё осталось
        share = self.wipe_share()
        if share:
            poured = self.reset.rect.copy()
            poured.width = round(poured.width * share)
            plate = pg.Surface(poured.size, pg.SRCALPHA)
            plate.fill((*self.t[1], WIPE_FILL))
            self.screen.blit(plate, poured)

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

        hint = self.hint_font.render(TURN_HINT, True, self.t[1])
        self.screen.blit(hint, (self.panel_rect.x,
                                self.panel_rect.bottom + self.hint_font.get_height()))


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
        """Разложить весь флот случайно.

        Прежнюю расстановку запоминаем: Backspace сразу после перемешивания
        вернёт её. Кубик на геймпаде — X, та же кнопка, что поворачивает
        корабль, и поставивший десятый корабль по привычке жал её, чтобы
        повернуть, — а флот, собранный руками, пропадал без возврата
        """
        self.shuffle_spin.snap(1)

        fleet = random_layout()
        if fleet is None:
            return  # расстановка не сложилась, оставляем поле как было

        before = [list(cells) for cells in self.placement.placed_cells]
        was = self.fleet_places()

        self.keyed = None
        self.placement.reset()
        self.add_ship()
        self.add_cells()
        self.place_fleet(fleet)
        self.fly_fleet(was)

        # С пустого поля перемешивали — возвращать нечего
        self.before_shuffle = before or None
        self.shuffled = self.fleet_now()

    def fleet_now(self):
        """Расстановка на поле — клетками, без оглядки на порядок: так её
        сравнивают с той, что оставил кубик"""
        return sorted(sorted(map(tuple, cells)) for cells in self.placement.placed_cells)

    def restore_fleet(self, fleet):
        """Вернуть на поле запомненную расстановку — своим ходом"""
        play_sound(self.click)

        was = self.fleet_places()
        self.keyed = None  # корабль в руке — из того же флота, флот собираем заново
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
