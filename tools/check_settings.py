"""Экран настроек: вёрстка обоих разделов и громкость, которая правда слышна.

Экран собран из двух половин: строки отмеряются от середины холста, кнопки и
опасная зона — от краёв полосы. Такие половины рано или поздно встречаются, и
встречались уже трижды: правая стрелка налезала на «Разработчиков», зона
выходила уже пары своих кнопок, а сама зона липла к краю подложки. Здесь
меряются оба раздела на всех проверяемых размерах холста.

Громкость проверяется до самого звука: она ставилась каналам микшера, а
играющий звук задаёт каналу свою собственную — на нуле щелчки звучали ровно
так же, как на сотне.
"""
import os
import sys

from harness import (HEIGHTS, TICK, WIDTHS, Done, Ticking, click_events,
                     hottest, report, resize, set_events, start, switch_monitor)

import pygame

from data.python.screen import Screen
from data.python.settings import Settings
from data.python.draw import arrow_glyph, draw_arrow, ARROW_SIZE, HIGHLIGHT
from data.python.assets import custom_font, get_font, fit_size
from data.python.saves import set_values

#: Сколько содержимое должно отступать от края подложки
MARGIN = 40

#: Наименьший зазор между блоком настроек и опасной зоной
GAP = 20

#: Наименьшее поле от кнопки опасной зоны до её рамки, до предупреждения над
#: ней и до соседней кнопки. Кнопки стояли в десяти пикселях от рамки и в
#: двух от предупреждения — на вид впритык.
ZONE_MARGIN = 12

#: Насколько середина блока настроек может разойтись с серединой холста
CENTRE_TOLERANCE = 1


def ink(surface):
    """Высота букв без пустых полей снизу — по ней и меряем строку"""
    mask = pygame.mask.from_surface(surface)
    rects = mask.get_bounding_rects()

    return max((rect.bottom for rect in rects), default=0)


def rows_bottom(page):
    """Нижняя граница букв последней строки открытого раздела"""
    texts = page.texts()
    bottom = 0

    for index, name in enumerate(page.shown()):
        caption, value, _colour, _value_colour = texts[name]
        for font, line in ((1, caption), (2, value)):
            bottom = max(bottom, page.row(index) + ink(
                get_font(custom_font(font), 50).render(line, True, (255, 255, 255))))

        for side in ("left", "right"):
            bottom = max(bottom, page.arrows[f"{side}_{name}"].bottom)

    return bottom


def warning_bottom(page):
    """Нижняя граница предупреждения в опасной зоне"""
    bottom = 0
    for line, offset in zip(page.WARNING, page.DANGER_WARNING):
        size = fit_size(line, custom_font(2), 18, page.danger.width - 40, minimum=10)
        bottom = max(bottom, page.danger.y + offset + ink(
            get_font(custom_font(2), size).render(line, True, (255, 0, 0))))

    return bottom


switch_monitor()
path, canvas = start()
problems = []

for width in WIDTHS:
    # 720 — самый низкий холст, какой бывает: полноэкранное 1280x720. На нём
    # строкам и опасной зоне теснее всего, и шаг между строками там убавлен
    for height in HEIGHTS:
        resize(width, height)
        page = Settings(canvas, 200, path)
        rhythm = set()

        for tab, (title, _names) in enumerate(Settings.TABS):
            page.tab = tab
            page.build()
            rhythm.add((page.top, page.step))

            panel, danger = page.panel, page.danger
            buttons = (page.developers.rect, page.apply_button.rect)
            zone_buttons = (page.recovery_settings.rect, page.new_game.rect)
            rows = rows_bottom(page)

            bad = []
            if danger.top - rows < GAP:
                bad.append(f"строки до {rows}, зона с {danger.top}")
            for rect, name in zip(buttons, ("«Разработчики»", "«Применить»")):
                if rect.top - rows < GAP:
                    bad.append(f"строки до {rows}, {name} с {rect.top}")
                if rect.colliderect(danger):
                    bad.append(f"{name} налезает на зону")

            # Отступы от подложки: зона слева и снизу, кнопки справа
            for gap, name in ((danger.left - panel.left, "слева"),
                              (panel.bottom - danger.bottom, "снизу"),
                              (panel.right - max(rect.right for rect in buttons), "справа")):
                if gap < MARGIN:
                    bad.append(f"до подложки {name} {gap} px")

            # Кнопки зоны — в ряд, внутри рамки и не впритык к ней: в
            # столбик они не помещаются, второй ряд ложится на предупреждение
            left_button, right_button = zone_buttons
            gaps = ((left_button.x - danger.x, "слева"),
                    (danger.right - right_button.right, "справа"),
                    (danger.bottom - left_button.bottom, "снизу"),
                    (left_button.top - warning_bottom(page), "от предупреждения"),
                    (right_button.x - left_button.right, "между кнопками"))

            for gap, where in gaps:
                if gap < ZONE_MARGIN:
                    bad.append(f"кнопка зоны {where}: {gap} px")

            for rect in zone_buttons:
                if not danger.contains(rect):
                    bad.append(f"кнопка зоны {rect} вне рамки {danger}")

            # Блок настроек по середине холста, пока холст его шире
            centre = page.rows_x + Settings.ROWS_WIDTH // 2
            canvas_centre = page.size[0] // 2
            if page.size[0] >= Settings.ROWS_WIDTH and abs(
                    centre - canvas_centre) > CENTRE_TOLERANCE:
                bad.append(f"середина блока {centre} против середины холста {canvas_centre}")

            # Версия в подвале подложки — под зоной и не за её краем
            version = get_font(custom_font(2), 25).render(
                f"Версия конфигурационного файла: {page.version}", True, (128, 128, 128))
            spot = version.get_rect(midleft=page.version_spot)
            if not panel.contains(spot) or spot.top < danger.bottom:
                bad.append(f"версия {spot} при зоне до {danger.bottom} и подложке {panel}")

            print(f"  {page.size[0]:>4}x{page.size[1]}, {title}: строки до {rows}, зона "
                  f"{danger.top}..{danger.bottom} шириной {danger.width}, подложка до "
                  f"{panel.bottom}{' — ' + '; '.join(bad) if bad else ''}")
            problems.extend(bad)

        # Оба раздела идут одним ритмом. Шаг на низком холсте считается по
        # длинному разделу как раз затем: посчитай его по открытому — и
        # «Геймплей» с двумя строками шёл бы шире, чем «Видео и звук» с
        # шестью, а строки прыгали бы при перелистывании
        if len(rhythm) > 1:
            problems.append(f"{width}x{height}: разделы идут разным шагом {sorted(rhythm)}")


