"""Текстовые экраны: статистика и обучение.

Оба набраны одним размером и стоят колонкой по середине холста — считанные
от левого края, они на широком экране жались в угол. Обучение вдобавок
переносится по ширине и прокручивается: прежде оно ужимало шрифт под окно и
на 1024 мельчало вдвое против остальных экранов.

Меряем: текст не вылезает за подложку, колонка стоит по середине, прокрутка
доходит до последней строки, а место чтения переживает изменение размера.
"""
import itertools
import os
import sys

from harness import WIDTHS, report, resize, start

from data.python.draw import laid_out

#: Цвет, которым обучение рисует текст
WHITE = (255, 255, 255)

import pygame

from data.python import menu as menu_module
from data.python.menu import Instruction, Statistic
from data.python.assets import custom_font, get_font
from data.python.place import key_names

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

        # Строки обучения переносятся по ширине колонки, а не по числу букв.
        #
        # Меряем нарисованное, а не натуральную ширину строки: текст выключен
        # по ширине, и перенос нарочно забирает слово, которое почти
        # помещается, — такая строка шире колонки на своих пробелах и ровно
        # по колонке на поджатых. По натуральной ширине проверка ругалась бы
        # на исправную вёрстку.
        drawn = [laid_out(help_page.font, line, help_page.column, WHITE, tail).get_width()
                 for line, tail in zip(help_page.text.lines, help_page.text.tails)]

        longest = max(drawn)
        if longest > help_page.column:
            bad.append(f"строка обучения {longest} px шире колонки {help_page.column}")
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

# «(НОВОЕ!)» помечает то, что появилось в этой версии, — сейчас управление
# с клавиатуры. Метку с прошлых версий отсюда уже убирали: следим, чтобы она
# стояла у одного пункта и не расползлась по всему тексту. Метка живёт ровно
# одну версию: патчи 1.4.x её оставляют, а в 2.0 её полагается снять — 1.5
# не будет.
marked = [line for line in page.text.lines if "(НОВОЕ!)" in line]
stale = [line for line in marked if "правление" not in line]

print(f"  «(НОВОЕ!)» стоит у {len(marked)} строк"
      f"{': ' + str(stale) if stale else ''}")
if len(marked) != 1:
    problems.append(f"«(НОВОЕ!)» у {len(marked)} строк, ждали одну")
if stale:
    problems.append(f"«(НОВОЕ!)» осталось не у управления: {stale}")

# Раздел про управление: с экранов подсказки сняты, и клавиши описаны только
# здесь. Про Tab в настройках иначе узнать неоткуда — так и вышло.
whole = " ".join(page.text.lines).lower()
missing = [key for key in ("стрелки", "enter", "tab", "PgUp", "PgDn", "Home", "End",
                          "esc", "F11", "«назад»", "дважды", "прицел", "wasd",
                          "shift+tab", "Backspace", " q ", "F1", "геймпад")
           if key_names(key).lower() not in whole]  # на Mac часть клавиш зовётся иначе

print(f"  управление в обучении: {'все клавиши описаны' if not missing else 'нет ' + str(missing)}")
if missing:
    problems.append(f"в обучении не описаны клавиши: {missing}")


# --- подложки --------------------------------------------------------------

print()
print("=== подложка одна на всех экранах ===")

from data.python.achievements import Achievements, Titles
from data.python.settings import About, Settings
from data.python.draw import panel_rect, heart_glyph, BUTTON_BORDER
from data.python.window import design_size

heights = set()

