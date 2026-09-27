"""Расстановка и бой переживают растягивание окна и посторонние кнопки мыши.

Спрайты поля свёрстаны в пикселях, поэтому при смене ширины собираются
заново. Ход партии при этом хранится клетками — проверяем, что после
пересборки на новой сетке оказывается ровно то же самое.

Заодно смотрим, что корабль берут с поля одной левой кнопкой: пока проверяли
просто нажатие, его снимали и правой, и колесом мыши.
"""
import os
import random
import sys
import time

from harness import (TICK, Done, Ticking, click_events, report, resize,
                     set_events, start)

import pygame

from data.python import window
from data.python import draw as drawing
from data.python import custom_map, play
from data.python.custom_map import SHIP_TOO_CLOSE
from data.python.saves import set_values
from data.python.draw import (mark_glyph, BOARD_BORDER, CELL_POINTED, HIGHLIGHT,
                              hit_mark, GREEN_ON_DARK, MARK_RED, MARK_INSET)

#: Отметки на тёмной теме — на ней здесь и заводят бои. Плитка попадания бота
#: цвета корпусов, а те идут за темой, значит зелёный тут чистый; плитка
#: попадания игрока красная, и крест на ней цвета поля, то есть чёрный
MARK_BOT = (GREEN_ON_DARK, MARK_RED)
MARK_HIT = hit_mark((0, 0, 0))

path, canvas = start()
problems = []


# --- расстановка -----------------------------------------------------------

frame = [0]
PLACE_WIDTHS = (1366, 1024, 2048, 2400, 1366)
holder = {}


class Probe(custom_map.Customization):
    def map_draw(self):
        holder["self"] = self
        super().map_draw()


def fleet():
    return sorted(tuple(sorted(ship.cells)) for ship in holder["self"].placement.ship_group
                  if ship.installed_map)


def check_place(step):
    """Флот стоит по клеткам текущей сетки"""
    game = holder["self"]
    placed = [ship for ship in game.placement.ship_group if ship.installed_map]
    occupied = sum(sum(row) for row in game.placement.board)

    bad = []
    if len(placed) != 10:
        bad.append(f"кораблей {len(placed)} вместо 10")
    if game.placement.placed_count != 10:
        bad.append(f"счётчик {game.placement.placed_count}")
    if occupied != 20:
        bad.append(f"занято клеток {occupied} вместо 20")

    for ship in placed:
        head = game.layout.cell_rect(*ship.cells[0])
        want = (head.x + custom_map.SHIP_SEGMENT_GAP // 2,
                head.y + custom_map.SHIP_SEGMENT_GAP // 2)
        if (ship.rect.x, ship.rect.y) != want:
            bad.append(f"корабль {ship.cells[0]} в {(ship.rect.x, ship.rect.y)}, ждали {want}")
        if ship.size != game.cell - custom_map.SHIP_SEGMENT_GAP:
            bad.append(f"клетка корабля {ship.size} против клетки поля {game.cell}")

    print(f"  расстановка, {step}: ширина {window.design_size()[0]}, клетка {game.cell} — "
          f"{'; '.join(bad) if bad else 'всё сходится'}")
    problems.extend(bad)


def place_events():
    """Первым кадром раскладываем флот, дальше тянем окно"""
    frame[0] += 1

    if frame[0] == 1:
        return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)]

    if frame[0] - 2 < len(PLACE_WIDTHS):
        if frame[0] == 2:
            holder["fleet"] = fleet()
            check_place("после перемешивания")
        else:
            check_place(f"после ширины {PLACE_WIDTHS[frame[0] - 3]}")

        resize(PLACE_WIDTHS[frame[0] - 2])
        return []

    raise Done


set_events(place_events, "custom_map")
resize(1366)
try:
    Probe(canvas, 200, path, True)
except (Done, SystemExit):
    pass

# Экран закрыт и свои спрайты отпустил, поэтому в конце сверяем не их, а то,
# что он отдаёт бою: клетки поставленных кораблей.
final = sorted(tuple(sorted(cells)) for cells in holder["self"].placement.placed_cells)
if final != holder.get("fleet"):
    problems.append("расстановка изменилась при пересборке")
print(f"  расстановка сохранилась: {'да' if final == holder.get('fleet') else 'НЕТ'} "
      f"({len(final)} кораблей после закрытия экрана)")


# --- перенос корабля мышью -------------------------------------------------

# Главная дорога расстановки: взять корабль в панели, довести до поля,
# отпустить. Она ломалась целиком, и вида поломки со стороны не было —
# корабль просто не поднимался: экран пересобирался на каждом кадре и
# заводил флот заново, а вместе с ним и корабль, который держали.
drag = {}


def drag_events():
    """Берём четырёхпалубный, ведём на клетку (3, 3), отпускаем"""
    frame[0] += 1

    game = holder.get("self")
    ship = next((s for s in game.placement.ship_group if s.length == 4), None) if game else None

    # Экран отдаёт себя из отрисовки, а она идёт после событий: до первого
    # кадра в holder лежит прошлый, уже отпустивший свои спрайты
    if ship is None:
        frame[0] = 0
        return []

    target = game.layout.cell_rect(3, 3).center

    if frame[0] == 1:
        drag["ship"] = ship
        drag["grab"] = (ship.rect.x + 15, ship.rect.centery)
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=drag["grab"])]

    if frame[0] == 2:
        drag["в руке"] = (ship is drag["ship"], ship.hover)
        return [pygame.event.Event(pygame.MOUSEMOTION, pos=target, rel=(0, 0),
                                   buttons=(1, 0, 0))]

    if frame[0] == 3:
        drag["ведём"] = ship.rect.topleft != drag["ship"].old_x, ship.rect.topleft
        return [pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=target)]

    if frame[0] == 4:
        drag["итог"] = (ship.installed_map, ship.cells, game.placement.placed_count)
        raise Done

    return []


set_events(drag_events, "custom_map")
frame[0] = 0
resize(1366)
try:
    Probe(canvas, 200, path, True)
except (Done, SystemExit):
    pass

same, hover = drag.get("в руке", (False, False))
placed, cells, count = drag.get("итог", (False, None, 0))

print(f"  перенос мышью: корабль тот же {same}, в руке {hover}, поставлен {placed}, "
      f"клетки {cells}, на поле {count}")
if not same:
    problems.append("корабль в руке подменили: экран пересобрал флот")
if not hover:
    problems.append("корабль не взялся в руку")
if not placed or count != 1:
    problems.append(f"корабль не встал на поле: {cells}, на поле {count}")


# --- корабль под указателем ------------------------------------------------

# Корабль в панели никак не отзывался на мышь: было не понять, за что
# берёшься. Под указателем он обводится, а тот, что несут, — нет: за него
# говорит подсветка клеток под ним.
point = {}


def point_events():
    """Наводим мышь на четырёхпалубный и уводим прочь"""
    frame[0] += 1

    game = holder.get("self")
    ship = next((s for s in game.placement.ship_group if s.length == 4), None) if game else None
    if ship is None:
        frame[0] = 0
        return []

    if frame[0] == 1:
        point["ship"] = ship
        return [pygame.event.Event(pygame.MOUSEMOTION, pos=ship.rect.center,
                                   rel=(0, 0), buttons=(0, 0, 0))]

    if frame[0] == 2:
        point["под мышью"] = ship.pointed
        point["обводка"] = sum(
            1 for x in range(ship.rect.left, ship.rect.right)
            if tuple(canvas.get_at((x, ship.rect.top + 1))[:3]) == HIGHLIGHT)
        return [pygame.event.Event(pygame.MOUSEMOTION, pos=(0, 0),
                                   rel=(0, 0), buttons=(0, 0, 0))]

    if frame[0] == 3:
        point["мимо"] = ship.pointed
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=ship.rect.center)]

    # Взяли в руку и повели: обводки быть не должно. Одного нажатия мало —
    # pointed считается при движении мыши, и без него остаётся прежним
    if frame[0] == 4:
        return [pygame.event.Event(pygame.MOUSEMOTION, pos=ship.rect.center,
                                   rel=(0, 0), buttons=(1, 0, 0))]

    if frame[0] == 5:
        point["в руке"] = (ship.hover, ship.pointed)
        raise Done

    return []


set_events(point_events, "custom_map")
frame[0] = 0
try:
    Probe(canvas, 200, path, True)
except (Done, SystemExit):
    pass

print(f"  корабль: под мышью {point.get('под мышью')} (обведено "
      f"{point.get('обводка')} точек), мимо {point.get('мимо')}, "
      f"в руке {point.get('в руке')} (несут, обведён)")

if not point.get("под мышью"):
    problems.append("корабль под мышью не отмечается")
if not point.get("обводка"):
    problems.append("корабль под мышью не обведён на холсте")
held, ringed = point.get("в руке", (False, False))
if point.get("мимо") or ringed:
    problems.append(f"обводка осталась не на месте: {point}")
if not held:
    problems.append("корабль не взялся в руку — замер про обводку ничего не сказал")


# --- клетка поля под указателем --------------------------------------------

# Пустое поле никак не отзывалось на мышь: было не видно, в какую клетку
# ведёшь корабль. Клетка под указателем красится серым; пока корабль в руке,
# за него говорит красная подсветка под ним, и серой быть не должно.
cursor = {}


def fill_of(game, pos):
    """Каким цветом залита эта клетка поля"""
    cell = next(c for c in game.placement.cell_group if c.pos == pos)

    return tuple(cell.image.get_at((1, 1))[:3])


