"""Всё, что нажимается, отзывается на указатель.

Правило простое: если по месту можно щёлкнуть, оно обязано меняться, когда
на нём стоит мышь. Иначе игрок не знает, что там что-то есть — так и жили
полосы прокрутки, вкладки настроек, значки ссылок в титрах, значок титула в
углу меню и плашка с наградой: все пять нажимались молча.

Меряем кадром, а не полями объектов: подсветка бывает и цветом буквы, и
подложкой, и рамкой, и полем в чужом виджете, а условие у всех одно — на
экране что-то изменилось.

**Пара к месту важна.** Кнопки гаснут, когда мышь ушла, — им парой идёт
пустой угол. А карточки и строки держат курсор: он не гаснет, а переезжает,
и сравнение с пустым углом соврало бы «не откликается» на работающем
курсоре. Им парой идёт соседняя карточка.

Крестик подсвечивает не `handle`, а кадровый цикл каркаса, — зовём и его,
иначе выйдет тот же обман.
"""
import hashlib
import os
import random
import sqlite3
import sys

from harness import Done, Ticking, hottest, report, resize, set_events, start

import pygame

from data.python import notify, window

#: Холст, на котором меряем
SIZE = (1366, 768)

#: Пустой угол: там нет ничего нажимаемого
AWAY = (5, 5)

#: Сколько кадров дать экрану успокоиться, прежде чем мерить. Экраны,
#: которые крутят свой цикл, первые кадры дособираются, и они отличаются
#: друг от друга без всякой мыши.
SETTLE = 6

# Титул надет — иначе в углу меню нечего подсвечивать
path, canvas = start({"XP": 4200, "games": 30, "victories": 18, "defeats": 12,
                      "mission": "5", "title": "1"})

from data.python.achievements import Achievements, Titles
from data.python.menu import Instruction, Statistic
from data.python.play import Play
from data.python.saves import set_values
from data.python.settings import Settings, About
from data.python.draw import Button, BUTTON_BORDER, HIGHLIGHT
from harness import make_menu

resize(*SIZE)
problems = []


def digest(area=None):
    """Хеш холста или его куска.

    Кусок нужен там, где экран живёт сам по себе: на завершении партии идут
    часы, и два любых кадра отличаются без всякой мыши. Считая весь холст,
    проверка говорила «откликается» на чём угодно — в том числе на нарочно
    погашенной подсветке.
    """
    view = canvas.subsurface(area or (0, 0, *SIZE))

    return hashlib.sha256(pygame.image.tobytes(view, "RGB")).hexdigest()[:16]


class Ticking:
    """Часы, у которых кадр длится ровно столько же"""

    def __init__(self, passed):
        self.passed = passed

    def get_time(self):
        return self.passed

    def tick(self, fps=0):
        return self.passed


#: Сколько кадров даём подсветке доехать. Подсветка строки настроек и рамка
#: карточки достижений переезжают, а не появляются на новом месте: спрашивать
#: их сразу после движения мыши — всё равно что судить о списке по первому
#: кадру прокрутки.
SETTLE = 30

#: Сколько кадров держим мышь на месте на один замер: наведение, переезд
#: подсветки и снимок
LINGER = 8


def frame(page, spot):
    """Кадр при мыши в этом месте — собранный так же, как каркасом"""
    page.clock = Ticking(16)
    page.light_close(spot)
    page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=spot,
                                   rel=(0, 0), buttons=(0, 0, 0)))

    for _ in range(SETTLE):
        page.move_lit(16)

    canvas.fill((0, 0, 0))
    page.paint()

    return digest()


def look(title, page, spots):
    print(f"\n=== {title} ===")
    for name, spot, pair, want in spots:
        lit = frame(page, spot) != frame(page, pair)
        print(f"  {name}: {'откликается' if lit else 'молчит'}")

        if lit != want:
            problems.append(f"{title}, {name}: "
                            + ("молчит" if want else "откликается, а не должен"))


