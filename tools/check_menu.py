"""Карусель главного меню: стрелки по бокам выреза.

Стрелки нарисованы кодом, и показывать их можно только туда, куда карусель
и правда листается. Пока это были спрайты, за краем списка стрелку просто не
собирали, и `alive()` отвечал сразу и за вид, и за клик. Теперь на оба
вопроса отвечает `able` — смотрим, что она не разошлась ни с отрисовкой, ни
с нажатием.
"""
import os
import sys

from harness import (TICK, Done, Quit, Ticking, click, make_menu, patch_events,
                     report, resize, start)

import pygame

from data.python import menu as menu_module
from data.python.menu import CAROUSEL_STEP
from data.python.draw import arrow_glyph, draw_arrow, ARROW_SIZE, BUTTON_BORDER, HIGHLIGHT
from data.python.saves import set_values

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
# развороте на 36 в длину при клетке 50. Размах в draw_arrow задан по осевой
# линии, и первым замером туда попали размеры чернил: галочка вышла вдвое
# шире в развороте, то есть заметно тупее прежней. На глаз это видно только
# рядом со старой, а старой больше нет, поэтому меряем.
#
# Меряем светлое: тёмная обводка вокруг — она нужна, чтобы белая стрелка не
# тонула в светлом фоне, но к размеру самой галочки отношения не имеет.
INK = (10, 36)


def light_box(sheet):
    """Прямоугольник по светлым пикселям — то есть по самой галочке"""
    spots = [(x, y) for x in range(sheet.get_width()) for y in range(sheet.get_height())
             if sheet.get_at((x, y))[3] > 128 and sum(sheet.get_at((x, y))[:3]) / 3 > 128]

    return pygame.Rect(min(x for x, _y in spots), min(y for _x, y in spots),
                       max(x for x, _y in spots) - min(x for x, _y in spots) + 1,
                       max(y for _x, y in spots) - min(y for _x, y in spots) + 1)


for turn, wanted in ((False, INK), (True, INK[::-1])):
    cell = pygame.Rect(0, 0, ARROW_SIZE, ARROW_SIZE)
    sheet = pygame.Surface(cell.size, pygame.SRCALPHA)
    draw_arrow(sheet, cell, 1, (255, 255, 255), vertical=turn)

    ink = light_box(sheet)
    whole = sheet.get_bounding_rect()

    # Допуск в два пикселя: перо кладётся с торцом, а не с закруглением, и
    # торец теряется при сжатии
    off = (abs(ink.width - wanted[0]), abs(ink.height - wanted[1]))
    middle = (abs(ink.centerx - cell.centerx), abs(ink.centery - cell.centery))

    if max(off) > 2:
        problems.append(f"галочка {'вниз' if turn else 'вбок'}: светлое {ink.size}")
    if max(middle) > 1:
        problems.append(f"галочка {'вниз' if turn else 'вбок'} не по середине клетки")

    # Вокруг светлого — тёмная обводка: без неё белая стрелка теряется на
    # светлом фоне, над дневным морем в меню её было почти не видно. Рамку
    # для этого мерить нельзя: она и от одного сглаживания шире на пиксель
    dark = sum(1 for x in range(ARROW_SIZE) for y in range(ARROW_SIZE)
               if sheet.get_at((x, y))[3] > 60
               and sum(sheet.get_at((x, y))[:3]) / 3 < 100)

    print(f"  галочка {'вниз' if turn else 'вбок'}: светлое {ink.size}, "
          f"ждали {wanted}; с обводкой {whole.size}, тёмных пикселей {dark}; "
          f"середина смещена на {middle}")
    if dark < 50:
        problems.append(f"галочка {'вниз' if turn else 'вбок'} без обводки: "
                        f"тёмных пикселей {dark}")

# И края у неё мягкие. Считать полупрозрачные пиксели тут нельзя: обводка
# кладётся полупрозрачной и сама набирает их сколько угодно. Смотрим, сколько
# разных значений прозрачности вышло: у линии без сглаживания их всего три —
# пусто, обводка, галочка.
cell = pygame.Rect(0, 0, ARROW_SIZE, ARROW_SIZE)
sheet = pygame.Surface(cell.size, pygame.SRCALPHA)
draw_arrow(sheet, cell, 1, (255, 255, 255))
shades = {sheet.get_at((x, y))[3] for x in range(ARROW_SIZE) for y in range(ARROW_SIZE)}

print(f"  ступеней прозрачности по краям: {len(shades)}")
if len(shades) < 10:
    problems.append(f"края галочки не сглажены: ступеней всего {len(shades)}")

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

