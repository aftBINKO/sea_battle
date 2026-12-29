from .window import terminate, present, get_events, design_size, mouse_spot, rumble, \
    help_shown, key_held, MODIFIER_KEYS
from .draw import (tuned, create_sprite, put_sprite, draw_panel, content_rect,
                   panel_rect, put_text, blit_text, laid_out, wrap_paragraphs, moving,
                   Glide, Glow,
                   scroll_width, mark_glyph, scrolled_row, BoardLayout, Button, Scrollbar,
                   cross_for, green_for, hit_mark,
                   BOARD_BORDER, CELL_POINTED, DIFFICULTIES, GREEN_ON_DARK,
                   FARM_XP, HIGHLIGHT, MARK_RED, MARK_INSET)
from .assets import cover_geometry, cover_surface, load_image, add_fon, custom_font, \
    get_font, play_sound, solid
from .notify import save_change, save_failed
from .saves import MAX_LEVEL, add_game, get_values, read_with_retries, set_statistic, write_json, \
    xp_level
from .custom_map import Customization, cell_free, AIM_KEYS, AIM_START, FLEET
from .achievements import recount
from .screen import AGAIN_WAIT, Screen, back_key, tab_step
from functools import lru_cache
import math
import pygame as pg
import os
import random

#: Пауза между выстрелами бота, мс. Ход считается каждый кадр, и без
#: паузы серия попаданий проходила бы за доли секунды — игрок не успевал
#: увидеть, куда именно стрелял противник.
BOT_SHOT_DELAY = 450

#: Сколько держим поле после решающего выстрела, мс. Без паузы экран
#: завершения открывался в тот же кадр, и последний ход оставался незамеченным.
GAME_OVER_PAUSE = 1000

#: А после поражения — дольше: на поле противника проявляются его корабли,
#: которые так и не нашли. Первое, что хочется узнать, проиграв, — где же
#: они стояли; на бумаге в конце партии поля показывают друг другу
LOSS_PAUSE = 2500

#: Через сколько мс после решающего выстрела паузу можно пропустить любым
#: нажатием. Раньше — нельзя: по полю стреляют щелчками, и щелчок, пришедший
#: вслед за решающим, съел бы конец партии. В серии «Ещё раз» за «Ещё раз»
#: ждать каждый раз все две с половиной секунды было бы в тягость
SKIP_AFTER = 500

#: Проявленные корабли противника — цветом надписей: это не попадания и не
#: свои корабли, а то, чего игрок не видел. Заливка плотная — при 90 из 255
#: флот выходил тусклым, бледнее своих кораблей, — но ложится только на
#: ненайденные палубы: подбитые остаются под своим красным крестом
REVEAL_ALPHA = 180

#: Соседи клетки — в том же порядке, в каком их обводили раньше
NEIGHBOURS = ((-1, -1), (-1, 1), (-1, 0), (1, -1), (1, 1), (1, 0), (0, -1), (0, 1))

#: Цвет рамки вокруг поля, по которому сейчас ходят. Раньше чей ход было не
#: видно вовсе — после промаха игрок ждал полсекунды без единого признака,
#: что стреляет противник.
#:
#: Рисуется ровно на месте обычной рамки поля и той же толщины: своя, потолще
#: и с отступом наружу, налезала на подписи строк и столбцов — между сеткой
#: и ними места нет.
TURN_COLOR = (0, 170, 70)

#: Прицел по чужому полю с клавиатуры: стрелки водят, Enter и пробел
#: стреляют. Стрелки и клетка, где прицел встаёт, — общие с расстановкой:
#: там корабль водят теми же клавишами
SHOOT_KEYS = (pg.K_RETURN, pg.K_SPACE)

#: Пометка «здесь корабля нет» на чужом поле: правой кнопкой по клетке или,
#: с клавиатуры, Backspace на клетке прицела — на геймпаде это Y
MARK_BUTTON = pg.BUTTON_RIGHT
MARK_KEY = pg.K_BACKSPACE

#: Прицел — та же серая заливка, что у клетки под мышью: наводка одна,
#: чем бы ни наводили. На обстрелянной клетке сплошная заливка стёрла бы
#: отметку, и там и прицел, и мышь ложатся тем же серым вполпрозрачности:
#: отметка видна сквозь него
AIM_VEIL = 128

#: Толчки геймпада в бою: сила низкого и высокого мотора и сколько, мс. По
#: тебе попали — коротко; потопили — долго и сильно, это событие партии;
#: потопил ты — легко, как награда. Промахи не толкают: их в партии
#: большинство, и геймпад дрожал бы без умолку
RUMBLE_HIT = (0.3, 0.5, 150)
RUMBLE_SUNK = (0.8, 1.0, 400)
RUMBLE_SANK = (0.2, 0.35, 120)

#: Надпись после первого Esc посреди партии. Одним нажатием бой бросался
#: целиком — без записи, без опыта, — а Esc и боковую кнопку «назад» жмут
#: и нечаянно. Уходит второе нажатие, пока надпись видна
LEAVE_HINT = "Партия не закончена — нажми {} ещё раз, чтобы выйти"

#: С какого уровня сложности прицел больше не помогает: на «Сложном» и
#: «Невозможном» стрелки ходят по всем клеткам подряд, а Tab не ведёт к
#: раненому. Ниже стрелки перешагивают обстрелянные клетки, а Tab водит по
#: клеткам у раненого корабля
AIM_HELP_BELOW = 4

#: До какого уровня включительно Tab ведёт только по линии раненого — туда,
#: где корабль может продолжаться. Выше, на «Нормальном», — по всем клеткам
#: вокруг: какие из них пустые, игрок решает сам
AIM_LINE_UP_TO = 2

#: До какого уровня включительно игра сама ставит точки «здесь корабля нет»
#: по диагоналям от попаданий — как на бумаге их ставит каждый. На
#: «Нормальном» и выше заведомо пустые клетки игрок вычисляет сам. Бока
#: линии из двух попаданий отдельно не нужны: каждая такая клетка лежит
#: наискосок от соседнего попадания
AUTO_MARK_UP_TO = 2

#: До какого уровня включительно игра ставит точки и туда, куда не влезает
#: ни один из кораблей на плаву: одиночная клетка между промахами, когда
#: однопалубных уже не осталось. На бумаге это вычисляют только опытные
#: игроки — помощь сильная, и она лишь «Обучению» и «Самому лёгкому»
AUTO_FIT_UP_TO = 1

#: Цвет точек, которые ставит игра, — чтобы отличать их от своих: те цвета
#: надписей. Синий на поле свободен: серый занят прицелом, жёлтый —
#: наведением, красный — попаданиями, зелёный — кораблями. На светлой теме
#: тёмный, на тёмной — светлый
AUTO_MARK_ON_LIGHT = (0, 90, 200)
AUTO_MARK_ON_DARK = (100, 180, 255)

#: Флот под полем — что ещё на плаву, как на бумаге пишут сбоку «4, 3, 3…» и
#: зачёркивают потопленные. Палуба силуэта — такая доля клетки поля; зазор
#: между кораблями одной длины и между длинами — в долях палубы. Ряд из
#: двадцати палуб с зазорами — около девяти клеток, у́же поля
FLEET_DECK = 0.3
FLEET_GAP = 0.6
FLEET_GROUP_GAP = 1.4


def fleet_tally(afloat):
    """Флот по длинам, от длинных к коротким: (длина, на плаву ли) на
    каждый корабль. Потопленные — в конце своей длины"""
    tally = []
    for length in sorted(set(FLEET), reverse=True):
        alive = list(afloat).count(length)
        tally.append([(length, index < alive) for index in range(FLEET.count(length))])
    return tally


#: Две стрелки сразу — прицел идёт по диагонали. Разом клавиши не нажимают
#: никогда: первая успевает сдвинуть прицел, а ниже «Сложного» — и
#: перешагнуть обстрелянные клетки. Вторая, пришедшая за столько мс, считает
#: диагональ оттуда, где прицел стоял до первой
CHORD_WAIT = 150


def wounded(hits):
    """Раненые корабли — попадания, сгруппированные по соседству.

    Берём только то, что видно игроку: попадания по кораблям, ещё не
    потопленным. Где корабль лежит на самом деле, не спрашиваем: соседние
    попадания — один корабль, потому что корабли друг друга не касаются
    """
    left, groups = set(hits), []
    while left:
        group, queue = [], [left.pop()]
        while queue:
            column, row = queue.pop()
            group.append((column, row))
            for dx, dy in DIRECTIONS:
                if (column + dx, row + dy) in left:
                    left.remove((column + dx, row + dy))
                    queue.append((column + dx, row + dy))
        groups.append(sorted(group))

    return groups


def wound_targets(hits, shot, line):
    """Клетки, куда Tab ведёт прицел, — в порядке чтения поля.

    line — только туда, где корабль может продолжаться: у одного попадания
    это четыре стороны, у нескольких — два конца их линии. Иначе — все
    клетки вокруг раненого, и по диагонали тоже. Обстрелянные не берём
    """
    targets = set()
    for group in wounded(hits):
        if line and len(group) > 1:
            (x1, y1), (x2, y2) = group[0], group[-1]
            dx, dy = (1, 0) if y1 == y2 else (0, 1)
            near = [(x1 - dx, y1 - dy), (x2 + dx, y2 + dy)]
        elif line:
            near = [(group[0][0] + dx, group[0][1] + dy) for dx, dy in DIRECTIONS]
        else:
            near = [(column + dx, row + dy) for column, row in group for dx, dy in NEIGHBOURS]

        targets.update(near)

    return sorted(((column, row) for column, row in targets
                   if 0 <= column <= 9 and 0 <= row <= 9 and (column, row) not in shot),
                  key=lambda cell: (cell[1], cell[0]))


class Battle:
    """Ход партии: чей ход, кто куда стрелял, что уже потоплено.

    Раньше всё это лежало переменными уровня модуля, а клетки правили их
    через `global`. Из-за этого партия существовала в одном экземпляре на
    процесс, и `reset_game()` был нужен только затем, чтобы вернуть модуль
    в исходное состояние перед следующим боем.

    Хранится клетками, а не пикселями: поэтому партия переживает
    растягивание окна, при котором все спрайты полей собираются заново.
    """

    def __init__(self, green=GREEN_ON_DARK, cross=MARK_RED):
        #: Цвет корпусов игрока и цвет креста на них: плитка попадания бота
        #: ложится прямо на корпус и залита им же. Держит их партия: отметку
        #: заводит клетка, а темы она не знает.
        self.green = green
        self.cross = cross

        #: Клетки, по которым стрелял игрок и по которым стрелял бот
        self.open_cell_player = []
        self.open_cell_bot = []

        #: Клетки вокруг потопленного корабля игрока: их обводят, но в
        #: open_cell_bot не пишут — бот по ним ещё может выстрелить. Помним
        #: отдельно, чтобы восстановить отметки при пересборке поля.
        self.marked_player = []

        #: Живые корабли: потопленный отсюда вычёркивается
        self.ship_cells_bot = []
        self.ship_cells_player = []

        #: Отметки попаданий бота по полю игрока
        self.bot_hit_group = pg.sprite.Group()

        #: Отметки, которые сейчас наплывают. Держим списком, а не спрашиваем
        #: каждую из двух сотен клеток в каждом кадре: наплывают разом одна-
        #: две, а остальные стоят.
        self.popping = []

        #: Чётный ход — стреляет игрок, нечётный — бот
        self.turn = 0

        self.hits_by_bot = 0
        self.hits_by_player = 0

    def sunk_around(self, side=0):
        """Клетки вокруг кораблей, потопленных к этому моменту.

        side 0 — корабли бота под выстрелами игрока, иначе наоборот.
        Потопленный корабль вычёркивается из списка, поэтому обводится он
        ровно один раз.

        Клетку, на которой отметка уже стоит, не возвращаем: обводить её
        нечем, а отметка на ней всплывала бы заново — и на соседней клетке
        прежнего потопленного, и на той, куда стреляли раньше. На своём
        поле обведённые не попадают в open_cell_bot — бот по ним ещё может
        выстрелить, — поэтому их и держит отдельный список.
        """
        if side == 0:
            ships, shots = self.ship_cells_bot, self.open_cell_player
            marked = shots
        else:
            ships, shots = self.ship_cells_player, self.open_cell_bot
            marked = shots + self.marked_player

        # Клетка помнит, насколько она отстоит от головы корабля: по этому
        # кольцо и открывается волной, а не разом
        around = []
        # Обходим копию: ниже потопленный корабль вычёркивается из списка, а
        # правка списка на ходу заставляет цикл перескочить через следующий
        for ship in list(ships):
            if not all(cell in shots for cell in ship):
                continue

            head, taken = ship[0], {cell for cell, _far in around}
            for column, row in ship:
                for dx, dy in NEIGHBOURS:
                    x, y = column + dx, row + dy

                    # Углы корабля соседят сразу с двумя его палубами, и без
                    # этой проверки такая клетка попадала бы в список дважды
                    if (0 <= x <= 9 and 0 <= y <= 9
                            and (x, y) not in marked and (x, y) not in taken):
                        taken.add((x, y))
                        around.append(((x, y), math.dist((x, y), head) - 1))

            ships.remove(ship)

        return around