def ready(page):
    """Собрать экран и один раз нарисовать: места карточек он узнаёт в отрисовке"""
    page.build()
    canvas.fill((0, 0, 0))
    page.paint()

    return page


def scroll_spots(page):
    """Полоса прокрутки, если ей есть что прокручивать.

    Верхняя галочка на первой строке нарочно погашена: подсвечивать то, что
    не нажимается, значит врать. Её и проверяем на молчание.
    """
    if not page.scrollbar.needed():
        return []

    return [("галочка вниз", page.scrollbar.down.center, AWAY, True),
            ("ползунок", page.scrollbar.thumb().center, AWAY, True),
            ("галочка вверх, погашенная", page.scrollbar.up.center, AWAY, False)]


# --- настройки -------------------------------------------------------------
page = ready(Settings(canvas, 200, path))
page.tab = 1
page.build()
look("настройки", page, [
    ("строка настройки", page.row_rect(2).center, page.row_rect(4).center, True),
    ("стрелка значения", page.arrows["left_fps"].center, AWAY, True),
    ("вкладка раздела", page.tabs[0].center, page.tabs[1].center, True),
    ("кнопка «Разработчики»", page.developers.rect.center, AWAY, True),
    ("кнопка опасной зоны", page.recovery_settings.rect.center, AWAY, True),
    ("крестик", page.close_button.rect.center, AWAY, True),
])

# --- титры -----------------------------------------------------------------
page = ready(About(canvas, 200, os.path.join(path, "config.json")))
look("титры", page, [
    ("кнопка «Сказать спасибо»", page.thank.rect.center, AWAY, True),
    ("значок Discord", page.discord.rect.center, AWAY, True),
    ("значок ВК", page.vk.rect.center, AWAY, True),
    ("значок Яндекса", page.yandex.rect.center, AWAY, True),
    ("значок pygame", page.pygame_sprite.rect.center, AWAY, True),
    ("крестик", page.close_button.rect.center, AWAY, True),
] + scroll_spots(page))

# Вышла новая версия — в титрах кнопка «Скачать»
from data.python import updates  # noqa: E402

updates._found[0] = ("9.9", "https://github.com/aftBINKO/sea_battle/releases")
page = ready(About(canvas, 200, os.path.join(path, "config.json")))
look("титры с новой версией", page, [
    ("кнопка «Скачать»", page.download.rect.center, AWAY, True)])
updates._found[0] = None

# --- достижения ------------------------------------------------------------
page = ready(Achievements(canvas, 200, path))
look("достижения", page, [
    ("карточка", page.card_rects[0].center, page.card_rects[1].center, True),
    ("вкладка списка", page.tabs[1].center, page.tabs[2].center, True),
    ("кнопка «Титульная»", page.title_page.rect.center, AWAY, True),
    ("крестик", page.close_button.rect.center, AWAY, True),
] + scroll_spots(page))

# --- титулы ----------------------------------------------------------------
# Кнопка «Надеть» есть только у полученного титула, а в эталонном сохранении
# не получен ни один: отмечаем один как выданный
with sqlite3.connect(os.path.join(path, "achievements.sqlite")) as con:
    con.execute("UPDATE titles SET completed = 1 WHERE id = 1")

page = ready(Titles(canvas, 200, path))
spots = [("карточка", page.cards[0][0].center, page.cards[1][0].center, True),
         ("крестик", page.close_button.rect.center, AWAY, True)]

buttons = {**page.apply_buttons, **page.remove_buttons}
if not buttons:
    problems.append("титулы: кнопки «Надеть» нет — проверять нечем")
else:
    spots.append(("кнопка «Надеть»", next(iter(buttons)).rect.center, AWAY, True))

look("титулы", page, spots)

# --- задание ---------------------------------------------------------------
page = ready(Play(canvas, 200, path))
spots = [("кнопка «Играть»", page.play.rect.center, AWAY, True),
         ("крестик", page.close_button.rect.center, AWAY, True)]
if page.surrender is not None:
    spots.append(("кнопка «Сдаться»", page.surrender.rect.center, AWAY, True))