for width, height in ((1024, 768), (1366, 768), (2560, 1080), (3840, 1440)):
    resize(width, height)

    # Настоящий размер холста, а не запрошенный: слишком узкое окно
    # растягивается до 4:3, слишком широкое ужимается до 32:9
    size = design_size()
    want = panel_rect(size)

    pages = (("статистика", Statistic(canvas, 200, path)),
             ("обучение", Instruction(canvas, 200, path)),
             ("титульная", Titles(canvas, 200, path)),
             ("настройки", Settings(canvas, 200, path)),
             ("титры", About(canvas, 200, os.path.join(path, "config.json"))))

    shapes = {}
    for name, page in pages:
        page.build()
        shapes[name] = page.panel

    same = len(set(tuple(rect) for rect in shapes.values())) == 1
    print(f"  {size[0]:>4}: {tuple(want)} — "
          f"{'у всех одинаковая' if same else 'РАЗНЫЕ: ' + str(shapes)}")
    if not same:
        problems.append(f"на {size[0]} подложки разные: {shapes}")
    for name, rect in shapes.items():
        if tuple(rect) != tuple(want):
            problems.append(f"{name} на {size[0]}: подложка {tuple(rect)}, ждали {tuple(want)}")

    # Титры набраны одним кеглем на любом холсте, а что не влезло —
    # прокручивается: прежде строки мельчали до нечитаемых на низком окне
    about = dict(pages)["титры"]
    tallest = max(height for _surface, height in about.lines)
    crowded = about.total > about.credits.height

    # Кегль строки один на всех холстах: заголовок вдвое выше обычной строки,
    # и самая высокая строка везде должна выходить одинаковой
    heights.add(tallest)

    # Строка шире столбца обрезалась бы его краем молча
    widest = max(surface.get_width() for surface, _height in about.lines)
    if widest > about.credits.width:
        problems.append(f"титры на {size[0]}: строка {widest} px при столбце "
                        f"{about.credits.width} px")

    print(f"    титры: строк {len(about.lines)} на {about.total} px, окно "
          f"{about.credits.height}, самая широкая {widest} из "
          f"{about.credits.width}, полоса "
          f"{'есть' if about.scrollbar.needed() else 'нет'}")
    if about.scrollbar.needed() != crowded:
        problems.append(f"титры на {size[0]}: строк на {about.total} px, окно "
                        f"{about.credits.height}, полоса "
                        f"{'есть' if about.scrollbar.needed() else 'нет'}")

    # Колесо мимо столбца титры не крутит: внизу подложки крутить нечего
    about.show_row(0)
    about.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=5,
                                    pos=about.thank.rect.center))
    if about.row:
        problems.append(f"титры на {size[0]}: колесо мимо столбца увезло на строку "
                        f"{about.row}")

    # Докручиваются до последней строки и не дальше
    for _turn in range(len(about.lines) + 5):
        about.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=5,
                                        pos=about.credits.center))

    # Докрутили до конца: остаток заполняет окно, а строка выше уже не влезла
    tail = sum(height for _surface, height in about.lines[about.row:])
    above = about.lines[about.row - 1][1] if about.row else 0
    if crowded and not about.credits.height - above <= tail <= about.credits.height:
        problems.append(f"титры на {size[0]}: докрутили до {tail} px при окне "
                        f"{about.credits.height} и строке выше в {above} px")
    about.show_row(0)

    # Всё, что на них нарисовано, лежит внутри подложки
    for sprite in about.sprites:
        if sprite is about.close_button:
            continue  # крестик стоит в углу холста, а не на подложке
        if not about.panel.contains(sprite.rect):
            problems.append(f"титры на {size[0]}: иконка {sprite.rect} вне подложки "
                            f"{about.panel}")

if len(heights) > 1:
    problems.append(f"кегль титров гуляет: строки {sorted(heights)} px")
print(f"  самая высокая строка титров: {sorted(heights)} px")

# Кнопка «Сказать спасибо» — единственная в игре, у которой рамка и значок
# одного цвета, а подпись другого. Раньше она была картинкой thank.png; за
# тем, что рисованная не растеряла ни сердце, ни белую подпись, смотрим на
# самом экране.
print()
print("=== кнопка «Сказать спасибо» ===")

resize(1366, 768)
about = About(canvas, 200, os.path.join(path, "config.json"))
about.build()
canvas.fill((0, 0, 0))
about.paint()

box = about.thank.rect
inner = box.inflate(-2 * BUTTON_BORDER, -2 * BUTTON_BORDER)


def painted(area, pick):
    """Прямоугольник по пикселям, которые прошли отбор"""
    spots = [(x, y) for x in range(area.left, area.right)
             for y in range(area.top, area.bottom) if pick(canvas.get_at((x, y)))]
    if not spots:
        return None

    return pygame.Rect(min(x for x, _y in spots), min(y for _x, y in spots),
                       max(x for x, _y in spots) - min(x for x, _y in spots) + 1,
                       max(y for _x, y in spots) - min(y for _x, y in spots) + 1)


def scarlet(colour):
    return colour[0] > 150 and colour[1] < 100 and colour[2] < 100


# Рамку меряем по всей кнопке, сердце — внутри неё: иначе рамка попадёт в
# сердце, они одного цвета
red = painted(box, scarlet)
heart = painted(inner, scarlet)
white = painted(box, lambda colour: min(colour[:3]) > 150)