#: Куда растёт корабль от первой клетки: вправо, вниз, влево, вверх
DIRECTIONS = ((1, 0), (0, 1), (-1, 0), (0, -1))


class Bot:
    """Противник: свой флот, свои выстрелы и подглядывание в чужое поле"""

    def __init__(self, level, ships):
        self.level = level

        #: Клетки кораблей игрока — то, куда бот подглядывает
        self.known_cells = []
        for ship in ships:
            self.known_cells.extend(ship)

        #: Из этого тянут перед каждым выстрелом: 1 — стрелять по подсказке.
        #: Чем выше уровень, тем короче список и тем чаще выпадает единица.
        self.hint_chance = [1] + [0] * (5 - level)

        self.ships = []
        self.board = [[0] * 10 for _ in range(10)]

        for count in range(1, 5):
            for _ in range(count):
                cells = self.place_ship(5 - count)
                self.ships.append(cells)
                for column, row in cells:
                    self.board[row][column] = 1

    def place_ship(self, length):
        """Случайное место для корабля, не касающееся уже поставленных.

        Соседство проверяется тем же cell_free, что и на экране расстановки:
        раньше здесь лежала третья по счёту копия этой проверки, набиравшая
        соседей срезами доски.
        """
        column, row = random.randint(0, 9), random.randint(0, 9)
        dx, dy = DIRECTIONS[random.randint(0, 3)]
        cells = [(column + dx * i, row + dy * i) for i in range(length)]

        if all(0 <= x <= 9 and 0 <= y <= 9 for x, y in cells) and \
                all(cell_free(self.board, x, y) for x, y in cells):
            return cells

        return self.place_ship(length)

    def result(self):
        """Поле бота и клетки его кораблей"""
        return self.board, self.ships

    def shoot(self, shots):
        """Куда бот стреляет; клетка сразу попадает в shots"""
        # Клетки, по которым уже стреляли, из подсказки выбрасываем: в них
        # мог попасть случайный выстрел. Раньше следующая строка брала
        # known_cells[0] у опустевшего списка и роняла игру по IndexError.
        while self.known_cells and self.known_cells[0] in shots:
            del self.known_cells[0]

        if self.known_cells and random.choice(self.hint_chance) == 1:
            rect = self.known_cells[0]
        else:
            # Перебор наугад крутился бы вечно, когда свободных клеток нет
            free = [(x, y) for x in range(10) for y in range(10)
                    if (x, y) not in shots]
            if not free:
                return None

            rect = random.choice(free)

        shots.append(rect)
        return rect


class HitMark(pg.sprite.Sprite):
    def __init__(self, battle, rect, size, x, y, *op):
        super().__init__(*op)

        self.pos = rect
        self.size = size

        #: Сколько наплыва осталось: от единицы к нулю. Отметка появляется
        #: крупнее клетки и садится в неё — как печать, которую прижали
        self.pop = Glide(1)
        battle.popping.append(self)

        # Рисуем сразу в размер клетки: картинка была в сотню пикселей, и
        # её растягивали вниз при каждой пересборке доски.
        #
        # Плитка в клетку целиком, крест с полем — тем же, что и у отметки
        # на чужом поле: рядом на одном экране два креста разного размера
        # читались как разные знаки.
        self.image = mark_glyph((battle.green, battle.cross), self.size - 1,
                                MARK_INSET)
        self.rect = self.image.get_rect()
        self.rect.x = x + 1
        self.rect.y = y + 1

    def settle(self):
        """Показать отметку сразу — без наплыва"""
        self.pop.snap(0)

    def move_mark(self, passed):
        """Подвинуть отметку за это время; False — приехали.

        Очереди она не ждёт: попадание случается по одному, волной
        открывается только кольцо вокруг потопленного корабля.
        """
        return self.pop.step(0, passed)


#: Сколько миллисекунд ждёт клетка на каждую клетку расстояния от головы
#: потопленного корабля. На четырёхпалубном дальний угол ждёт около двух
#: десятых секунды — волна успевает прочитаться и не заставляет ждать.
MARK_WAVE = 60


#: Насколько отметка крупнее клетки в начале наплыва. Больше половины: на
#: трети наплыв читается как дрожание, а не как удар.
MARK_POP = 0.6


#: Зачем клетку обновляют. Раньше это были числа 0, 1, 20 и 30 без пояснений.
CLICK = 0          # игрок кликнул по полю врага
POINT = 2          # мышь прошла над полем врага: красим клетку под ней
BOT_SHOT = 1       # бот выстрелил по клетке своего поля
AROUND_OWN = 20    # обвести потопленный корабль игрока на его поле
AROUND_ENEMY = 30  # обвести потопленный корабль бота на поле врага


#: Насколько плотна штриховка промаха на светлом и на тёмном поле. В полную
#: силу она к концу партии перекрикивала корабли и нетронутые клетки. На
#: чёрном держим плотнее: белый штрих там тускнеет заметнее, чем чёрный на белом.
MISS_ON_LIGHT = 92
MISS_ON_DARK = 117


@lru_cache(maxsize=64)
def miss_mark(color, size):
    """Штриховка поверх цвета поля, одинаковая после выстрела и растягивания."""
    mark = solid((size, size))
    mark.fill(color)
    hatch = pg.transform.smoothscale(load_image("nepopal.png"), (size, size))
    hatch.set_alpha(MISS_ON_LIGHT if sum(color[:3]) > 382 else MISS_ON_DARK)
    mark.blit(hatch, (0, 0))
    return mark


class Cell(pg.sprite.Sprite):
    def __init__(self, battle, rect, size, x, y, theme, *op):
        super().__init__(*op)
        self.battle = battle
        self.color = theme
        self.pos = rect
        self.size = size
        self.image = solid((size - 1, size - 1))
        self.image.fill(theme)
        self.rect = self.image.get_rect()
        self.rect.x = x + 1
        self.rect.y = y + 1

        #: Указатель стоит на этой клетке
        self.pointed = False

        #: Сколько наплыва осталось у отметки на этой клетке
        self.pop = Glide(0)

        #: Отметка на клетке уже стоит
        self.marked = False

        #: Сколько ещё ждать своей очереди в волне и что за отметка ждёт
        self.waiting = 0
        self.pending = None

    def stamp(self, image, wait=0):
        """Поставить отметку выстрела — с наплывом.

        Отдельно от простой подмены картинки: подсветка под указателем и
        восстановление отметок после пересборки поля меняют её без всякого
        наплыва — там ничего не случилось, там просто перерисовали.

        Дважды одну клетку не отмечаем. Обведённую вокруг потопленного
        корабля бот может обстрелять и позже — отметка на ней та же самая, и
        всплывать заново ей незачем: игрок прочитал бы это как новое
        попадание туда, где давно всё открыто.
        """
        if self.marked:
            return

        self.marked = True
        self.pending = image

        # Кольцо вокруг потопленного корабля открывается волной от его
        # головы: дальняя клетка ждёт своей очереди и до неё стоит закрытой.
        # Ждёт только рисунок — поле про эту клетку уже всё знает
        self.waiting = wait if moving() else 0
        self.battle.popping.append(self)

        if not self.waiting:
            self.land()

    def land(self):
        """Опустить отметку на клетку — отсюда и начинается наплыв"""
        self.image, self.pending = self.pending, None
        self.pop.snap(1)

    def move_mark(self, passed):
        """Подвинуть отметку за это время; False — приехали.

        Дождавшись своей очереди, отметка тут же трогается остатком этого же
        кадра, а не всем им целиком: иначе волна шла бы рывками по кадру, и
        на тридцати кадрах в секунду это было бы вдвое грубее, чем на
        шестидесяти.
        """
        if self.waiting:
            waited = min(self.waiting, passed)
            self.waiting -= waited
            if self.waiting:
                return True

            self.land()
            passed -= waited

        return self.pop.step(0, passed)

    def restore(self, image):
        """Вернуть отметку на пересобранное поле — без наплыва.

        Она уже стояла: поле собрали заново под новую ширину окна, а не
        выстрелили. Клетку при этом помечаем отмеченной — иначе выстрел по
        ней или кольцо вокруг потопленного корабля заставили бы ту же самую
        картинку всплыть заново.
        """
        self.marked = True
        self.image, self.pending = image, None
        self.waiting = 0
        self.pop.snap(0)

    def point(self, position):
        """Клетка под указателем — серая.

        Обстрелянную только отмечаем, а картинку не трогаем: на ней отметка,
        и залить её значило бы стереть то, что игрок уже знает про эту
        клетку. Подсветку поверх отметки кладёт экран — полупрозрачную, той
        же, что у прицела клавиатуры.
        """
        pointed = bool(self.rect.collidepoint(position))
        if pointed == self.pointed:
            return

        self.pointed = pointed
        if self.pos in self.battle.open_cell_player:
            return

        self.image = solid((self.size - 1, self.size - 1))
        self.image.fill(CELL_POINTED if pointed else self.color)

    def update(self, board, event, mode=CLICK):
        state = self.battle
        if mode == POINT:
            self.point(event.pos)

        elif mode == BOT_SHOT:
            if self.pos == event:
                if board[event[1]][event[0]] == 1:
                    HitMark(state, self.pos, self.size, self.rect.x, self.rect.y,
                            state.bot_hit_group)
                    state.hits_by_bot += 1

                else:
                    self.stamp(miss_mark(self.color, self.size - 1))
                    state.turn += 1

        elif mode == AROUND_OWN:
            for cell, far in event:
                if self.pos == cell:
                    self.stamp(miss_mark(self.color, self.size - 1),
                               far * MARK_WAVE)
                    state.marked_player.append(self.pos)

        elif mode == AROUND_ENEMY:
            for cell, far in event:
                if self.pos == cell:
                    self.stamp(miss_mark(self.color, self.size - 1),
                               far * MARK_WAVE)
                    state.open_cell_player.append(self.pos)

        else:
            if event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(
                    event.pos) and self.pos not in state.open_cell_player:
                if board[self.pos[1]][self.pos[0]] == 1:
                    self.stamp(mark_glyph(hit_mark(self.color), self.size - 1,
                                          MARK_INSET))
                    state.hits_by_player += 1
                else:
                    self.stamp(miss_mark(self.color, self.size - 1))
                    state.turn += 1
                state.open_cell_player.append(self.pos)


#: Зазор между кнопками на экране завершения. Сами кнопки — общий виджет:
#: прежде «Продолжить» и «Повторить попытку» рисовались здесь своим кодом,
#: потому что готовые картинки все одной ширины в 250 пикселей и вторая
#: надпись в неё не влезала.
AGAIN_GAP = 30

#: Экран завершения: кегль заголовка и его место сверху — постоянные; кегль
#: строк итога и шаг между ними — под холст 768 и 1080, между ними и за ними
#: считается.
#:
#: Заголовок оставлен постоянным нарочно: он крупный и на малом холсте, а
#: выросши вместе с высотой, на 1440 занимал чуть не половину подложки.
OVER_TITLE = 100
OVER_TOP = 100
OVER_TEXT = (25, 35)
OVER_STEP = (25, 35)

#: Вся заливка, даже при нескольких новых уровнях, занимает меньше полутора секунд.
OVER_XP_TIME = 1400

#: Пустая часть полосы — тёмная и в светлой рамке. Серая без рамки сливалась
#: с кораблём на фоне: где у полосы конец и сколько осталось, видно не было.
OVER_XP_EMPTY = (30, 30, 30)
OVER_XP_EDGE = (200, 200, 200)

#: Что предлагаем после сюжетной партии: победа ведёт к следующему заданию,
#: поражение — к тому же самому
AGAIN_WIN = "Продолжить"
AGAIN_LOSS = "Повторить попытку"

#: А после боя с ботом и «Добычи» — сыграть ещё одну партию того же режима,
#: не возвращаясь в меню. Прежде кнопка была одна — «На главное меню», и за
#: каждой партией шли через карусель
AGAIN_BOT = "Ещё раз"

#: Под какими ключами статистика копит выстрелы и попадания всех партий. В
#: старых сохранениях их нет — запись итога начинает с нуля
SHOTS_KEY = "shots"
HITS_KEY = "hits"

#: И рекорд — самая длинная серия попаданий подряд за все партии
STREAK_KEY = "best_streak"


def remaining_decks(count):
    """Сколько палуб противника осталось, с учётом исключения для 11–14."""
    ending = count % 10 if not 11 <= count % 100 <= 14 else 0
    if ending == 1:
        return f"У противника осталась {count} палуба"

    noun = "палубы" if 2 <= ending <= 4 else "палуб"
    return f"У противника осталось {count} {noun}"