def cell_events():
    """Ведём мышь по полю, потом берём корабль и ведём его туда же"""
    frame[0] += 1

    game = holder.get("self")
    if game is None:
        frame[0] = 0
        return []

    spot = game.layout.cell_rect(4, 3).center
    ship = next((s for s in game.placement.ship_group if s.length == 4), None)

    if frame[0] == 1:
        return [pygame.event.Event(pygame.MOUSEMOTION, pos=spot, rel=(0, 0),
                                   buttons=(0, 0, 0))]

    if frame[0] == 2:
        cursor["клетки"] = [cell.pos for cell in game.placement.cell_group if cell.pointed]
        cursor["цвет"] = fill_of(game, (4, 3))
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=ship.rect.center)]

    if frame[0] == 3:
        return [pygame.event.Event(pygame.MOUSEMOTION, pos=spot, rel=(0, 0),
                                   buttons=(1, 0, 0))]

    if frame[0] == 4:
        # Смотрим на сами клетки, а не на холст: сверху лежит корпус корабля.
        # Серых быть не должно ни одной — за корабль в руке говорит красная
        # подсветка под ним
        cursor["серых с кораблём"] = [
            cell.pos for cell in game.placement.cell_group
            if tuple(cell.image.get_at((1, 1))[:3]) == custom_map.CELL_POINTED]
        cursor["стоит на"] = [cell.pos for cell in game.placement.cell_group if cell.pointed]
        raise Done

    return []


set_events(cell_events, "custom_map")
frame[0] = 0
resize(1366)
try:
    Probe(canvas, 200, path, True)
except (Done, SystemExit):
    pass

print(f"  клетка поля: помечено {cursor.get('клетки')}, цвет {cursor.get('цвет')}; "
      f"с кораблём в руке указатель на {cursor.get('стоит на')}, "
      f"серых клеток {cursor.get('серых с кораблём')}")

if cursor.get("клетки") != [(4, 3)]:
    problems.append(f"под указателем помечено {cursor.get('клетки')}, ждали [(4, 3)]")
if cursor.get("цвет") != custom_map.CELL_POINTED:
    problems.append(f"клетка под указателем {cursor.get('цвет')}, "
                    f"а не {custom_map.CELL_POINTED}")
# Указатель по-прежнему стоит на клетке — серым её красить всё равно нельзя
if not cursor.get("стоит на"):
    problems.append("с кораблём в руке указатель потерял клетку — замер ничего не проверил")
if cursor.get("серых с кораблём"):
    problems.append(f"с кораблём в руке остались серые клетки: "
                    f"{cursor.get('серых с кораблём')}")


# --- подсветка кубика ------------------------------------------------------

# Кубик — значок, а не подпись, поэтому и тема, и подсветка под мышью
# достаются ему крашением: под мышью он жёлтый, мимо — цвета темы. Желтеет
# он не разом, а перетекает — как вкладки, стрелки и крестик
tint, warming = {}, []

#: Сколько кадров даём подсветке доехать. Кадр здесь идёт по настоящим
#: часам, и за один она проходит малую долю пути
SETTLED = 150


def die_events():
    """Наводим мышь на кубик, ждём и уводим прочь"""
    frame[0] += 1

    game = holder.get("self")
    if game is None:
        frame[0] = 0
        return []

    # Цвет снимаем с холста, а не со спрайта: кубик рисуется, копий на
    # каждый случай у него больше нет. Смотрим в середину — там его точка
    die = game.shuffle_button
    step = frame[0] - 1
    shade = tuple(canvas.get_at(die.center)[:3])

    if step == 0:
        return [pygame.event.Event(pygame.MOUSEMOTION, pos=die.center)]

    # Кадры сразу после наведения — кубик обязан быть в пути, а не на
    # месте. Первый пропускаем: на нём холст ещё держит кадр, собранный
    # до того, как мышь наехала
    if 2 <= step <= 4:
        warming.append(shade)

    if step == SETTLED:
        tint["под мышью"] = shade
        return [pygame.event.Event(pygame.MOUSEMOTION, pos=(0, 0))]

    if step == 2 * SETTLED:
        tint["мимо"] = shade
        raise Done

    return []


set_events(die_events, "custom_map")
frame[0] = 0
try:
    Probe(canvas, 200, path, True)
except (Done, SystemExit):
    pass

# Под мышью он того же жёлтого, что строка настроек и стрелка карусели.
# Точного попадания не ждём: перед сжатием значок слегка размывается
lit = tint.get("под мышью")
gap = None if lit is None else max(abs(a - b) for a, b in zip(lit, HIGHLIGHT))

print(f"  кубик: под мышью {lit} (жёлтый {HIGHLIGHT}, расхождение {gap}), "
      f"мимо {tint.get('мимо')}")
if lit == tint.get("мимо"):
    problems.append(f"кубик под мышью не подсвечивается: {tint}")
if gap is None or gap > 20:
    problems.append(f"кубик под мышью {lit}, а не {HIGHLIGHT}")

print(f"  разгорается: {warming}")
if any(shade in (tint.get("мимо"), lit) for shade in warming):
    problems.append(f"кубик перескочил, а не разгорелся: {warming}")
if len(set(warming)) != len(warming):
    problems.append(f"цвета кубика на переезде повторяются: {warming}")


#: Кадров на разгон. Настоящие часы каркаса первые кадры отдают ноль, а
#: два кадра подряд успевают уложиться в одну миллисекунду — и тогда
#: между ними ничего не движется. Дальше ставим свои, ровные
WARM = 3

# --- кубик проворачивается -------------------------------------------------

# Кубик от нажатия проворачивается на пол-оборота: бросок — единственное, что
# тут просится в движение. Меряем по кадру: наискось след кубика шире, чем у
# него же, стоящего ровно.
print()
print("=== кубик проворачивается ===")

rolled = []


def die_events():
    """Жмём кубик и смотрим на его след кадр за кадром"""
    frame[0] += 1

    game = holder.get("self")
    if game is None:
        frame[0] = 0
        return []

    step = frame[0] - 1 - WARM
    if step < 0:
        return []

    if step == 0:
        game.clock = Ticking(TICK)
        return click_events(game.shuffle_button)

    if 1 <= step <= 6:
        rolled.append(die_box(game))
        return []

    if step == 7:
        for _ in range(200):
            game.move_lit(TICK)

        game.paint()
        rolled.append(die_box(game))
        raise Done

    return []


def die_box(game):
    """Габарит следа кубика на кадре"""
    room = game.shuffle_button.inflate(24, 24)
    ink = [(x, y) for x in range(room.left, room.right)
           for y in range(room.top, room.bottom)
           if tuple(canvas.get_at((x, y))[:3]) != tuple(game.t[0])]

    if not ink:
        return None

    return (max(x for x, _ in ink) - min(x for x, _ in ink),
            max(y for _, y in ink) - min(y for _, y in ink))


holder.clear()
frame[0] = 0
random.seed(1)
set_events(die_events, "custom_map")
resize(1366)

try:
    Probe(canvas, 200, path, True)
except (Done, SystemExit):
    pass

turning, still = rolled[:-1], rolled[-1]
print(f"  след кубика на обороте {turning}, в покое {still}")

if None in rolled:
    problems.append("кубика на кадре не нашлось")
elif not any(box[0] > still[0] for box in turning):
    problems.append(f"кубик не проворачивается: след {turning} против {still} в покое")
elif len({box for box in turning}) < 3:
    problems.append(f"кубик дёрнулся, а не провернулся: {turning}")


# --- флот едет к своим местам ----------------------------------------------

# По кубику флот раскладывается заново. Прежде корабли оказывались на новых
# местах разом, одним кадром; теперь каждый едет от своего старого места и
# доворачивается по дороге. Смотрим на кадры поля: они обязаны отличаться
# друг от друга, а доехав — совпасть с флотом, поставленным сразу.
print()
print("=== флот едет к своим местам ===")

import hashlib

FLYING = 6



def board_mark(game):
    """Отпечаток поля — только его: кубик под мышью в это время разгорается"""
    return hashlib.blake2b(pygame.image.tobytes(
        canvas.subsurface(game.board_area), "RGB"), digest_size=8).hexdigest()


flight, turning = [], []


def shuffle_events():
    """Жмём кубик и смотрим, как флот разъезжается"""
    frame[0] += 1

    game = holder.get("self")
    if game is None:
        frame[0] = 0
        return []

    step = frame[0] - 1

    if step == WARM:
        game.clock = Ticking(TICK)
        return click_events(game.shuffle_button)

    if WARM < step <= WARM + FLYING:
        flight.append(board_mark(game))

        # Корабли, которые сейчас показаны повёрнутыми: их картинка не той
        # стороны, какой она стала после раскладки
        turning.append(sum(1 for ship in game.placement.ship_group
                           if ship.drawn()[0].get_size() != ship.image.get_size()))
        return []

    if step == WARM + FLYING + 1:
        # Доводим флот до места и сверяем с тем же флотом, поставленным сразу
        for _ in range(400):
            game.move_lit(16)

        game.paint()
        arrived = board_mark(game)

        for ship in game.placement.ship_group:
            ship.settle()

        game.paint()
        flight.append(arrived)
        flight.append(board_mark(game))
        raise Done

    return []


# Раскладку закрепляем: сколько кораблей встанет поперёк — дело случая, а
# проверка ждёт, что хоть один довернётся
random.seed(1)

set_events(shuffle_events, "custom_map")
frame[0] = 0
holder.clear()  # прежний экран уже закрыт и спрайты отпустил
resize(1366)
try:
    Probe(canvas, 200, path, True)
except (Done, SystemExit):
    pass

steps, arrived, at_once = flight[:FLYING], flight[FLYING], flight[FLYING + 1]

print(f"  кадров полёта {len(set(steps))} из {len(steps)}; "
      f"повёрнутых кораблей по кадрам {turning}")