print(f"  рамка {None if red is None else red.size}, "
      f"сердце {None if heart is None else heart.size}, "
      f"подпись {None if white is None else white.size}")

if red is None or red.size != box.size:
    problems.append(f"рамка кнопки «Спасибо»: {None if red is None else red.size}")
if heart is None or not (20 <= heart.width <= 36 and 18 <= heart.height <= 34):
    problems.append(f"сердце на кнопке «Спасибо»: {None if heart is None else heart.size}")
if white is None or white.width < 100:
    problems.append(f"подпись кнопки «Спасибо»: {None if white is None else white.size}")

# И сердце стоит слева от подписи, а не поверх неё
if heart is not None and white is not None and heart.right > white.left:
    problems.append(f"сердце {tuple(heart)} налезает на подпись {tuple(white)}")

# Края у сердца мягкие: оно собирается из кругов и острия, а pygame.draw
# кладёт их по пикселям. Считаем ступени прозрачности в самом значке: при
# укрупнении вчетверо их выходило шестнадцать, и сердце выглядело рваным.
glyph = heart_glyph((255, 0, 0))
shades = {glyph.get_at((x, y))[3]
          for x in range(glyph.get_width()) for y in range(glyph.get_height())}

# Внутри сердце сплошное: первая сборка оставляла посередине вмятину — там,
# где остриё сходилось с долями в одну точку
body = min(glyph.get_at((x, y))[3] for x in range(8, 20) for y in range(8, 16))

# И контур у него выпуклый: ниже самого широкого места сердце обязано только
# сужаться. Пока оно складывалось из кругов и острия, доля успевала сузиться
# прежде, чем её подхватывало плечо, — с обоих боков оставалась ступенька, и
# значок читался рваным.
rows = []
for y in range(glyph.get_height()):
    spots = [x for x in range(glyph.get_width()) if glyph.get_at((x, y))[3] > 128]
    rows.append(max(spots) - min(spots) + 1 if spots else 0)

# Считаем от последней строки в самом широком месте: у макушки одна ширина
# держится несколько строк по самой природе сердца
widest = len(rows) - 1 - rows[::-1].index(max(rows))
steps = [y for y in range(widest + 1, len(rows)) if rows[y] > rows[y - 1]]

# Ниже самого широкого места бок не должен вставать отвесно: у склейки из
# кругов и острия там на четыре строки подряд держалась одна ширина
flat = max((sum(1 for _ in run) for _width, run in
            itertools.groupby(rows[widest + 1:])), default=0)

# И край такой же мягкий, как был у картинки: у неё по краю 103
# полупрозрачные точки, у резко обрезанного значка — семь десятков
soft = sum(1 for x in range(glyph.get_width()) for y in range(glyph.get_height())
           if 20 < glyph.get_at((x, y))[3] < 235)

print(f"  сердце: ступеней прозрачности {len(shades)}, самая тусклая точка "
      f"внутри {body}, ширина по строкам {max(rows)} -> {rows[-1]}, "
      f"отвесный бок {flat} строк, мягких точек по краю {soft}")
if len(shades) < 40:
    problems.append(f"края сердца рваные: ступеней всего {len(shades)}")
if flat > 3:
    problems.append(f"бок сердца отвесен на {flat} строк подряд")
if soft < 90:
    problems.append(f"край сердца жёстче, чем был у картинки: мягких точек {soft}")
if body < 250:
    problems.append(f"внутри сердца просвет: самая тусклая точка {body}")
if steps:
    problems.append(f"на контуре сердца ступенька: строки {steps} шире соседних сверху")

# Абзацы миссий не слипаются. В файле рассказ и само задание разделены
# пустой строкой, но экран рвал текст на слова целиком, и перевод строки
# пропадал вместе с прочими пробелами: «Научитесь играть в морской бой» шло
# сплошняком за последней фразой рассказа.
#
# Спрашиваем сам экран, а не помощника, которым он пользуется: первая
# редакция этой проверки звала разбор абзацев напрямую и потому проходила
# даже с поломанным экраном.
print()
print("=== абзацы миссий доживают до экрана ===")

import json
import glob

from data.python.play import Play
from data.python.saves import set_values

resize(1366, 768)

