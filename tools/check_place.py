"""Проверяет геометрию расстановки: шаг, центровку и безопасную зону."""
import os
import sys

import pygame

sys.path.insert(0, os.getcwd())
pygame.init()
pygame.display.set_mode((1366, 768))

from data.python.main_functions import BoardLayout
from data.python import custom_map as cm


def geometry(w, h):
    margin, title, footer = int(h * 0.06), int(h * 0.1), int(h * 0.14)
    content = pygame.Rect(margin, title, w - margin * 2, h - title - footer)
    board_area = pygame.Rect(content.x, content.y, content.width // 2, content.height)
    panel_area = pygame.Rect(content.centerx, content.y, content.width // 2, content.height)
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
    cm.up_per()
    for i in range(10):
        for g in range(10):
            rect = layout.cell_rect(i, g)
            cm.Cell((i, g), cell, rect.x, rect.y, (0, 0, 0), cm.all_sprites_cell)

    ship = cm.Ship(ship_cell, 3, 0, 0, cm.all_sprites)
    target = layout.cell_rect(2, 3)
    ship.rect.x, ship.rect.y = target.x + cm.SHIP_SEGMENT_GAP // 2, \
        target.y + cm.SHIP_SEGMENT_GAP // 2
    ship.hover = True

    probes = ship.return_pos()
    hit = []
    for point in probes:
        for c in cm.all_sprites_cell:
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
cm.up_per()
cm.board[3][3] = 1
for name, cells in (("вплотную сбоку", [(4, 3)]),
                    ("по диагонали", [(4, 4)]),
                    ("через клетку", [(5, 3)])):
    allowed = cm.test_board(cells, 1)
    print(f"  {name:16} -> {'разрешено' if allowed else 'запрещено'}")
