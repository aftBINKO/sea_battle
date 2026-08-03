"""Проверяет геометрию расстановки: шаг, центровку и безопасную зону."""
import os
import sys

import pygame

sys.path.insert(0, os.getcwd())
pygame.init()
pygame.display.set_mode((1366, 768))

from data.python.draw import BoardLayout
from data.python import custom_map as cm


def geometry(w, h):
    """Колонки берём у самой игры, а не считаем заново: свой расчёт здесь
    уже разошёлся с настоящим и проверял то, чего на экране нет"""
    board_area, panel_area = cm.columns((w, h))

    return BoardLayout(board_area), panel_area


for w, h in ((1366, 768), (1920, 1080)):
    layout, panel_area = geometry(w, h)
    cell = layout.cell
    ship_cell = cell - cm.SHIP_SEGMENT_GAP
    step = ship_cell + cm.SHIP_SEGMENT_GAP
    gap, pad = max(6, cell // 5), cell // 2
    widest = max(count * cm.ship_width(ship_cell, 5 - count) + gap * (count - 1)
                 for count in range(1, 5))

    print(f"{w}x{h}: клетка {cell}, корабль {ship_cell}, шаг {step} "
          f"{'== клетке' if step == cell else 'РАСХОДИТСЯ'}; "
          f"панель {widest + pad * 2} из {panel_area.width} "
          f"{'влезает' if widest + pad * 2 <= panel_area.width else 'НЕ ВЛЕЗАЕТ'}")

    # клетки поля и корабль, поставленный в клетку (2, 3)
    place = cm.Placement()
    for i in range(10):
        for g in range(10):
            rect = layout.cell_rect(i, g)
            cm.Cell(place, (i, g), cell, rect.x, rect.y, (0, 0, 0), place.cell_group)

    ship = cm.Ship(place, ship_cell, 3, 0, 0, place.ship_group)
    target = layout.cell_rect(2, 3)
    ship.rect.x, ship.rect.y = target.x + cm.SHIP_SEGMENT_GAP // 2, \
        target.y + cm.SHIP_SEGMENT_GAP // 2
    ship.hover = True

    probes = ship.segment_points()
    hit = []
    for point in probes:
        for c in place.cell_group:
            if c.rect.collidepoint(point):
                hit.append(c.pos)
                break
    print(f"   точки корабля попадают в клетки {hit} — ожидалось [(2, 3), (3, 3), (4, 3)]")

    # центровка: отступ слева и справа внутри клетки
    left = ship.rect.x - target.x
    right = (target.x + cell) - (ship.rect.x + ship_cell)
    print(f"   отступы в клетке: слева {left}, справа {right} "
          f"{'— по центру' if abs(left - right) <= 1 else '— СМЕЩЁН'}")
    print()

# безопасная зона: ставим корабли вплотную и по диагонали
print("=== безопасная зона ===")
place = cm.Placement()
place.board[3][3] = 1
for name, cells in (("вплотную сбоку", [(4, 3)]),
                    ("по диагонали", [(4, 4)]),
                    ("через клетку", [(5, 3)])):
    allowed = place.free(cells)
    print(f"  {name:16} -> {'разрешено' if allowed else 'запрещено'}")

# Два поля не мешают друг другу: состояние расстановки лежит в объекте, а не
# переменными уровня модуля. Пока оно было в модуле, второй экран расстановки
# в том же процессе унаследовал бы поле от первого.
print("\n=== два поля независимы ===")
first, second = cm.Placement(), cm.Placement()
first.occupy([(0, 0), (1, 0)])
first.placed_count = 2

separate = []
if sum(sum(row) for row in second.board) != 0:
    separate.append("поле второго не пустое")
if second.placed_count != 0:
    separate.append(f"счётчик второго {second.placed_count}")
if sum(sum(row) for row in first.board) != 2:
    separate.append("поле первого потерялось")

print(f"  первое: занято 2, счётчик {first.placed_count}; "
      f"второе: занято {sum(sum(row) for row in second.board)}, "
      f"счётчик {second.placed_count} — "
      f"{'не пересекаются' if not separate else '; '.join(separate)}")

if separate:
    import sys as _sys
    _sys.exit(1)

# Закрытый экран отпускает спрайты по счётчику ссылок, не дожидаясь сборщика
# циклического мусора. Пока он этого не делал, кольца «состояние — группа —
# спрайт — состояние» копились тысячами, и pygame-ce падал на их разборе с
# access violation. Сборщик тут выключен нарочно: с ним проверка прошла бы
# даже при вернувшемся кольце.
print()
print("=== закрытый экран отпускает спрайты ===")
import gc

def sprites_alive():
    """Сколько спрайтов расстановки сейчас живо во всём процессе"""
    return sum(1 for o in gc.get_objects() if type(o) in (cm.Cell, cm.Ship))


gc.disable()
try:
    # Считаем прирост: выше по файлу спрайты тоже создавались и живы до сих пор
    before = sprites_alive()

    doomed = cm.Placement()
    for i in range(10):
        cm.Cell(doomed, (i, 0), 30, 0, 0, (0, 0, 0), doomed.cell_group)
    cm.Ship(doomed, 20, 3, 0, 0, doomed.ship_group)
    created = sprites_alive() - before

    doomed.release()
    del doomed
    alive = sprites_alive() - before
finally:
    gc.enable()

print(f"  создано {created}, живо после закрытия {alive} — "
      f"{'отпущены' if alive == 0 else 'ОСТАЛИСЬ В КОЛЬЦЕ'}")
if alive:
    import sys as _sys
    _sys.exit(1)
