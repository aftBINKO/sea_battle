"""Карусель главного меню: стрелки по бокам выреза.

Стрелки нарисованы кодом, и показывать их можно только туда, куда карусель
и правда листается. Пока это были спрайты, за краем списка стрелку просто не
собирали, и `alive()` отвечал сразу и за вид, и за клик. Теперь на оба
вопроса отвечает `able` — смотрим, что она не разошлась ни с отрисовкой, ни
с нажатием.
"""
import os
import sys

from harness import (TICK, Done, Ticking, make_menu, patch_events, report,
                     resize, start)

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
    page.update()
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

# Кнопка в вырезе — та, что выбрана: по ней и кликают
page = show(2)
page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=page.frame.center))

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
    page.clock = type("Часы", (), {"get_time": lambda self, ms=1000 // fps: ms})()

    far = CAROUSEL_STEP * page.n
    frames = 0
    while page.x < far and frames < 20 * fps:
        page.update()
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
    page.update()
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
    page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=page.frame.center))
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


sys.exit(report("карусель меню", problems))