def save_battle_result(path_statistic, win, xp, difficulty, mission, trophy, summary):
    """Записать итог партии и вернуть опыт до и после неё и признак рекорда."""
    before_xp = after_xp = 0
    #: Побила ли серия этой партии прежний рекорд. В первой партии
    #: «рекордна» любая серия, поэтому надпись там не показываем.
    record = False
    saved = True
    try:
        # Весь итог — одной записью. Раньше их было до семи подряд, и отказ
        # посередине засчитывал победу в миссии без её опыта: пройденную
        # миссию не переиграть, и награда пропадала навсегда
        #
        # Читаем тоже здесь: занятый другой программой файл не отдаёт и
        # чтение, и партия кончалась падением игры
        statistic = read_with_retries(get_values, path_statistic, a=True, d=True)
        before_xp = after_xp = statistic["XP"]
        add_game(statistic, win, difficulty)

        if summary is not None:
            shots, hits, streak = summary
            statistic[SHOTS_KEY] = int(statistic.get(SHOTS_KEY, 0)) + shots
            statistic[HITS_KEY] = int(statistic.get(HITS_KEY, 0)) + hits

            best = int(statistic.get(STREAK_KEY, 0))
            if streak > best:
                statistic[STREAK_KEY] = streak
                record = best > 0

        if mission is not None and win:
            if mission not in ["8", "8a", "8b"]:
                statistic["mission"] = str(int(statistic["mission"]) + 1)
            elif mission == "8":
                statistic["mission"] = "8a"

        statistic["XP"] = int(statistic["XP"]) + xp

        if difficulty == 5 and win:
            statistic["impossible_levels"] = int(statistic["impossible_levels"]) + 1

        write_json(path_statistic, statistic)
        after_xp = statistic["XP"]
    except OSError:
        saved = record = False

    # После попытки записать итог — считаем достижения прямо сейчас, до цикла
    # экрана. Раньше их считали по возвращении в главное меню, и плашка
    # «Press F» за первое поражение выезжала уже там, а не здесь, где
    # игрок это поражение и увидел.
    recount(trophy)
    if not saved:
        save_failed("Итог партии не записан")

    # Опыт могли прибавить и достижения. Файл снова заняли — покажем без них
    try:
        after_xp = get_values(path_statistic, "XP")[0]
    except OSError:
        pass
    return before_xp, after_xp, record


class GameOver(Screen):
    """Завершение игры"""

    KEYS_HELP = (("Влево, вправо", "выбрать кнопку"),
                 ("Enter", "нажать её"))


    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))

    #: Крестика нет: с этого экрана уходят кнопкой. Enter каркасу не отдаём —
    #: он закрывал бы экран мимо кнопок, а их тут две и ведут они в разные
    #: места. Разбираем его сами, в on_key.
    close_colour = None
    close_keys = ()

    def __init__(self, screen, fps, path, win, hits, xp, difficulty, mission=None,
                 trophy=None, summary=None, *, own_decks=None, saved_result=None):
        self.path_config, path_statistic = os.path.join(
            path, "config.json"), os.path.join(path, "statistic.json")

        self.win = win
        self.hits = hits
        self.own_decks = own_decks
        self.xp = xp

        #: Выстрелы, попадания и лучшая серия партии; None — итога нет
        self.summary = summary

        if saved_result is None:
            saved_result = save_battle_result(path_statistic, win, xp, difficulty,
                                              mission, trophy, summary)
        before_xp, after_xp, self.record = saved_result
        self.xp_stages = self.level_stages(before_xp, after_xp)
        self.xp_elapsed = 0 if moving() and before_xp != after_xp else OVER_XP_TIME

        super().__init__(screen, fps)

        self.in_main_menu = Button("На главное меню")

        # В сюжете вторая кнопка ведёт к заданию, у боя с ботом и фермы задания
        # нет — там она начинает следующую партию того же режима. Ширину ей не
        # задаём: «Повторить попытку» длиннее прочих надписей
        if mission is not None:
            self.again = Button(AGAIN_WIN if win else AGAIN_LOSS, width=None)
            self.again_outcome = "mission"
        else:
            self.again = Button(AGAIN_BOT, width=None)
            self.again_outcome = "again"

        #: Кнопка, на которой стоят: по ней ходят стрелки, её нажимает Enter.
        #: Идёт за мышью, поэтому наводиться и жать можно вперемешку.
        self.cursor = 0

        self.menu()

    def move_lit(self, passed):
        """Залить полосу опыта по времени, а не по числу кадров."""
        super().move_lit(passed)

        if not moving():
            self.xp_elapsed = OVER_XP_TIME
            return

        self.xp_elapsed = min(OVER_XP_TIME, self.xp_elapsed + passed)

    @staticmethod
    def level_stages(before, after):
        """Отрезки заливки, каждый в пределах одного уровня."""
        last_level, last_xp, last_requirement = xp_level(after)
        level, xp, requirement = xp_level(before)
        stages = []
        while level < last_level:
            stages.append((level, xp, requirement, requirement))
            before += requirement - xp
            level, xp, requirement = xp_level(before)
        stages.append((last_level, xp, last_xp, last_requirement))
        return stages

    def level_progress(self):
        """Уровень на текущем шаге, подпись XP и доля заливки."""
        position = self.xp_elapsed * len(self.xp_stages) / OVER_XP_TIME
        index = min(int(position), len(self.xp_stages) - 1)
        level, start, end, requirement = self.xp_stages[index]
        # Перед сбросом ненадолго оставляем полную полосу, чтобы переход
        # был заметен и при редких кадрах. Последний отрезок идёт до конца.
        portion = position - index
        if index < len(self.xp_stages) - 1:
            portion = min(1, portion / 0.8)
        xp = start + (end - start) * portion
        if level == MAX_LEVEL:
            return level, f"{int(xp)} XP", 1
        return level, f"{int(xp)}/{requirement} XP", xp / requirement

    def level_texts(self, level, progress):
        """Подписи над полосой и под ней, вместе с плашкой нового уровня."""
        font = get_font(custom_font(2), tuned(self.size[1], *OVER_TEXT))
        label = font.render(f"Уровень {level}", True, (255, 255, 255))
        labels = [label]
        # Раньше времени не поздравляем: полоса ещё на прежнем уровне
        if level > self.xp_stages[0][0]:
            labels.append(font.render("Новый уровень!", True, HIGHLIGHT))
        gap = 20
        left = self.xp_bar.centerx - (sum(text.get_width() for text in labels)
                                      + gap * (len(labels) - 1)) // 2
        for text in labels:
            yield text, text.get_rect(bottomleft=(left, self.xp_bar.top - 6))
            left += text.get_width() + gap

        text = font.render(progress, True, (255, 255, 255))
        yield text, text.get_rect(midtop=(self.xp_bar.centerx, self.xp_bar.bottom + 5))

    def summary_text(self):
        """Строка итога: выстрелы, меткость и лучшая серия попаданий"""
        if not self.summary or not self.summary[0]:
            return ""

        shots, hits, streak = self.summary
        return (f"Выстрелов: {shots}, меткость {round(100 * hits / shots)}%, "
                f"лучшая серия: {streak}" + (" — новый рекорд!" if self.record else ""))

    def decks_text(self):
        if self.win is None:
            return f"Подбито {self.hits} из 20 палуб"
        if not self.win:
            return remaining_decks(20 - self.hits)
        if self.own_decks is None:
            return ""

        verb = "Уцелела" if self.own_decks == 1 else "Уцелело"
        return f"{verb} {self.own_decks} из 20 ваших палуб"

    def result_texts(self):
        """Итог партии — надписи по центру экрана."""
        center = self.size[0] // 2
        title = ("Победа" if self.win else
                 ("Игра завершена" if self.win is None else "Поражение"))
        text = get_font(custom_font(1), OVER_TITLE).render(title, True, (255, 255, 255))
        texts = [(text, text.get_rect(center=(center, OVER_TOP)))]

        body = get_font(custom_font(2), tuned(self.size[1], *OVER_TEXT))
        step = tuned(self.size[1], *OVER_STEP)
        y = self.size[1] // 2 - 2 * step
        for line in (self.decks_text(), f"Награда: {self.xp} XP", self.summary_text()):
            if line:
                text = body.render(line, True, (255, 255, 255))
                texts.append((text, text.get_rect(center=(center, y))))
                y += step + 8

        return texts

    def build(self):
        """Фон, подложка и кнопки — всё от размера холста"""
        self.fon = add_fon(get_values(self.path_config, "theme")[0], self.size)

        # Подложка рисуется, а не берётся картинкой под конкретную высоту
        self.panel = panel_rect(self.size, top=50)

        # Кнопки стоят строкой по середине холста
        top = self.size[1] - 150
        buttons = [button for button in (self.again, self.in_main_menu) if button is not None]
        row = sum(button.rect.width for button in buttons) + AGAIN_GAP * (len(buttons) - 1)

        left = self.size[0] // 2 - row // 2
        for button in buttons:
            button.place(left, top)
            left += button.rect.width + AGAIN_GAP

        step = tuned(self.size[1], *OVER_STEP)
        self.texts = self.result_texts()
        self.xp_bar = pg.Rect(0, 0, tuned(self.size[1], 350, 480), 12)
        self.xp_bar.midtop = (self.size[0] // 2, self.texts[-1][1].bottom + step + 18)

    def row(self):
        """Кнопки слева направо: «Продолжить», «Повторить попытку» или
        «Ещё раз» — и «На главное меню»"""
        return [button for button in (self.again, self.in_main_menu)
                if button is not None]

    def press(self, index, sound=True):
        """Нажать кнопку под этим номером.

        Уходя, звучим как подтверждение, а не как щелчок. Молча — когда оно
        уже прозвучало: мышью его играют на нажатии кнопки, а уходит игрок
        по отпусканию.
        """
        buttons = self.row()
        if not 0 <= index < len(buttons):
            return

        if sound:
            play_sound(self.enter)

        self.close(self.again_outcome if buttons[index] is self.again else None)

    def on_key(self, key):
        """Стрелки ходят по кнопкам, Enter нажимает ту, на которой стоят"""
        if key in (pg.K_LEFT, pg.K_RIGHT):
            moved = min(max(self.cursor + (1 if key == pg.K_RIGHT else -1), 0),
                        len(self.row()) - 1)
            if moved != self.cursor:
                self.sound.play()
                self.cursor = moved

        elif key == pg.K_RETURN:
            self.press(self.cursor)

    def handle(self, event):
        """Кнопки закрывают экран, но ведут в разные места"""
        if event.type == pg.KEYDOWN:
            self.on_key(event.key)
            return

        if event.type == pg.MOUSEMOTION:
            # Курсор идёт за мышью: наводиться и жать можно вперемешку
            for index, button in enumerate(self.row()):
                if button.rect.collidepoint(event.pos):
                    self.cursor = index
            return

        # Кнопки срабатывают по отпусканию: партия кончилась, и уйти отсюда
        # мимо нажатием было бы обиднее всего
        if event.type not in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP) \
                or event.button != 1:
            return

        for index, button in enumerate(self.row()):
            if self.clicked(event, button, sound=self.enter):
                self.press(index, sound=False)
                return

    def paint(self):
        """Меню завершения игры"""
        self.screen.blit(self.fon, (0, 0))
        draw_panel(self.screen, self.panel)

        self.sprites.draw(self.screen)

        for index, button in enumerate(self.row()):
            # Кнопка под курсором подсвечена — иначе с клавиатуры не видно,
            # куда нажмёт Enter
            button.hover = index == self.cursor
            button.paint(self.screen)

        for text in self.texts:
            self.screen.blit(text[0], text[1])

        level, progress, fraction = self.level_progress()
        pg.draw.rect(self.screen, OVER_XP_EMPTY, self.xp_bar, border_radius=6)
        fill = self.xp_bar.copy()
        fill.width = round(fill.width * fraction)
        if fill.width:
            pg.draw.rect(self.screen, HIGHLIGHT, fill, border_radius=6)
        pg.draw.rect(self.screen, OVER_XP_EDGE, self.xp_bar.inflate(4, 4), 2, border_radius=8)
        for text, rect in self.level_texts(level, progress):
            self.screen.blit(text, rect)


#: Оставляем время прочитать слова при быстрой серии, затем гасим их.
SHOT_HOLD = 1200
SHOT_TIME = 1550
SUNK_NAMES = ("однопалубный", "двухпалубный", "трёхпалубный", "четырёхпалубный")