# Стрелка под мышью желтеет — как строка настроек и крестик.
#
# Куда смотреть, спрашиваем у самой галочки: под ней светлое море, и
# «светлый пиксель в клетке» с одинаковым успехом находит и стрелку, и фон.
def core(direction):
    """Точка внутри линии галочки — в клетке, а не на экране"""
    glyph = arrow_glyph(direction, (255, 255, 255))
    spots = [(x, y) for x in range(ARROW_SIZE) for y in range(ARROW_SIZE)
             if glyph.get_at((x, y))[:3] == (255, 255, 255) and glyph.get_at((x, y))[3] > 250]

    return spots[len(spots) // 2]


def on_screen(page, cell, direction):
    """Каким цветом галочка легла на экран"""
    spot = core(direction)

    return page.screen.get_at((cell.x + spot[0], cell.y + spot[1]))[:3]


page = show(1)
page.clock = Ticking(TICK)


def arrow_frame():
    """Кадр — и каким цветом легла на экран правая галочка"""
    page.move_lit(TICK)
    page.paint()

    return on_screen(page, page.right_arrow, 1)


# Желтеет не разом: подсветка перетекает тем же переездом, что и подпись
# строки настроек, — иначе стрелки мигали бы посреди плавного экрана
page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=page.right_arrow.center))
warming = [arrow_frame() for _ in range(3)]
for _ in range(30):
    under = arrow_frame()

past = on_screen(page, page.left_arrow, -1)

print(f"  разгорается {warming}")
print(f"  под мышью {under}, соседняя {past}")
if any(colour in (HIGHLIGHT, (255, 255, 255)) for colour in warming):
    problems.append(f"подсветка стрелки перескочила, а не перетекла: {warming}")
if len(set(warming)) != len(warming):
    problems.append(f"цвета стрелки на переезде повторяются: {warming}")
if under != HIGHLIGHT:
    problems.append(f"стрелка под мышью {under}, а не {HIGHLIGHT}")
if past == HIGHLIGHT:
    problems.append("подсветилась и соседняя стрелка")

# Увели мышь — так же плавно гаснет
page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=(0, 0)))
cooling = [arrow_frame() for _ in range(3)]
for _ in range(30):
    away = arrow_frame()

print(f"  гаснет {cooling}, увели мышь: {away}")
if any(colour in (HIGHLIGHT, (255, 255, 255)) for colour in cooling):
    problems.append(f"подсветка стрелки погасла разом: {cooling}")
if away != (255, 255, 255):
    problems.append(f"стрелка мимо мыши {away}, а не белая")

# За краем списка стрелки нет — подсвечивать нечего
page = show(last)
page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=page.right_arrow.center))

print(f"  наводим за край списка: подсвечена {page.pointed}")
if page.pointed is not None:
    problems.append(f"подсветилась стрелка за краем списка: {page.pointed}")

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
    cutout = page.frame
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

# Кнопки карусели: подпись у каждой своя и целиком внутри рамки. Раньше все
# восемь лежали лентой buttons.png 2350×50 — подписи в исходнике было не
# найти, девятой кнопке в ленту не влезть, а подогнать кегль под рамку некому.
print()
resize(1366)
page = show(0)

fat = []
for button, (_action, caption) in zip(page.buttons, type(page).CAROUSEL):
    ink = button.font.render(caption, True, (255, 255, 255)).get_bounding_rect()
    room = (button.rect.width - 2 * BUTTON_BORDER, button.rect.height - 2 * BUTTON_BORDER)

    if button.caption != caption:
        fat.append(f"{caption!r} подписана как {button.caption!r}")
    if ink.width > room[0] or ink.height > room[1]:
        fat.append(f"{caption!r}: подпись {ink.size} в рамке {room}")

print(f"  подписи кнопок: {len(page.buttons)} штук, самая высокая "
      f"{max(button.font.render(c, True, (255, 255, 255)).get_bounding_rect().height for button, (_a, c) in zip(page.buttons, type(page).CAROUSEL))} px"
      f"{' — ' + '; '.join(fat) if fat else ''}")
problems.extend(fat)

# Кнопка в вырезе — та, что выбрана: по ней и кликают. Жмём как игрок —
# нажатие и отпускание: кнопка срабатывает по второму
page = show(2)
click(page, page.frame)

print(f"  клик по вырезу на кнопке 2: {page.outcome!r}")
if page.outcome != type(page).CAROUSEL[2][0]:
    problems.append(f"клик по вырезу вернул {page.outcome!r}")