for name in sorted(glob.glob(os.path.join("data", "missions", "*.json"))):
    number = os.path.basename(name)[len("mission_"):-len(".json")]
    set_values(os.path.join(path, "statistic.json"), {"mission": number})

    task = Play(canvas, 200, path)
    task.build()

    with open(name, encoding="utf-8") as source:
        written = json.load(source)["mission"].split(chr(10))

    print(f"  {os.path.basename(name):>18}: абзацев в файле {len(written)}, "
          f"концов абзацев на экране {sum(task.tails)}")
    if sum(task.tails) != len(written):
        problems.append(f"{os.path.basename(name)}: абзацев {len(written)}, "
                        f"а концов {sum(task.tails)} — разрывы потерялись")

# Выключка не разносит слова по строке. Строку, из которой длинное слово
# ушло на следующую, разгон растягивал на полколонки: слова плыли порознь, и
# глаз читал это как сбитую строку. Теперь пробелы шире потолка не растут, а
# строка кончается раньше правого края.
#
# Меряем по картинке строки: самый широкий просвет между чернилами. Сравниваем
# с той же строкой, набранной обычными пробелами: просвет между словами шире
# самого пробела на боковые отступы букв, и знать их заранее неоткуда.
print()
print("=== выключка не разносит слова ===")

from data.python.draw import wrap_paragraphs  # noqa: E402


def widest_gap(picture):
    """Самый широкий просвет между чернилами строки"""
    height = picture.get_height()
    empty = [x for x in range(picture.get_width())
             if not picture.subsurface((x, 0, 1, height)).get_bounding_rect().height]

    ink = [x for x in range(picture.get_width()) if x not in set(empty)]
    if not ink:
        return 0

    widest = run = 0
    for x in range(ink[0], ink[-1]):
        run = run + 1 if x in set(empty) else 0
        widest = max(widest, run)

    return widest


#: Все тексты, какие в игре выключают по ширине
STORIES = []
for story in sorted(glob.glob(os.path.join("data", "missions", "*.json"))):
    with open(story, encoding="utf-8") as source:
        STORIES += json.load(source)["mission"].split(chr(10))

with open(os.path.join("data", "txt", "instruction.txt"), encoding="utf-8") as source:
    STORIES += source.read().split(chr(10))

page = Instruction(canvas, 200, path)
page.build()
font = page.font
space = font.size(" ")[0]

#: Насколько просвет между словами может превысить тот же просвет обычными
#: пробелами. Полтора пробела — своё число, а не пересказ потолка из игры:
#: возьми мы его оттуда, проверка подстроилась бы под любой разгон и
#: молчала бы, даже когда слова разносит через всю строку.
ALLOWED = round(1.5 * space) + 2

loose = []
for limit in (430, 500, 660, 780):
    for line, tail in zip(*wrap_paragraphs(STORIES, font, limit)[::2]):
        if tail or len(line.split()) < 2:
            continue

        drawn = widest_gap(laid_out(font, line, limit, WHITE, tail))
        plain = widest_gap(font.render(line, True, WHITE))

        if drawn - plain > ALLOWED:
            loose.append((drawn - plain, limit, line.strip()[:40]))

loose.sort(reverse=True)
print(f"  пробел {space} — просвет между словами шире обычного "
      f"не больше чем на {ALLOWED} px")
print(f"  строк с разносом сверх потолка: {len(loose)}"
      + (f", худшая на {loose[0][0]} px — {loose[0][2]}" if loose else ""))

if loose:
    problems.append(f"выключка разносит слова: {len(loose)} строк, худшая шире "
                    f"обычного на {loose[0][0]} px при потолке {ALLOWED} "
                    f"(колонка {loose[0][1]}, «{loose[0][2]}»)")

# Слова выключенной строки стоят на одной линии письма. Картинку слова
# pygame наращивает кверху под самую высокую букву — «й» с дужкой, «ё» с
# точками, заглавную, — и слово с такой буквой, поставленное по верху
# картинки, съезжает вниз на пару пикселей.
#
# Берём два слова: одно с высокой буквой, другое без неё. Ставим их рядом и
# сверяем с той же парой, набранной одним куском, — так выглядит правильно.
print()
print("=== слова стоят на одной линии письма ===")

from data.python.draw import justified  # noqa: E402

PAIR = "заказал высокотехнологичный"

#: Колонка заведомо шире пары: в тесной строке выключка не разгоняет
#: слова вовсе, а отдаёт строку одним куском — проверять было бы нечего
COLUMN = None  # считаем ниже, когда узнаем шрифт