# --- управление ------------------------------------------------------------

print()
print("=== колесо, клавиатура и «Применить» ===")

resize(1366, 768)
page = Settings(canvas, 200, path)
page.tab = 1
page.build()

set_values(os.path.join(path, "config.json"), {"screenmode": "fullscreen"})


def press(key):
    page.handle(pygame.event.Event(pygame.KEYDOWN, key=key))


def wheel(up, position):
    page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=4 if up else 5,
                                   pos=position))


def click(position, button=1):
    """Нажать и отпустить: кнопки и вкладки срабатывают по отпусканию"""
    for event in click_events(position, button):
        page.handle(event)
        if event.type == pygame.MOUSEBUTTONUP:
            page.armed = None


# Колесо крутит молча: щелчок на каждый зубец складывался в треск, стоило
# покрутить быстро. Стрелки и клавиатура щёлкают по-прежнему.
#
# Считаем по самому звуку экрана, а не по `play_sound`: щелчок идёт через
# общий объект, который умеет молчать на повторах удержания, и подмена
# модульной функции его больше не видит.
played = []
_sound = page.sound
page.sound = type("Счётчик", (), {
    "play": lambda self: played.append("клик")})()

# Колесо крутит ту строку, на которой стоит курсор, и молчит мимо строк.
# Ставим громкость в середину списка: с краю значения идут по кругу
volume = page.shown().index("volume")
page.value_volume = was = len(page.values_volume) // 2
wheel(False, page.row_rect(volume).center)
wheel(False, page.row_rect(volume).center)
wheel(True, page.row_rect(volume).center)
turned = page.value_volume
wheel(False, (page.rows_x, page.danger.centery))

print(f"  колесом по громкости: {was} -> {turned}, мимо строк -> {page.value_volume}")
if turned != was + 1 or page.value_volume != turned:
    problems.append(f"колесо: {was} -> {turned} -> {page.value_volume}")

# Три зубца колеса позади — ни одного щелчка; стрелка клавиатуры щёлкает
by_wheel = len(played)
page.cursor = volume
press(pygame.K_RIGHT)
by_key = len(played) - by_wheel

print(f"  щелчков: от колеса {by_wheel}, от стрелки клавиатуры {by_key}")
if by_wheel:
    problems.append(f"колесо щёлкнуло {by_wheel} раз — быстрая прокрутка даст треск")
if not by_key:
    problems.append("стрелка клавиатуры не щёлкнула")

page.sound = _sound

# Подсветка: подпись строки под курсором жёлтая, чужие — своего цвета.
# Подсветка переезжает между строками, поэтому даём ей доехать: спрашивать
# цвет сразу после переноса курсора — всё равно что смотреть на первый кадр
# прокрутки и говорить, что список не поехал.
page.cursor = page.shown().index("fps")
page.clock = type("Часы", (), {"get_time": lambda self: 16,
                               "tick": lambda self, fps=0: 16})()
for _ in range(30):
    page.move_lit(TICK)

lit = page.caption_colour(page.cursor, "fps", (255, 255, 255))
plain = page.caption_colour(page.cursor + 1, page.shown()[page.cursor + 1], (255, 255, 255))

print(f"  подпись под курсором {lit}, соседняя {plain}")
if lit != HIGHLIGHT or plain == HIGHLIGHT:
    problems.append(f"подсветка строки: своя {lit}, чужая {plain}")

# Стрелка стоит вровень со значением, которое переключает. Шрифт значений
# сидит в своей строке выше шрифта подписей, поэтому стрелка, поставленная по
# клетке строки, оказывалась на семь пикселей ниже текста.
#
# Стрелку ставят раз при сборке, а значение перелистывают без неё, поэтому
# меряем не только то, что показано сейчас: прогоняем каждую строку по всем
# её значениям. Хвост «р» тянет середину слова вниз, «Окно» без хвостов
# сидит выше — стрелка обязана лечь между ними, а не за одним из них.
print()
sheet = pygame.Surface((ARROW_SIZE, ARROW_SIZE), pygame.SRCALPHA)
draw_arrow(sheet, sheet.get_rect(), 1, (255, 255, 255))
lit = [y for x in range(ARROW_SIZE) for y in range(ARROW_SIZE)
       if sheet.get_at((x, y))[3] > 128 and sum(sheet.get_at((x, y))[:3]) / 3 > 128]
head = (min(lit) + max(lit)) / 2

#: Насколько середина галочки может разойтись с серединой заглавной буквы
SKEW = 1

#: Середина заглавной буквы шрифта подписей — то, чем строка держится.
#: Считаем её здесь заново, а не берём у экрана.
CAP = get_font(custom_font(1), 50).render("Н", True, (255, 255, 255)).get_bounding_rect()
CAP_MIDDLE = (CAP.top + CAP.bottom - 1) / 2

skew = []
worst = (0, "")

for tab in range(len(Settings.TABS)):
    page.tab = tab
    page.build()

    for index, name in enumerate(page.shown()):
        if not page.adjustable(name):
            continue  # у неизменяемой строки стрелок и не рисуют

        for side in ("left", "right"):
            off = page.arrows[f"{side}_{name}"].y + head - (page.row(index) + CAP_MIDDLE)
            if abs(off) > abs(worst[0]):
                worst = (off, f"{side}_{name}")
            if abs(off) > SKEW:
                skew.append(f"{side}_{name} мимо середины заглавной на {off:+.1f}")