# Карусель едет по времени, а не по кадрам: на 150 пикселей за кадр она при
# 120 кадрах приезжала вчетверо быстрее, чем при 30.
#
# Гоним её через весь список, а не на соседнюю кнопку: соседнюю она проходит
# за кадр-другой, и весь замер оказывается про округление последнего кадра, а
# не про скорость.
speed = {}
for fps in (30, 120):
    page = show(0)
    page.n = len(page.actions)
    far = CAROUSEL_STEP * page.n
    frames = 0
    while page.x < far and frames < 20 * fps:
        page.move_lit(1000 // fps)
        frames += 1

    speed[fps] = far / (frames / fps)

print(f"  скорость карусели: при 30 кадрах {speed[30]:.0f} px/с, "
      f"при 120 — {speed[120]:.0f} px/с")
if min(speed.values()) / max(speed.values()) < 0.9:
    problems.append(f"скорость карусели зависит от кадров: {speed}")

# Переезд виден и на самой низкой частоте. Своя скорость у карусели была
# линейной и укладывалась в тридцать миллисекунд: при тридцати кадрах в
# секунду весь путь проходил за один кадр, то есть анимации не было вовсе —
# кнопка просто оказывалась на новом месте.
#: Сколько кадров пути хватает, чтобы движение читалось глазом
SEEN = 4

page = show(0)
page.clock = type("Часы", (), {"get_time": lambda self: 1000 // 30})()
page.n = 1

places = []
while abs(page.x - CAROUSEL_STEP) > 1 and len(places) < 60:
    page.move_lit(TICK)
    places.append(round(page.x))

print(f"  при 30 кадрах пункт проезжает за {len(places)} кадров, "
      f"из них разных мест {len(set(places))}")
if len(set(places)) < SEEN:
    problems.append(f"на 30 кадрах карусель проходит пункт за {len(set(places))} "
                    f"кадра — движения не видно")

# Закрытые режимы гаснут, как «Применить» без изменений, и не нажимаются.
# Прежде они выглядели обычными кнопками, щёлкали на нажатие и молча ничего
# не делали: главный цикл получал None и заходил на новый круг
print()
print("=== закрытые режимы, пока пролог не пройден ===")

#: Что закрыто до «Пролога» и на каком месте карусели стоит
LOCKED = {1: "ИГРА ПРОТИВ БОТА", 2: "ДОБЫЧА"}

set_values(os.path.join(path, "statistic.json"), {"mission": "1"})
page = show(0)

dim = {index for index, button in enumerate(page.buttons) if not button.active}
print(f"  погашены: {sorted(dim)} — {', '.join(page.CAROUSEL[i][1] for i in sorted(dim))}")
if dim != set(LOCKED):
    problems.append(f"погашены {sorted(dim)}, ждали {sorted(LOCKED)}")

# Нажатие на погашенную кнопку молчит и никуда не ведёт
played = []
_play = menu_module.play_sound
menu_module.play_sound = lambda name: played.append(name)

for index in LOCKED:
    page = show(index)
    click(page, page.frame)
    print(f"  клик по «{LOCKED[index]}»: {page.outcome!r}, звуков {len(played)}")
    if page.outcome is not None or played:
        problems.append(f"«{LOCKED[index]}»: закрытая кнопка ответила "
                        f"{page.outcome!r}, звуков {len(played)}")

menu_module.play_sound = _play

# Закрытые режимы карусель перешагивает: вставать на них незачем — нажать
# нельзя, а видно их и на ходу. «Играть» листается прямо в «Настройки»
FIRST, AFTER = 0, 3  # «Играть» и первая открытая за закрытыми

WAYS = (("стрелкой на экране", FIRST, lambda p: pygame.event.Event(
    pygame.MOUSEBUTTONDOWN, button=1, pos=p.right_arrow.center), AFTER),
        ("стрелкой обратно", AFTER, lambda p: pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, button=1, pos=p.left_arrow.center), FIRST),
        ("колесом вниз", FIRST, lambda p: pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, button=5, pos=p.frame.center), AFTER),
        ("колесом вверх", AFTER, lambda p: pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, button=4, pos=p.frame.center), FIRST),
        ("клавишей вправо", FIRST, lambda _p: pygame.event.Event(
            pygame.KEYDOWN, key=pygame.K_RIGHT), AFTER),
        ("клавишей влево", AFTER, lambda _p: pygame.event.Event(
            pygame.KEYDOWN, key=pygame.K_LEFT), FIRST))

for note, start_at, make_event, wanted in WAYS:
    page = show(start_at)
    page.handle(make_event(page))

    print(f"  {note}: {page.CAROUSEL[start_at][1]} -> {page.CAROUSEL[page.n][1]}")
    if page.n != wanted:
        problems.append(f"{note}: встали на {page.CAROUSEL[page.n][1]}, "
                        f"ждали {page.CAROUSEL[wanted][1]}")