look("задание", page, spots + scroll_spots(page))

# --- обучение и статистика -------------------------------------------------
page = ready(Instruction(canvas, 200, path))
look("обучение", page, [("крестик", page.close_button.rect.center, AWAY, True)]
     + scroll_spots(page))

page = ready(Statistic(canvas, 200, path))
look("статистика", page, [("крестик", page.close_button.rect.center, AWAY, True)])

# --- меню ------------------------------------------------------------------
page = ready(make_menu(canvas, 200, path))
spots = [("кнопка карусели", page.frame.center, AWAY, True),
         ("стрелка карусели", page.right_arrow.center, AWAY, True),
         ("значок Discord", page.discord_sprite.rect.center, AWAY, True)]

# Значок новой версии — когда та вышла
from data.python import updates  # noqa: E402

updates._found[0] = ("9.9", "https://github.com/aftBINKO/sea_battle/releases")
page = ready(make_menu(canvas, 200, path))
spots.append(("значок новой версии", page.update_spot().center, AWAY, True))

if page.title_sprite is None:
    problems.append("меню: титул не надет — значок проверить нечем")
else:
    spots.append(("значок титула", page.title_sprite.rect.center, AWAY, True))

look("меню", page, spots)
updates._found[0] = None  # дальше новой версии нет

# --- плашка с наградой -----------------------------------------------------
# Она не экран: рисуется поверх любого из них и событий не разбирает вовсе,
# поэтому указатель спрашивает сама. Кадр собираем её же отрисовкой.
print("\n=== плашка с наградой ===")
notify.notify("Первое достижение", None, number=1)
notify._push["offset"] = 0  # выехала целиком
notify._push["stage"] = "hold"
notify._push["until"] = pygame.time.get_ticks() + 100000

plate = notify.push_rect()


def plate_frame(spot):
    pygame.mouse.set_pos(spot)
    canvas.fill((0, 0, 0))
    notify._tick = pygame.time.get_ticks()
    notify.draw(canvas, SIZE)

    return canvas.get_at((plate.centerx, plate.y + 4))[:3]


quiet, lit = plate_frame(AWAY), plate_frame(plate.center)
print(f"  плашка {plate.width}x{plate.height}: без мыши {quiet}, под мышью {lit}")
if quiet == lit:
    problems.append("плашка с наградой не отзывается на указатель")

# Пока список достижений открыт, клик по плашке ничего не делает — и светить
# её незачем
notify._inside_achievements = True
covered = plate_frame(plate.center)
notify._inside_achievements = False
print(f"  она же при открытом списке: {covered}")
if covered != quiet:
    problems.append("плашка светится, когда нажатие по ней ничего не делает")

# --- экраны, которые крутят свой кадровый цикл -----------------------------
# Расстановка, бой и завершение работают прямо в конструкторе, событий им
# никто не подаёт, а места карточек и кораблей известны только изнутри.
# Поэтому ведём их сценарием: кадр — двинуть мышь, следующий — снять холст.
from data.python import custom_map, play  # noqa: E402