def bottoms(picture):
    """Низ чернил слева и справа от просвета между словами.

    Просвет ищем только внутри чернил: строка кончается раньше правого края,
    и пустое поле за ней шире любого пробела — сунься мы туда, оба слова
    оказались бы по одну сторону, и проверка ничего бы не значила.
    """
    height = picture.get_height()
    blank = {x for x in range(picture.get_width())
             if not picture.subsurface((x, 0, 1, height)).get_bounding_rect().height}

    ink = [x for x in range(picture.get_width()) if x not in blank]
    widest, run, edge = 0, 0, 0
    for x in range(ink[0], ink[-1] + 1):
        run = run + 1 if x in blank else 0
        if run > widest:
            widest, edge = run, x

    split = edge - widest // 2
    left = picture.subsurface((0, 0, split, height)).get_bounding_rect()
    right = picture.subsurface((split, 0, picture.get_width() - split,
                                height)).get_bounding_rect()

    # Считаем от низа картинки: сама высота у выключенной строки и у набранной
    # одним куском одна и та же, а вот отсчёт сверху сбивает лишний ряд
    return height - left.bottom, height - right.bottom


COLUMN = help_page.font.size(PAIR)[0] + 120

spread = justified(help_page.font, PAIR, COLUMN, WHITE)
whole = help_page.font.render(PAIR, True, WHITE)

print(f"  «{PAIR}»: высота выключенной {spread.get_height()}, "
      f"одним куском {whole.get_height()}")
print(f"  низ чернил от низа картинки: выключено {bottoms(spread)}, "
      f"одним куском {bottoms(whole)}")

if spread.get_height() != whole.get_height():
    problems.append(f"выключенная строка {spread.get_height()} px высотой, "
                    f"а набранная одним куском {whole.get_height()} — "
                    f"буквы обрежет")
if bottoms(spread) != bottoms(whole):
    problems.append(f"слова в выключенной строке не на одной линии письма: "
                    f"{bottoms(spread)} против {bottoms(whole)} одним куском")

print()
print("=== кавычки в русском тексте — «ёлочки» ===")

# Всё, что игрок читает, набрано «ёлочками». Прямые кавычки вокруг русского
# текста стояли в подсказке меню, в концовках и в условиях титулов — теперь
# их нет нигде, и новые сюда не вернутся. Смотрим строки кода (без
# docstring — те читает не игрок), тексты в data и базы эталонных пакетов
import io  # noqa: E402
import re  # noqa: E402
import sqlite3  # noqa: E402
import tempfile  # noqa: E402
import tokenize  # noqa: E402
import zipfile  # noqa: E402

STRAIGHT = re.compile(r'"[^"\n]*[А-Яа-яЁё][^"\n]*"')
straight = []

for source_path in sorted(glob.glob(os.path.join("data", "python", "*.py"))) + ["run.py"]:
    with open(source_path, encoding="utf-8") as source:
        for token in tokenize.generate_tokens(io.StringIO(source.read()).readline):
            if token.type != tokenize.STRING or token.string.lstrip("rbuRBU").startswith(('"""', "'''")):
                continue
            try:
                value = eval(token.string)  # литерал из нашего же кода
            except Exception:
                continue
            if isinstance(value, str) and STRAIGHT.search(value):
                straight.append(f"{source_path}:{token.start[0]}: {value[:60]}")

for text_path in sorted(glob.glob(os.path.join("data", "missions", "*.json"))):
    with open(text_path, encoding="utf-8") as source:
        for field in json.load(source).values():
            if isinstance(field, str) and STRAIGHT.search(field):
                straight.append(f"{text_path}: {STRAIGHT.search(field).group(0)}")

with open(os.path.join("data", "txt", "instruction.txt"), encoding="utf-8") as source:
    straight += [f"instruction.txt: {hit}" for hit in STRAIGHT.findall(source.read())]

for package_path in sorted(glob.glob(os.path.join("data", "packages", "*.zip"))):
    with zipfile.ZipFile(package_path) as archive, \
            tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as copy:
        copy.write(archive.read("achievements.sqlite"))
    con = sqlite3.connect(copy.name)
    for table, columns in (("achievements", ("name", "description")), ("titles", ("name", "access"))):
        for row in con.execute(f"SELECT id, {', '.join(columns)} FROM {table}"):
            for value in row[1:]:
                if isinstance(value, str) and STRAIGHT.search(value):
                    straight.append(f"{os.path.basename(package_path)}:{table} {row[0]}: {value}")
    con.close()
    os.unlink(copy.name)

print(f"  прямых кавычек вокруг русского текста: {len(straight)}")
if straight:
    problems.append(f"прямые кавычки вместо «ёлочек»: {straight}")

sys.exit(report("текстовые экраны", problems))