# «Выход» стоит за концом списка действий, и его легко принять за закрытый:
# тогда правая стрелка пропадала бы на «Обучении», а выйти из игры мышью
# стало бы нельзя
page = show(0)
last_mode = len(page.actions) - 1

page = show(last_mode)
page.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
print(f"  за последним режимом: {page.CAROUSEL[last_mode][1]} -> "
      f"{page.CAROUSEL[page.n][1]}")
if page.n != last_mode + 1:
    problems.append(f"«Выход» недостижим: с {last_mode} ушли на {page.n}")

# С пройденным прологом гаснуть нечему и перешагивать некого
set_values(os.path.join(path, "statistic.json"), {"mission": "5"})
page = show(0)
lit = [button.active for button in page.buttons]
print(f"  пролог пройден: горят все {sum(lit)} из {len(lit)}")
if not all(lit):
    problems.append("после пролога кнопки всё ещё погашены")

page = show(FIRST)
page.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
print(f"  и листается по одной: {page.CAROUSEL[FIRST][1]} -> {page.CAROUSEL[page.n][1]}")
if page.n != FIRST + 1:
    problems.append(f"после пролога карусель перешагнула на {page.n}")

# Надписи меню лежат прямо на фотографии, а не на подложке, и написаны белым.
# Фон подменяем сплошь белым — хуже для белого текста не бывает — и смотрим,
# осталось ли от надписи хоть что-то тёмное. Без тени там ноль пикселей:
# белое на белом. Мерить контраст на самой фотографии бесполезно — она пёстрая,
# и тёмные пиксели найдутся под любой надписью, даже неразличимой.
print()
print("=== надписи меню читаются на самом светлом фоне ===")

#: Темнее этого пиксель уже не «белое на белом»
DARK = 128

SIZE = (1024, 768)
resize(*SIZE)

page = make_menu(canvas, 200, path)
page.build()
page.fon = pygame.Surface(SIZE)
page.fon.fill((255, 255, 255))

canvas.fill((255, 255, 255))
page.paint()

places = {
    "уровень": pygame.Rect(0, 0, 300, 50),
    "опыт": pygame.Rect(0, 50, 300, 50),
    "ник": pygame.Rect(SIZE[0] - 300, 0, 300, 50),
    "название игры": pygame.Rect(50, page.text_menu[0][3], 400, 60),
    "метка offline": pygame.Rect(0, SIZE[1] - 25, 200, 25),
    # Выбранная кнопка карусели стоит в вырезе полосы — то есть на голой
    # фотографии. Соседние приглушены самой полосой, а этой приглушать нечем
    "подпись в вырезе": page.buttons[page.n].rect,
}

for name, area in places.items():
    view = canvas.subsurface(area.clip(pygame.Rect(0, 0, *SIZE)))
    raw = pygame.image.tobytes(view, "RGB")
    dark = sum(1 for i in range(0, len(raw), 3) if raw[i] < DARK)

    print(f"  {name}: тёмных пикселей {dark}")
    if not dark:
        problems.append(f"надпись «{name}» на белом фоне не читается вовсе")

# Заливка под мышью уходит целиком, вместе с ореолом вокруг подписи. Подписи
# кнопок карусели идут с тенью — они лежат прямо на фотографии, — и пока
# заливка рисовалась в один лист с тенью, тень брала её цвет в полную силу:
# заливка уходила, а светлый ореол вокруг букв держался на месте.
print()
print("=== заливка кнопки уходит вместе с ореолом подписи ===")

page = show(1)
page.clock = Ticking(TICK)
button = page.buttons[page.n]


def button_shot():
    """Кадр — и кусок холста под кнопкой"""
    page.move_lit(TICK)
    canvas.fill((0, 0, 0))
    page.paint()

    return canvas.subsurface(button.rect).copy()


button.hover = False
for _ in range(60):
    cold = button_shot()

button.hover = True
for _ in range(60):
    hot = button_shot()

# Гасим до пятой части заливки и смотрим, что за ней ушло всё, что она
# принесла: доля пути от покоя считается по каждому изменившемуся пикселю
button.hover = False
while button.lit.at > 0.2:
    fading = button_shot()

left, stuck = 0.0, None
for x in range(button.rect.width):
    for y in range(button.rect.height):
        for was, now, up in zip(cold.get_at((x, y))[:3], fading.get_at((x, y))[:3],
                                hot.get_at((x, y))[:3]):
            # Пиксели, которые заливка почти не трогает, ничего не говорят:
            # доля пути в них — это шум округления
            if abs(up - was) < 8:
                continue

            share = (now - was) / (up - was)
            if share > left:
                left, stuck = share, (x, y)