def walk(title, module, spots_of, make):
    """Провести мышь по местам живого экрана"""
    holder, marks, plan, names = {}, [], [], []
    frame = [0]

    def events():
        frame[0] += 1
        page = holder.get("page")
        if page is None:
            frame[0] = 0  # экран ещё собирается — счёт кадрам не начинали
            return []

        # Первые кадры экран дособирается, и они отличаются друг от друга
        # безо всякой мыши. Меряя их, проверка объявляла отклик там, где его
        # нет: нарочно погашенная подсветка завершения так и не поймалась
        if frame[0] <= SETTLE:
            return []

        if not plan:
            for name, area, pair, want in spots_of(page):
                names.append((name, want))

                # Меряем не весь холст, а место вокруг элемента: эти экраны
                # живут сами по себе — на завершении партии идут часы, — и
                # посторонняя рябь сошла бы за отклик
                room = area.inflate(20, 20).clip((0, 0, *SIZE))
                plan.extend(((pair, room), (area.center, room)))

        step = frame[0] - 1 - SETTLE
        if step >= LINGER * len(plan):
            raise Done

        spot, room = plan[step // LINGER]
        turn = step % LINGER

        if turn == 0:
            return [pygame.event.Event(pygame.MOUSEMOTION, pos=spot,
                                       rel=(0, 0), buttons=(0, 0, 0))]

        # Снимаем не следующим кадром, а дав подсветке разгореться:
        # заливка кнопки за один кадр набирает три единицы прозрачности
        # из сорока, и на снимке это не отличить от её отсутствия
        if turn == LINGER - 1:
            marks.append(digest(room))

        return []

    set_events(events, module)
    try:
        make(holder)
    except (Done, SystemExit):
        pass

    print(f"\n=== {title} ===")
    for index, (name, want) in enumerate(names):
        if 2 * index + 1 >= len(marks):
            problems.append(f"{title}, {name}: кадров не хватило")
            print(f"  {name}: КАДРОВ НЕ ХВАТИЛО")
            continue

        lit = marks[2 * index] != marks[2 * index + 1]
        print(f"  {name}: {'откликается' if lit else 'молчит'}")

        if lit != want:
            problems.append(f"{title}, {name}: "
                            + ("молчит" if want else "откликается, а не должен"))


def place_spots(page):
    return [("корабль", next(iter(page.placement.ship_group)).rect, AWAY, True),
            ("клетка поля", page.layout.cell_rect(9, 9), AWAY, True),
            ("кнопка «Сброс»", page.reset.rect, AWAY, True),
            # «В бой» на пустом поле погашена: флот не расставлен, нажимать
            # нечего — и отзываться на указатель ей незачем
            ("кнопка «В бой», погашенная", page.go.rect, AWAY, False),
            ("кубик перемешивания", page.shuffle_button, AWAY, True),
            ("крестик", page.close_button.rect, AWAY, True)]


def make_place(holder):
    class Probe(custom_map.Customization):
        def map_draw(self):
            holder["page"] = self
            super().map_draw()

    Probe(canvas, 200, path, True)


walk("расстановка", "custom_map", place_spots, make_place)


def battle_spots(page):
    return [("клетка чужого поля", page.layout_bot.cell_rect(4, 4), AWAY, True),
            # Своё поле в бою не нажимается, и подсвечивать его незачем
            ("своё поле", page.layout.cell_rect(4, 4), AWAY, False),
            ("крестик", page.close_button.rect, AWAY, True)]


def make_battle(holder):
    class Probe(play.PlayWithBot):
        def map_draw(self):
            holder["page"] = self
            super().map_draw()

    Probe(canvas, 200, path, 300, 3, False, None, "Тест")


# Бой сперва открывает расстановку — она крутится своим циклом и ждёт
# событий, которых ей никто не шлёт. Подменяем её готовым полем
random.seed(1)
board, positions = play.Bot(3, [[0] * 10 for _ in range(10)]).result()


class ReadyBoard:
    """Расстановка, уже закончившая работу"""

    left = False  # крестиком с неё не уходили — бой начинается

    def __init__(self, *args, **kwargs):
        pass

    def result(self):
        return board, [list(ship) for ship in positions]


play.Customization = ReadyBoard

walk("бой", "play", battle_spots, make_battle)


def over_spots(page):
    # Кнопки экрана завершения держат курсор: он не гаснет, а переезжает,
    # поэтому парой одной кнопке идёт другая
    if page.again is None:
        problems.append("завершение: второй кнопки нет — курсор проверить нечем")
        return []

    return [("курсор между кнопками", page.in_main_menu.rect,
             page.again.rect.center, True)]


def make_over(holder):
    class Probe(play.GameOver):
        def paint(self):
            holder["page"] = self
            super().paint()

    # Задание указываем нарочно: без него второй кнопки — «Повторить попытку»
    # — на экране нет, и курсору некуда переезжать
    Probe(canvas, 200, path, True, 14, 300, 3, mission="5")


walk("завершение партии", "play", over_spots, make_over)

# Крестик не вспыхивает, а разгорается — тем же переездом, что вкладки и
# стрелки. Цвет снимаем с кадра: картинка крестика собирается заново, и в
# самом экране готового цвета нет.
print()
print("=== крестик разгорается ===")

page = ready(Settings(canvas, 200, path))
cross = page.close_button.rect


def cross_frame(pos, steps):
    """Навести мышь сюда, провернуть столько кадров и снять холст"""
    page.clock = Ticking(16)
    page.light_close(pos)

    for _ in range(steps):
        page.move_lit(16)

    canvas.fill((0, 0, 0))
    page.paint()

    return canvas.copy()


cold = cross_frame(AWAY, SETTLE)
hot = cross_frame(cross.center, SETTLE)
spot = hottest(cold, hot, cross)

ends = (tuple(cold.get_at(spot)[:3]), tuple(hot.get_at(spot)[:3]))

cross_frame(AWAY, SETTLE)
page.light_close(cross.center)

warming = []
for _ in range(3):
    page.move_lit(16)
    canvas.fill((0, 0, 0))
    page.paint()
    warming.append(tuple(canvas.get_at(spot)[:3]))

print(f"  крестик: {ends[0]} -> {warming} -> {ends[1]}")

if ends != ((255, 255, 255), HIGHLIGHT):
    problems.append(f"крестик в покое {ends[0]} и под мышью {ends[1]}, "
                    f"а ждали белый и {HIGHLIGHT}")
if any(colour in ends for colour in warming):
    problems.append(f"крестик перескочил, а не разгорелся: {warming}")
if len(set(warming)) != len(warming):
    problems.append(f"цвета крестика на переезде повторяются: {warming}")

# Заливка под мышью набирается так же плавно, как желтеет всё остальное.
# Меряем по кадру: густота заливки — прозрачность поверх фона, и готового
# цвета в самой кнопке нет.
print()
print("=== кнопка наливается ===")

page = ready(Settings(canvas, 200, path))
button = page.developers


def button_frame(pos, steps):
    """Навести мышь сюда, провернуть столько кадров и снять холст"""
    page.clock = Ticking(16)
    page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=pos,
                                   rel=(0, 0), buttons=(0, 0, 0)))
    for _ in range(steps):
        page.move_lit(16)

    canvas.fill((0, 0, 0))
    page.paint()

    return canvas.copy()