print(f"  стрелки против середины заглавной: дальше всего {worst[1]} — "
      f"на {worst[0]:+.1f} px (допуск {SKEW})")
problems.extend(sorted(set(skew)))

# И с места не двигаются, чем строку ни перелистывай: по чернилам показанного
# слова стрелку равнять нельзя — «Нормальный» несёт знак над «й» и хвост под
# «р», «Окно» не несёт ничего, и строка дёргалась бы при перелистывании
moved = []
for tab in range(len(Settings.TABS)):
    page.tab = tab
    page.build()

    for name in page.shown():
        spots = {f"{side}_{name}": page.arrows[f"{side}_{name}"].center
                 for side in ("left", "right")}

        # По одному шагу за раз: полный круг вернул бы строку к прежнему
        # значению, и замер прошёл бы, даже если стрелка ходит за словом
        for _step in range(len(getattr(page, f"values_{name}")) - 1):
            page.cycle(name, 1)
            page.build()
            moved.extend(f"{key} при {page.texts()[name][1]!r}"
                         for key, spot in spots.items() if page.arrows[key].center != spot)

        page.cycle(name, 1)  # вернули строку как было

moved = sorted(set(moved))
print(f"  перелистали каждую строку по значениям: "
      f"{'стрелки на месте' if not moved else 'СЪЕХАЛИ ' + '; '.join(moved)}")
problems.extend(f"стрелка {key} съехала при смене значения" for key in moved)

# А сама середина — на экране, а не в расчётах. Гасим фон и меряем строку
# FPS: у «FPS:» и «60» нет ни выносных, ни знаков над буквами, поэтому их
# чернила — это и есть полоса заглавной. Подпись, значение и стрелка обязаны
# стоять серединами на одной высоте.
page.tab = 1
page.build()
page.fon = pygame.Surface(page.size)
canvas.fill((0, 0, 0))
page.paint()

fps_row = page.shown().index("fps")
fps_caption, fps_value = page.texts()["fps"][:2]


def letters_band(left, width):
    """Где начинаются и кончаются светлые пиксели в этой колонке строки.

    Полосу берём в ширину самих букв и в высоту одной строки: рядом стоят и
    соседняя строка, и вторая стрелка, а они выше, ниже и правее.
    """
    top, bottom = page.row(fps_row) - 5, page.row(fps_row) + page.step - 5
    spots = [y for x in range(left, left + width) for y in range(top, bottom)
             if sum(canvas.get_at((x, y))[:3]) / 3 > 110]

    return (min(spots), max(spots)) if spots else None


bands = {
    "подпись": letters_band(page.rows_x, get_font(custom_font(1), 50).size(fps_caption)[0]),
    "значение": letters_band(page.rows_x + page.VALUE_COLUMN,
                             get_font(custom_font(2), 50).size(fps_value)[0]),
    "стрелка": letters_band(page.arrows["left_fps"].x, ARROW_SIZE),
}

print("  строка FPS на экране: " + ", ".join(
    f"{name} {band[0]}..{band[1]} (середина {(band[0] + band[1]) / 2})"
    for name, band in bands.items() if band))

if any(band is None for band in bands.values()):
    problems.append(f"не нашлись буквы строки FPS: {bands}")
else:
    centres = {name: (band[0] + band[1]) / 2 for name, band in bands.items()}
    for name in ("значение", "стрелка"):
        off = centres[name] - centres["подпись"]
        if abs(off) > 1:
            problems.append(f"{name} строки FPS мимо середины подписи на {off:+.1f}")

# Стрелка под мышью желтеет, отвели мышь — снова белеет. И то и другое не
# разом: подсветка перетекает тем же переездом, что и подпись строки.
#
# Смотрим на пиксель внутри линии галочки, а не на «есть ли жёлтое в клетке»:
# на переезде чистого жёлтого там нет вовсе, а края галочки сглажены.
def arrow_core():
    """Точка внутри линии галочки — в клетке, а не на экране"""
    glyph = arrow_glyph(1, (255, 255, 255))
    spots = [(x, y) for x in range(ARROW_SIZE) for y in range(ARROW_SIZE)
             if glyph.get_at((x, y))[:3] == (255, 255, 255)
             and glyph.get_at((x, y))[3] > 250]

    return spots[len(spots) // 2]


arrow = page.arrows["right_fps"]
spot = arrow_core()
page.clock = Ticking(TICK)


def arrow_pixel():
    """Кадр — и каким цветом галочка легла на экран"""
    page.move_lit(TICK)
    page.paint()

    return canvas.get_at((arrow.x + spot[0], arrow.y + spot[1]))[:3]


page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=arrow.center))
warming = [arrow_pixel() for _ in range(3)]
for _ in range(30):
    lit = arrow_pixel()

page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=(page.rows_x, page.row(0))))
cooling = [arrow_pixel() for _ in range(3)]
for _ in range(30):
    away = arrow_pixel()

print(f"  стрелка разгорается {warming} и гаснет {cooling}")
print(f"  доехало: под мышью {lit}, мимо {away}")

for name, steps in (("разгорается", warming), ("гаснет", cooling)):
    if any(colour in (HIGHLIGHT, (255, 255, 255)) for colour in steps):
        problems.append(f"подсветка стрелки перескакивает, а не {name}: {steps}")
    if len(set(steps)) != len(steps):
        problems.append(f"цвета стрелки на переезде повторяются: {steps}")

if lit != HIGHLIGHT:
    problems.append(f"стрелка под мышью {lit}, а не {HIGHLIGHT}")
if away != (255, 255, 255):
    problems.append(f"стрелка мимо мыши {away}, а не белая")

# Мышь ведёт за собой подсветку, стрелки её двигают
page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=page.row_rect(2).center))
moved = page.cursor
press(pygame.K_DOWN)
press(pygame.K_DOWN)
down = page.cursor
press(pygame.K_UP)

print(f"  мышь на третьей строке -> {moved}, две вниз -> {down}, вверх -> {page.cursor}")
if (moved, down, page.cursor) != (2, 4, 3):
    problems.append(f"строка: мышь {moved}, вниз {down}, вверх {page.cursor}")