print(f"  заливки осталось {round(button.lit.at, 3)}, "
      f"дальше всех от покоя точка {stuck} — на {left:.2f} пути")

if stuck is None:
    problems.append("не нашлось ни одной точки, которую меняет заливка")
elif left > 0.45:
    problems.append(f"заливки осталось {round(button.lit.at, 2)}, "
                    f"а точка {stuck} ушла от покоя на {left:.2f} пути")


# --- выход из игры вторым Esc -----------------------------------------------

# Одним Esc игра закрывалась целиком: его жмут, чтобы уйти назад, и на главном
# меню привычка уводила прямо на рабочий стол. Теперь первое нажатие ставит
# подсказку на место подсказки про «Пролог», а выходит только второе.
#
# Смотрим по кадру, а не по полю: подсказка обязана появиться там, где её
# ищут глазами, и уйти, когда второго нажатия не дождались.
print()
print("=== выход из игры — вторым Esc ===")

ESC = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="")


def hint_frame(page):
    """Полоса подсказки внизу слева — какой её видит игрок"""
    canvas.fill((0, 0, 0))
    page.paint()
    room = pygame.Rect(page.hint_spot, (page.size[0] // 2, 40))

    return pygame.image.tobytes(canvas.subsurface(room), "RGB")


def pressed(page):
    """Нажать Esc; вернуть, вышла ли игра"""
    try:
        page.handle(ESC)
    except Quit:
        return True

    return False


quitting = []

# Первое нажатие не выходит, а меняет подсказку на экране
page = show(0)
calm = hint_frame(page)
first = pressed(page)
asked = hint_frame(page)
second = pressed(page)

print(f"  первый Esc: {'ВЫШЛИ' if first else 'остались'}, подсказка "
      f"{'сменилась' if asked != calm else 'НЕ СМЕНИЛАСЬ'}; второй Esc: "
      f"{'вышли' if second else 'ОСТАЛИСЬ'}")
if first:
    quitting.append("игра вышла с первого Esc")
if asked == calm:
    quitting.append("после первого Esc подсказка на экране не сменилась")
if not second:
    quitting.append("второй Esc сразу за первым игру не закрыл")

# Не дождались второго — подсказка уходит, и следующий Esc снова только
# спрашивает
page = show(0)
calm = hint_frame(page)
pressed(page)
for _ in range(menu_module.QUIT_WAIT // TICK + 2):
    page.move_lit(TICK)
back = hint_frame(page)
late = pressed(page)

print(f"  выждали {menu_module.QUIT_WAIT} мс: подсказка "
      f"{'вернулась прежней' if back == calm else 'НЕ ВЕРНУЛАСЬ'}, следующий Esc "
      f"{'ВЫШЕЛ' if late else 'снова спрашивает'}")
if back != calm:
    quitting.append("не дождавшись второго Esc, подсказка не вернулась прежней")
if late:
    quitting.append("Esc после истёкшего ожидания закрыл игру с одного нажатия")

# Экран открывают заново после каждого режима — начатый выход туда не
# переносится
page = show(0)
pressed(page)
page.build()  # так каркас собирает меню, открывая его снова
again = pressed(page)

print(f"  Esc, вышли в режим и вернулись, Esc: {'ВЫШЛИ' if again else 'спрашивает заново'}")
if again:
    quitting.append("начатый выход пережил уход в режим — хватило одного Esc")

problems.extend(quitting)

# --- клик по соседней кнопке карусели ------------------------------------------

# Соседние режимы видны по сторонам выреза, и нажать хочется именно на них, а
# клик молчал — листали только стрелки. Теперь клик приводит соседа в вырез;
# режим он не открывает, открывает его следующий клик.
print()
print("=== клик по соседней кнопке карусели ===")

reaching = []


def settled(number):
    """Меню с этой кнопкой в вырезе — карусель доехала и стоит"""
    page = show(number)
    page.clock = Ticking(TICK)
    for _ in range(200):
        page.move_lit(TICK)

    return page


def shade(colour):
    parts = []
    for one in colour[:3]:
        one /= 255
        parts.append(one / 12.92 if one <= 0.04045 else ((one + 0.055) / 1.055) ** 2.4)

    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


set_values(os.path.join(path, "statistic.json"), {"mission": "5"})

# Открытый сосед справа: клик листает к нему и режим не открывает
page = settled(0)
neighbour = page.buttons[1]
click(page, neighbour)
print(f"  клик по соседу справа: в вырезе {page.n}, режим открыт: {page.outcome!r}")
if page.n != 1:
    reaching.append(f"клик по соседу не долистал до него: в вырезе {page.n}")
if page.outcome is not None:
    reaching.append(f"клик по соседу сразу открыл режим {page.outcome!r}")

# Нажали на соседа и увели мышь — не листаем: кнопки срабатывают по отпусканию
page = settled(0)
neighbour = page.buttons[1]
page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=neighbour.rect.center))
page.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(5, 5)))
print(f"  нажали на соседа и увели мышь: в вырезе {page.n}")
if page.n != 0:
    reaching.append("нажатие на соседа, уведённое в сторону, всё равно пролистало")

