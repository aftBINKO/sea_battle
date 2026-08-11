"""Текстовые экраны: статистика и обучение.

Оба набраны одним размером и стоят колонкой по середине холста — считанные
от левого края, они на широком экране жались в угол. Обучение вдобавок
переносится по ширине и прокручивается: прежде оно ужимало шрифт под окно и
на 1024 мельчало вдвое против остальных экранов.

Меряем: текст не вылезает за подложку, колонка стоит по середине, прокрутка
доходит до последней строки, а место чтения переживает изменение размера.
"""
import sys

from harness import WIDTHS, report, resize, start

import pygame

from data.python import menu as menu_module
from data.python.menu import Instruction, Statistic
from data.python.assets import custom_font, get_font

#: Насколько колонка может разойтись с серединой холста
CENTRE_TOLERANCE = 1

path, canvas = start({"XP": 3000, "games": 8, "victories": 3, "defeats": 4, "mission": "4"})
problems = []

for width in WIDTHS:
    for height in (768, 1080, 1440):
        resize(width, height)

        stat, help_page = Statistic(canvas, 200, path), Instruction(canvas, 200, path)
        stat.build()
        help_page.build()
        size = stat.size

        rows = stat.rows()
        font = get_font(custom_font(2), menu_module.TEXT_SIZE)
        block = max(font.size(row)[0] for row in rows)
        left = menu_module.text_left(size[0], block)

        bad = []

        # Обе колонки — по середине холста, пока он их шире
        for name, edge, span in (("статистика", left, block),
                                 ("обучение", help_page.left, help_page.block)):
            centre, canvas_centre = edge + span // 2, size[0] // 2
            if size[0] > span + 200 and abs(centre - canvas_centre) > CENTRE_TOLERANCE:
                bad.append(f"{name}: середина {centre} против {canvas_centre}")
            if edge < stat.panel.left + 20:
                bad.append(f"{name}: колонка с {edge}, подложка с {stat.panel.left}")

        # Текст статистики не выходит за подложку ни вправо, ни вниз
        bottom = menu_module.TEXT_TOP + menu_module.TEXT_SIZE * len(rows)
        if bottom > stat.panel.bottom:
            bad.append(f"статистика до {bottom}, подложка до {stat.panel.bottom}")
        if left + block > stat.panel.right:
            bad.append(f"статистика до {left + block}, подложка до {stat.panel.right}")

        # Строки обучения переносятся по ширине колонки, а не по числу букв
        longest = max(help_page.font.size(line)[0] for line in help_page.text.lines)
        if longest > help_page.block:
            bad.append(f"строка обучения {longest} px шире колонки {help_page.block}")
        if help_page.block > menu_module.CONTENT_WIDTH - 200:
            bad.append(f"колонка обучения {help_page.block} шире полосы "
                       f"{menu_module.CONTENT_WIDTH - 200}")
        if help_page.left + help_page.block > help_page.panel.right:
            bad.append(f"обучение до {help_page.left + help_page.block}, подложка до "
                       f"{help_page.panel.right}")

        # Полоса нужна ровно тогда, когда текст не помещается целиком, и
        # стоит в колонке, не залезая на текст
        crowded = len(help_page.text.lines) > help_page.text.visible
        if help_page.scrollbar.needed() != crowded:
            bad.append(f"строк {len(help_page.text.lines)}, видно "
                       f"{help_page.text.visible}, полоса "
                       f"{'есть' if help_page.scrollbar.needed() else 'нет'}")
        if help_page.scrollbar.bar.right > help_page.left + help_page.block:
            bad.append(f"полоса до {help_page.scrollbar.bar.right}, колонка до "
                       f"{help_page.left + help_page.block}")

        print(f"  {size[0]:>4}x{size[1]}: статистика {left}..{left + block}, обучение "
              f"{help_page.left}..{help_page.left + help_page.block}, строк "
              f"{len(help_page.text.lines)}, видно {help_page.text.visible}"
              f"{' — ' + '; '.join(bad) if bad else ''}")
        problems.extend(bad)

# --- прокрутка -------------------------------------------------------------

print()
print("=== обучение долистывается и помнит место ===")

resize(1366, 768)
page = Instruction(canvas, 200, path)
page.build()

for _turn in range(len(page.text.lines) + 5):
    page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=5, pos=(10, 10)))

last = page.text.row
print(f"  колесом до упора: строка {last} из {len(page.text.lines)}, видно "
      f"{page.text.visible}")
if last != len(page.text.lines) - page.text.visible:
    problems.append(f"докрутили до {last}, а последняя страница с "
                    f"{len(page.text.lines) - page.text.visible}")

# Место чтения запоминается словом: другая ширина разложит текст иначе
page.text.show_row(len(page.text.lines) // 2)
word = page.text.anchor
line = page.text.lines[page.text.row]

resize(2048, 1080)
page.size = (2048, 1080)
page.build()

# Слово должно остаться на виду. Первой строкой оно окажется не всегда: на
# высоком холсте видно больше, и прокрутка упирается в последнюю страницу
found = 0
for index, start in enumerate(page.text.starts):
    if start <= word:
        found = index

visible = range(page.text.row, page.text.row + page.text.visible)

print(f"  на 1366 стояли на {line[:32]!r}")
print(f"  на 2048 слово {word} на строке {found}, видны {visible.start}"
      f"..{visible.stop - 1}")
if found not in visible:
    problems.append(f"после растягивания слово {word} на строке {found}, "
                    f"а видны {visible.start}..{visible.stop - 1}")

# Пустая строка между абзацами и в самом начале не теряется
if page.text.lines[0].startswith("Как играть"):
    print(f"  первая строка: {page.text.lines[0][:32]!r}")
else:
    problems.append(f"текст начинается с {page.text.lines[0][:32]!r}")

if "(НОВОЕ!)" in " ".join(page.text.lines):
    problems.append("в обучении осталось «(НОВОЕ!)»")

sys.exit(report("текстовые экраны", problems))