print(f"  доехало {'как надо' if arrived == at_once else 'НЕ ТУДА'}")

if len(set(steps)) != len(steps):
    problems.append(f"кадры полёта повторяются: флот встал разом ({len(set(steps))} "
                    f"из {len(steps)})")
if not any(turning):
    problems.append("ни один корабль не показан повёрнутым — доворота не видно")
if arrived != at_once:
    problems.append("доехав, флот встал не туда, где стоит на самом деле")


# --- корабль на весу доворачивается ----------------------------------------

# Пробел поворачивает корабль в руке. Прежде он менял стороны одним кадром;
# теперь доворачивается. Меряем по самому кадру: корабль зелёный, других
# зелёных пятен на поле нет, и по его следу видно, как он идёт через косое
# положение — там след шире и той стороны, и другой.
print()
print("=== корабль на весу доворачивается ===")

#: Голова корабля — клетка, которую поворот оставляет на месте
HEAD = "голова"

#: Пустое поле светлой темы — на нём и смотрим углы габарита
EMPTY = (255, 255, 255)
spin_boxes, heads, held = [], [], {}


def green_trace(game):
    """Габарит зелёного следа на поле и сколько его вообще на кадре.

    Габарита мало: у корабля, растянутого в свой габарит, он ровно тот же,
    что у повёрнутого. Первая редакция этой проверки на том и обожглась —
    поворот заливал углы зелёным, а она докладывала, что всё хорошо. Пятно
    же при повороте своей площади не меняет, а при растягивании растёт.
    """
    spots = [(x, y) for x in range(game.board_area.left, game.board_area.right, 2)
             for y in range(game.board_area.top, game.board_area.bottom, 2)
             if tuple(canvas.get_at((x, y))[:3]) == game.green]

    if not spots:
        return None

    xs, ys = [spot[0] for spot in spots], [spot[1] for spot in spots]
    box = pygame.Rect(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

    # Сколько углов габарита пусты. У бруска наискось пусты все четыре, у
    # прямоугольника — ни одного: тем и отличается поворот от растягивания.
    # Поле здесь белое, так что видно и зелёную заливку углов, и чёрную
    empty = sum(1 for corner in (box.topleft, box.topright,
                                 box.bottomleft, box.bottomright)
                if tuple(canvas.get_at((min(max(corner[0], box.left + 4), box.right - 4),
                                        min(max(corner[1], box.top + 4),
                                            box.bottom - 4)))[:3]) == EMPTY)

    return (box.width, box.height, len(spots), empty)


def spin_events():
    """Берём корабль, ведём на поле и жмём пробел"""
    frame[0] += 1

    game = holder.get("self")
    if game is None:
        frame[0] = 0
        return []

    step = frame[0] - 1
    middle = game.board_area.center

    if step == WARM:
        game.clock = Ticking(TICK)
        ship = max(game.placement.ship_group, key=lambda one: one.length)
        held["ship"] = ship
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=ship.rect.center,
                                   button=1),
                pygame.event.Event(pygame.MOUSEMOTION, pos=middle, rel=(0, 0),
                                   buttons=(1, 0, 0))]

    if step == WARM + 1:
        held["лёжа"] = green_trace(game)
        return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0,
                                   unicode=" ")]

    if WARM + 1 < step <= WARM + 7:
        spin_boxes.append(green_trace(game))

        # Голова стоит на месте весь доворот — значит, корабль накрывает
        # её на каждом кадре. Крутись он вокруг своей середины, тело
        # уходило бы от головы прочь и возвращалось с другой стороны
        heads.append(tuple(canvas.get_at(held["ship"].pivot())[:3]) == game.green)
        return []

    if step == WARM + 8:
        for _ in range(400):
            game.move_lit(16)

        game.paint()
        held["на попа"] = green_trace(game)
        raise Done

    return []


set_events(spin_events, "custom_map")
frame[0] = 0
holder.clear()
try:
    Probe(canvas, 200, path, True)
except (Done, SystemExit):
    pass

flat, upright = held.get("лёжа"), held.get("на попа")
print(f"  след корабля (ширина, высота, пятен): лёжа {flat}, на попа {upright}")
print(f"  по дороге: {spin_boxes}")
print(f"  голова накрыта на кадрах: {heads}")

if not flat or not upright:
    problems.append(f"зелёного следа на поле не нашлось: лёжа {flat}, на попа {upright}")
elif flat[0] <= flat[1] or upright[1] <= upright[0]:
    problems.append(f"корабль не сменил сторону: лёжа {flat}, на попа {upright}")
else:
    # Между ними он идёт наискось: габарит и не тот, и не другой, и меняется
    if any(box is None or box[:2] in (flat[:2], upright[:2]) for box in spin_boxes):
        problems.append(f"корабль перевернулся разом: {spin_boxes}")
    if len({box[:2] for box in spin_boxes}) != len(spin_boxes):
        problems.append(f"след на довороте повторяется: {spin_boxes}")

    # И это поворот, а не растягивание: корабль своей площади не меняет...
    stays = min(flat[2], upright[2])
    if any(box[2] > stays * 1.25 for box in spin_boxes):
        problems.append(f"корабль на довороте раздаётся: пятен {[b[2] for b in spin_boxes]} "
                        f"против {stays} в покое — это растягивание, а не поворот")

    # ...и голову свою при этом не покидает
    if not all(heads):
        problems.append(f"корабль уходит от головы: накрыта на кадрах {heads}")

    # ...и хоть на одном кадре стоит наискось: у бруска наискось все четыре
    # угла габарита пусты, у растянутого прямоугольника — ни одного, чем бы
    # его ни залили
    if max(box[3] for box in spin_boxes) != 4:
        problems.append(f"корабль ни на одном кадре не стоит наискось: пустых углов "
                        f"{[b[3] for b in spin_boxes]} из четырёх")


# --- однопалубный не поворачивается ----------------------------------------

# Поворачивать его не во что: он квадратный, стороны у него одни и те же.
# Пока это разрешалось, пробел заставлял его крутиться вокруг себя ни за чем.
print()
print("=== однопалубный на пробел не отзывается ===")

alone = []


def alone_events():
    """Берём однопалубный, ведём на поле и жмём пробел"""
    frame[0] += 1

    game = holder.get("self")
    if game is None:
        frame[0] = 0
        return []

    step = frame[0] - 1

    if step == WARM:
        game.clock = Ticking(TICK)
        ship = min(game.placement.ship_group, key=lambda one: one.length)
        held["one"] = ship
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=ship.rect.center,
                                   button=1),
                pygame.event.Event(pygame.MOUSEMOTION, pos=game.board_area.center,
                                   rel=(0, 0), buttons=(1, 0, 0))]

    if step == WARM + 1:
        alone.append(green_trace(game))
        return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0,
                                   unicode=" ")]

    if WARM + 1 < step <= WARM + 6:
        alone.append(green_trace(game))
        return []

    if step == WARM + 7:
        alone.append(("на поле", game.placement.placed_count,
                      "боком", held["one"].flip))
        raise Done

    return []


set_events(alone_events, "custom_map")
frame[0] = 0
holder.clear()
try:
    Probe(canvas, 200, path, True)
except (Done, SystemExit):
    pass

standing, after = alone[:-1], alone[-1]
print(f"  однопалубный длиной {held['one'].length}: след {standing[0]}, "
      f"дальше {len(set(standing))} разных")
print(f"  после пробела: {after}")

if standing[0] is None or standing[0][0] != standing[0][1]:
    problems.append(f"взяли не однопалубный: след {standing[0]}")
if len(set(standing)) != 1:
    problems.append(f"однопалубный на пробел зашевелился: {standing}")
if after[3]:
    problems.append("однопалубный встал боком")
if after[1]:
    problems.append(f"пробел с кораблём в руке разложил флот: на поле {after[1]}")


# --- тень корабля в руке ---------------------------------------------------

# Клетки под кораблём в руке говорят, что будет, если его отпустить: жёлтые —
# встанет, красные — лёг бы вплотную к чужому борту, а между кораблями нужна
# клетка. Накрыл он чужой корпус — тени нет вовсе, и краснеет сам корпус.
print()
print("=== тень корабля в руке ===")

aim = {}


def edge(game, cell):
    """Цвет клетки у самого верха — туда картинка корабля не достаёт"""
    spot = game.layout.cell_rect(*cell)

    return tuple(canvas.get_at((spot.centerx, spot.top + 3))[:3])


def middle(game, cell):
    """Цвет середины клетки — там лежит корпус, если он там есть"""
    return tuple(canvas.get_at(game.layout.cell_rect(*cell).center)[:3])