# Под мышью сосед наливается, и это видно сквозь полупрозрачную полосу над
# ним — так же, как наливается кнопка в вырезе, на которой полосы нет.
# Меряем по кадру, внутри рамки и выше подписи, на обеих темах: тема «смена
# дня и ночи» берёт время с часов, и прежде проверка меряла ту, что выпала,
# — днём и ночью у неё выходили разные ответы
def hover_shift(page, button):
    spot = (button.rect.left + 8, button.rect.top + 7)

    def lit(where):
        page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=where, rel=(0, 0),
                                       buttons=(0, 0, 0)))
        for _ in range(60):
            page.move_lit(TICK)
        canvas.fill((0, 0, 0))
        page.paint()

        return tuple(canvas.get_at(spot)[:3])

    quiet, loud = lit((5, 5)), lit(button.rect.center)
    light, dark = sorted((shade(quiet), shade(loud)), reverse=True)

    return (light + 0.05) / (dark + 0.05)


#: Насколько сосед может отставать от кнопки в вырезе: на пять сотых. Он
#: виден сквозь полосу, и подсветку ему дают с поправкой на неё — ровно
#: такой, чтобы вышло так же; округление и сама фотография дают разницу в
#: сотые, но не больше
NEIGHBOUR_SLACK = 0.95

for theme in ("day", "night"):
    set_values(os.path.join(path, "config.json"), {"theme": theme})
    page = settled(0)
    own = hover_shift(page, page.buttons[0])
    page = settled(0)
    neighbour = hover_shift(page, page.buttons[1])
    print(f"  {theme}: кнопка в вырезе под мышью {own:.2f}, сосед {neighbour:.2f}")
    if neighbour < own * NEIGHBOUR_SLACK:
        reaching.append(f"{theme}: сосед под мышью меняется в {neighbour:.2f} раза, а кнопка "
                        f"в вырезе — в {own:.2f}: не видно, что он нажимается")

# Закрытый сосед молчит: не листает и не щёлкает
set_values(os.path.join(path, "statistic.json"), {"mission": "1"})
page = settled(0)
clicks = []
page.sound = type("Счётчик", (), {"play": lambda self: clicks.append(1)})()
click(page, page.buttons[1])
print(f"  клик по закрытому соседу: в вырезе {page.n}, щелчков {len(clicks)}")
if page.n != 0 or clicks:
    reaching.append(f"закрытый сосед ответил: в вырезе {page.n}, щелчков {len(clicks)}")

set_values(os.path.join(path, "statistic.json"), {"mission": "5"})
problems.extend(reaching)

print("=== меню помнит режим с прошлого запуска ===")

remembering = []
config = os.path.join(path, "config.json")


def launched():
    """Меню, каким его открывает новый запуск игры, — до первого кадра"""
    return make_menu(canvas, 200, path)


def chosen(number):
    """Открыть режим этой кнопкой карусели — как Enter в вырезе"""
    page = show(number)
    page.choose(sound=False)

    return page.outcome


# Проверки выше уже открывали режимы — запомненный стираем: первый запуск
# его не знает
import json  # noqa: E402

with open(config, encoding="utf-8") as source:
    values = json.load(source)
values.pop(menu_module.LAST_MODE_KEY, None)
with open(config, "w", encoding="utf-8") as target:
    json.dump(values, target, ensure_ascii=False)

fresh = launched()
print(f"  первый запуск: в вырезе {fresh.n}")
if fresh.n != 0:
    remembering.append(f"без запомненного режима меню встало на {fresh.n}, а не на «Играть»")

for number, name in ((1, "ИГРА ПРОТИВ БОТА"), (2, "ДОБЫЧА"), (0, "ИГРАТЬ")):
    outcome = chosen(number)
    again = launched()
    print(f"  открыли «{name}» ({outcome}) — следующий запуск встал на {again.n}")
    if again.n != number:
        remembering.append(f"после «{name}» следующий запуск встал на {again.n}")