empty = button_frame(AWAY, SETTLE)
full = button_frame(button.rect.center, SETTLE)

# Ищем внутри рамки: сама рамка от заливки не меняется, а край кнопки —
# место, где легче всего промахнуться мимо неё вовсе
spot = hottest(empty, full, button.rect.inflate(-2 * BUTTON_BORDER, -2 * BUTTON_BORDER))
ends = (tuple(empty.get_at(spot)[:3]), tuple(full.get_at(spot)[:3]))

button_frame(AWAY, SETTLE)
page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=button.rect.center,
                               rel=(0, 0), buttons=(0, 0, 0)))

filling = []
for _ in range(3):
    page.move_lit(16)
    canvas.fill((0, 0, 0))
    page.paint()
    filling.append(tuple(canvas.get_at(spot)[:3]))

print(f"  кнопка: {ends[0]} -> {filling} -> {ends[1]}")

if ends[0] == ends[1]:
    problems.append(f"кнопка под мышью не наливается вовсе: {ends}")
if any(colour in ends for colour in filling):
    problems.append(f"заливка кнопки появилась разом: {filling}")
if len(set(filling)) != len(filling):
    problems.append(f"густота заливки на переезде повторяется: {filling}")

# Кнопку, до которой из полей экрана два пути — своё поле и строка рядом, —
# двигают один раз за кадр: иначе она наливалась бы вдвое быстрее соседней.
# Экран берём чистый: у прежнего заливка уже в пути
page = ready(Settings(canvas, 200, path))
for one in page.own_buttons():
    one.hover = True