def aim_events():
    """Ставим четырёхпалубный и водим над ним однопалубный"""
    frame[0] += 1

    game = holder.get("self")
    if game is None:
        frame[0] = 0
        return []

    step = frame[0] - WARM
    long = max(game.placement.ship_group, key=lambda one: one.length)
    small = min(game.placement.ship_group, key=lambda one: one.length)
    middle_cell = game.layout.cell_rect(4, 4).center

    if step == 0:
        game.clock = Ticking(TICK)
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=long.rect.center, button=1)]
    if step == 1:
        return [pygame.event.Event(pygame.MOUSEMOTION, pos=middle_cell, rel=(0, 0),
                                   buttons=(1, 0, 0))]
    if step == 2:
        return [pygame.event.Event(pygame.MOUSEBUTTONUP, pos=middle_cell, button=1)]

    if step == 3:
        aim["стоит на"] = sorted(long.cells or [])
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=small.rect.center, button=1)]

    # Однопалубный водим по трём местам: пустая вода, соседняя клетка и
    # прямо на корпусе
    places = {4: ("вода", (8, 8)), 6: ("борт", (2, 5)), 8: ("корпус", (5, 4))}

    if step in places:
        return [pygame.event.Event(pygame.MOUSEMOTION,
                                   pos=game.layout.cell_rect(*places[step][1]).center,
                                   rel=(0, 0), buttons=(1, 0, 0))]

    if step - 1 in places:
        name, cell = places[step - 1]
        aim[name] = (game.placement.aim, edge(game, cell),
                     middle(game, (3, 4)),
                     sum(1 for one in game.placement.ship_group if one.crossed))

    # Однопалубный за край не свесить — он в одну клетку. Берём трёхпалубный
    # и уводим его за правый край: часть секций клеток не найдёт, поставить
    # его туда нельзя, и тень обязана краснеть
    if step == 10:
        return [pygame.event.Event(pygame.MOUSEBUTTONUP, button=1,
                                   pos=game.layout.cell_rect(8, 8).center)]

    if step == 11:
        three = next(one for one in game.placement.ship_group
                     if one.length == 3 and not one.installed_map)
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=three.rect.center)]

    if step == 12:
        return [pygame.event.Event(pygame.MOUSEMOTION,
                                   pos=game.layout.cell_rect(9, 1).center,
                                   rel=(0, 0), buttons=(1, 0, 0))]

    if step == 13:
        aim["за краем"] = (game.placement.aim, edge(game, (9, 1)),
                           len(game.placement.aimed))

    if step == 14:
        raise Done

    return []


set_events(aim_events, "custom_map")
frame[0] = 0
holder.clear()
try:
    Probe(canvas, 200, path, True)
except (Done, SystemExit):
    pass

print(f"  четырёхпалубный стоит на {aim.get('стоит на')}")
for name in ("вода", "борт", "корпус"):
    got = aim.get(name)
    print(f"  {name}: прицел {got[0] if got else '—'}, клетка {got[1] if got else '—'}, "
          f"корпус {got[2] if got else '—'}, красных корпусов {got[3] if got else '—'}")

over = aim.get("за краем")
print(f"  за краем: прицел {over[0] if over else '—'}, клетка "
      f"{over[1] if over else '—'}, клеток под кораблём {over[2] if over else '—'}")

#: Вода и корпус на светлой теме — на ней и стоят эти бои
WATER, HULL = (255, 255, 255), drawing.GREEN_ON_LIGHT

if aim.get("стоит на") != [(3, 4), (4, 4), (5, 4), (6, 4)]:
    problems.append(f"четырёхпалубный встал не туда: {aim.get('стоит на')} — "
                    f"дальше проверять нечего")
else:
    if aim["вода"][:2] != ("пусто", HIGHLIGHT):
        problems.append(f"над пустой водой тень {aim['вода'][:2]}, а ждали жёлтую")
    if aim["борт"][:2] != ("рядом", SHIP_TOO_CLOSE):
        problems.append(f"у чужого борта тень {aim['борт'][:2]}, а ждали красную")
    if aim["корпус"][:2] != ("занято", WATER):
        problems.append(f"на корпусе тень {aim['корпус'][:2]}, а её быть не должно")

    # Красный корпус — только под накрывшим его кораблём
    if aim["корпус"][2:] != (SHIP_TOO_CLOSE, 1):
        problems.append(f"накрытый корпус {aim['корпус'][2]} при {aim['корпус'][3]} "
                        f"красных, а ждали красный и один")
    for name in ("вода", "борт"):
        if aim[name][2:] != (HULL, 0):
            problems.append(f"{name}: корпус {aim[name][2]} при {aim[name][3]} красных, "
                            f"а краснеть ему не с чего")

    # Свесившийся за край: клетки нашлись не под всеми секциями, и тень такая
    # же красная, как у всякого места, куда корабль не встанет
    if over is None:
        problems.append("корабль за край не заводился — проверять нечего")
    else:
        if over[2] >= 3:
            problems.append(f"корабль не свесился за край: клеток под ним "
                            f"{over[2]} из трёх — проверка прошла вхолостую")
        elif over[:2] != ("мимо", SHIP_TOO_CLOSE):
            problems.append(f"за краем поля тень {over[:2]}, а ждали красную")


# --- экран не пересобирается сам по себе -----------------------------------

# Каркас пересобирает экран, когда меняется размер холста. Стоит экрану
# занять поле каркаса своим значением, сверка перестаёт сходиться, и
# пересборка идёт каждый кадр — со всеми спрайтами, какие на экране есть.
builds = [0]


class CountingProbe(Probe):
    def build(self):
        builds[0] += 1
        super().build()


def idle_events():
    frame[0] += 1
    if frame[0] > 8:
        raise Done

    return []


set_events(idle_events, "custom_map")
frame[0] = 0
try:
    CountingProbe(canvas, 200, path, True)
except (Done, SystemExit):
    pass

print(f"  расстановка без событий: {frame[0]} кадров, пересборок {builds[0]}")
if builds[0] > 1:
    problems.append(f"расстановка пересобралась {builds[0]} раз за {frame[0]} кадров")


# --- посторонние кнопки мыши -----------------------------------------------

# Корабль берут левой кнопкой. Пока проверяли одно нажатие, его снимали с поля
# и правой, и колесом: колесо приходит той же MOUSEBUTTONDOWN, номером 4 или 5.
taken = []
picked = [None]


def button_events():
    """Тычем в поставленный корабль правой, колесом и наконец левой"""
    frame[0] += 1

    if frame[0] == 1:
        return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)]

    game = holder["self"]
    if frame[0] in (2, 4, 6):
        picked[0] = next(ship for ship in game.placement.ship_group if ship.installed_map)
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                   button={2: 3, 4: 5, 6: 1}[frame[0]],
                                   pos=picked[0].rect.center)]

    if frame[0] in (3, 5, 7):
        taken.append((picked[0].installed_map, picked[0].hover,
                      game.placement.placed_count))
        if frame[0] == 7:
            raise Done

    return []


set_events(button_events, "custom_map")
frame[0] = 0
resize(1366)
try:
    Probe(canvas, 200, path, True)
except (Done, SystemExit):
    pass