# Стрелки клавиатуры крутят строку под курсором
page.cursor, was = volume, page.value_volume
press(pygame.K_RIGHT)
press(pygame.K_RIGHT)
press(pygame.K_LEFT)

print(f"  стрелками по громкости: {was} -> {page.value_volume}")
if page.value_volume != was + 1:
    problems.append(f"стрелки клавиатуры: {was} -> {page.value_volume}")

# В оконном режиме разрешение не крутится ни колесом, ни стрелками. Список
# разрешений задаём свой: стенд без окна сообщает всего одно, и крутись оно
# хоть сколько, значение осталось бы прежним
page.value_screenmode = page.values_screenmode.index("window")
page.values_screensize = ["1024x768", "1280x720", "1920x1080"]
page.cursor = page.shown().index("screensize")
page.value_screensize = was = 0
press(pygame.K_RIGHT)
wheel(False, page.row_rect(page.cursor).center)

print(f"  разрешение в оконном режиме: {was} -> {page.value_screensize}")
if page.value_screensize != was:
    problems.append(f"разрешение в оконном режиме крутится: {was} -> {page.value_screensize}")

# И курсор через него проходит насквозь: подсветки там нет
page.cursor = page.shown().index("screenmode")
press(pygame.K_DOWN)

print(f"  строка вниз с режима экрана: {page.cursor} ({page.shown()[page.cursor]})")
if page.shown()[page.cursor] == "screensize":
    problems.append("курсор встал на строку, которая не крутится")

# Tab переключает раздел, и подсветка не остаётся за его пределами
page.cursor = 4
press(pygame.K_TAB)
switched = (page.tab, page.cursor)
press(pygame.K_TAB)

print(f"  Tab: раздел {switched[0]}, строка {switched[1]}; ещё раз — раздел {page.tab}")
if switched != (0, 0) or page.tab != 1:
    problems.append(f"Tab: {switched}, потом {page.tab}")

# «Применить» закрывает экран только ради того, что пересоздаёт окно
for name, keeps in (("volume", True), ("fps", False)):
    page = Settings(canvas, 200, path)
    page.tab = 1
    page.build()
    page.cycle(name, 1)
    click(page.apply_button.rect.center)

    print(f"  «Применить» после смены {name}: экран "
          f"{'остался' if not page.done else 'закрылся с ' + str(page.outcome)}")
    if page.done is keeps:
        problems.append(f"после смены {name} экран {'закрылся' if page.done else 'остался'}")


# --- громкость -------------------------------------------------------------

print()
print("=== громкость ===")

resize(1366, 768)
page = Settings(canvas, 200, path)
click = Screen(canvas, 200).sound

for percent in (100, 40, 0):
    page.value_volume = page.values_volume.index(percent)
    page.apply()

    # Звук, заведённый до правки, и звук, заведённый после неё
    after = Screen(canvas, 200).sound
    got = (round(click.get_volume(), 2), round(after.get_volume(), 2))
    want = percent / 100

    print(f"  {percent:>3}%: щелчок {got[0]}, заведённый после {got[1]}")
    if got != (want, want):
        problems.append(f"на {percent}% громкость звука {got}, ждали {want}")

# Значение настройки перелистывается с переездом, а не подменяется на месте.
# Смотрим на сам кадр: сразу после листания он обязан отличаться и от того,
# что было, и от того, что будет, — то есть значение в пути. Доехав, экран
# должен совпасть с собранным на этом значении сразу.
print()
print("=== значение перелистывается с переездом ===")

import hashlib


def canvas_mark():
    """Отпечаток холста"""
    canvas.fill((0, 0, 0))
    page.paint()

    return hashlib.blake2b(pygame.image.tobytes(
        canvas.subsurface((0, 0, 1366, 768)), "RGB"), digest_size=8).hexdigest()


resize(1366, 768)
set_values(os.path.join(path, "config.json"), {"screenmode": "fullscreen"})

page = Settings(canvas, 200, path)
page.tab = 1
page.build()
page.clock = Ticking(16)

was = canvas_mark()
page.cycle("fps", 1)

# Кадр гоняем так же, как каркас: кнопки двигает move_lit, и без него
# «Применить» осталась бы погашенной — она загорается не разом
on_the_way = [canvas_mark()]
for _ in range(3):
    page.move_lit(TICK)
    on_the_way.append(canvas_mark())

for _ in range(60):
    page.move_lit(TICK)
arrived = canvas_mark()

# Собранный на этом же значении сразу — переезда там нет и в помине
page = Settings(canvas, 200, path)
page.tab = 1
page.build()
page.cycle("fps", 1)
page.sliding.clear()
at_once = canvas_mark()

print(f"  кадров в пути {len(set(on_the_way))} из {len(on_the_way)}, "
      f"доехал {'как надо' if arrived == at_once else 'не туда'}")

if len(set(on_the_way)) != len(on_the_way):
    problems.append("кадры переезда значения повторяются — оно подменяется на месте")
# Первый кадр после нажатия — ещё прежний, и так и надо: переезд
# начинается оттуда, где значение стояло. Дальше кадр обязан пойти
if was in on_the_way[1:]:
    problems.append("после листания кадр вернулся к прежнему")
if arrived != at_once:
    problems.append("доехавшее значение не совпало с поставленным сразу")

# На переезде надписи целы. Сперва значение уезжало во всю колонку, а лишнее
# обрезалось по её краям: у «д» и «р» отсекало выносные элементы, и в конце
# пути они вставали обратно. Считаем, сколько места надпись занимает со
# сдвигом: выйди она за колонку — её снова пришлось бы резать.
print()
print("=== надпись при листании никуда не упирается ===")

widest = max((get_font(custom_font(2), 50).size(str(page.label(value)))[0], name, value)
             for name in page.OPTIONS
             for value in getattr(page, f"values_{name}"))

room = page.ARROW_RIGHT - page.VALUE_COLUMN
taken = widest[0] + page.VALUE_NUDGE