page.move_lit(16)
shares = {round(one.lit.at, 3) for one in page.own_buttons()}

alone = Button("Проверка")
alone.hover = True
alone.move(16)
step = round(alone.lit.at, 3)

print(f"  доля заливки за кадр: у кнопок экрана {shares}, у отдельной {step}")
if shares != {step}:
    problems.append(f"кнопки экрана двигают не по разу за кадр: {shares}, "
                    f"а за кадр набирается {step}")

# Подсветка переливается, а не скачет. Меряем по кадру: пока место под мышью
# разгорается, ни один его пиксель не меняется рывком.
#
# Так поймалась подложка под крестиком: сам он переливался в жёлтый плавно, а
# подложку берут по яркости чернил, и на светлой теме, где крестик чёрный,
# она переключалась с белой на чёрную одним кадром — скачок в полторы сотни.
print()
print("=== подсветка переливается, а не скачет ===")

#: Больше этого за кадр не меняется ни один пиксель. Своё число: переключись
#: что-нибудь разом, скачок был бы под две сотни, а самый резкий переезд —
#: первый шаг с белого на жёлтый — даёт около сорока
SMOOTH = 60

#: Кадров разгорания и через сколько пикселей смотрим: подсветка садится за
#: полтора десятка кадров, а рывок виден на любом пикселе
STEPS, EVERY = 14, 3


def watch_place(theme):
    """Расстановка на этой теме, доведённая до кадра"""
    held, frames = {}, [0]

    def events():
        frames[0] += 1
        if frames[0] > 2:
            raise Done

        return []

    set_events(events, "custom_map")

    class Probe(custom_map.Customization):
        def map_draw(self):
            held["page"] = self
            super().map_draw()

    try:
        Probe(canvas, 200, path, theme)
    except (Done, SystemExit):
        pass

    return held["page"]


def biggest_jump(page, spot, room):
    """Наибольший скачок пикселя за кадр, пока место под мышью разгорается"""
    page.clock = Ticking(16)

    def frame(where):
        page.light_close(where)
        page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=where, rel=(0, 0),
                                       buttons=(0, 0, 0)))
        page.move_lit(16)
        canvas.fill((0, 0, 0))
        page.paint()

        return canvas.subsurface(room).copy()

    for _ in range(SETTLE):
        frame(AWAY)

    seen = [frame(spot) for _ in range(STEPS)]
    worst = 0

    for was, now in zip(seen, seen[1:]):
        for x in range(0, room.width, EVERY):
            for y in range(0, room.height, EVERY):
                worst = max(worst, max(abs(a - b) for a, b in
                                       zip(was.get_at((x, y))[:3],
                                           now.get_at((x, y))[:3])))

    return worst


lit = Settings(canvas, 200, path)
lit.build()
canvas.fill((0, 0, 0))
lit.paint()

first = lit.shown()[0]
places = [("настройки, раздел", lit, lit.tabs[1]),
          ("настройки, стрелка", lit, lit.arrows["right_" + first]),
          ("настройки, кнопка", lit, lit.developers.rect),
          ("настройки, крестик", lit, lit.close_button.rect)]

board = Achievements(canvas, 200, path)
board.build()
canvas.fill((0, 0, 0))
board.paint()

places += [("достижения, вкладка", board, board.tabs[1]),
           ("достижения, галочка полосы", board, board.scrollbar.down),
           ("достижения, ползунок", board, board.scrollbar.thumb())]

# Расстановка — на обеих темах: крестик и кубик там красят цветом темы, и
# подложку под чёрным крестиком считают иначе, чем под белым
for theme, what in ((True, "светлая"), (False, "тёмная")):
    place = watch_place(theme)
    places += [(f"расстановка ({what}), кубик", place,
                place.shuffle_button.inflate(20, 20)),
               (f"расстановка ({what}), крестик", place, place.close_button.rect)]