for name, (placed, hover, count), want in zip(("правая", "колесо", "левая"), taken,
                                              (True, True, False)):
    bad = []
    if placed is not want:
        bad.append(f"{name}: корабль {'сняли' if want else 'не сняли'} с поля")
    if hover is not (not want):
        bad.append(f"{name}: корабль {'взяли' if want else 'не взяли'} в руку")

    print(f"  {name} кнопка: на поле {placed}, в руке {hover}, кораблей {count}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)

# Кнопка «В бой» — единственная дорога с расстановки в партию, и её ветку
# тоже правили: клик по кнопке больше не идёт дальше в корабли
for name, shuffled in (("полный флот", True), ("неполный флот", False)):
    def go_events(shuffled=shuffled):
        frame[0] += 1

        if frame[0] == 1 and shuffled:
            return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)]
        if frame[0] == 2:
            return click_events(holder["self"].go)
        if frame[0] > 6:
            raise Done

        return []

    set_events(go_events, "custom_map")
    frame[0] = 0
    started = True
    try:
        Probe(canvas, 200, path, True)
    except (Done, SystemExit):
        started = False

    game = holder["self"]
    hands = sum(1 for ship in game.placement.ship_group if ship.hover)

    bad = []
    if started is not shuffled:
        bad.append(f"«В бой» при {name}: экран "
                   f"{'закрылся' if started else 'остался открыт'}")

    # Живой кнопка бывает ровно тогда, когда флот расставлен: нажатие
    # вхолостую молча ничего не делало, и по кнопке этого было не понять
    if game.go.active is not shuffled:
        bad.append(f"«В бой» при {name}: кнопка "
                   f"{'жива' if game.go.active else 'погашена'}")
    if hands:
        bad.append(f"«В бой» при {name}: клик подхватил {hands} корабля")

    print(f"  «В бой», {name}: кораблей {game.placement.placed_count}, "
          f"{'ушли в партию' if started else 'остались на расстановке'}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)


# --- бой -------------------------------------------------------------------

random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
#: Настоящая пауза бота — на ней держится проверка ниже. Всё остальное
#: гоняем без неё: партия целиком в проверке иначе тянулась бы минуту
BOT_PAUSE = play.BOT_SHOT_DELAY
play.BOT_SHOT_DELAY = 0  # бот стреляет каждый кадр, а не раз в 450 мс

board, positions = play.Bot(3, [[0] * 10 for _ in range(10)]).result()


class Stub:
    """Экран расстановки подменяем готовым полем"""

    #: Крестиком с него не уходили — бой начинается
    left = False

    def __init__(self, *a, **k):
        pass

    def result(self):
        return board, [list(ship) for ship in positions]


play.Customization = Stub


#: Что за партию легло на поля: отметки рисуются, а не берутся картинкой,
#: поэтому смотрим на них в бою, а не после — экран отпускает спрайты
drawn = {"игрок": 0, "бот": 0, "размеры": set(), "клетки": set(), "не свои": set()}


def same_as_drawn(sprite, colours, inset=0):
    """Та ли это плитка, что нарисовал бы mark_glyph в размер клетки.

    Размера мало: растянутая из сотни пикселей плитка тоже придёт нужного
    размера, только мягче — сверяем пиксели.
    """
    want = mark_glyph(colours, sprite.image.get_width(), inset)

    return (pygame.image.tobytes(sprite.image, "RGBA")
            == pygame.image.tobytes(want, "RGBA"))


def is_mark(sprite, colours):
    """Легла ли на спрайт наша плитка: крест в середине, заливка в углу"""
    picture = sprite.image
    across = picture.get_width() // 2
    middle = picture.get_at((across, picture.get_height() // 2))[:3]

    # Заливку смотрим по середине верхнего края: в углу у попадания игрока
    # лежит сам крест — он идёт от угла до угла
    fill = picture.get_at((across, 1))[:3]

    return (max(abs(a - b) for a, b in zip(middle, colours[1])) < 40
            and max(abs(a - b) for a, b in zip(fill, colours[0])) < 40)


class Battle(play.PlayWithBot):
    def map_draw(self):
        holder["self"] = self

        for cell in list(self.all_sprites_1) + list(self.all_sprites_2):
            if is_mark(cell, MARK_HIT):
                drawn["игрок"] += 1
                drawn["размеры"].add(cell.image.get_width())
                drawn["клетки"].add(cell.size - 1)
                if not same_as_drawn(cell, MARK_HIT, MARK_INSET):
                    drawn["не свои"].add("попадание игрока")

        for mark in self.battle.bot_hit_group:
            if is_mark(mark, MARK_BOT):
                drawn["бот"] += 1
                if not same_as_drawn(mark, MARK_BOT, MARK_INSET):
                    drawn["не свои"].add("попадание бота")

        super().map_draw()


def painted(cell, game):
    """Клетка закрашена не фоном — значит на ней отметка"""
    import pygame.surfarray as sa

    return bool((sa.array3d(cell.image) != list(game.t[0])).any())


def marks():
    """Что нарисовано на полях"""
    game = holder["self"]

    return ({sprite.pos for sprite in game.battle.bot_hit_group},
            {cell.pos for cell in game.all_sprites_1 if painted(cell, game)},
            {cell.pos for cell in game.all_sprites_2 if painted(cell, game)},
            {(sprite.rect.x, sprite.rect.y) for sprite in game.ships})


def expected():
    """То же самое, посчитанное по спискам ходов"""
    game = holder["self"]
    # Корабль рисуется одним телом, а не по клетке на палубу: внутри него
    # сетке не место
    ships = set()
    for ship in game.ship_cells:
        body = None
        for column, row in ship:
            cell = game.layout.cell_rect(column, row)
            body = cell if body is None else body.union(cell)

        ships.add((body.x + 1, body.y + 1))

    state = game.battle

    # Отметки, которые ещё летят волной: поле про них уже знает, а на экране
    # их пока нет — кольцо вокруг потопленного корабля открывается от головы
    # к корме, а не разом. Ждут по полям отдельно: одна и та же клетка на
    # чужом поле может быть давно открыта
    own = {cell.pos for cell in game.all_sprites_1 if cell.pending is not None}
    enemy = {cell.pos for cell in game.all_sprites_2 if cell.pending is not None}

    return ({pos for pos in state.open_cell_bot if game.board[pos[1]][pos[0]] == 1},
            {pos for pos in list(state.open_cell_bot) + list(state.marked_player)
             if game.board[pos[1]][pos[0]] == 0} - own,
            set(state.open_cell_player) - enemy,
            ships)


NAMES = ("попадания бота", "промахи на своём поле", "отметки на поле врага",
         "клетки своих кораблей")
CELLS = [(column, row) for column in range(10) for row in range(10)]
random.shuffle(CELLS)
BATTLE_WIDTHS = (1024, 1200, 1366, 1700, 2048, 2400)
resizes = [0]
checked = [0]


def check_battle():
    bad = [f"{name}: {sorted(got ^ want)}"
           for name, got, want in zip(NAMES, marks(), expected()) if got != want]
    checked[0] += 1
    problems.extend(bad)

    return bad


def battle_events():
    frame[0] += 1
    if frame[0] == 1:
        return []  # экран ещё не нарисован, ссылки на него нет

    bad = check_battle()
    if bad:
        print(f"  бой, кадр {frame[0]}: РАСХОЖДЕНИЕ {'; '.join(bad)}")
        raise Done

    if frame[0] > 140:
        raise Done

    if frame[0] % 7 == 0:
        resizes[0] += 1
        resize(BATTLE_WIDTHS[resizes[0] % len(BATTLE_WIDTHS)])
        return []

    if holder["self"].battle.turn % 2 == 0 and CELLS:
        cell = holder["self"].layout_bot.cell_rect(*CELLS.pop())
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=(cell.centerx, cell.centery))]

    return []


class Ended:
    """Экран завершения не запускаем; бой спрашивает у него, куда дальше"""

    outcome = None

    def __init__(self, *args, **values):
        pass


set_events(battle_events, "play")
play.GameOver = Ended

#: Отметки, всплывшие впустую: клетка пошла всплывать, а картинка на ней та
#: же самая. Игрок прочитал бы это как новую отметку там, где давно всё
#: открыто. Ловится это на потоплениях: кольцо вокруг убитого корабля
#: задевает и клетки прежнего кольца, и те, куда уже стреляли.
wasted = []
plain_land = play.Cell.land


def counted_land(self):
    """Та же посадка отметки, только считаем всплывшие впустую"""
    was = pygame.image.tobytes(self.image, "RGBA")

    plain_land(self)

    if pygame.image.tobytes(self.image, "RGBA") == was:
        wasted.append(self.pos)


play.Cell.land = counted_land

frame[0] = 0
resize(1366)
try:
    Battle(canvas, 200, path, 300, 3, False, None, "Тест")
except Done:
    pass

play.Cell.land = plain_land

print(f"  отметок всплыло впустую: {len(wasted)}")
if wasted:
    problems.append(f"отметка всплывает на уже открытых клетках: "
                    f"{sorted(set(wasted))[:6]} ({len(wasted)} за партию)")

print(f"  бой: {checked[0]} сверок за партию, пересборок {resizes[0]}, "
      f"выстрелов игрока {len(holder['self'].battle.open_cell_player)}, "
      f"бота {len(holder['self'].battle.open_cell_bot)}")

# Отметки попаданий рисуются, а не берутся картинкой в сотню пикселей, и
# рисуются сразу в размер клетки. Считали их по ходу партии: к её концу
# экран отпускает спрайты, и после боя считать уже нечего.
print(f"  отметки за партию: попаданий игрока {drawn['игрок']}, бота {drawn['бот']}; "
      f"размер {drawn['размеры']} при клетке {drawn['клетки']}")
if not drawn["игрок"] or not drawn["бот"]:
    problems.append(f"отметки попаданий не нарисовались: {drawn}")
if drawn["размеры"] != drawn["клетки"]:
    problems.append(f"отметки размером {drawn['размеры']}, а клетки {drawn['клетки']}")
if drawn["не свои"]:
    problems.append(f"отметки не совпали с нарисованными: {sorted(drawn['не свои'])}")
# --- корабль на своём поле в бою -------------------------------------------

# Корабль рисовали по клетке на палубу, и каждая была на пиксель уже своей
# ячейки — как ячейки поля, ради сетки между ними. Внутри корабля сетка ни к
# чему: поперёк тела шли тёмные полосы.
solid = {}


def solid_events():
    """Просто доводим бой до первого кадра"""
    frame[0] += 1
    game = holder.get("self")
    if game is None:
        frame[0] = 0
        return []

    # Мышь ведём вторым кадром, а не первым: на первом поле ещё стоит по
    # прошлой ширине окна, и курсор осел бы на клетке, которая там была
    if frame[0] == 2:
        return [pygame.event.Event(pygame.MOUSEMOTION,
                                   pos=game.layout_bot.cell_rect(2, 2).center,
                                   rel=(0, 0), buttons=(0, 0, 0))]

    if frame[0] == 3:
        solid["чужое поле"] = [cell.pos for cell in game.all_sprites_2 if cell.pointed]
        solid["своё поле"] = [cell.pos for cell in game.all_sprites_1 if cell.pointed]
        solid["цвет"] = next(
            (tuple(cell.image.get_at((1, 1))[:3]) for cell in game.all_sprites_2
             if cell.pos == (2, 2)), None)

        longest = max(game.ship_cells, key=len)
        body = None
        for column, row in longest:
            cell = game.layout.cell_rect(column, row)
            body = cell if body is None else body.union(cell)

        # Идём по середине тела и считаем, сколько точек не зелёные
        middle = body.centery if body.width > body.height else body.centerx
        if body.width > body.height:
            line = [canvas.get_at((x, middle))[:3] for x in range(body.left + 2, body.right - 2)]
        else:
            line = [canvas.get_at((middle, y))[:3] for y in range(body.top + 2, body.bottom - 2)]

        solid["палуб"] = len(longest)
        solid["дырок"] = sum(1 for colour in line
                             if tuple(colour) != game.battle.green)
        solid["точек"] = len(line)

        # Стреляем в ту же клетку: обстрелянную курсор красить не должен —
        # под серым пропала бы отметка, которая и есть ответ поля.
        # Заодно считаем щелчки: экран берёт их у sound
        clicks[0] = 0
        game.sound = counter
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=game.layout_bot.cell_rect(2, 2).center)]

    if frame[0] == 4:
        # Выстрел прошёл — щёлкнуло. Бьём в ту же клетку ещё раз
        solid["выстрел"] = (clicks[0], (2, 2) in game.battle.open_cell_player)
        clicks[0] = 0
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=game.layout_bot.cell_rect(2, 2).center)]

    if frame[0] == 5:
        # По обстрелянной — молча: ничего не произошло, щёлкать не о чем
        solid["повторно"] = clicks[0]
        clicks[0] = 0

        game.battle.turn = 1  # ход противника
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=game.layout_bot.cell_rect(5, 5).center)]

    if frame[0] == 6:
        solid["не свой ход"] = clicks[0]
        game.battle.turn = 0
        return [pygame.event.Event(pygame.MOUSEMOTION, pos=(0, 0), rel=(0, 0),
                                   buttons=(0, 0, 0))]

    if frame[0] == 7:
        return [pygame.event.Event(pygame.MOUSEMOTION,
                                   pos=game.layout_bot.cell_rect(2, 2).center,
                                   rel=(0, 0), buttons=(0, 0, 0))]

    if frame[0] == 8:
        shot = next(cell for cell in game.all_sprites_2 if cell.pos == (2, 2))
        solid["обстрелянная"] = (
            (2, 2) in game.battle.open_cell_player,
            tuple(shot.image.get_at((1, 1))[:3]))

        # Растягиваем окно, не трогая мышь: клетки соберутся заново, а
        # события мыши не придёт. Курсор обязан найтись сам — иначе серая
        # клетка пропадала бы до первого движения мыши.
        #
        # Указатель ставим по-настоящему: экран спрашивает его у системы, а
        # не у наших событий
        pygame.mouse.set_pos(game.layout_bot.cell_rect(7, 4).center)
        solid["мышь"] = pygame.mouse.get_pos()
        resize(2048)
        return []

    if frame[0] == 9:
        solid["после растягивания"] = [cell.pos for cell in game.all_sprites_2
                                       if cell.pointed]
        raise Done

    return []