print(f"  самая широкая подпись {widest[2]!r}: {widest[0]} px, со сдвигом {taken} "
      f"из {room} отведённых")
if taken > room:
    problems.append(f"подпись {widest[2]!r} со сдвигом занимает {taken} из {room} — "
                    f"её придётся резать")

# Зажатая стрелка листает сама. Одиночное нажатие при этом остаётся
# одиночным: без паузы перед первым повтором щелчок проскакивал бы сразу два
# значения.
#
# Крутим настоящий цикл кадра, а не зовём повтор напрямую: первая редакция
# этой проверки дёргала его сама и проходила даже тогда, когда цикл кадра
# повтор не звал вовсе.
print()
print("=== зажатая стрелка листает, пока её держат ===")

from data.python.screen import REPEAT_DELAY, REPEAT_RATE

#: Сколько длится обычное короткое нажатие. Числом, а не долей REPEAT_DELAY:
#: возьми мы долю самой настройки — проверка подстроилась бы под любую паузу,
#: даже под нулевую, и одиночное нажатие, проскакивающее два значения, прошло
#: бы незамеченным.
TAP = 200


def hold_for(press, ms, release=True):
    """Подержать стрелку столько миллисекунд и вернуть, сколько раз листнуло.

    Экран крутится своим циклом: событие приходит один раз, дальше цикл сам
    решает, повторять ли его. Часы подменяем — настоящие в стенде стоят.
    """
    page = Settings(canvas, 200, path)
    page.tab = 1
    page.clock = Ticking(TICK)

    frames, seen = [0], []
    _cycle = Settings.cycle

    def counted(self, name, direction, wrap=True):
        seen.append(name)
        return _cycle(self, name, direction, wrap)

    def events():
        frames[0] += 1
        if frames[0] == 1:
            return [press]
        if release and frames[0] == 2 + round(ms / TICK):
            raise Done
        if not release and frames[0] > 2 + round(ms / TICK):
            raise Done

        return []

    set_events(events, "settings")
    Settings.cycle = counted
    try:
        page.menu()
    except (Done, SystemExit):
        pass
    finally:
        Settings.cycle = _cycle

    return len(seen)


key = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, mod=0, unicode="")
short = hold_for(key, TAP)
long_hold = REPEAT_DELAY + 10 * REPEAT_RATE
many = hold_for(key, long_hold)

spot = Settings(canvas, 200, path)
spot.tab = 1
spot.build()
by_mouse = hold_for(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                       pos=spot.arrows["right_volume"].center), long_hold)

print(f"  клавиша: за {TAP} мс листнуло {short} раз, за {long_hold} мс — {many}")
print(f"  экранная стрелка мышью: за {long_hold} мс листнуло {by_mouse} раз")

if short != 1:
    problems.append(f"за {TAP} мс листнуло {short} раз, ждали одно нажатие")
if many < 8:
    problems.append(f"за {long_hold} мс удержания листнуло всего {many} раз")
if by_mouse < 8:
    problems.append(f"экранная стрелка при удержании листнула {by_mouse} раз")

# Зажатая стрелка доводит до края и там встаёт. По кругу значения листаются
# только на отдельное нажатие: иначе, поднимая громкость с нуля, зажатой
# стрелкой проскакиваешь сотню и оказываешься снова на нуле.
print()
print("=== удержание доводит до края и останавливается ===")


def volume_after(start, key, ms):
    """Громкость после нажатия такой длительности"""
    set_values(os.path.join(path, "config.json"),
               {"screenmode": "fullscreen", "volume": start})

    page = Settings(canvas, 200, path)
    page.tab = 1
    page.clock = Ticking(TICK)
    page.cursor = page.shown().index("volume")

    frames = [0]
    press = pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="")

    def events():
        frames[0] += 1
        if frames[0] == 1:
            return [press]
        if frames[0] > 2 + round(ms / TICK):
            raise Done

        return []

    set_events(events, "settings")
    try:
        page.menu()
    except (Done, SystemExit):
        pass

    return page.values_volume[page.value_volume]


#: Сколько держать, чтобы наверняка дойти до края списка громкости
LONG = 3000

# Щёлкает только первое нажатие. Щелчок на каждый шаг удержания слился бы в
# треск — ровно поэтому молчит и колесо мыши.
print()
print("=== удержание щёлкает один раз ===")

set_values(os.path.join(path, "config.json"),
           {"screenmode": "fullscreen", "volume": 0})

page = Settings(canvas, 200, path)
page.tab = 1
page.clock = Ticking(TICK)
page.cursor = page.shown().index("volume")

heard = [0]
page.sound.sound = type("Звук", (), {
    "play": lambda self: heard.__setitem__(0, heard[0] + 1)})()

frames = [0]
press = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, mod=0, unicode="")


def held_events():
    frames[0] += 1
    if frames[0] == 1:
        return [press]
    if frames[0] > 2 + round(LONG / TICK):
        raise Done

    return []


set_events(held_events, "settings")
try:
    page.menu()
except (Done, SystemExit):
    pass

print(f"  громкость дошла до {page.values_volume[page.value_volume]}%, "
      f"щелчков {heard[0]}")

if heard[0] != 1:
    problems.append(f"за удержание щёлкнуло {heard[0]} раз, ждали один")

edges = {
    "держим вправо от 0": (volume_after(0, pygame.K_RIGHT, LONG), 100),
    "держим влево от 0": (volume_after(0, pygame.K_LEFT, LONG), 0),
    "держим вправо от 100": (volume_after(100, pygame.K_RIGHT, LONG), 100),
    "одиночное вправо от 100": (volume_after(100, pygame.K_RIGHT, 0), 0),
    "одиночное влево от 0": (volume_after(0, pygame.K_LEFT, 0), 100),
}

for what, (got, want) in edges.items():
    print(f"  {what}: {got}% (ждали {want}%)")
    if got != want:
        problems.append(f"{what}: вышло {got}%, ждали {want}%")

# Подсветка перетекает с одной подписи на другую, а не перескакивает: жёлтое
# гаснет там, откуда ушли, и разгорается там, куда пришли. Список под ней
# едет плавно, и прыгающая подсветка рядом с этим особенно заметна.
print()
print("=== подсветка строки перетекает ===")