for name, page, room in places:
    jump = biggest_jump(page, room.center, room)
    print(f"  {name}: наибольший скачок за кадр {jump}")

    if not jump:
        # Кадры разгорания одинаковы: подсветка встала на место первым же
        # из них, то есть переключилась разом
        problems.append(f"{name}: за кадры разгорания кадр не поменялся — "
                        f"подсветка встаёт разом")
    elif jump > SMOOTH:
        problems.append(f"{name}: скачок {jump} за кадр — подсветка "
                        f"переключается разом, а не переливается")

# Заливка под мышью не просто есть, а видна. Держится она на прозрачности,
# и густота подобрана под подложку экрана: на своей тёмной плашке тот же
# налив пропадал. Заливка идёт цветом самой кнопки, а красный добавляет
# яркости меньше всех — красные кнопки на тёмном и потерялись: опасная зона
# и «Сказать спасибо».
print()
print("=== заливка под мышью заметна ===")

#: Во сколько раз кнопка под мышью должна отличаться от себя же спокойной.
#: Число из наблюдения, а не из формулы: незаметной оказалась заливка,
#: менявшая кнопку в 1.08 раза, — её пропажу заметили живьём, — а самая
#: слабая из читаемых даёт 1.33. Порог посередине.
NOTICED = 1.2


def shade(colour):
    """Относительная яркость по WCAG"""
    parts = []
    for one in colour[:3]:
        one /= 255
        parts.append(one / 12.92 if one <= 0.04045 else ((one + 0.055) / 1.055) ** 2.4)

    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def apart(one, other):
    """Во сколько раз одно ярче другого"""
    light, dark = sorted((shade(one), shade(other)), reverse=True)

    return (light + 0.05) / (dark + 0.05)


def filling(page, button):
    """Цвет нутра кнопки без мыши и под мышью.

    Точку берём внутри рамки и выше подписи: на самой рамке и на буквах
    краска непрозрачна, и заливка их не меняет — мерили бы мы там, любая
    кнопка отвечала бы «не откликается».
    """
    page.clock = Ticking(16)
    spot = (button.rect.left + 8, button.rect.top + 7)

    seen = []
    for where in (AWAY, button.rect.center):
        button.track(where)
        for _ in range(SETTLE * 10):
            page.move_lit(16)

        canvas.fill((0, 0, 0))
        page.paint()
        seen.append(tuple(canvas.get_at(spot)[:3]))

    return seen


# Тему закрепляем, а не берём какая стоит: в эталонном сохранении она
# «смена дня и ночи», фотографии экранов от этого разные, и проверка
# зависела бы от часов. Так и вышло: «Сказать спасибо» проходила ночью и
# проваливалась днём — под ней бирюзовая вода, с которой красный налив
# совпадает по яркости.
for theme in ("day", "night"):
    set_values(os.path.join(path, "config.json"), {"theme": theme})

    lit = ready(Settings(canvas, SIZE[1] // 4, path))
    board = ready(Achievements(canvas, SIZE[1] // 4, path))
    credits = ready(About(canvas, SIZE[1] // 4, os.path.join(path, "config.json")))
    task = ready(Play(canvas, SIZE[1] // 4, path))
    place = watch_place(theme == "day")

    FILLED = (("настройки, «Разработчики»", lit, lit.developers),
              ("настройки, «Восстановить настройки»", lit, lit.recovery_settings),
              ("настройки, «Начать новую игру»", lit, lit.new_game),
              ("достижения, «Титульная»", board, board.title_page),
              ("титры, «Сказать спасибо»", credits, credits.thank),
              ("задание, «Играть»", task, task.play),
              ("расстановка, «Сброс»", place, place.reset))

    for name, page, button in FILLED:
        quiet, under = filling(page, button)
        seen = apart(under, quiet)

        print(f"  {theme}, {name}: {quiet} -> {under}, сдвиг {seen:.2f}")

        if seen < NOTICED:
            problems.append(f"{theme}, {name}: под мышью кнопка меняется лишь в "
                            f"{seen:.2f} раза — заливки не видно")

sys.exit(report("указатель на нажимаемом", problems))