clicks = [0]
counter = type("Клик", (), {"play": lambda self: clicks.__setitem__(0, clicks[0] + 1)})()

set_events(solid_events, "play")
frame[0] = 0
resize(1366)
try:
    Battle(canvas, 200, path, 300, 3, False, None, "Тест")
except (Done, SystemExit):
    pass

print(f"  корабль в {solid.get('палуб')} палубы: по телу {solid.get('точек')} точек, "
      f"не зелёных {solid.get('дырок')}")
if solid.get("дырок"):
    problems.append(f"поперёк корабля идёт сетка: {solid['дырок']} точек из "
                    f"{solid['точек']}")

print(f"  курсор в бою: на чужом поле {solid.get('чужое поле')} цветом "
      f"{solid.get('цвет')}, на своём {solid.get('своё поле')}")
if solid.get("чужое поле") != [(2, 2)]:
    problems.append(f"курсор на чужом поле: {solid.get('чужое поле')}, ждали [(2, 2)]")
if solid.get("цвет") != CELL_POINTED:
    problems.append(f"клетка под курсором {solid.get('цвет')}, а не {CELL_POINTED}")
if solid.get("своё поле"):
    problems.append(f"курсор забрёл на своё поле: {solid.get('своё поле')}")

heard, went = solid.get("выстрел", (0, False))
print(f"  щелчки: выстрел прошёл {went}, щелчков {heard}; по обстрелянной "
      f"{solid.get('повторно')}; не в свой ход {solid.get('не свой ход')}")
if not went:
    problems.append("выстрел не прошёл — про звук замер ничего не сказал")
if heard != 1:
    problems.append(f"прошедший выстрел щёлкнул {heard} раз, ждали один")
if solid.get("повторно"):
    problems.append(f"по обстрелянной клетке щёлкнуло {solid['повторно']} раз")
if solid.get("не свой ход"):
    problems.append(f"не в свой ход щёлкнуло {solid['не свой ход']} раз")

fired, colour = solid.get("обстрелянная", (False, None))
print(f"  обстрелянная клетка под курсором: стреляли {fired}, цвет {colour}")
if not fired:
    problems.append("выстрел не прошёл — про обстрелянную клетку замер ничего не сказал")
if colour == CELL_POINTED:
    problems.append("курсор закрасил обстрелянную клетку — отметка пропала")

# После пересборки клетки заводятся заново, а события мыши не приходит:
# курсор обязан найти себя сам. Ширина сменилась, поэтому клетка под мышью
# другая — сверяем не номер, а то, что она ровно одна
print(f"  после растягивания окна: мышь на {solid.get('мышь')}, "
      f"курсор на {solid.get('после растягивания')}")
if len(solid.get("после растягивания") or []) != 1:
    problems.append(f"после пересборки курсор на {solid.get('после растягивания')}, "
                    f"ждали одну клетку под мышью")



# --- бот держит паузу ------------------------------------------------------

# Пауза перед ходом бота отсчитывается с того мига, как ход перешёл. Пока её
# считали от прошлого выстрела самого бота, она успевала выйти, пока игрок
# целился, — и бот отвечал в тот же кадр, в котором игрок промахнулся.
print()
print("=== бот отвечает не в тот же кадр ===")

answer = {}
play.BOT_SHOT_DELAY = BOT_PAUSE


def pause_events():
    """Долго целимся, промахиваемся и ждём ответа"""
    frame[0] += 1

    game = holder.get("self")
    if game is None:
        frame[0] = 0
        return []

    if frame[0] < WARM:
        return []

    # Целимся дольше, чем длится сама пауза: с этого и начиналась беда
    if "прицел" not in answer:
        answer["прицел"] = pygame.time.get_ticks()
        return []

    if "выстрел" not in answer:
        if pygame.time.get_ticks() - answer["прицел"] < BOT_PAUSE * 1.5:
            time.sleep(0.005)
            return []

        empty = next(cell for cell in game.all_sprites_2
                     if game.board_bot[cell.pos[1]][cell.pos[0]] == 0
                     and cell.pos not in game.battle.open_cell_player)
        answer["выстрел"] = pygame.time.get_ticks()

        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=empty.rect.center,
                                   button=1)]

    if game.battle.open_cell_bot:
        answer["ответ"] = pygame.time.get_ticks()
        raise Done

    if pygame.time.get_ticks() - answer["выстрел"] > BOT_PAUSE * 4:
        raise Done  # бот не ответил вовсе — скажем об этом ниже

    time.sleep(0.005)
    return []


holder.clear()
frame[0] = 0
set_events(pause_events, "play")
resize(1366)

try:
    Battle(canvas, 200, path, 300, 3, False, None, "Тест")
except (Done, SystemExit):
    pass

play.BOT_SHOT_DELAY = 0

aimed = answer.get("выстрел", 0) - answer.get("прицел", 0)
waited = answer.get("ответ", 0) - answer.get("выстрел", 0)

print(f"  пауза {BOT_PAUSE} мс: игрок целился {aimed} мс, бот ответил через {waited} мс")

#: Меньше этого ход бота сливается с ходом игрока. Своё число, а не доля
#: паузы: возьми мы долю, проверка подстроилась бы под любую — хоть под ноль
TOGETHER = 200

if "ответ" not in answer:
    problems.append(f"бот не ответил за {BOT_PAUSE * 4} мс")
elif waited < TOGETHER:
    problems.append(f"бот ответил через {waited} мс после хода игрока — "
                    f"ходят как будто разом")
elif waited < BOT_PAUSE * 0.7:
    problems.append(f"бот ответил через {waited} мс, а пауза {BOT_PAUSE} мс")


# --- рамка хода перетекает -------------------------------------------------

# Рамка обводит поле, по которому сейчас стреляют. Ход переходит — она гаснет
# на одном поле и разгорается на другом, а не перескакивает: с паузой бота
# это стало видимым событием, а не отметкой об итоге.
print()
print("=== рамка хода перетекает ===")

edges = []
play.BOT_SHOT_DELAY = BOT_PAUSE


def edge_colour(layout):
    """Цвет рамки поля на кадре"""
    box = layout.rect.inflate(BOARD_BORDER * 2, BOARD_BORDER * 2)

    return tuple(canvas.get_at((box.centerx, box.y + 1))[:3])


def frame_events():
    """Стреляем мимо и смотрим, как ход переходит к боту"""
    frame[0] += 1

    game = holder.get("self")
    if game is None:
        frame[0] = 0
        return []

    step = frame[0] - 1 - WARM
    if step < 0:
        return []

    if step == 0:
        game.clock = Ticking(TICK)
        for _ in range(200):
            game.move_lit(TICK)  # рамка доехала до чужого поля

        game.paint()
        edges.append(("до выстрела", edge_colour(game.layout_bot),
                      edge_colour(game.layout)))

        empty = next(cell for cell in game.all_sprites_2
                     if game.board_bot[cell.pos[1]][cell.pos[0]] == 0
                     and cell.pos not in game.battle.open_cell_player)

        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=empty.rect.center,
                                   button=1)]

    if 1 <= step <= 4:
        edges.append((f"кадр {step}", edge_colour(game.layout_bot),
                      edge_colour(game.layout)))
        return []

    if step == 5:
        for _ in range(200):
            game.move_lit(TICK)

        game.paint()
        edges.append(("доехало", edge_colour(game.layout_bot),
                      edge_colour(game.layout)))
        raise Done

    return []


holder.clear()
frame[0] = 0
set_events(frame_events, "play")
resize(1366)

try:
    Battle(canvas, 200, path, 300, 3, False, None, "Тест")
except (Done, SystemExit):
    pass

play.BOT_SHOT_DELAY = 0

for name, enemy, own in edges:
    print(f"  {name:12s} чужое {enemy}, своё {own}")

lit, plain = tuple(play.TURN_COLOR), edges[0][2]
midway = [(enemy, own) for name, enemy, own in edges[1:-1]]

if edges[0][1] != lit:
    problems.append(f"до выстрела рамка на чужом поле {edges[0][1]}, а ждали {lit}")
if edges[-1][1:] != (plain, lit):
    problems.append(f"доехав, рамки {edges[-1][1:]}, а ждали {(plain, lit)}")
if any(lit in pair or plain in pair for pair in midway):
    problems.append(f"рамка перескочила, а не перетекла: {midway}")
if len({pair for pair in midway}) != len(midway):
    problems.append(f"цвета рамки на переходе повторяются: {midway}")


