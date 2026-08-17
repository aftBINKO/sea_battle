"""Карусель главного меню: стрелки по бокам выреза.

Стрелки нарисованы кодом, и показывать их можно только туда, куда карусель
и правда листается. Пока это были спрайты, за краем списка стрелку просто не
собирали, и `alive()` отвечал сразу и за вид, и за клик. Теперь на оба
вопроса отвечает `able` — смотрим, что она не разошлась ни с отрисовкой, ни
с нажатием.
"""
import sys

from harness import Done, make_menu, patch_events, report, resize, start

import pygame

from data.python import menu as menu_module
from data.python.draw import draw_arrow, ARROW_SIZE

path, canvas = start({"mission": "5"})
frame = [0]


def events():
    frame[0] += 1
    if frame[0] > 2:
        raise Done

    return []


patch_events(events)
menu_module.arrow_offset = lambda: 0  # заставка съезжает, вёрстка нет

problems = []
resize(1366)

# Сама галочка: чернила у неё те же, что были у картинок, — 10 пикселей в
# развороте на 36 в длину при клетке 50. Размах в draw_arrow задан по
# осевой линии, и первым замером туда попали размеры чернил: галочка вышла
# вдвое шире в развороте, то есть заметно тупее прежней. На глаз это видно
# только рядом со старой, поэтому меряем.
INK = (10, 36)

for turn, wanted in ((False, INK), (True, INK[::-1])):
    cell = pygame.Rect(0, 0, ARROW_SIZE, ARROW_SIZE)
    sheet = pygame.Surface(cell.size, pygame.SRCALPHA)
    draw_arrow(sheet, cell, 1, (255, 255, 255), vertical=turn)
    ink = pygame.mask.from_surface(sheet).get_bounding_rects()[0]

    # Допуск в пиксель: перо кладётся с торцом, а не с закруглением
    off = (abs(ink.width - wanted[0]), abs(ink.height - wanted[1]))
    middle = (abs(ink.centerx - cell.centerx), abs(ink.centery - cell.centery))

    print(f"  галочка {'вниз' if turn else 'вбок'}: чернила {ink.size}, "
          f"ждали {wanted}; середина смещена на {middle}")
    if max(off) > 1:
        problems.append(f"галочка {'вниз' if turn else 'вбок'}: чернила {ink.size}")
    if max(middle) > 1:
        problems.append(f"галочка {'вниз' if turn else 'вбок'} не по середине клетки")

print()


def painted(page, cell):
    """Есть ли в клетке белые пиксели — то есть нарисована ли там стрелка"""
    return any(canvas.get_at((x, y))[:3] == (255, 255, 255)
               for x in range(cell.left, cell.right)
               for y in range(cell.top, cell.bottom))


def show(number):
    """Меню с выбранной кнопкой карусели, доведённое до кадра"""
    frame[0] = 0
    page = make_menu(canvas, 200, path)
    page.n = number
    try:
        page.menu()
    except (Done, SystemExit):
        pass

    return page


page = show(0)
last = len(page.actions)

for number, wanted in ((0, (False, True)), (1, (True, True)), (last, (True, False))):
    page = show(number)
    drawn = (painted(page, page.left_arrow), painted(page, page.right_arrow))
    able = (page.able(-1), page.able(1))

    print(f"  кнопка {number} из {last}: нарисованы {drawn}, листается {able}")
    if drawn != wanted:
        problems.append(f"кнопка {number}: стрелки {drawn}, ждали {wanted}")
    if able != wanted:
        problems.append(f"кнопка {number}: able {able}, ждали {wanted}")

# Клетка не съехала: клик по нарисованной стрелке листает карусель
page = show(1)
page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                               pos=page.right_arrow.center))
turned = page.n

page = show(1)
page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                               pos=page.left_arrow.center))
back = page.n

print(f"  клик по стрелке: вправо 1 -> {turned}, влево 1 -> {back}")
if (turned, back) != (2, 0):
    problems.append(f"клик по стрелке: вправо {turned}, влево {back}")

# А за краем списка стрелки нет — и клик в её клетку не листает
page = show(last)
page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                               pos=page.right_arrow.center))

print(f"  клик мимо края: {last} -> {page.n}")
if page.n != last:
    problems.append(f"клик за краем списка пролистал на {page.n}")

# Подсказка «карусель ниже» рисуется всегда и стоит над вырезом
page = show(1)
hint = painted(page, page.down_arrow)
above = page.down_arrow.bottom <= page.left_arrow.top

print(f"  подсказка вниз: {'нарисована' if hint else 'НЕ НАРИСОВАНА'}, "
      f"{'над вырезом' if above else 'НАЕХАЛА НА КАРУСЕЛЬ'}")
if not hint or not above:
    problems.append("подсказка вниз")

# Клетки все одного размера — стрелка рисуется от середины клетки
cells = {"левая": page.left_arrow, "правая": page.right_arrow,
         "подсказка": page.down_arrow}
wrong = [name for name, cell in cells.items() if cell.size != (ARROW_SIZE, ARROW_SIZE)]

print(f"  клетки стрелок: {', '.join(f'{n} {c.size}' for n, c in cells.items())}")
problems.extend(f"клетка {name} не {ARROW_SIZE}" for name in wrong)

# И стоят они вплотную к вырезу, а не где-то рядом. Клетка — единственный
# источник и для отрисовки, и для клика, поэтому сама с собой она сходится
# всегда; сверять её надо с тем, около чего она стоит.
print()
for width in (1366, 2048, 2560):
    resize(width)
    page = show(1)
    cutout = page.frame.rect
    left, right, hint = page.left_arrow, page.right_arrow, page.down_arrow

    places = []
    if (left.right, left.y, left.height) != (cutout.left, cutout.y, cutout.height):
        places.append(f"левая {tuple(left)} не примыкает к вырезу {tuple(cutout)}")
    if (right.left, right.y, right.height) != (cutout.right, cutout.y, cutout.height):
        places.append(f"правая {tuple(right)} не примыкает к вырезу {tuple(cutout)}")
    if hint.centerx != cutout.centerx:
        places.append(f"подсказка на {hint.centerx}, вырез на {cutout.centerx}")

    print(f"  {width}: вырез {tuple(cutout)}, стрелки {left.right}|{right.left}, "
          f"подсказка {hint.centerx} — {'вплотную' if not places else '; '.join(places)}")
    problems.extend(places)

sys.exit(report("карусель меню", problems))