page = Settings(canvas, 200, path)
page.tab = 1
page.build()
page.clock = Ticking(TICK)

rows = page.shown()
page.cursor = 1

midway = []
for _ in range(3):
    page.move_lit(TICK)
    midway.append((page.caption_colour(0, rows[0], (255, 255, 255)),
                   page.caption_colour(1, rows[1], (255, 255, 255))))

for _ in range(30):
    page.move_lit(TICK)

settled = (page.caption_colour(0, rows[0], (255, 255, 255)),
           page.caption_colour(1, rows[1], (255, 255, 255)))

print(f"  на переезде первая строка {midway[0][0]}, вторая {midway[0][1]}")
print(f"  доехало: первая {settled[0]}, вторая {settled[1]}")

# На переезде обе подписи между белым и жёлтым: одна ещё не погасла, другая
# ещё не разгорелась
if any(colour in (HIGHLIGHT, (255, 255, 255)) for colour in midway[0]):
    problems.append(f"подсветка перескочила, а не перетекла: {midway[0]}")
if len({pair for pair in midway}) != len(midway):
    problems.append(f"цвета на переезде повторяются: {midway}")
if settled != ((255, 255, 255), HIGHLIGHT):
    problems.append(f"доехав, подсветка встала не туда: {settled}")

# Раздел не подменяется разом: уходящий гаснет поверх пришедшего. Снимок для
# этого берётся прямо с холста — собрать прежние строки заново нельзя, их
# состояние уже сменилось.
print()
print("=== раздел настроек проявляется ===")

page = Settings(canvas, 200, path)
page.build()
page.clock = Ticking(TICK)

canvas.fill((0, 0, 0))
page.paint()
was = canvas_mark()

page.open_tab(1)
fading = [canvas_mark()]
for _ in range(3):
    page.move_lit(TICK)
    fading.append(canvas_mark())

for _ in range(60):
    page.move_lit(TICK)
arrived = canvas_mark()

# Собранный сразу на этом разделе — с ним и должен совпасть доехавший
page = Settings(canvas, 200, path)
page.tab = 1
page.build()
plain = canvas_mark()

print(f"  кадров проявления {len(set(fading))} из {len(fading)}, "
      f"доехало {'как надо' if arrived == plain else 'не туда'}")

if was in fading:
    problems.append("раздел сменился разом: первый кадр совпал с прежним")
if len(set(fading)) != len(fading):
    problems.append("кадры проявления раздела повторяются")
if arrived != plain:
    problems.append("доехав, раздел не совпал с собранным сразу")

# Закрытый раздел под мышью желтеет не разом: подписи строк уже перетекают,
# и мигающая рядом полоса разделов выдавала бы, что подсветка тут двух
# сортов. Цвет снимаем с кадра: в самом экране его нет, он складывается при
# отрисовке.
print()
print("=== раздел под мышью разгорается ===")

page = Settings(canvas, 200, path)
page.build()
page.clock = Ticking(TICK)

GREY, AWAY = (128, 128, 128), (0, 0)
closed = page.tabs[1]


def look(pos):
    """Навести мышь сюда, домотать переезд и вернуть снимок холста"""
    page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=pos))
    for _ in range(60):
        page.move_lit(TICK)

    canvas.fill((0, 0, 0))
    page.paint()

    return canvas.copy()


cold = look(AWAY)
hot = look(closed.center)
spot = hottest(cold, hot, closed)

ends = (tuple(cold.get_at(spot)[:3]), tuple(hot.get_at(spot)[:3]))

look(AWAY)
page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=closed.center))

warming = []
for _ in range(3):
    page.move_lit(TICK)
    canvas.fill((0, 0, 0))
    page.paint()
    warming.append(tuple(canvas.get_at(spot)[:3]))

print(f"  раздел: {ends[0]} -> {warming} -> {ends[1]}")

if ends != (GREY, HIGHLIGHT):
    problems.append(f"раздел в покое {ends[0]} и под мышью {ends[1]}, "
                    f"а ждали {GREY} и {HIGHLIGHT}")
if any(colour in (GREY, HIGHLIGHT) for colour in warming):
    problems.append(f"раздел перескочил, а не разгорелся: {warming}")
if len(set(warming)) != len(warming):
    problems.append(f"цвета раздела на переезде повторяются: {warming}")

# Выключенные анимации гасят движение по всей игре: то, что переезжало,
# встаёт на место первым же кадром. Держит это одно место — `draw.MOTION`, —
# и настройка обязана до него доезжать: и с «Применить», и при запуске.
print()
print("=== анимации выключаются ===")

from data.python import draw as drawing  # noqa: E402
from data.python.saves import get_setting  # noqa: E402

page = Settings(canvas, 200, path)
page.build()
page.clock = Ticking(TICK)

rows = page.shown()
motion = {"строка": "animation" in rows}


def colours():
    """Цвета подписей первых двух строк — по ним видно, переезжает ли жёлтое"""
    return (page.caption_colour(0, rows[0], (255, 255, 255)),
            page.caption_colour(1, rows[1], (255, 255, 255)))


def moved(steps=3):
    """Провести подсветку с первой строки на вторую и снять первые кадры"""
    page.cursor = 0
    page.cursor_at.snap(0)
    page.cursor = 1

    return [colours() for _ in range(steps) if page.move_lit(TICK) is None]


motion["с анимациями"] = moved()

# Выключаем настройку так же, как это делает игрок: крутим строку и жмём
# «Применить»
while page.values_animation[page.value_animation]:
    page.cycle("animation", 1)

page.apply()

motion["выключены"] = (drawing.MOTION, get_setting(os.path.join(path, "config.json"), "animation", True))
motion["без анимаций"] = moved()

# И обратно: настройка возвращает движение, не дожидаясь перезапуска
while not page.values_animation[page.value_animation]:
    page.cycle("animation", 1)

page.apply()
motion["включены"] = drawing.MOTION
motion["снова с анимациями"] = moved()