# --- отметка выстрела наплывает --------------------------------------------

# Отметка не возникает готовой, а приходит крупнее клетки и садится в неё —
# как печать, которую прижали. Меряем по самому кадру и по тому, что на нём
# поменялось: цвет отметки для этого знать не нужно, а размер её чернил —
# ровно то, что игрок и видит.
print()
print("=== отметка выстрела наплывает ===")

pop = {"кадры": [], "клетка": None}


def changed_box(before, room):
    """Габарит того, что поменялось на этом куске холста"""
    now = canvas.subsurface(room)
    spots = [(x, y) for x in range(room.width) for y in range(room.height)
             if before.get_at((x, y))[:3] != now.get_at((x, y))[:3]]

    if not spots:
        return None

    xs, ys = [spot[0] for spot in spots], [spot[1] for spot in spots]

    return (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)


def pop_events():
    """Стреляем по длинному кораблю и смотрим на отметку кадр за кадром"""
    frame[0] += 1

    game = holder.get("self")
    if game is None:
        frame[0] = 0
        return []

    step = frame[0] - 1

    if step == WARM:
        game.clock = Ticking(TICK)

        # Целимся в середину длинного корабля: однопалубный утонет с первого
        # выстрела, и вокруг него разом откроется кольцо отметок
        long = max(game.battle.ship_cells_bot, key=len)
        cell = next(one for one in game.all_sprites_2
                    if one.pos == tuple(long[len(long) // 2]))

        pop["клетка"] = cell
        pop["место"] = pygame.Rect(0, 0, 200, 200)
        pop["место"].center = cell.rect.center
        pop["до"] = canvas.subsurface(pop["место"]).copy()

        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=cell.rect.center,
                                   button=1)]

    if WARM < step <= WARM + 6:
        pop["кадры"].append(changed_box(pop["до"], pop["место"]))
        return []

    if step == WARM + 7:
        for _ in range(400):
            game.move_lit(TICK)

        game.paint()
        pop["доехало"] = changed_box(pop["до"], pop["место"])
        raise Done

    return []


holder.clear()
frame[0] = 0
set_events(pop_events, "play")
resize(1366)

try:
    Battle(canvas, 200, path, 300, 3, False, None, "Тест")
except (Done, SystemExit):
    pass

# И с выключенными анимациями наплыва нет вовсе. Проверяем саму отрисовку, а
# не то, кто заводит наплыв: отметка бота рождается прямо в ней, и запрети мы
# наплыв только там, где его заводят, она мигнула бы крупной ровно на один
# кадр — до того, как его успеют погасить.
game = holder["self"]
game.battle.popping = [pop["клетка"]]
pop["клетка"].pop.snap(1)

game.paint()
lively = canvas.subsurface(pop["место"]).copy()

drawing.set_motion(False)
game.paint()
quiet = canvas.subsurface(pop["место"]).copy()
drawing.set_motion(True)

game.battle.popping = []
pop["клетка"].pop.snap(0)
game.paint()
plain = canvas.subsurface(pop["место"]).copy()

def same(one, other):
    return pygame.image.tobytes(one, "RGB") == pygame.image.tobytes(other, "RGB")

print(f"  с анимациями наплыв {'виден' if not same(lively, plain) else 'НЕ ВИДЕН'}, "
      f"без них {'нет' if same(quiet, plain) else 'ВСЁ РАВНО ЕСТЬ'}")

if same(lively, plain):
    problems.append("наплыв не доезжает до кадра: с ним и без него одно и то же")
if not same(quiet, plain):
    problems.append("выключенные анимации не гасят наплыв отметки")

steps, arrived = pop["кадры"], pop.get("доехало")
side = pop["клетка"].rect.width if pop["клетка"] is not None else 0


print(f"  клетка {side}, отметка по кадрам {steps}, доехала до {arrived}")

if None in steps or arrived is None:
    problems.append(f"отметки на кадре не нашлось: {steps}, доехало {arrived}")
elif arrived[0] > side or arrived[1] > side:
    problems.append(f"доехав, отметка {arrived} больше клетки {side}")
else:
    # Приходит крупнее клетки и уменьшается — кадр за кадром, ни разу не
    # прибавив
    if steps[0][0] <= side:
        problems.append(f"отметка пришла размером {steps[0]} при клетке {side} — "
                        f"наплыва нет")
    if any(later[0] > earlier[0] for earlier, later in zip(steps, steps[1:])):
        problems.append(f"отметка на наплыве растёт: {steps}")
    if len({box[0] for box in steps}) < len(steps) - 1:
        problems.append(f"отметка стоит на месте, а не наплывает: {steps}")


# --- кольцо открывается волной ---------------------------------------------

# Клетки вокруг потопленного корабля открываются одна за другой, от головы к
# корме, а не все разом. Считаем по кадру, сколько их уже открылось.
print()
print("=== кольцо открывается волной ===")

wave = {"кадры": [], "кольцо": 0}


def wave_events():
    """Топим длинный корабль и смотрим, как открывается кольцо вокруг него"""
    frame[0] += 1

    game = holder.get("self")
    if game is None:
        frame[0] = 0
        return []

    step = frame[0] - 1 - WARM
    if step < 0:
        return []

    if step == 0:
        game.clock = Ticking(TICK)
        wave["корабль"] = max(game.battle.ship_cells_bot, key=len)

    # Топим корабль палуба за палубой: попадание не отдаёт ход боту
    decks = wave.get("корабль") or []
    if step < len(decks):
        # Перед решающим выстрелом снимаем поле: кольцо ещё закрыто целиком,
        # и по этим цветам потом видно, какая клетка открылась. Снимать его
        # позже нельзя — часть кольца уже легла бы и попала в снимок
        if step == len(decks) - 1:
            wave["до"] = {one.pos: canvas.get_at(one.rect.center)[:3]
                          for one in game.all_sprites_2}

        cell = next(one for one in game.all_sprites_2 if one.pos == tuple(decks[step]))
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=cell.rect.center,
                                   button=1)]

    if step == len(decks):
        ring = {cell for cell, _far in wave["роздано"]}
        wave["клетки"] = [one for one in game.all_sprites_2 if one.pos in ring]
        wave["кольцо"] = len(wave["клетки"])

    if len(decks) <= step <= len(decks) + 12:
        opened = sum(1 for one in wave["клетки"]
                     if canvas.get_at(one.rect.center)[:3] != wave["до"][one.pos])
        wave["кадры"].append(opened)
        return []

    if step > len(decks) + 12:
        raise Done

    return []


# Кольцо, роздано клеткам на потоплении, нужно знать заранее: к моменту
# замера корабль из списка живых уже вычеркнут
plain_around = play.Battle.sunk_around


def remembered(self, side=0):
    ring = plain_around(self, side)
    if ring and side == 0:
        wave["роздано"] = ring

    return ring


play.Battle.sunk_around = remembered

holder.clear()
frame[0] = 0
set_events(wave_events, "play")
resize(1366)

try:
    Battle(canvas, 200, path, 300, 3, False, None, "Тест")
except (Done, SystemExit):
    pass

# С выключенными анимациями кольцо ждать не должно: игрок, который их
# выключил, увидел бы, как клетки открываются с запозданием без всякой на то
# причины
drawing.set_motion(False)
quick, wave = wave, {"кадры": [], "кольцо": 0}

holder.clear()
frame[0] = 0
try:
    Battle(canvas, 200, path, 300, 3, False, None, "Тест")
except (Done, SystemExit):
    pass

drawing.set_motion(True)
play.Battle.sunk_around = plain_around

at_once, wave = wave["кадры"], quick
print(f"  без анимаций: {at_once}")
if not at_once or len(set(at_once)) != 1:
    problems.append(f"без анимаций кольцо всё равно открывается волной: {at_once}")

opened = wave["кадры"]
print(f"  кольцо из {wave['кольцо']} клеток открывается: {opened}")

if wave["кольцо"] < 8:
    problems.append(f"кольцо всего из {wave['кольцо']} клеток — волну на нём не увидеть")
elif not opened:
    problems.append("кольцо не открылось вовсе")
else:
    if opened[0] >= wave["кольцо"]:
        problems.append(f"кольцо открылось разом: первым же кадром {opened[0]} "
                        f"из {wave['кольцо']}")
    if opened[-1] != wave["кольцо"]:
        problems.append(f"кольцо открылось не до конца: {opened[-1]} "
                        f"из {wave['кольцо']}")
    if any(later < earlier for earlier, later in zip(opened, opened[1:])):
        problems.append(f"кольцо то открывается, то закрывается: {opened}")
    if len(set(opened)) < 3:
        problems.append(f"кольцо открылось в один шаг, а не волной: {opened}")


# Кольцо вокруг потопленного корабля не берёт клетки, на которых отметка уже
# стоит. Два корабля через клетку делят её кольца между собой, и второе
# потопление возвращало бы её заново — а на поле она давно открыта.
print()
print("=== кольцо вокруг потопленного не берёт открытые клетки ===")

rings = {}

# Своё поле: обведённые клетки не попадают в open_cell_bot — бот по ним ещё
# может выстрелить, — и живут отдельным списком
own = play.Battle()
# Первый корабль двухпалубный: клетка наискось от него соседит сразу с
# двумя палубами и без отсева попала бы в кольцо дважды
own.ship_cells_player = [[(1, 1), (1, 2)], [(3, 1)]]
own.open_cell_bot = [(1, 1), (1, 2)]
rings["своё, первый"] = own.sunk_around(1)

own.marked_player.extend(cell for cell, _far in rings["своё, первый"])
own.open_cell_bot.append((3, 1))
rings["своё, второй"] = own.sunk_around(1)