class PlayWithBot(Screen):
    """Бой"""

    KEYS_HELP = (("Стрелки", "прицел по полю противника"),
                 ("Стрелки", "две сразу — прицел по диагонали"),
                 ("Shift+стрелки", "прицел к краю поля"),
                 ("Enter, пробел", "выстрел"),
                 ("Правая кнопка, Backspace", "пометить: здесь корабля нет"),
                 ("Правая кнопка, Backspace", "держать и вести — пометить подряд"))
    ESC_HELP = "бросить партию — дважды"

    def key_help(self):
        """Ниже «Сложного» прицел помогает — подсказка говорит и об этом.

        Экран подсказки спрашивают и без партии, у пустого экрана: тогда
        сложности нет, и говорим как о лёгкой
        """
        rows = super().key_help()
        if getattr(self, "difficulty", 0) < AIM_HELP_BELOW:
            rows[0] = ("Стрелки", "прицел, мимо обстрелянных клеток")
            rows.insert(3, ("Tab, Shift+Tab", "прицел к раненому кораблю"))

        return rows

    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path, xp, difficulty, theme, mission=None, name="Игрок",
                 trophy=None):

        # Тему разбираем первой: от неё цвет корпусов, а корпуса помнит партия
        if theme:
            self.t = (255, 255, 255), (0, 0, 0)
        else:
            self.t = (0, 0, 0), (255, 255, 255)

        self.battle = Battle(green_for(theme), cross_for(theme))

        #: Дошла ли партия до конца. Достижения за режим выдаются по нему:
        #: раньше их получали за один заход на расстановку и выход оттуда.
        self.finished = False

        #: Чем кончился экран завершения: "mission" — игрок попросил вернуться
        #: к заданию, а не в главное меню
        self.ending = None

        #: Когда решился исход партии; до этого None. По нему держим поле
        #: с последним ходом, прежде чем открыть экран завершения
        self.over_at = None

        #: Достижение за дошедшую до конца партию — у каждого режима своё.
        #: Выдаётся при записи итога: плашка выезжает на экране завершения,
        #: а закрытие окна раньше не лишает игрока награды.
        self.trophy = trophy

        placement = Customization(screen, fps, path, theme)
        if placement.left:
            return  # ушли с расстановки крестиком — боя не будет

        self.board, self.battle.ship_cells_player = placement.result()
        self.bot = Bot(difficulty, self.battle.ship_cells_player)
        self.board_bot, self.battle.ship_cells_bot = self.bot.result()

        self.all_sprites_1 = pg.sprite.Group()
        self.all_sprites_2 = pg.sprite.Group()

        self.path = path
        self.xp = xp
        self.difficulty = difficulty
        self.mission = mission
        self.name = name
        # Крестик тёмной темы — своя картинка; и стоит он выше, чем у прочих
        # Крестик берёт цвет темы: белый на тёмной, чёрный на светлой
        self.close_colour = self.t[1]
        super().__init__(screen, fps)

        # Свой список клеток кораблей: sunk_around по ходу партии вычёркивает
        # потопленные из battle.ship_cells_player, а рисовать их надо до конца боя
        self.ship_cells = [list(ship) for ship in self.battle.ship_cells_player]

        self.shot_text = ""
        self.shot_elapsed = 0
        self.shot_opacity = Glide(0)
        self.measure()
        self.measure_shot()

        # Свои корабли рисуем заново по клеткам: спрайты с экрана расстановки
        # свёрстаны под другую сетку и в бою оказались бы не на своих местах.
        self.ships = self.build_ships(self.ship_cells)

        self.last_shot = pg.time.get_ticks()
        self.last_turn = self.battle.turn

        #: Насколько горит рамка хода на своём и на чужом поле. Ход переходит
        #: не мгновенно для глаза: рамка гаснет на одном поле и разгорается на
        #: другом — видно само событие, а не только его итог
        self.turn_glow = Glow()

        #: Клетка чужого поля под клавиатурным прицелом; None — прицела нет,
        #: по полю ходят мышью. Хранится клеткой, а не пикселями, поэтому
        #: переживает пересборку поля
        self.aim = None

        #: Сколько ещё ждём второго Esc, мс; ноль — не ждём
        self.quitting = 0

        #: Клетки чужого поля, помеченные «здесь корабля нет». Клетками, а не
        #: на спрайтах: поле при пересборке заводится заново, пометки остаются
        self.marks = set()

        #: Какие из пометок поставила игра — их рисуют своим цветом. И клетки,
        #: с которых игрок свою или игровую точку снял: туда игра её больше не
        #: ставит — спорить с игроком не её дело
        self.auto_marks = set()
        self.unmarked = set()

        #: Куда бот выстрелил последним; None — ещё не стрелял. Его отметка
        #: наплывает и дальше ничем не отличается от прочих: отвлёкся на
        #: чужое поле — и куда тебе сейчас попали, уже не понять
        self.bot_last = None

        #: Итог для экрана завершения: сколько раз выстрелил игрок, сколько
        #: попаданий подряд у него сейчас и сколько было самое большее. Свои
        #: счётчики: среди открытых клеток врага есть и кольца вокруг
        #: потопленных — их ставила игра, а не выстрелы
        self.shots = 0
        self.streak = 0
        self.best_streak = 0

        #: Насколько залит каждый силуэт флота под полями: единица — на плаву,
        #: ноль — один контур. Потопленный гаснет переездом, а не разом
        self.fleet_fill = {side: [Glide(1) for _ in FLEET] for side in ("свой", "чужой")}

        #: Насколько проявились корабли противника после поражения: ноль —
        #: не видны, единица — видны целиком
        self.reveal = Glide(0)

        #: Пропустил ли игрок паузу перед экраном завершения нажатием
        self.skipped = False

        #: Последняя стрелка, шагнувшая одна, — клавиша, клетка до шага и
        #: когда: вторая стрелка сразу следом шагнёт по диагонали оттуда
        self.chord = (None, None, 0)

        #: Пометки протягиванием: ставят их сейчас или снимают — решает
        #: первая клетка. None — не протягивают. У мыши и у клавиатуры
        #: свои: правую кнопку и Backspace отпускают порознь
        self.mouse_marking = None
        self.key_marking = None

        self.add_cell()
        try:
            self.menu()
        finally:
            # Экран закрылся — спрайты больше не нужны, а копить их нельзя
            self.release()

    def release(self):
        """Отпустить спрайты боя: то же кольцо ссылок, что и на расстановке.

        Клетка держит партию, партия — группу отметок, группа — клетки.
        Такие кольца разбирает только сборщик циклического мусора, и на
        тысяче колец сразу pygame-ce падает с access violation.
        """
        for group in (self.all_sprites_1, self.all_sprites_2, self.sprites,
                      self.ships, self.battle.bot_hit_group):
            for sprite in group.sprites():
                sprite.kill()
            group.empty()

    def measure(self):
        """Посчитать вёрстку обоих полей под текущую ширину холста"""
        # Берём используемую часть холста, а не всю поверхность: она шире
        # видимой области, и вёрстка по ней уезжала за край экрана.
        self.width, self.height = design_size()

        # Два поля по половинам содержимого; имена — в своей полосе над
        # полем, иначе они наезжали на номера столбцов.
        margin = int(self.height * 0.05)
        self.title_height = int(self.height * 0.1)

        content = content_rect((self.width, self.height))
        half = content.width // 2

        area = pg.Rect(content.x + margin, self.title_height, half - margin * 2,
                       self.height - self.title_height - margin)
        self.layout = BoardLayout(area)
        self.layout_bot = BoardLayout(area.move(half, 0))

        # Имя не size: так каркас экрана зовёт размер холста. Пока клетка
        # звалась им, каркас каждый кадр видел «размер поменялся» и
        # пересобирал оба поля со всеми двумя сотнями клеток
        self.cell = self.layout.cell
        self.font = get_font(self.font_2, int(self.cell * 0.6))
        self.title_font = get_font(self.font_1, int(self.title_height * 0.55))

    def measure_shot(self):
        layout = self.layout_bot
        top = self.title_height // 2 + self.title_font.get_height() // 2 + 3
        bottom = layout.y - layout.label // 2 - self.font.get_height() // 2 - 3
        center = layout.rect.centerx
        width = layout.size
        # Серия — через двоеточие: знак умножения в игровом шрифте выглядит
        # как буква «Ч», а строка чужим шрифтом среди остальных терялась
        longest = f"Потоплен {SUNK_NAMES[-1]}! Серия: 12"
        for size in range(tuned(self.height, 27, 38), 0, -1):
            font = get_font(self.font_2, size)
            height = font.get_height()
            y = (top + bottom) // 2
            # Если крестик попал в ту же строку, оставляем ему место справа.
            row_width = (min(width, 2 * (self.close_button.rect.left - center - 4))
                         if y - height // 2 < self.close_button.rect.bottom
                         and y + height // 2 > self.close_button.rect.top else width)
            if font.size(longest)[0] <= row_width and height <= bottom - top:
                break

        self.shot_font = font
        self.shot_font_size = size
        self.shot_center = (center, y)
        self.render_shot()

    def render_shot(self):
        self.shot_picture = (self.shot_font.render(self.shot_text, True, self.t[1])
                             if self.shot_text else None)

    def report_shot(self, hit, sunk):
        if not hit:
            self.shot_text = ""
        elif sunk:
            self.shot_text = f"Потоплен {SUNK_NAMES[sunk - 1]}!"
        else:
            self.shot_text = "Ранен!"
        if hit and self.streak >= 3:
            self.shot_text += f" Серия: {self.streak}"

        self.shot_elapsed = 0
        self.shot_opacity.snap(1 if hit else 0)
        self.render_shot()

    def relayout(self):
        """Пересобрать оба поля под новую ширину и вернуть на них отметки.

        Клетка меняет размер вместе с шириной, поэтому спрайты не сдвинуть.
        Зато весь ход партии хранится клетками: куда стреляли, где корабли —
        по этим спискам поля и восстанавливаются.
        """
        self.measure()
        self.measure_shot()

        for sprite in (list(self.all_sprites_1) + list(self.all_sprites_2)
                       + list(self.battle.bot_hit_group) + list(self.ships)):
            sprite.kill()

        self.ships = self.build_ships(self.ship_cells)
        self.add_cell()

        # Своё поле: попадания бота — отдельными значками, промахи — прямо
        # на клетке. Обведённые клетки вокруг потопленного корабля игрока
        # нигде не записаны, поэтому их помнит battle.marked_player.
        for cell in self.all_sprites_1:
            if (cell.pos not in self.battle.open_cell_bot
                    and cell.pos not in self.battle.marked_player):
                continue

            if self.board[cell.pos[1]][cell.pos[0]] == 1:
                HitMark(self.battle, cell.pos, cell.size, cell.rect.x, cell.rect.y,
                        self.battle.bot_hit_group).settle()
            else:
                cell.restore(miss_mark(cell.color, cell.size - 1))

        # Поле противника: и попадания, и промахи лежат на самой клетке
        for cell in self.all_sprites_2:
            if cell.pos not in self.battle.open_cell_player:
                continue

            hit = self.board_bot[cell.pos[1]][cell.pos[0]] == 1
            cell.restore(mark_glyph(hit_mark(cell.color), cell.size - 1,
                                    MARK_INSET) if hit
                         else miss_mark(cell.color, cell.size - 1))

        # Отметки на пересобранном поле уже стоят: они не случились только
        # что, а пережили растягивание окна — наплывать им незачем
        del self.battle.popping[:]

        # Клетки собраны заново, а мышь за это время не двигалась: событий,
        # по которым курсор находит себя, не будет до первого её движения.
        # Спрашиваем указатель сами, иначе серая клетка осталась бы там, где
        # поле стояло до растягивания.
        spot = mouse_spot()
        for cell in self.all_sprites_2:
            cell.point(spot)

    def build_ships(self, positions):
        """Зелёные корабли игрока — по одному телу на корабль.

        Раньше рисовали по клетке на палубу, и каждая была на пиксель уже
        своей ячейки — как ячейки поля, чтобы между ними осталась сетка.
        Внутри корабля эта сетка ни к чему: поперёк тела шли тёмные полосы.
        """
        ships = pg.sprite.Group()

        for ship in positions:
            body = None
            for column, row in ship:
                cell = self.layout.cell_rect(column, row)
                body = cell if body is None else body.union(cell)

            sprite = pg.sprite.Sprite()
            sprite.image = solid((body.width - 1, body.height - 1))
            sprite.image.fill(self.battle.green)
            sprite.rect = sprite.image.get_rect(topleft=(body.x + 1, body.y + 1))
            ships.add(sprite)

        return ships

    def build(self):
        """Пересобрать оба поля под новую ширину, сохранив ход партии"""
        self.relayout()

    def frame_events(self, events):
        """Связать поперечные нажатия, которые пришли вместе."""
        first = None
        for event in events:
            if event.type == pg.KEYDOWN and event.key in AIM_KEYS \
                    and not getattr(event, "repeat", False):
                dx, _dy = AIM_KEYS[event.key]
                if first is not None and bool(AIM_KEYS[first.key][0]) != bool(dx):
                    # Окно уже обновило обе оси стика. Если спросить их
                    # состояние дважды, обе стрелки дадут по диагонали.
                    first.aim_partner = event
                    first = None
                else:
                    first = event
            elif event.type != pg.KEYDOWN or event.key not in MODIFIER_KEYS:
                # Через другие события пару не переносим: между стрелками
                # могли отпустить первую, сдвинуть мышь или выстрелить.
                first = None
        return events

    def handle(self, event):
        """Выстрел игрока — единственное, что зависит от события.

        Пока держим кадр с решающим ходом, стрелять уже нельзя: партия
        решена, и лишний выстрел ушёл бы в счёт.
        """
        if self.over_at is not None:
            # Поле держим ради последнего хода, но смотреть на него силой не
            # заставляем: спустя полсекунды любое нажатие ведёт дальше
            if event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN) \
                    and pg.time.get_ticks() - self.over_at >= SKIP_AFTER:
                self.skipped = True
            return

        if event.type == pg.KEYDOWN:
            self.on_key(event)
            return

        # Отпустили Backspace — протяжка пометок с клавиатуры кончилась
        if event.type == pg.KEYUP and event.key == MARK_KEY:
            self.key_marking = None

        # Курсор по чужому полю — своё не для кликов. Ведём его вне
        # очереди хода: наводиться можно и пока стреляет бот. Мышь двинулась
        # — клавиатурный прицел уходит: подсветка за раз одна
        if event.type == pg.MOUSEMOTION:
            self.aim = None
            self.keep_marking()  # протяжка заканчивается вместе с прицелом
            self.all_sprites_2.update(self.board_bot, event, POINT)

            # Правую держат — пометка ложится на каждую клетку по пути. Не
            # держат, а протяжка не кончилась — отпустили её за окном
            if self.mouse_marking is not None:
                if getattr(event, "buttons", (0, 0, 0))[2]:
                    cell = self.enemy_cell(event.pos)
                    if cell is not None:
                        self.drag_mark(cell, self.mouse_marking)
                else:
                    self.mouse_marking = None

        # Правая кнопка по чужому полю — пометка, а не выстрел. Ставят её в
        # любой ход: думать над полем можно и пока стреляет бот
        if event.type == pg.MOUSEBUTTONDOWN and event.button == MARK_BUTTON:
            cell = self.enemy_cell(event.pos)
            if cell is not None:
                self.mouse_marking = self.toggle_mark(cell)
            return

        if event.type == pg.MOUSEBUTTONUP and event.button == MARK_BUTTON:
            self.mouse_marking = None
            return

        # Щёлкаем на выстрел, который прошёл. Нажатие не в свой ход или по
        # уже обстрелянной клетке ничего не делает — и звучать ему нечем:
        # щелчок означал бы, что что-то произошло.
        aimed = (event.type == pg.MOUSEBUTTONDOWN and event.button == 1
                 and self.layout_bot.rect.collidepoint(event.pos))
        before = len(self.battle.open_cell_player)

        if self.battle.turn % 2 == 0:
            afloat = self.battle.ship_cells_bot[:]
            hits = self.battle.hits_by_player
            self.all_sprites_2.update(self.board_bot, event)
            if self.battle.hits_by_player == 20:
                self.over_at = pg.time.get_ticks()

            # Выстрел прошёл — в счёт, и серия попаданий растёт или рвётся.
            # Меряем до кольца вокруг потопленного: его клетки не выстрелы
            fired = len(self.battle.open_cell_player) > before
            if fired:
                hit = self.battle.hits_by_player > hits
                self.shots += 1
                self.streak = self.streak + 1 if hit else 0
                self.best_streak = max(self.best_streak, self.streak)

            self.all_sprites_2.update(self.board, self.battle.sunk_around(), AROUND_ENEMY)
            sunk = next((len(ship) for ship in afloat if ship not in self.battle.ship_cells_bot), 0)
            if sunk:
                rumble(*RUMBLE_SANK)
            if fired:
                self.report_shot(hit, sunk)

        if aimed and len(self.battle.open_cell_player) > before:
            self.sound.play()

        if len(self.battle.open_cell_player) > before:
            self.auto_mark()

    def auto_mark(self):
        """Поставить точки по диагоналям от попаданий — на лёгких уровнях.

        Берём попадания по кораблям на плаву: вокруг потопленного игра уже
        ставит кольцо. Точка — обычная пометка: стрелять по ней можно, снять
        её — тоже, и снятую игра не ставит снова
        """
        if self.difficulty > AUTO_MARK_UP_TO:
            return

        state = self.battle
        afloat = {tuple(cell) for ship in state.ship_cells_bot for cell in ship}
        shot = set(state.open_cell_player)
        empty = set()
        for column, row in (cell for cell in shot if cell in afloat):
            for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                cell = (column + dx, row + dy)
                if 0 <= cell[0] <= 9 and 0 <= cell[1] <= 9 and cell not in shot:
                    empty.add(cell)

        if self.difficulty <= AUTO_FIT_UP_TO:
            empty |= self.no_room(shot, empty)

        for cell in empty:
            if cell not in self.marks and cell not in self.unmarked:
                self.marks.add(cell)
                self.auto_marks.add(cell)

    def no_room(self, shot, empty):
        """Клетки, куда не влезает ни один корабль на плаву.

        Корабль не лежит ни на промахе — и кольцо вокруг потопленного тоже
        промахи, — ни на клетке, заведомо пустой: наискосок от попадания
        корабля не бывает. Через попадания класть можно — там раненый и
        лежит. Найденная пустая клетка сама мешает соседям, поэтому ищем,
        пока находится.

        Ошибиться в сторону корабля это не может: клетки настоящего корабля
        не промахи и не диагонали, и его собственное положение проверку
        проходит всегда. Длины кораблей на плаву игроку известны —
        потопленные он видел
        """
        state = self.battle
        lengths = {len(ship) for ship in state.ship_cells_bot}
        if not lengths:
            return set()

        hits = {cell for cell in shot if self.board_bot[cell[1]][cell[0]] == 1}
        blocked = (shot - hits) | empty

        def room(column, row):
            """Влезает ли через эту клетку хоть один корабль на плаву"""
            for length in lengths:
                for dx, dy in ((1, 0), (0, 1)):
                    for back in range(length):
                        cells = [(column + dx * (i - back), row + dy * (i - back))
                                 for i in range(length)]
                        if all(0 <= x <= 9 and 0 <= y <= 9 and (x, y) not in blocked
                               for x, y in cells):
                            return True
            return False

        found = set()
        while True:
            fresh = {(column, row) for column in range(10) for row in range(10)
                     if (column, row) not in shot and (column, row) not in blocked
                     and not room(column, row)}
            if not fresh:
                return found
            found |= fresh
            blocked |= fresh

    def set_mark(self, cell, marking):
        """Поставить пометку игрока или снять любую.

        Поставленная игроком — его, даже там, где точку раньше ставила игра.
        Снятую игра больше не ставит
        """
        self.auto_marks.discard(cell)
        if marking:
            self.marks.add(cell)
            self.unmarked.discard(cell)
        else:
            self.marks.discard(cell)
            self.unmarked.add(cell)

    def on_key(self, event):
        """Стрелки водят прицел по чужому полю, Enter и пробел стреляют"""
        if event.key in AIM_KEYS:
            if getattr(event, "aim_used", False) and not getattr(event, "repeat", False):
                return

            if self.aim is None:
                # Прицел встаёт, а не шагает: первое нажатие показывает, где
                # он. Встаёт туда, где мышь, — если она над чужим полем
                self.aim = next((cell.pos for cell in self.all_sprites_2
                                 if cell.pointed), AIM_START)
                self.unpoint()
                self.sound.play()
                return

            partner = getattr(event, "aim_partner", None)
            mod = getattr(event, "mod", 0) | getattr(partner, "mod", 0)
            far = bool(mod & pg.KMOD_SHIFT)
            step, start = self.aim_chord(event)
            moved = self.aim_step(step, far, start)

            # На краю поля прицел стоит, и щёлкать нечему
            if moved != self.aim:
                self.aim = moved
                self.sound.play()
                self.keep_marking()

        elif event.key == pg.K_TAB and self.aim_helps():
            self.aim_wound(tab_step(event))
            self.keep_marking()

        elif event.key in SHOOT_KEYS and self.aim is not None:
            # Стреляем тем же путём, что и мышь, — нажатием в середину
            # клетки. Своего выстрела у клавиатуры нет: второй такой путь
            # разошёлся бы с первым — в звуке, в очереди хода, в отметках
            spot = self.layout_bot.cell_rect(*self.aim).center
            self.handle(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=spot))

        elif event.key == MARK_KEY and self.aim is not None \
                and not getattr(event, "repeat", False):
            self.key_marking = self.toggle_mark(self.aim)

    def keep_marking(self):
        """Прицел встал на новую клетку, а Backspace всё держат — пометить и
        её. Держат ли, спрашиваем устройство: отпускания может не прийти,
        если геймпад выдернули с зажатой Y"""
        if self.key_marking is None:
            return

        if self.aim is not None and key_held(MARK_KEY):
            self.drag_mark(self.aim, self.key_marking)
        else:
            self.key_marking = None

    def enemy_cell(self, spot):
        """Клетка чужого поля под этой точкой; None — мимо поля"""
        return next((one.pos for one in self.all_sprites_2
                     if one.rect.collidepoint(spot)), None)

    def drag_mark(self, cell, marking):
        """Пометка протягиванием: поставить или снять, как на первой клетке.

        Обстрелянную пропускаем, как и одиночная пометка. Молча: щёлкнула
        первая клетка, на нажатии, а щелчок на каждую следующую сливался в
        треск, стоило провести мышью по полю, — так же, как молчат повторы
        удержанной стрелки. Точки и так видно
        """
        if cell in self.battle.open_cell_player or (cell in self.marks) == marking:
            return

        self.set_mark(cell, marking)

    def aim_helps(self):
        """Помогает ли прицел: ниже «Сложного» — да"""
        return self.difficulty < AIM_HELP_BELOW

    def aim_chord(self, event):
        """Куда и откуда шагает прицел по этой стрелке.

        Держат поперечную — по диагонали: на бумаге к клетке наискосок
        тянутся так же часто, как вбок, а стрелками туда выходило два шага,
        и первый ниже «Сложного» улетал через обстрелянные клетки. Держат,
        а не нажали: стрелка приходит и с клавиатуры, и с WASD, и с
        крестовины, и со стика — спрашиваем устройства
        """
        dx, dy = AIM_KEYS[event.key]
        partner = getattr(event, "aim_partner", None)
        if partner is not None:
            # Для повтора вторая стрелка остаётся в очереди, но прицел уже
            # учёл её одним шагом, без промежуточной клетки для пометки.
            partner.aim_used = True
            self.chord = (None, None, 0)
            ax, ay = AIM_KEYS[partner.key]
            return (dx + ax, dy + ay), self.aim

        now, again = pg.time.get_ticks(), getattr(event, "repeat", False)
        across = next((key for key, (ax, _ay) in AIM_KEYS.items()
                       if (ax != 0) != (dx != 0) and key_held(key)), None)

        if across is None:
            if not again:
                self.chord = (event.key, self.aim, now)
            return (dx, dy), self.aim

        # Поперечную нажали только что, и она уже шагнула одна — диагональ
        # считаем от клетки до её шага. Потом — от того места, где прицел
        # стоит: держат одну и постукивают другой
        key, before, at = self.chord
        start = self.aim
        if key == across and not again and now - at <= CHORD_WAIT:
            start = before
        self.chord = (None, None, 0)

        ax, ay = AIM_KEYS[across]
        return (dx + ax, dy + ay), start

    def aim_step(self, step, far=False, start=None):
        """Куда шагнёт прицел по стрелке; с Shift — до упора.

        Пока прицел помогает, обстрелянные клетки он перешагивает: стрелять
        туда нельзя, а пометку там не ставят. Дальше в ту сторону нетронутых
        нет — стоит где стоял. До упора — это последняя клетка, куда он
        ступил бы: край поля или последняя нетронутая перед ним.

        start — откуда шагать, если не оттуда, где прицел сейчас
        """
        shot = set(self.battle.open_cell_player) if self.aim_helps() else set()
        column, row = start or self.aim
        landed = self.aim

        while True:
            column, row = column + step[0], row + step[1]
            if not (0 <= column <= 9 and 0 <= row <= 9):
                return landed

            if (column, row) not in shot:
                landed = (column, row)
                if not far:
                    return landed

    def aim_wound(self, step):
        """Перевести прицел на следующую клетку у раненого корабля; Shift+Tab
        — на предыдущую.

        Раненый — попадания по кораблю, ещё не потопленному: это видно и
        игроку. На лёгких уровнях клетки — только по линии, где корабль может
        продолжаться, на «Нормальном» — все вокруг. Пометки «здесь корабля
        нет» не берём: игрок их уже решил. Раненых нет — Tab молчит
        """
        state = self.battle
        afloat = {tuple(cell) for ship in state.ship_cells_bot for cell in ship}
        hits = [cell for cell in state.open_cell_player if cell in afloat]
        targets = [cell for cell in wound_targets(hits, set(state.open_cell_player),
                                                  self.difficulty <= AIM_LINE_UP_TO)
                   if cell not in self.marks]
        if not targets:
            return

        if self.aim in targets:
            target = targets[(targets.index(self.aim) + step) % len(targets)]
        else:
            # Прицел не у раненого — к ближайшей клетке от него, от мыши над
            # полем или от середины
            start = self.aim or next((cell.pos for cell in self.all_sprites_2
                                      if cell.pointed), AIM_START)
            target = min(targets, key=lambda cell: (math.dist(cell, start), cell[1], cell[0]))

        if target == self.aim:
            return  # клетка у раненого одна, и прицел уже на ней

        self.aim = target
        self.unpoint()
        self.sound.play()

    def toggle_mark(self, cell):
        """Поставить или снять пометку «здесь корабля нет» на чужом поле.

        Как точка на бумажном поле: кольцо вокруг потопленного игра ставит
        сама, а клетки по диагонали от раненого корабля на лёгких уровнях
        тоже ставит она, а выше — помнят в уме. Пометка
        ни на что не влияет — стрелять по ней можно. На обстрелянной клетке
        она ни к чему: там уже стоит отметка выстрела.

        Возвращает, что делает протяжка, начатая с этой клетки: ставит
        пометки — правда, снимает — ложь. С обстрелянной — ставит
        """
        if cell in self.battle.open_cell_player:
            return True

        self.set_mark(cell, cell not in self.marks)
        self.sound.play()
        return cell in self.marks

    def paint_marks(self):
        """Пометки — точкой поверх клеток и прицела. Свои — цвета надписей,
        поставленные игрой — синие.

        Синюю обводим цветом фона: на серой подсветке прицела синий
        средней яркости почти сливался бы с ней, а белая или чёрная точка
        игрока видна на ней и так
        """
        radius = max(3, self.cell // 8)
        auto = AUTO_MARK_ON_LIGHT if self.t[0] == (255, 255, 255) else AUTO_MARK_ON_DARK
        for cell in self.marks - set(self.battle.open_cell_player):
            centre = self.layout_bot.cell_rect(*cell).center
            if cell in self.auto_marks:
                pg.draw.circle(self.screen, self.t[0], centre, radius + 2)
                pg.draw.circle(self.screen, auto, centre, radius)
            else:
                pg.draw.circle(self.screen, self.t[1], centre, radius)

    def unpoint(self):
        """Снять серую подсветку мыши: прицел теперь клавиатурный"""
        for cell in self.all_sprites_2:
            cell.point((-1, -1))

    def paint_aim(self):
        """Наводка поверх клеток и отметок: прицел клавиатуры — на любой
        клетке, мышь — на обстрелянной. Нетронутую под мышью клетка заливает
        сама, а по отметке — только полупрозрачно, и это делаем здесь"""
        if self.aim is not None:
            if self.over_at is None:
                self.paint_target(self.aim)
            return

        shots = self.battle.open_cell_player
        pointed = next((cell.pos for cell in self.all_sprites_2
                        if cell.pointed and cell.pos in shots), None)
        if pointed is not None:
            self.paint_target(pointed)

    def paint_target(self, target):
        """Серая наводка на клетку: сплошная на нетронутой, по отметке —
        полупрозрачная"""
        # Заливаем картинку клетки, а не всю клетку: между клетками сетка
        cell = self.layout_bot.cell_rect(*target)
        spot = pg.Rect(cell.x + 1, cell.y + 1, cell.width - 1, cell.height - 1)

        if target in self.battle.open_cell_player:
            veil = pg.Surface(spot.size, pg.SRCALPHA)
            veil.fill((*CELL_POINTED, AIM_VEIL))
            self.screen.blit(veil, spot)
        else:
            self.screen.fill(CELL_POINTED, spot)

    def closes(self, event):
        """Уходят ли из боя этим событием.

        Esc и «назад» посреди партии переспрашивают: первое нажатие
        показывает надпись, уходит второе. Крестик уводит сразу — по нему не
        промахиваются. Пока ни одного выстрела не было, терять нечего, и
        переспрашивать незачем.

        После решающего выстрела не уходят вовсе: поле держится до экрана
        завершения — секунду, после поражения дольше, — и уход в это время
        терял исход партии, а с ним и опыт за победу. Esc в эту паузу
        доходит до handle и, как любое нажатие, её пропускает.
        """
        leaving = super().closes(event)
        if not leaving:
            return False

        if self.over_at is not None:
            return False

        shot = self.battle.open_cell_player or self.battle.open_cell_bot
        if self.quitting or not shot \
                or not (event.type == pg.KEYDOWN or self.backs(event)):
            return True

        self.quitting = AGAIN_WAIT
        self.sound.play()
        return False

    def move_lit(self, passed):
        """Крестик, кнопки, рамка хода — и отметки, которые ещё наплывают"""
        super().move_lit(passed)
        self.quitting = max(0, self.quitting - passed)

        active = self.active_board()
        self.turn_glow.step({board for board, one in (("свой", self.layout),
                                                      ("чужой", self.layout_bot))
                             if one is active}, passed)

        self.battle.popping = [mark for mark in self.battle.popping
                               if mark.move_mark(passed)]

        for side, ships in self.fleet_sides():
            alive = [one for group in fleet_tally([len(ship) for ship in ships])
                     for _length, one in group]
            for fill, one in zip(self.fleet_fill[side], alive):
                fill.step(1 if one else 0, passed)

        if self.shot_picture is not None:
            elapsed = self.shot_elapsed
            self.shot_elapsed += passed
            if self.shot_elapsed >= SHOT_TIME:
                self.shot_text = ""
                self.shot_picture = None
                self.shot_opacity.snap(0)
            elif moving() and self.shot_elapsed > SHOT_HOLD:
                self.shot_opacity.step(0, self.shot_elapsed - max(elapsed, SHOT_HOLD))
            elif not moving():
                self.shot_opacity.snap(1)

        # Проиграли — корабли противника проявляются, пока держим поле
        self.reveal.step(1 if self.lost() else 0, passed)

    def lost(self):
        """Партия решена не в пользу игрока: бот потопил весь его флот"""
        return self.over_at is not None and self.battle.hits_by_bot == 20

    def fleet_sides(self):
        """Чей флот под каким полем: своё и чужое — с кораблями на плаву"""
        return (("свой", self.battle.ship_cells_player),
                ("чужой", self.battle.ship_cells_bot))

    def paint_pops(self):
        """Наплывающие отметки — поверх всего, что на полях.

        Крупная отметка вылезает за свою клетку, и рисовать её надо после
        соседних: иначе они срезали бы ей края.

        Выключенные анимации гасит одно это место. Отметка бота рождается
        прямо в отрисовке, и запрети мы наплыв только там, где его заводят,
        она всё равно мигнула бы крупной ровно на один кадр — до того, как
        его успеют погасить.
        """
        if not moving():
            return

        for mark in self.battle.popping:
            if not mark.pop.at:
                continue  # эта отметка ещё ждёт своей очереди в волне

            grown = 1 + MARK_POP * mark.pop.at
            image = pg.transform.smoothscale(
                mark.image, (round(mark.rect.width * grown),
                             round(mark.rect.height * grown)))

            self.screen.blit(image, image.get_rect(center=mark.rect.center))

    def bot_turn(self):
        """Ход бота и переход к итогу — вне разбора событий.

        Раньше они стояли внутри, и без движений мыши игра просто замирала.
        Перед ходом смотрим, не решена ли уже партия.
        """
        state = self.battle

        # Паузу отсчитываем с того мига, как ход перешёл, а не с прошлого
        # выстрела бота. Пока игрок целился, она успевала выйти, и бот
        # отвечал в тот же кадр, в котором игрок промахнулся: ходили как
        # будто вдвоём разом. Своя серия попаданий у бота при этом идёт
        # по-прежнему — ход в ней не меняется
        if state.turn != self.last_turn:
            self.last_turn = state.turn
            self.last_shot = pg.time.get_ticks()

        # Под подсказкой по клавишам бот ждёт: игрок её читает, а не смотрит
        # на поле, и выстрелы за ней прошли бы мимо него. Пауза перед
        # выстрелом начнётся заново, когда подсказку уберут
        if help_shown():
            self.last_shot = pg.time.get_ticks()
            return

        if self.over_at is None and state.turn % 2 == 1 and (
                pg.time.get_ticks() - self.last_shot >= BOT_SHOT_DELAY):
            shot = self.bot.shoot(state.open_cell_bot)
            if shot is not None:
                self.bot_last = tuple(shot)
                hits, afloat = state.hits_by_bot, len(state.ship_cells_player)
                self.all_sprites_1.update(self.board, shot, BOT_SHOT)
                if state.hits_by_bot == 20:
                    self.over_at = pg.time.get_ticks()
                self.all_sprites_1.update(self.board, state.sunk_around(1), AROUND_OWN)

                # Потопленный вычёркивается из списка — по нему и узнаём
                if len(state.ship_cells_player) < afloat:
                    rumble(*RUMBLE_SUNK)
                elif state.hits_by_bot > hits:
                    rumble(*RUMBLE_HIT)
            self.last_shot = pg.time.get_ticks()

        if self.over_at is None:
            return

        # Последний выстрел дорисовываем и держим кадр секунду. Раньше экран
        # завершения открывался тем же кадром, в котором отметка только
        # появилась, — до отрисовки поля, — и решающий ход игрок не видел
        # вовсе: экран сменялся будто на пустом месте.
        pause = LOSS_PAUSE if state.hits_by_bot == 20 else GAME_OVER_PAUSE
        if pg.time.get_ticks() - self.over_at < pause and not self.skipped:
            return

        self.finish_battle()

    def on_quit(self):
        if self.over_at is not None:
            self.finish_battle(show_result=False)

    def finish_battle(self, show_result=True):
        # Закрыть окно можно и в паузе, пока экран итога ещё не открыт.
        # Отмечаем попытку до записи: при отказе часть итога уже могла сохраниться.
        if self.finished:
            return

        self.finished = True
        state = self.battle
        win = state.hits_by_player == 20
        if self.xp == "Farm":
            self.xp = state.hits_by_player * FARM_XP[self.difficulty]
            win = None
        elif not win:
            self.xp = 0

        summary = (self.shots, state.hits_by_player, self.best_streak)
        path_statistic = os.path.join(self.path, "statistic.json")
        saved_result = save_battle_result(path_statistic, win, self.xp, self.difficulty,
                                          self.mission, self.trophy, summary)
        if not show_result:
            return

        over = GameOver(self.screen, self.fps, self.path, win, state.hits_by_player,
                        self.xp, self.difficulty, mission=self.mission, summary=summary,
                        own_decks=20 - state.hits_by_bot, saved_result=saved_result)
        self.ending = over.outcome

        self.close(over)

    def paint(self):
        """Оба поля со всем, что на них стоит"""
        self.screen.fill(self.t[0])

        self.bot_turn()
        if self.done:
            return  # партия кончилась, рисовать поверх экрана завершения нечего

        self.map_draw()

        self.all_sprites_1.draw(self.screen)
        self.all_sprites_2.draw(self.screen)
        self.sprites.draw(self.screen)
        self.ships.draw(self.screen)
        self.battle.bot_hit_group.draw(self.screen)
        self.paint_pops()
        self.paint_aim()
        self.paint_marks()
        self.paint_bot_last()
        self.paint_fleets()
        self.paint_reveal()

        if self.quitting:
            self.paint_leave_hint()

    def paint_reveal(self):
        """Корабли противника, которые так и не нашли, — после поражения.

        Контуром вокруг всего корабля, как свои — одним телом, и заливкой
        цвета надписей по палубам, которые так и не нашли. Подбитые палубы
        не заливаем: их красный крест остаётся виден как есть
        """
        if not self.reveal.at:
            return

        colour = self.t[1][:3]
        shot = set(self.battle.open_cell_player)
        fill = (*colour, round(REVEAL_ALPHA * self.reveal.at))
        for ship in self.battle.ship_cells_bot:
            body = None
            for column, row in ship:
                cell = self.layout_bot.cell_rect(column, row)
                body = cell if body is None else body.union(cell)

            plate = pg.Surface(body.size, pg.SRCALPHA)
            for column, row in ship:
                if (column, row) not in shot:
                    deck = self.layout_bot.cell_rect(column, row).move(-body.x, -body.y)
                    plate.fill(fill, deck)
            pg.draw.rect(plate, (*colour, round(255 * self.reveal.at)),
                         plate.get_rect(), max(3, self.cell // 12))
            self.screen.blit(plate, body)

    def paint_bot_last(self):
        """Рамка на последнем выстреле бота — до следующего его выстрела.

        Цвета надписей: жёлтый на поле значит наведение, красный — попадание
        и на красном кресте пропал бы, зелёный — корабль. Чёрная или белая
        рамка видна и на пустой клетке, и на корабле, и на отметке
        """
        if self.bot_last is None or not self.aim_helps():
            return  # на «Сложном» и выше игрок следит за полем сам

        rect = self.layout.cell_rect(*self.bot_last)
        pg.draw.rect(self.screen, self.t[1], rect, max(2, self.cell // 14))

    def fleet_rects(self, layout, afloat):
        """Силуэты флота под этим полем: (место, на плаву ли) на корабль.

        Ряд стоит по середине поля и по середине полосы под ним: от низа
        поля до низа холста. Отдельно от рисования — его меряют проверки
        """
        deck = max(4, round(self.cell * FLEET_DECK))
        gap, group_gap = round(deck * FLEET_GAP), round(deck * FLEET_GROUP_GAP)
        tally = fleet_tally(afloat)

        width = (sum(length * deck for group in tally for length, _alive in group)
                 + sum(gap * (len(group) - 1) for group in tally)
                 + group_gap * (len(tally) - 1))
        x = layout.rect.centerx - width // 2
        y = (layout.rect.bottom + self.height) // 2 - deck // 2

        rects = []
        for index, group in enumerate(tally):
            if index:
                x += group_gap - gap
            for length, alive in group:
                rects.append((pg.Rect(x, y, length * deck, deck), alive))
                x += length * deck + gap

        return rects

    def paint_fleets(self):
        """Что на плаву у обоих: свой флот — зелёным, как сами корабли,
        флот противника — цветом надписей. Потопленный — одним контуром.

        Какие корабли противника потоплены, игрок и так видел: это память,
        которую на бумаге ведут сбоку от поля. Ведёт её игра — как и прочая
        помощь, ниже «Сложного»; свой ряд — по тому же правилу, иначе под
        одним полем ряд был бы, а под другим нет
        """
        if not self.aim_helps():
            return

        # Контур есть у всех; заливка поверх — насколько корабль ещё на плаву:
        # потопленный не гаснет разом, а уходит к контуру
        looks = {"свой": (self.layout, self.battle.green), "чужой": (self.layout_bot, self.t[1])}
        for side, ships in self.fleet_sides():
            layout, colour = looks[side]
            rects = self.fleet_rects(layout, [len(ship) for ship in ships])
            for (rect, _alive), fill in zip(rects, self.fleet_fill[side]):
                pg.draw.rect(self.screen, colour, rect, max(1, rect.height // 6))
                if fill.at >= 1:
                    pg.draw.rect(self.screen, colour, rect)
                elif fill.at > 0:
                    body = pg.Surface(rect.size, pg.SRCALPHA)
                    body.fill((*colour[:3], round(255 * fill.at)))
                    self.screen.blit(body, rect)

    def paint_leave_hint(self):
        """Надпись «нажми Esc ещё раз» — внизу, под полями, поверх черты
        между ними: подложка цвета фона эту черту и перекрывает"""
        text = self.font.render(LEAVE_HINT.format(back_key()), True, self.t[1])
        spot = text.get_rect(center=(self.width // 2,
                                     (self.layout.rect.bottom + self.height) // 2))
        plate = spot.inflate(24, 0)
        plate.height = self.height - plate.top  # до низа: черта ниже не торчит
        pg.draw.rect(self.screen, self.t[0], plate)
        self.screen.blit(text, spot)

    def active_board(self):
        """Поле, по которому сейчас ходят; None — ходить больше некому.

        Свой ход — стреляют по чужому полю, ход бота — по своему. В паузу
        после решающего выстрела рамки нет: ходов больше не будет.
        """
        if self.over_at is not None:
            return None

        return self.layout_bot if self.battle.turn % 2 == 0 else self.layout

    def map_draw(self):
        """Оба поля, подписи и разделитель"""
        pg.draw.line(self.screen, self.t[1], (self.width // 2, 0),
                     (self.width // 2, self.height), 4)

        active = self.active_board()

        for layout, caption, side in ((self.layout, self.name, "свой"),
                                      (self.layout_bot, "Противник", "чужой")):
            layout.draw(self.screen, self.t[1], self.font)
            layout.draw_frame(self.screen, TURN_COLOR, self.turn_glow.share(side))

            # Подпись по центру своего поля и выше подписей столбцов
            text = self.title_font.render(caption, True, self.t[1])
            self.screen.blit(text, text.get_rect(
                center=(layout.rect.centerx, self.title_height // 2)))

        if self.shot_picture is not None:
            self.shot_picture.set_alpha(round(255 * self.shot_opacity.at))
            self.screen.blit(self.shot_picture,
                             self.shot_picture.get_rect(center=self.shot_center))

    def add_cell(self):

        for layout, group in ((self.layout, self.all_sprites_1),
                              (self.layout_bot, self.all_sprites_2)):
            for i in range(10):
                for g in range(10):
                    cell = layout.cell_rect(i, g)
                    Cell(self.battle, (i, g), self.cell, cell.x, cell.y,
                         self.t[0], group)


#: Окно с текстом задания вырезано прямо в картинке приборной панели, а
#: картинка тянется за шириной экрана. Поэтому храним доли её сторон:
#: рамка едет вместе с картинкой, и текст должен ехать за рамкой.
#: Где на приборной панели лежит поле для текста задания — долями самой
#: картинки. Замерено по ней: центральное тёмное поле mat_new.png. Оно по
#: центру, поэтому при обрезке под любую пропорцию остаётся на виду.
#:
#: Поле на картинке — не прямоугольник, а восьмиугольник: сверху оно
#: 468..1200, посередине расходится до 419..1262, снизу опять сходится.
#: Границы обошли по пикселям, строка за строкой, и взяли самое узкое место —
#: на глаз выходило по бокам на четыре десятка пикселей шире, и текст верхних
#: строк ложился на скошенный угол.
MISSION_WINDOW = (470 / 1672, 1199 / 1672, 168 / 941, 750 / 941)

def mission_panel():
    """Картинка приборной панели"""
    return load_image(MISSION_PANEL)


def mission_window(size):
    """Поле для текста задания на экране заданного размера.

    Считается по самой панели и тому же обрезанию, что и она: поле нарисовано
    в картинке, и разойтись им нельзя. У прежней панели оно было прижато к
    левому краю и при обрезке уезжало за экран; у нынешней лежит по центру,
    поэтому переживает любую пропорцию.
    """
    left, right, top, bottom = MISSION_WINDOW
    panel = mission_panel()

    scale, offset_x, offset_y = cover_geometry(panel.get_size(), size)
    width, height = panel.get_width() * scale, panel.get_height() * scale

    window = pg.Rect(round(width * left) - offset_x, round(height * top) - offset_y,
                     round(width * (right - left)), round(height * (bottom - top)))

    # Растянутое до 32:9 окно обрезает панель так, что поле целиком уходит за
    # верх и низ экрана. Оставляем видимую часть: текст в ней всё же читается,
    # а без обрезки он рисовался бы там, где экрана нет.
    return window.clip(pg.Rect(0, 0, *size))


#: Отступ текста от рамки окна задания — долей его ширины, а не числом.
#: Числом он не поспевал за окном: на 1366 это была почти сотая ширины, на
#: 2560 — половина сотой, и текст ложился впритык к рамке, а местами за неё.
MISSION_PAD_RATIO = 0.02

#: Сбоку отступ шире: углы поля на панели срезаны наискось, и строка, дотянув
#: до самого края, заходила на срез.
MISSION_SIDE_RATIO = 0.035


def mission_pad(size):
    """Безопасная зона сверху и снизу — от рамки окна задания до текста"""
    return round(mission_window(size).width * MISSION_PAD_RATIO)


def mission_side(size):
    """Безопасная зона по бокам окна задания"""
    return round(mission_window(size).width * MISSION_SIDE_RATIO)


#: Приборная панель экрана заданий. Одна картинка на все размеры: она
#: обрезается, как обычный фон, а поле для текста нарисовано в ней самой.
MISSION_PANEL = "mat_new.png"

#: Зазор между кнопками под панелью
BUTTON_GAP = 20

#: Кегль названия задания. Текст начинается ровно под ним, и прокрутка
#: обрезается по той же черте — держим в одном месте, чтобы они не разошлись.
MISSION_TITLE = 50

#: Цвета кнопок задания и ширина каждой, когда их две: сняты с картинок,
#: которые они заменили
PLAY_COLOR = (255, 255, 255)

#: Цвет рассказа задания: серый, чтобы название над ним читалось
#: заголовком, а не первой строкой
STORY_TEXT = (192, 192, 192)
SURRENDER_COLOR = (255, 0, 0)
CHOICE_WIDTH = 150

#: Плашка со сложностью и наградой. Размер и кегль постоянные: кнопки рядом
#: с холстом не растут, а растущая плашка оказывалась заметно крупнее
#: кнопки «Играть».
INFO_SIZE = (310, 60)
INFO_TEXT = 25

#: Кнопка на концовке сюжета: ведёт на экран разработчиков — тот же, что
#: открывается из настроек
DEVELOPERS = "Разработчики"

#: Плашка лежит на самой панели, а та в этом месте почти чёрная. При
#: половинной прозрачности подложка на ней пропадала — берём почти
#: непрозрачную.
INFO_COLOR = (0, 0, 0, 200)


class Play(Screen):
    """Игра по сюжету"""

    STICK_SCROLLS = True

    KEYS_HELP = (("Вверх, вниз, PgUp, PgDn", "листать задание"),
                 ("Влево, вправо", "выбрать «Играть» или «Сдаться»"),
                 ("Enter", "нажать выбранную кнопку"))

    def key_help(self):
        """На концовке выбирать не из чего: одна кнопка — «Разработчики»"""
        rows = super().key_help()
        if getattr(self, "mode", None) == "text":
            rows = [row for row in rows if not row[0].startswith("Влево")]
            rows = [("Enter", "открыть «Разработчики»") if keys == "Enter" else (keys, what)
                    for keys, what in rows]
        return rows

    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path):
        path_config = os.path.join(path, "config.json")

        #: Показываемое место текста: догоняет выбранную строку, пока та
        #: стоит целой. Едет только рисунок.
        self.glide = Glide()

        self.path_statistic = os.path.join(path, "statistic.json")

        self.scrollbar = Scrollbar()

        super().__init__(screen, fps)

    def surrender_mission(self, sound=True):
        """Действие "Сдаться".

        Имя не surrender: так называется спрайт кнопки. Молча — когда
        подтверждение уже прозвучало на нажатии этой кнопки.
        """
        if sound:
            play_sound(self.enter)

        if save_change(set_statistic, self.path_statistic, "8b", key="mission", add=False):
            return "replay"

    def info_texts(self, mission_file):
        """Заголовок экрана и сведения о задании под панелью"""
        plate = self.info_rect
        left = plate.x + 15
        column = plate.x + 125

        return [["Задания", (255, 255, 255), 50, 50, 50, 1],
                ["Сложность:", (255, 255, 255), left, plate.y + 5, INFO_TEXT, 1],
                [*DIFFICULTIES[int(get_values(mission_file, "difficulty")[0])],
                 column, plate.y + 5, INFO_TEXT, 1],
                ["Награда:", (255, 255, 255), left, plate.y + 30, INFO_TEXT, 1],
                [f"{get_values(mission_file, 'reward')[0]} XP", (255, 255, 255),
                 column, plate.y + 30, INFO_TEXT, 1]]

    def build(self):
        """Приборная панель, кнопки и перенос текста задания по ширине"""
        mission_file = os.path.join(
            os.path.join("data", "missions"),
            "mission_" + get_values(self.path_statistic, "mission")[0] + ".json")

        # Экран живёт весь заход в сюжет: с расстановки и из боя крестик
        # возвращает сюда. Прокрутка привязана к тексту, поэтому со сменой
        # миссии её начинаем сначала — иначе слово из прошлого рассказа
        # завело бы в середину нового.
        if mission_file != getattr(self, "mission_file", None):
            self.mission_file, self.anchor = mission_file, 0

        # Приборная панель тянется во всю ширину — иначе по краям чёрные поля
        self.mat = cover_surface(mission_panel(), self.size)

        # Набор кнопок зависит от режима, а режим меняется вместе с миссией:
        # сдавшись в восьмой, игрок попадает на 8b, где кнопок нет вовсе.
        # Пересобираем их по режиму, а не единожды за жизнь экрана.
        mode = get_values(self.mission_file, "mode")[0]
        if mode != getattr(self, "mode", None):
            self.mode = mode
            self.add_buttons()

        # Поле панели считаем до кнопок: они встают под ним, и без него
        # расставлять их не от чего
        self.window = mission_window(self.size)
        self.pad = mission_pad(self.size)
        self.side = mission_side(self.size)

        # Текст начинается под названием, внутри поля панели. Раньше начало
        # отсчитывалось от холста, и с полем оно сходилось только на тех двух
        # высотах, под которые подбирали.
        self.title_font = get_font(self.font_1, MISSION_TITLE)
        self.top = self.window.y + self.pad + self.title_font.get_height()

        # Сведения и кнопки — одной строкой под полем панели, по середине
        # холста. В столбик они не годятся: на 2560x1080 панель обрезается
        # сверху и снизу, под полем остаётся полторы сотни пикселей, и нижняя
        # кнопка уходила за край экрана.
        # На концовке сведений нет — боя там нет, — и кнопка стоит одна по
        # середине, а не справа от пустого места под сведения
        buttons = self.choices()
        widths = [button.rect.width for button in buttons]
        info = (0, 0) if self.mode == "text" else INFO_SIZE

        # Зазоры — между соседями в ряду: сведения тоже сосед, если они есть
        gaps = len(buttons) if info[0] else len(buttons) - 1
        row = pg.Rect(0, 0, info[0] + sum(widths) + BUTTON_GAP * gaps,
                      max([info[1]] + [button.rect.height for button in buttons]))
        row.midtop = (self.size[0] // 2, self.window.bottom + BUTTON_GAP)
        row.bottom = min(row.bottom, self.size[1] - BUTTON_GAP)

        self.info_rect = pg.Rect(0, 0, *INFO_SIZE)
        self.info_rect.midleft = (row.x, row.centery)

        x = row.x + (info[0] + BUTTON_GAP if info[0] else 0)
        for button in buttons:
            button.place(x, row.centery - button.rect.height // 2)
            x += button.rect.width + BUTTON_GAP

        self.info = self.info_texts(self.mission_file)

        # Название читаем здесь, а не в отрисовке: пока оно бралось из файла
        # миссии на каждом кадре, экран задания открывал json шестьдесят раз
        # в секунду
        self.name = get_values(self.mission_file, "name")[0]

        self.wrap()

        # Место текста ведёт переезд, а он после пересборки стоит на строке:
        # другая ширина разложит текст иначе, доезжать неоткуда
        self.offset = self.top - self.glide.at * self.size_text

        # Полоса прокрутки в правом поле окна задания. Место под неё в строке
        # отводится всегда, а показывается она, только когда текст не
        # помещается: иначе перенос зависел бы от того, нужна ли полоса, а
        # нужна она — от переноса.
        width = scroll_width(self.size[1])
        self.scrollbar.place(self.window.right - self.side - width, self.top,
                             self.window.bottom - self.pad, width)

        # На каком слове стоял читатель. Номер строки для этого не годится:
        # другая ширина окна разложит текст на другое число строк, и та же
        # третья строка окажется совсем в другом месте рассказа.
        self.scroll_to(getattr(self, "anchor", 0))

    def add_buttons(self):
        """Кнопки задания: их набор зависит от режима миссии.

        Заводятся заново на каждую сборку: экран переживает смену миссии, а
        вместе с ней меняется и набор кнопок.
        """
        self.play = self.surrender = self.developers = None

        # С тенью: кнопки лежат на приборной панели — та пёстрая, и своей
        # тёмной подложки под кнопкой хватает не везде
        if self.mode == "text":
            # Концовка: история договорена, дальше — кто её делал. Прежде
            # кнопок здесь не было вовсе, и с концовки уходили крестиком
            self.developers = Button(DEVELOPERS, PLAY_COLOR, width=None, shadow=True)

        elif self.mode == "normal":
            self.play = Button("Играть", PLAY_COLOR, shadow=True)

        elif self.mode == "choice":
            # Вдвоём во всю ширину они не встали бы: миссия с выбором даёт
            # обеим по узкой кнопке
            self.surrender = Button("Сдаться", SURRENDER_COLOR, width=CHOICE_WIDTH,
                                    shadow=True)
            self.play = Button("Играть", PLAY_COLOR, width=CHOICE_WIDTH, shadow=True)

        #: Кнопка, которую нажмёт Enter, — подсвечена. Стоит на «Играть»:
        #: сдача в восьмой миссии необратима, и оказаться на ней можно только
        #: нарочно — стрелкой или мышью
        self.cursor = len(self.choices()) - 1

    def choices(self):
        """Кнопки слева направо: «Сдаться», если она есть, и «Играть» — или,
        на концовке, одна «Разработчики».

        Не row: так зовётся первая видимая строка текста"""
        return [button for button in (self.surrender, self.play, self.developers)
                if button is not None]

    def press(self, index, sound=True):
        """Нажать кнопку под этим номером. Молча — когда подтверждение уже
        прозвучало на нажатии мыши"""
        button = self.choices()[index]
        if button is self.surrender:
            # Сдача не записалась — остаёмся на задании: закрытый без исхода
            # экран цикл принял бы за крестик и увёл в главное меню
            outcome = self.surrender_mission(sound)
            if outcome is not None:
                self.close(outcome)
            return

        if button is self.developers:
            if sound:
                play_sound(self.enter)
            self.close("developers")
            return

        if sound:
            play_sound(self.enter)
        self.close(self.reward())

    def wrap(self):
        """Разбить текст задания на строки по ширине окна.

        Раньше это считалось заново на каждом кадре. Перенос зависит только
        от ширины, поэтому считаем при пересборке.
        """
        mission = get_values(self.mission_file, "mission")[0]

        # Текст задания переносится по ширине окна, а не по числу букв:
        # ширина окна зависит от ширины экрана, и на узком строки
        # уезжали под приборную панель
        self.size_text = tuned(self.size[1], 22, 30)
        self.font = get_font(self.font_2, self.size_text)
        # Полторы ширины полосы прокрутки — сама полоса и зазор до текста.
        # Отводим их всегда, даже когда полосы нет: иначе на грани, где текст
        # почти помещается, её появление сужало бы строку, от чего строк
        # становилось больше — и полоса оказывалась нужна ещё сильнее.
        # Ширина колонки: по ней текст переносится, по ней же строки
        # разгоняются по ширине
        # Место под полосу прокрутки отводим с обеих сторон, а не только
        # справа. Отведённое с одной стороны, оно делало поля от рамки до
        # текста разными: слева 21 пиксель, справа 48 — и колонка сидела в
        # доске не по центру, хотя сама доска стоит ровно посередине.
        reserve = round(scroll_width(self.size[1]) * 1.5)
        self.column = self.window.width - 2 * self.side - 2 * reserve

        #: Левый край текста: от него же считается и середина колонки
        self.text_left = self.window.x + self.side + reserve
        limit = self.column

        # Абзацы разделены переводом строки прямо в файле миссии. Прежде
        # текст рвался на слова целиком — `split()` съедает любые пробелы, и
        # перевод строки среди них, — а разрыв искали как буквальное \\n
        # внутри слова: так писали текст когда-то, сейчас там настоящий
        # перевод. Разрыва не находилось никогда, и задание вроде
        # «Научитесь играть в морской бой» шло сплошняком за последней
        # фразой рассказа. Разбираем по строкам файла, как это делает
        # обучение.
        self.glide.snap(self.row if hasattr(self, "row") else 0)
        self.wrapped, self.starts, self.tails = wrap_paragraphs(
            mission.split("\n"), self.font, limit)

        # Сколько строк помещается в окно — от этого зависит прокрутка
        self.lines = max(
            1, (self.window.bottom - self.pad - self.top) // self.size_text)

    def scroll_to(self, word):
        """Показать текст, начиная со строки, в которую попало это слово.

        Слово запоминаем как есть, а не пересчитываем из начала найденной
        строки: строка почти всегда начинается раньше, и от пересчёта
        прокрутка отползала бы к началу с каждым изменением размера.

        Дальше последней страницы не уводим: иначе после растягивания окна
        текста стало бы видно больше, а прокрутка стояла бы на прежнем месте
        и внизу зияла бы пустота.
        """
        row = 0
        while row + 1 < len(self.starts) and self.starts[row + 1] <= word:
            row += 1

        self.show_row(row)
        self.anchor = word

    def repeat_spots(self):
        """Галочки полосы прокрутки: зажатая листает, пока её держат"""
        return self.scrollbar.up, self.scrollbar.down

    def move_lit(self, passed):
        """Подвинуть текст к выбранной строке — раз в кадр"""
        super().move_lit(passed)

        self.glide.step(self.row, passed)
        self.scrollbar.move(passed)
        self.offset = self.top - self.glide.at * self.size_text
        self.scrollbar.follow(self.row, len(self.wrapped), self.lines,
                              shown=self.glide.at)

    def show_row(self, row):
        """Поставить эту строку первой видимой, не выходя за края текста"""
        self.row = min(max(row, 0), max(0, len(self.wrapped) - self.lines))
        self.anchor = self.starts[self.row]

        # Ни место текста, ни ползунок отсюда не двигаем: их ведёт переезд, и
        # новую строку они догонят сами. Запиши мы сюда доехавшее положение —
        # на этом кадре показалась бы цель, а на следующем всё вернулось бы в
        # путь; это и читается как рывок.
        self.scrollbar.follow(self.row, len(self.wrapped), self.lines,
                              shown=self.glide.at)

    def scroll(self, step):
        """Прокрутить текст задания на строку"""
        self.show_row(self.row + step)

    def step(self, row):
        """Перейти на эту строку и щёлкнуть, если сдвинулись.

        Молча щёлкать в конце текста нельзя: звук означает, что что-то
        произошло, а на упоре не происходит ничего.
        """
        was = self.row
        self.show_row(row)

        if self.row != was:
            self.sound.play()

    def reward(self):
        """Награда и сложность миссии — с чем уходим в бой"""
        return tuple(map(int, get_values(self.mission_file, "reward", "difficulty")))

    def handle(self, event):
        """Кнопки миссии и прокрутка текста"""
        # Кнопки срабатывают по отпусканию, полоса прокрутки — по нажатию:
        # за ползунок берутся, чтобы вести, а не чтобы отпустить
        if event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            if event.type == pg.MOUSEBUTTONUP and event.button == 1:
                self.scrollbar.release()

            if event.button == 1:
                pressed = next((index for index, button in enumerate(self.choices())
                                if self.clicked(event, button, sound=self.enter)), None)
                if pressed is not None:
                    self.press(pressed, sound=False)

                elif event.type == pg.MOUSEBUTTONDOWN:
                    row = self.scrollbar.press(event.pos)
                    if row is not None:
                        # Взявшись за ползунок, никуда не едем — но щёлкаем:
                        # игрок должен слышать, что взялся
                        self.sound.play() if row == self.row else self.step(row)

            # Колесо не щёлкает: щелчок на каждый зубец превратился бы в
            # треск, а прокрутку колесом и так видно по ползунку
            elif event.type == pg.MOUSEBUTTONDOWN and event.button in (4, 5):
                self.scroll(-1 if event.button == 4 else 1)

        elif event.type == pg.MOUSEMOTION:
            # Курсор идёт за мышью, как на экране завершения: при выборе
            # подсвечена всегда та кнопка, которую нажмёт Enter
            for index, button in enumerate(self.choices()):
                button.track(event.pos)
                if button.hover:
                    self.cursor = index

            self.scrollbar.point(event.pos)

            row = self.scrollbar.drag(event.pos[1])
            if row is not None:
                self.show_row(row)

        elif event.type == pg.KEYDOWN:
            # Стрелки вбок ходят по кнопкам, Enter жмёт подсвеченную. Прежде
            # «Сдаться» висела на Backspace: одно нажатие без вопроса
            # необратимо уводило сюжет в другую ветку, а на расстановке
            # Backspace значит «отменить»
            if event.key in (pg.K_LEFT, pg.K_RIGHT) and self.choices():
                moved = min(max(self.cursor + (1 if event.key == pg.K_RIGHT else -1), 0),
                            len(self.choices()) - 1)
                if moved != self.cursor:
                    self.sound.play()
                    self.cursor = moved

            elif event.key == pg.K_RETURN and self.choices():
                self.press(self.cursor)

            else:
                row = scrolled_row(event.key, self.row, self.scrollbar)
                if row is not None:
                    self.step(row)

    def paint(self):
        """Меню игры"""
        self.screen.fill((0, 0, 0))
        self.screen.blit(self.mat, (0, 0))

        # Рисуем только то, что помещается в окно. Раньше строки клались все
        # подряд, и нижняя обрезалась рамкой пополам: за краем окна их просто
        # закрывала приборная панель, а на границе — нет.
        # Верхняя граница — та же, с которой начинается текст: под названием.
        # Пока здесь резервировалась одна строка текста, а название набрано
        # вдвое крупнее, прокрученные строки уезжали под него.
        bottom = self.window.bottom - self.pad

        # Текст едет плавно: строки сверху и снизу видны наполовину, поэтому
        # рисуем всё, что задевает окно, и обрезаем по нему. Прежде строка
        # рисовалась, только если помещалась целиком, — на переезде половинки
        # просто пропадали бы.
        # Обрезаем ровно по видимым строкам, а не по всему окну: внизу
        # остаётся немного пустоты, и половинка следующей строки выглядывала
        # бы в неё, стоя на месте
        self.screen.set_clip(pg.Rect(0, self.top, self.size[0],
                                     self.lines * self.size_text))

        y = self.offset
        # Строки выключены по ширине: правый край ровный, как левый.
        # Последнюю строку абзаца не разгоняют — в ней остаётся сколько
        # осталось, иначе хвост из пары слов растянулся бы во всю колонку.
        for line, tail in zip(self.wrapped, self.tails):
            if y + self.size_text > self.top and y < bottom:
                picture = laid_out(self.font, line, self.column, STORY_TEXT, tail)
                self.screen.blit(picture, (self.text_left, y))
            y += self.size_text

        self.screen.set_clip(None)

        if self.scrollbar.needed():
            self.scrollbar.paint(self.screen)

        # Приборная панель пёстрая, и кнопки на ней терялись: под каждую
        # кладём тёмную подложку. Крестик носит свою с собой
        for sprite in self.choices():
            draw_panel(self.screen, sprite.rect.inflate(24, 24), radius=12)

        self.sprites.draw(self.screen)

        # При выборе кнопка под курсором подсвечена — иначе с клавиатуры не
        # видно, куда нажмёт Enter. Одна «Играть» подсвечивается под мышью,
        # как любая кнопка: Enter жмёт её и так, а горящая постоянно, она
        # перестала бы отзываться на указатель
        choices = self.choices()
        for index, button in enumerate(choices):
            if len(choices) > 1:
                button.hover = index == self.cursor
            button.paint(self.screen)

        if self.mode != "text":
            draw_panel(self.screen, self.info_rect, INFO_COLOR, radius=12)

            for j in self.info:
                put_text(self.screen, j, self.info_rect)

        # Название миссии стоит по середине окна, а не жмётся к левому краю:
        # сам текст под ним выключен по левому краю, и заголовок над ним
        # читался началом первой строки. Тень ему не нужна — под окном лежит
        # тёмная накладка приборной панели.
        blit_text(self.screen, self.title_font, self.name,
                  (self.text_left + self.column // 2,
                   self.window.y + self.pad),
                  anchor="midtop", shadow=False)