# Не игровые режимы не запоминаются: вернувшись в игру, начинают партию
chosen(1)
chosen(3)
after_settings = launched()
print(f"  открыли «Против бота», затем «Настройки» — запуск встал на {after_settings.n}")
if after_settings.n != 1:
    remembering.append(f"«Настройки» перебили запомненный режим: {after_settings.n}")

# Карусель при запуске стоит на месте, а не едет к запомненному режиму
after_settings.build()
after_settings.move_lit(0)
print(f"  карусель при запуске: стоит на {after_settings.travel.at}")
if after_settings.travel.at != after_settings.n:
    remembering.append("карусель при запуске едет к запомненному режиму у всех на глазах")

# Новая игра закрыла «Против бота» — запуск встаёт на «Играть»
set_values(os.path.join(path, "statistic.json"), {"mission": "1"})
locked = launched()
print(f"  «Против бота» закрыт новой игрой — запуск встал на {locked.n}")
if locked.n != 0:
    remembering.append(f"запуск встал на закрытый режим {locked.n}")
set_values(os.path.join(path, "statistic.json"), {"mission": "5"})

problems.extend(remembering)

print("=== цифры ставят режим в вырез ===")


def digit(page, number):
    """Цифра верхнего ряда — по месту клавиши, а на ней французский знак"""
    page.handle(pygame.event.Event(pygame.KEYDOWN, key=ord("'"), mod=0, unicode="'",
                                   scancode=getattr(pygame, f"KSCAN_{number}")))


numbers = []
page = show(0)
page.sound = type("Счётчик", (), {"play": lambda self: numbers.append(1)})()
digit(page, 4)
four = page.n, page.outcome, len(numbers)
digit(page, 4)
again = len(numbers)
digit(page, 8)
eight = page.n

set_values(os.path.join(path, "statistic.json"), {"mission": "1"})
page = show(0)
page.sound = type("Счётчик", (), {"play": lambda self: numbers.append(1)})()
numbers.clear()
digit(page, 2)
locked = page.n, len(numbers)
set_values(os.path.join(path, "statistic.json"), {"mission": "5"})

print(f"  4: в вырезе {four[0]}, открыто {four[1]!r}, щелчков {four[2]}; 4 ещё раз — щелчков "
      f"{again}; 8: в вырезе {eight}; 2 при закрытом режиме: {locked}")
if four != (3, None, 1) or again != 1 or eight != 7:
    problems.append(f"цифры ставят в вырез не то: 4 -> {four}, повтор {again}, 8 -> {eight}")
if locked != (0, 0):
    problems.append(f"цифра поставила в вырез закрытый режим: {locked}")

# --- значок Discord ----------------------------------------------------------

# Справа сверху — значок нашего Discord: туда пишут об ошибках. Под мышью или
# под Tab он получает подложку, как значок титула, а подсказка внизу говорит,
# зачем он. Нажимается мышью и Enter; Esc с него возвращает на карусель, а не
# начинает выход из игры
print()
print("=== значок Discord ===")

from data.python.menu import Menu  # noqa: E402
from data.python.support import BUG_HINT  # noqa: E402

discord = []
statistic = os.path.join(path, "statistic.json")
SIZE = (1024, 768)
resize(*SIZE)


def key(page, code, mod=0):
    page.handle(pygame.event.Event(pygame.KEYDOWN, key=code, mod=mod, unicode="",
                                   scancode=0))


def move(page, spot):
    page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=spot, rel=(0, 0),
                                   buttons=(0, 0, 0)))


def icon_frame(page):
    """Кусок кадра вокруг значка: сам значок и его подложка"""
    canvas.fill((0, 0, 0))
    page.paint()

    return pygame.image.tobytes(canvas.subsurface(
        page.discord_sprite.rect.inflate(24, 24).clip(page.screen.get_rect())), "RGB")


# Стоит в углу целиком; с ником — под ним, без ника — у самого края
for name in ("Игрок", None):
    page = Menu(canvas, 200, path, name, offline=True)
    page.build()
    icon = page.discord_sprite.rect
    room = pygame.Rect(0, 0, *SIZE)
    print(f"  ник {name!r}: значок {tuple(icon)}")
    if not room.contains(icon) or icon.right < SIZE[0] - 30:
        discord.append(f"ник {name!r}: значок не в правом углу: {tuple(icon)}")
    if name and icon.top < 50:
        discord.append(f"значок налез на ник: верх на {icon.top}")
    if not name and icon.top > 20:
        discord.append(f"без ника значок висит на {icon.top}, а не у края")

# Наведение: подложка и подсказка про ошибки
page = show(0)
calm, calm_hint = icon_frame(page), hint_frame(page)
move(page, page.discord_sprite.rect.center)
lit, lit_hint = icon_frame(page), hint_frame(page)