# Чужое поле: там обведённые ложатся в те же open_cell_player
enemy = play.Battle()
enemy.ship_cells_bot = [[(1, 1), (1, 2)], [(3, 1)]]
enemy.open_cell_player = [(1, 1), (1, 2)]
rings["чужое, первый"] = enemy.sunk_around()

enemy.open_cell_player.extend(cell for cell, _far in rings["чужое, первый"])
enemy.open_cell_player.append((3, 1))
rings["чужое, второй"] = enemy.sunk_around()

# Кольцо приходит парами «клетка — насколько ждать»: волна открывает его
# от головы корабля, а не разом
for side in ("своё", "чужое"):
    first = [cell for cell, _far in rings[f"{side}, первый"]]
    second = [cell for cell, _far in rings[f"{side}, второй"]]
    shared = sorted(set(first) & set(second))

    print(f"  {side} поле: первое кольцо {len(first)} клеток, второе {len(second)}, "
          f"общих {shared or 'нет'}")

    if not first or not second:
        problems.append(f"{side} поле: кольцо пустое — проверять нечего")
    if shared:
        problems.append(f"{side} поле: кольцо снова берёт открытые клетки {shared}")
    for name, ring in (("первом", first), ("втором", second)):
        if len(ring) != len(set(ring)):
            problems.append(f"{side} поле: в {name} кольце повторы — "
                            f"{len(ring)} клеток на {len(set(ring))} разных")


# Две партии не мешают друг другу: ход боя лежит в объекте, а не переменными
# уровня модуля. Пока он был в модуле, вторая партия в том же процессе
# начиналась бы с чужими выстрелами, и её спасал только reset_game().
print()
print("=== две партии независимы ===")
first, second = play.Battle(), play.Battle()
first.open_cell_player.append((0, 0))
first.turn = 7
first.hits_by_player = 3
first.bot_hit_group.add(pygame.sprite.Sprite())

separate = []
if second.open_cell_player or second.turn or second.hits_by_player:
    separate.append("вторая партия унаследовала ход первой")
if len(second.bot_hit_group):
    separate.append("отметки попаданий общие")
if len(first.open_cell_player) != 1 or first.turn != 7:
    separate.append("первая партия потерялась")

print(f"  первая: ход {first.turn}, выстрелов {len(first.open_cell_player)}, "
      f"отметок {len(first.bot_hit_group)}; вторая: ход {second.turn}, "
      f"выстрелов {len(second.open_cell_player)}, отметок {len(second.bot_hit_group)} — "
      f"{'не пересекаются' if not separate else '; '.join(separate)}")
problems.extend(separate)

# --- корабль в руке переживает пересборку -----------------------------------

# Пересборка заводит флот заново, и корабль из руки уходил в панель: игрок
# оставался с пустой рукой, не отпустив кнопки. Мышью такое было не устроить —
# окно тянут той же мышью, которой держат корабль, — а F11 переключает экран
# одной клавишей.
print()
print("=== корабль в руке переживает пересборку ===")


def dragged(how, turned):
    """Взять корабль, пересобрать экран и попробовать его поставить"""
    set_values(os.path.join(path, "config.json"),
               {"screenmode": "window", "screensize": "1280x720"})
    window.create_window(path)
    resize(1366)  # своя ширина: иначе пересборка мышью ниже могла не случиться

    held, step, seen = {}, [0], {}

    def events():
        step[0] += 1
        game = held.get("page")
        if game is None:
            return []

        if step[0] == 3:
            # Берём двухпалубный, а не самый длинный: тот стоит в списке
            # первым, и рука, взявшая «любой свободный», досталась бы тому же
            # кораблю — подмену длины так было бы не заметить
            ship = next(one for one in game.placement.ship_group if one.length == 2)
            return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                       pos=ship.rect.center)]

        if step[0] == 4:
            spot = game.layout.cell_rect(3, 4)
            out = [pygame.event.Event(pygame.MOUSEMOTION, pos=spot.center,
                                      rel=(0, 0), buttons=(1, 0, 0))]
            if turned:
                out.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE))

            return out

        if step[0] == 5:
            hands = [one for one in game.placement.ship_group if one.hover]
            seen["до"] = (len(hands), hands[0].flip, hands[0].length)
            seen["вёрстка"] = (game.width, game.height)

            # Указатель стоит там, где корабль: рука ищет его у системы
            pygame.mouse.set_pos(game.layout.cell_rect(3, 4).center)

            if how == "клавишей":
                window.toggle_fullscreen()
            else:
                resize(1024)

            return []

        if step[0] == 6:
            hands = [one for one in game.placement.ship_group if one.hover]
            seen["после"] = (len(hands), hands[0].flip if hands else None,
                             hands[0].length if hands else None)

            # Доворота в полёте нет: корабль был повёрнут ещё до
            # пересборки, и крутиться у игрока на глазах ему не с чего.
            # Место при этом не меряем — корабль в руке идёт за мышью без
            # переезда, и оно совпадает всегда
            if hands:
                seen["крутится"] = hands[0].spin.at

            seen["пересобрано"] = (game.width, game.height) != seen["вёрстка"]
            spot = game.layout.cell_rect(3, 4)

            return [pygame.event.Event(pygame.MOUSEMOTION, pos=spot.center,
                                       rel=(0, 0), buttons=(1, 0, 0))]

        if step[0] == 7:
            spot = game.layout.cell_rect(3, 4)

            return [pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=spot.center)]

        if step[0] == 9:
            seen["поставлено"] = game.placement.placed_count
            raise Done

        return []

    set_events(events, "custom_map")

    class Probe(custom_map.Customization):
        def paint(self):
            held["page"] = self
            super().paint()

    try:
        Probe(canvas, 200, path, True)
    except (Done, SystemExit):
        pass

    return seen


for how in ("мышью", "клавишей"):
    for turned in (False, True):
        seen = dragged(how, turned)
        what = "повёрнутый" if turned else "лёжа"

        print(f"  {how}, {what}: в руке было {seen['до'][0]}, стало "
              f"{seen['после'][0]}; поворот {seen['до'][1]} -> {seen['после'][1]}; "
              f"поставлено {seen['поставлено']}")

        # Если экран не пересобрался, проверять нечего: мы смотрели бы на
        # тот же самый корабль, который никто и не трогал
        if not seen["пересобрано"]:
            problems.append(f"пересборка {how} ({what}): экран не пересобрался "
                            f"— проверка прошла вхолостую")

        if seen["после"][0] != 1:
            problems.append(f"пересборка {how} ({what}): корабль выпал из руки")
        elif seen["после"][1:] != seen["до"][1:]:
            problems.append(f"пересборка {how} ({what}): в руке оказался другой "
                            f"корабль — было {seen['до'][1:]}, стало {seen['после'][1:]}")
        if seen.get("крутится"):
            problems.append(f"пересборка {how} ({what}): корабль в руке "
                            f"доворачивается на {seen['крутится']:.2f} — "
                            f"поворот показывают заново, хотя он давно сделан")
        if seen["поставлено"] != 1:
            problems.append(f"пересборка {how} ({what}): корабль после неё не "
                            f"ставится — расставлено {seen['поставлено']}")

# --- отметки одного размера -------------------------------------------------

# Своё попадание и чужое стоят на одном экране рядом, и крест у них обязан
# быть один. Своя отметка рисовалась в плитку на 11 пикселей меньше клетки, а
# чужая — в клетку целиком крестом от угла до угла: два креста разного
# размера читались как разные знаки.
#
# Обе берём тем же путём, каким их ставит игра: свою заводит HitMark, чужую
# клетка на выстреле. Считать по mark_glyph самим было бы проверкой самой
# себя — разошлись-то не рисунки, а места, откуда их зовут.
print()
print("=== крест один на обоих полях ===")


def cross_box(image, tile):
    """Габарит креста и толщина пера: всё, что на плитке не её заливкой"""
    spots = [(x, y) for x in range(image.get_width())
             for y in range(image.get_height())
             if tuple(image.get_at((x, y))[:3]) != tuple(tile)
             and image.get_at((x, y))[3] > 200]

    if not spots:
        return None, 0

    left, right = min(x for x, _y in spots), max(x for x, _y in spots)
    top, bottom = min(y for _x, y in spots), max(y for _x, y in spots)
    middle = (top + bottom) // 2

    return ((right - left + 1, bottom - top + 1),
            sum(1 for _x, y in spots if y == middle))


#: Клетки, на которых сверяем: поле подстраивается под окно, и мелкая клетка
#: с крупной округляются по-разному
MARK_CELLS = (34, 46, 70)

for cell_size in MARK_CELLS:
    for theme, what in ((True, "светлая"), (False, "тёмная")):
        battle = play.Battle(drawing.green_for(theme), drawing.cross_for(theme))
        field = (255, 255, 255) if theme else (0, 0, 0)

        mine = cross_box(play.HitMark(battle, (0, 0), cell_size, 0, 0).image,
                         battle.green)

        cell = play.Cell(battle, (0, 0), cell_size, 0, 0, field)
        cell.update([[1] * 10 for _ in range(10)],
                    pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                       pos=cell.rect.center))
        if cell.pending is not None:
            cell.land()

        theirs = cross_box(cell.image, drawing.MARK_RED)

        print(f"  клетка {cell_size}, {what} тема: свой крест {mine[0]} пером "
              f"{mine[1]}, чужой {theirs[0]} пером {theirs[1]}")

        if mine != theirs:
            problems.append(f"клетка {cell_size}, {what} тема: свой крест "
                            f"{mine[0]} пером {mine[1]}, а чужой {theirs[0]} "
                            f"пером {theirs[1]}")

sys.exit(report("пересборка поля", problems))