print(f"  строка в разделе «{page.TABS[0][0]}»: "
      f"{'есть' if motion['строка'] else 'НЕТ'}")
print(f"  выключили: draw.MOTION {motion['выключены'][0]}, "
      f"в сохранении {motion['выключены'][1]}; включили: {motion['включены']}")
print(f"  подсветка с анимациями {motion['с анимациями'][0]}, "
      f"без них {motion['без анимаций'][0]}")

WHITE = (255, 255, 255)

if not motion["строка"]:
    problems.append(f"строки анимаций нет в разделе: {rows}")
if motion["выключены"] != (False, False):
    problems.append(f"выключенные анимации не доехали: draw.MOTION "
                    f"{motion['выключены'][0]}, в сохранении {motion['выключены'][1]}")
if motion["включены"] is not True:
    problems.append("включённые обратно анимации не доехали до draw.MOTION")

# С анимациями подсветка идёт с кадра на кадр, без них стоит на месте сразу
if len(set(motion["с анимациями"])) != len(motion["с анимациями"]):
    problems.append(f"с анимациями подсветка не переезжает: {motion['с анимациями']}")
if set(motion["без анимаций"]) != {(WHITE, HIGHLIGHT)}:
    problems.append(f"без анимаций подсветка всё равно переезжает: "
                    f"{motion['без анимаций']}")
if motion["снова с анимациями"] != motion["с анимациями"]:
    problems.append(f"включённые обратно анимации идут иначе: "
                    f"{motion['снова с анимациями']} против {motion['с анимациями']}")

# «Применить» гаснет, пока настройки не тронуты, и загорается, когда их
# тронули. Прежде это был один кадр — рядом с заливкой, которая под мышью
# набирается плавно, скачок читался как подмена картинки.
print()
print("=== погашенная кнопка загорается ===")

page = Settings(canvas, 200, path)
page.build()
page.clock = Ticking(TICK)

button = page.apply_button
SPOT = (button.rect.centerx, button.rect.top + 2)  # рамка кнопки


def shade():
    """Цвет рамки на кадре"""
    canvas.fill((0, 0, 0))
    page.paint()

    return tuple(canvas.get_at(SPOT)[:3])


#: Как выглядит погашенная и как живая — спрашиваем у самой кнопки, чтобы не
#: переписывать сюда её прозрачность
first = shade()

button.awake.snap(0)
dim = shade()
button.awake.snap(1)
lively = shade()
button.awake.snap(0)

print(f"  на открытии {first}, погашенная {dim}, живая {lively}")

# Открылась погашенной — такой и нарисовалась, без вспышки на первом кадре
if first != dim:
    problems.append(f"на открытии «Применить» {first}, а погашенная {dim} — "
                    f"кнопка мигнула живой")

page.cycle("volume", 1)  # настройку тронули — кнопке пора загораться

# Первый кадр пропускаем: что кнопка ожила, экран узнаёт в отрисовке — она
# идёт после того, как кнопки подвинули, — и трогается кнопка со следующего
# кадра
page.move_lit(TICK)
shade()

rising = [shade() for _ in range(4) if page.move_lit(TICK) is None]
for _ in range(80):
    page.move_lit(TICK)

arrived = shade()

print(f"  загорается {rising} -> {arrived}")

if any(colour in (dim, lively) for colour in rising):
    problems.append(f"кнопка загорелась разом: {rising}")
if len(set(rising)) != len(rising):
    problems.append(f"цвета на загорании повторяются: {rising}")
if arrived != lively:
    problems.append(f"загоревшись, кнопка {arrived}, а живая {lively}")

# С выключенными анимациями — тот же кадр
drawing.set_motion(False)

page = Settings(canvas, 200, path)
page.build()
page.clock = Ticking(TICK)
button = page.apply_button
page.cycle("volume", 1)
page.move_lit(TICK)

at_once = shade()
drawing.set_motion(True)

print(f"  без анимаций: {at_once}")
if at_once != lively:
    problems.append(f"без анимаций кнопка загорается не сразу: {at_once}, "
                    f"а живая {lively}")

# --- F11 мимо этого экрана --------------------------------------------------

# F11 переключает полный экран на любом экране игры, в том числе на этом:
# окно меняется, режим ложится в файл, а строка «Режим экрана» показывала бы
# прежнее. Хуже того, «Применить» записало бы прежнее обратно — игра осталась
# бы в полном экране с настройкой «окно».
print()
print("=== экран настроек идёт за F11 ===")

from data.python import window as window_module  # noqa: E402
from data.python.saves import get_values  # noqa: E402

config = os.path.join(path, "config.json")
set_values(config, {"screenmode": "window", "screensize": "1280x720"})
canvas, _fps = window_module.create_window(path)

page = Settings(canvas, 200, path)
page.build()
page.clock = Ticking(TICK)


def hit_f11():
    """Нажать F11 так, как её нажимает игрок, и дать экрану ход кадра"""
    pygame.event.clear()
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F11,
                                         mod=0, unicode=""))
    window_module.get_events()
    page.move_lit(TICK)

    return (get_values(config, "screenmode")[0], window_module.screen_mode(),
            page.values_screenmode[page.value_screenmode])


for step, wanted in (("первое F11", "fullscreen"), ("второе F11", "window")):
    saved, opened, shown = hit_f11()

    print(f"  {step}: в файле {saved}, окно {opened}, строка {shown}, "
          f"разрешение спрашивают {page.chooses_size}")

    if not saved == opened == shown == wanted:
        problems.append(f"{step}: в файле {saved}, окно {opened}, строка "
                        f"{shown}, а ждали везде {wanted}")

    # «Применить» после F11 не загорается: применять нечего — режим уже и в
    # окне, и в файле. Загоревшись, оно ещё и пересоздало бы окно впустую
    if page.changed:
        problems.append(f"{step}: «Применить» загорелось, хотя F11 уже "
                        f"поставил режим и в окно, и в файл")

    # От режима зависит, крутится ли строка разрешения: её спрашивают только
    # в полноэкранном
    if page.chooses_size != (wanted == "fullscreen"):
        problems.append(f"{step}: разрешение "
                        f"{'спрашивают' if page.chooses_size else 'не спрашивают'} "
                        f"при режиме {wanted}")