page.hint = BUG_HINT  # та же строка, поставленная прямо, — эталон кадра
page.discord_lit = False
wanted_hint = hint_frame(page)
page.hint = None
page.discord_lit = True

print(f"  мышь на значке: подложка {'есть' if lit != calm else 'НЕТ'}, подсказка "
      f"{'про ошибки' if lit_hint == wanted_hint else 'НЕ ТА'}")
if lit == calm:
    discord.append("под мышью у значка Discord нет подложки")
if lit_hint != wanted_hint or lit_hint == calm_hint:
    discord.append("под мышью внизу не написано, что об ошибках пишут в Discord")

move(page, (5, 300))
print(f"  увели мышь: {'погасло' if icon_frame(page) == calm else 'ГОРИТ'}")
if icon_frame(page) != calm or hint_frame(page) != calm_hint:
    discord.append("мышь ушла со значка, а подложка или подсказка остались")

# Клик открывает Discord
page = show(0)
click(page, page.discord_sprite)
print(f"  клик по значку: {page.outcome!r}")
if page.outcome != "Discord":
    discord.append(f"клик по значку вернул {page.outcome!r}")

# Tab: без титула — карусель, Discord, снова карусель; Shift+Tab — обратно
set_values(statistic, {"title": "not"})
page = show(0)
walk = []
for mod in (0, 0, pygame.KMOD_LSHIFT, pygame.KMOD_LSHIFT):
    key(page, pygame.K_TAB, mod)
    walk.append(page.corner)
print(f"  Tab, Tab, Shift+Tab, Shift+Tab без титула: {walk}")
if walk != ["discord", None, "discord", None]:
    discord.append(f"Tab без титула ходит не так: {walk}")

# С титулом — через оба угла
set_values(statistic, {"title": "1"})
page = show(0)
walk = []
for _ in range(3):
    key(page, pygame.K_TAB)
    walk.append(page.corner)
print(f"  Tab трижды с титулом: {walk}")
if walk != ["title", "discord", None]:
    discord.append(f"Tab с титулом ходит не так: {walk}")

# Рамка Tab выглядит как наведение мышью — та же подложка и та же подсказка
page = show(0)
key(page, pygame.K_TAB)
key(page, pygame.K_TAB)
tabbed, tabbed_hint = icon_frame(page), hint_frame(page)
print(f"  Discord под Tab: {'как под мышью' if (tabbed, tabbed_hint) == (lit, lit_hint) else 'ИНАЧЕ'}")
if (tabbed, tabbed_hint) != (lit, lit_hint):
    discord.append("значок под Tab выглядит не так, как под мышью")

# Enter жмёт значок под рамкой
key(page, pygame.K_RETURN)
print(f"  Enter на Discord: {page.outcome!r}")
if page.outcome != "Discord":
    discord.append(f"Enter на значке Discord вернул {page.outcome!r}")

page = show(0)
key(page, pygame.K_TAB)
key(page, pygame.K_RETURN)
print(f"  Enter на титуле: {page.outcome!r}")
if page.outcome != "Titles":
    discord.append(f"Enter на значке титула вернул {page.outcome!r}")

# Esc на значке — назад на карусель, без вопроса о выходе
page = show(0)
key(page, pygame.K_TAB)
key(page, pygame.K_ESCAPE)
print(f"  Esc на значке: рамка {page.corner!r}, выход спрошен: {page.quitting}, "
      f"открыто {page.outcome!r}")
if page.corner is not None or page.quitting or page.outcome is not None:
    discord.append("Esc на угловом значке не вернул на карусель")

# Стрелка и мышь тоже возвращают на карусель; Enter после этого — режим в вырезе
page = show(0)
key(page, pygame.K_TAB)
key(page, pygame.K_RIGHT)
arrow = page.corner
key(page, pygame.K_TAB)
move(page, (5, 300))
mouse = page.corner
print(f"  после стрелки рамка {arrow!r}, после мыши {mouse!r}")
if arrow is not None or mouse is not None:
    discord.append(f"рамка Tab не ушла со значка: после стрелки {arrow!r}, после мыши {mouse!r}")

# Мышь на Discord, Tab увёл рамку на титул — горит один титул, и подсказка
# не про Discord
page = show(0)
move(page, page.discord_sprite.rect.center)
key(page, pygame.K_TAB)
print(f"  мышь на Discord, Tab: рамка {page.corner!r}, Discord горит: {page.discord_active()}")
if page.corner != "title" or page.discord_active():
    discord.append("мышь на Discord и рамка Tab на титуле подсвечивают оба значка")

set_values(statistic, {"title": "not"})
problems.extend(discord)

sys.exit(report("карусель меню", problems))