# Выбор в строке «Режим экрана» экран не перебивает. Игрок ставит там режим,
# не нажимая «Применить»: окно пока прежнее, и экран, сверяющий строку с
# окном, вернул бы её обратно в тот же кадр — выбрать режим стало бы нельзя
picked = (page.value_screenmode + 1) % len(page.values_screenmode)
page.value_screenmode = picked
page.move_lit(TICK)

print(f"  выбранный, но не применённый режим: строка "
      f"{page.values_screenmode[page.value_screenmode]}, окно "
      f"{window_module.screen_mode()}")

if page.value_screenmode != picked:
    problems.append(f"выбор режима перебит: ставили "
                    f"{page.values_screenmode[picked]}, осталось "
                    f"{page.values_screenmode[page.value_screenmode]}")

page.value_screenmode = page.choice(page.values_screenmode,
                                    window_module.screen_mode(),
                                    page.values_screenmode[0])

# Игрок нажал F11, потом покрутил громкость и применил: режим должен остаться
# тем, что выбрала клавиша, а не вернуться прежним
hit_f11()
page.value_volume = (page.value_volume + 1) % len(page.values_volume)
page.confirm(sound=False)

after = get_values(config, "screenmode")[0]
print(f"  F11, затем громкость и «Применить»: в файле {after}, "
      f"окно {window_module.screen_mode()}")

if after != window_module.screen_mode():
    problems.append(f"после «Применить» в файле {after}, а окно "
                    f"{window_module.screen_mode()} — настройка разошлась с игрой")

# --- уход с неприменёнными правками ------------------------------------------

# Esc, «назад» и крестик молча выбрасывали всё, что игрок накрутил: покрутил
# громкость, нажал Esc — и правки пропали без единого слова. Теперь первая
# попытка уйти ставит подсказку на место строки с версией, вторая уходит.
print()
print("=== уход с неприменёнными правками — со второго раза ===")

from data.python.screen import AGAIN_WAIT  # noqa: E402

LEAVE_ESC = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="")
LEAVE_BACK = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=pygame.BUTTON_X1,
                                pos=(300, 300))
leave = []


def fresh(changed):
    """Экран настроек — с правкой или без"""
    page = Settings(canvas, 200, path)
    page.build()
    page.clock = Ticking(TICK)
    if changed:
        page.value_volume = (page.value_volume + 1) % len(page.values_volume)

    return page


def note_frame(page):
    """Полоса под опасной зоной, где стоит строка с версией"""
    canvas.fill((0, 0, 0))
    page.paint()
    spot = page.version_spot
    room = pygame.Rect(spot[0], spot[1] - 20, page.panel.right - spot[0] - 40, 40)

    return pygame.image.tobytes(canvas.subsurface(room), "RGB")


def attempt(page, how):
    """Попытка уйти этим путём; вернуть, ушли ли.

    Крестик — нажатием и отпусканием: срабатывает он по отпусканию
    """
    if how == "крестиком":
        return any([page.closes(event) for event in click_events(page.close_button)])

    return page.closes(LEAVE_ESC if how == "Esc" else LEAVE_BACK)


# Без правок уходим сразу, как и раньше
calm = fresh(False).closes(LEAVE_ESC)
print(f"  без правок Esc: {'уходит' if calm else 'ДЕРЖИТ'}")
if not calm:
    leave.append("без правок Esc не выпускает с экрана")

# С правками — всеми тремя путями: первая попытка держит и ставит подсказку,
# вторая уходит
for how in ("Esc", "«назад»", "крестиком"):
    page = fresh(True)
    before = note_frame(page)
    first = attempt(page, how)
    shown = note_frame(page) != before
    second = attempt(page, how)

    print(f"  с правкой, {how}: первая попытка {'УШЛА' if first else 'держит'}, "
          f"вторая {'уходит' if second else 'ДЕРЖИТ'}, подсказка "
          f"{'появилась' if shown else 'НЕ ПОЯВИЛАСЬ'}")

    if first:
        leave.append(f"с правкой {how} ушёл с первого раза — правки пропали молча")
    if not second:
        leave.append(f"с правкой {how} не ушёл и со второго раза")
    if not shown:
        leave.append(f"после первой попытки {how} подсказка на экране не появилась")

# Не дождались второй — подсказка уходит, и следующая попытка снова держит
page = fresh(True)
calm_note = note_frame(page)
page.closes(LEAVE_ESC)
for _ in range(AGAIN_WAIT // TICK + 2):
    page.move_lit(TICK)
back_note = note_frame(page)
late = page.closes(LEAVE_ESC)

print(f"  выждали {AGAIN_WAIT} мс: строка с версией "
      f"{'вернулась' if back_note == calm_note else 'НЕ ВЕРНУЛАСЬ'}, следующий Esc "
      f"{'УШЁЛ' if late else 'снова держит'}")
if back_note != calm_note:
    leave.append("не дождавшись второй попытки, подсказка не ушла")
if late:
    leave.append("Esc после истёкшего ожидания ушёл с первого раза")

# Правки применили — держать больше нечего
page = fresh(True)
page.confirm(sound=False)
applied = page.closes(LEAVE_ESC)
print(f"  применили и Esc: {'уходит' if applied else 'ДЕРЖИТ'}")
if not applied:
    leave.append("после «Применить» Esc всё равно держит")

# Экран собирают заново — после «Разработчиков» — и начатый уход не переносится
page = fresh(True)
page.closes(LEAVE_ESC)
page.build()
again = page.closes(LEAVE_ESC)
print(f"  Esc, заход в «Разработчиков» и обратно, Esc: {'УШЁЛ' if again else 'держит'}")
if again:
    leave.append("начатый уход пережил заход в «Разработчиков» — хватило одного Esc")

problems.extend(leave)

sys.exit(report("экран настроек", problems))
