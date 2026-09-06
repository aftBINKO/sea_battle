"""Текст задания долистывается до последней строки на любой ширине.

Крутим колесо до упора и проверяем два свойства: прокрутка дошла до конца
списка строк, и последняя строка при этом лежит внутри окна задания, а не
уехала под приборную панель. Строки переносятся по ширине окна, поэтому на
каждой ширине их число своё.

Раньше проверка искала пиксели последней строки на холсте, сравнивая их с
надписью, положенной на чёрный фон. Работало это лишь потому, что стенд
обрывал кадр между отрисовкой текста и отрисовкой панели: в полном кадре
фон под текстом уже не чёрный.
"""
import os
import sys

from harness import (HEIGHTS, WIDTHS, Done, hottest, report, resize,
                     set_events, start)

import pygame

from data.python import play

path, canvas = start({"mission": "2"})

frame = [0]
WHEEL_DOWN = 5
FRAMES = 200


def events():
    """Крутим колесо вниз, пока экран не упрётся"""
    frame[0] += 1
    if frame[0] > FRAMES:
        raise Done

    return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=WHEEL_DOWN, pos=(10, 10))]


set_events(events, "play")

holder = {}


class Probe(play.Play):
    """Экран нужен целиком: у него спрашивают, докуда он долистался"""

    def paint(self):
        holder["self"] = self
        super().paint()


problems = []

#: Кадр при шестидесяти в секунду
FRAME = 16
for width in (1024, 1200, 1366, 1700, 2048):
    resize(width)
    frame[0] = 0

    try:
        Probe(canvas, 200, path).menu()
    except (Done, SystemExit):
        pass

    game = holder["self"]
    # Докуда вообще можно долистать; на широком окне текст влезает целиком
    last = max(0, len(game.wrapped) - game.lines)

    # Где окажется последняя строка при полной прокрутке
    bottom = game.offset + len(game.wrapped) * game.size_text

    bad = []
    if game.row != last:
        bad.append(f"долистали до {game.row} из {last}")
    if bottom > game.window.bottom - game.pad:
        bad.append(f"последняя строка на {bottom}, окно кончается "
                   f"на {game.window.bottom - game.pad}")

    print(f"  ширина {width}: строк {len(game.wrapped)}, влезает {game.lines}, "
          f"долистали до {game.row} — {'; '.join(bad) if bad else 'до конца'}")
    problems.extend(bad)

# Прочитанное место переживает изменение размера окна. Номером строки его не
# удержать: другая ширина переносит текст иначе, и прокрутка уносилась к
# началу. Держим слово, на котором стоит верхняя строка, — и здесь же следим,
# чтобы оно не отползало от растягивания туда-сюда.
print()
print("=== место чтения переживает изменение размера ===")

resize(1366)
frame[0] = 0
try:
    Probe(canvas, 200, path).menu()
except (Done, SystemExit):
    pass

game = holder["self"]
for _ in range(len(game.wrapped)):
    game.scroll(-1)
for _ in range(5):
    game.scroll(1)

anchor = game.anchor
words = game.wrapped[game.row]

for width in (2048, 1024, 1700, 1366):
    resize(width)
    game.size = play.design_size()
    game.build()

    where = "" if game.anchor == anchor else f"якорь {game.anchor} вместо {anchor}"
    print(f"  ширина {width}: строка {game.row}, якорь {game.anchor} "
          f"{'— ' + where if where else '— на месте'}")
    if where:
        problems.append(where)

if game.wrapped[game.row] != words:
    problems.append(f"вернулись к 1366, а строка другая: {game.wrapped[game.row]!r}")
print(f"  вернулись к 1366: {game.wrapped[game.row][:40]!r}")

# Полоса прокрутки: стрелки, жёлоб и ползунок. Заодно считаем щелчки — по
# ним игрок и понимает, что нажатие дошло; на упоре щёлкать не за что.
print()
print("=== полоса прокрутки ===")

resize(1366)
game.size = play.design_size()
game.build()
game.show_row(0)  # предыдущая проверка оставила прокрутку не в начале

clicks = [0]
game.sound = type("Клик", (), {"play": lambda self: clicks.__setitem__(0, clicks[0] + 1)})()

last = max(0, len(game.wrapped) - game.lines)


def press(pos, button=1, kind=pygame.MOUSEBUTTONDOWN):
    game.handle(pygame.event.Event(kind, button=button, pos=pos))


def expect(what, row, sound=True):
    heard = clicks[0]
    clicks[0] = 0

    bad = []
    if game.row != row:
        bad.append(f"{what}: строка {game.row} вместо {row}")
    if bool(heard) != sound:
        bad.append(f"{what}: щелчков {heard}, ожидали {'один' if sound else 'ни одного'}")

    print(f"  {what}: строка {game.row}, щелчков {heard}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)


bar = game.scrollbar

if not bar.needed():
    problems.append("полоса прокрутки не появилась там, где текст не помещается")
else:
    press(bar.up.center)
    expect("стрелка вверх в самом начале", 0, sound=False)

    press(bar.down.center)
    expect("стрелка вниз", 1)

    press(bar.up.center)
    expect("стрелка вверх", 0)

    press((bar.track.centerx, bar.thumb().bottom + 2))
    expect("жёлоб ниже ползунка", min(game.lines, last))

    press((bar.track.centerx, bar.thumb().y - 2))
    expect("жёлоб выше ползунка", 0)

    press(bar.thumb().center)
    expect("взяли ползунок", 0)

    game.handle(pygame.event.Event(pygame.MOUSEMOTION,
                                   pos=(bar.track.centerx, bar.track.bottom)))
    expect("потянули ползунок вниз", last, sound=False)

    press(bar.thumb().center, kind=pygame.MOUSEBUTTONUP)
    game.handle(pygame.event.Event(pygame.MOUSEMOTION,
                                   pos=(bar.track.centerx, bar.track.y)))
    expect("отпустили и повели мышь", last, sound=False)

    game.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0, unicode=""))
    expect("клавиша вниз в самом конце", last, sound=False)

    game.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP, mod=0, unicode=""))
    expect("клавиша вверх", last - 1)

# Список достижений. Строки в нём целые: раньше их выкладывали все подряд, а
# лишние закрывались полосами — та, что попадала на край, оказывалась
# обрезана, а под нижним затемнением пропадала целиком, хотя место было.
print()
print("=== список достижений ===")

from data.python.achievements import (Achievements, ROW_MARGIN, ROW_STEP,
                                      ROW_NAME, ROW_PROGRESS)

#: Сколько карточек должно быть видно на любом холсте и до какой доли строку
#: позволено ужимать — на узком экране она ужимается целиком, вместе с
#: колонками. Числа свои, а не из самого экрана: сверять его с его же
#: настройками — значит не сверять ничего.
MIN_SHOWN = 3
TIGHTEST = 0.6
from data.python.draw import ROW_HEIGHT
from data.python.assets import cover, custom_font, fit_size, get_font

shares, spans = {}, {}
for width, height in ((1024, 768), (1366, 768), (2035, 827), (1382, 853),
                      (1920, 1080), (2524, 1341), (2560, 1440), (3840, 1080)):
    resize(width, height)
    list_screen = Achievements(canvas, 200, path)
    list_screen.build()

    top, bottom = list_screen.list_top, list_screen.list_bottom
    seen = list_screen.visible
    tail = list_screen.list_tail
    spare = bottom - tail

    bad = []
    step, row_height = list_screen.row_step, list_screen.row_height
    if tail != top + seen * step - (step - row_height):
        bad.append(f"{width}x{height}: полоса кончается не там, где карточка")
    if tail > bottom:
        bad.append(f"{width}x{height}: последняя строка кончается на {tail}, "
                   f"место — до {bottom}")
    if spare >= step:
        bad.append(f"{width}x{height}: под списком пустует {spare} — "
                   f"влезла бы ещё строка")

    # Карточек всегда хотя бы три: на низком холсте строку ради этого ужимают,
    # но не сильнее положенного, и на полосу выполнения она не ложится
    if seen < MIN_SHOWN:
        bad.append(f"{width}x{height}: карточек {seen}, ждали хотя бы {MIN_SHOWN}")
    if list_screen.scale < TIGHTEST:
        bad.append(f"{width}x{height}: строка ужата до {list_screen.scale:.2f}")
    if tail > list_screen.footer_top - 10:
        bad.append(f"{width}x{height}: карточка до {tail}, полоса выполнения с "
                   f"{list_screen.footer_top}")
    panel = list_screen.panel
    for gap, side in ((list_screen.row_x - panel.left, "слева"),
                      (panel.right - list_screen.scrollbar.bar.right, "справа"),
                      (list_screen.list_top - panel.top, "сверху"),
                      (panel.bottom - list_screen.title_page.rect.bottom, "снизу")):
        if gap < 25:
            bad.append(f"{width}x{height}: до края подложки {side} {gap} px")

    if list_screen.scrollbar.bar.colliderect(list_screen.title_page.rect):
        bad.append(f"{width}x{height}: полоса прокрутки наезжает на «Титульную»")

    # Полоса выполнения вместе с подписью тоже не должна доставать до кнопки:
    # она идёт по ширине списка, а кнопка стоит от правого края экрана
    label = get_font(custom_font(1), 25).size("100%")[0]
    if list_screen.progress_line.right + 25 + label > list_screen.title_page.rect.x:
        bad.append(f"{width}x{height}: полоса выполнения наезжает на «Титульную»")

    shares[(width, height)] = list_screen.row_width

    # Полоска прогресса в карточке не залезает в колонку «Награда»
    from data.python.achievements import CARD_BAR, ROW_PROGRESS, ROW_REWARD

    if CARD_BAR[0] >= ROW_PROGRESS - ROW_REWARD:
        bad.append(f"{width}x{height}: полоска в карточке шире места до награды")

    # Название и описание не залезают на колонку прогресса. Места под них
    # тем меньше, чем уже экран, поэтому кегль подбирается — но у подбора
    # есть предел, и на 1024 описание наезжало на дату выполнения
    space = (list_screen.content_width - list_screen.column(ROW_NAME)
             - list_screen.column(ROW_PROGRESS) - list_screen.column(20))
    for row in list_screen.achievements:
        for column, font, base in (("name", 1, 50), ("description", 2, 20)):
            line = row[list_screen.columns[column]]
            size = fit_size(line, custom_font(font), list_screen.inside(base), space)
            room_needed = get_font(custom_font(font), size).size(line)[0]

            if room_needed > space:
                bad.append(f"{width}x{height}: {line!r} занимает {room_needed} px "
                           f"при {space} px места")
                break

    # Полоса выполнения показывает свою долю без поправок. Прежде заливка
    # складывалась из кусочков числом «процент минус четыре», и до пяти
    # процентов полоса пустовала, а на ста не заполнялась.
    for percent in (0, 4, 50, 100):
        list_screen.completed = percent
        list_screen.build()
        line = list_screen.progress_line
        got = round(round(line.width * percent / 100) / line.width * 100)

        if got != percent:
            bad.append(f"{width}x{height}: на {percent}% полоса залита на {got}%")

    list_screen.completed = 0
    list_screen.build()

    # Расстояние от названия до колонки «Прогресс». Начинка строки не тянется
    # за экраном, поэтому везде, где ей хватает места, оно одно и то же
    spans[(width, height)] = (list_screen.content_width - list_screen.column(ROW_NAME)
                              - list_screen.column(ROW_PROGRESS))

    # Свободные от карточек полосы кадра должны совпадать с обрезанным фоном
    # пиксель в пиксель. Пока сверху и снизу клали картинки mat_2 и mat_3 —
    # копии фона, растянутые во всю ширину, — на их границах фон рвался.
    # Холст чистим, а образец кладём на такой же чёрный: у fon_4 местами
    # альфа чуть меньше 255, поэтому цвет зависит от того, что лежало под
    # ним, и сравнение расходилось бы на пару единиц там, где ничего не рвётся
    canvas.fill((0, 0, 0))
    list_screen.paint()

    clean = pygame.Surface((width, height))
    clean.blit(cover("fon_4.png", (width, height)), (0, 0))

    torn = 0
    for probe in (20, list_screen.panel.bottom + 10):
        for x in range(400, width, 17):
            if canvas.get_at((x, probe))[:3] != clean.get_at((x, probe))[:3]:
                torn += 1
    if torn:
        bad.append(f"{width}x{height}: фон разошёлся в {torn} точках")

    print(f"  {width}x{height}: строк {seen} по {list_screen.scale:.2f}, "
          f"карточка {list_screen.row_width} px, "
          f"название→прогресс {spans[(width, height)]}, фон "
          f"{'рвётся' if torn else 'цел'}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)

# Карточка стоит на подложке, а подложка шире 1366 не растёт: везде, где
# места ей хватает, карточка одной и той же ширины. Раньше её ширину
# ограничивал потолок, посчитанный по высоте холста, и на широком экране
# карточка съёживалась до двух третей.
wide_rows = {size: row for size, row in shares.items() if size[0] >= 1366}
if len(set(wide_rows.values())) > 1:
    problems.append(f"ширина карточки гуляет: {sorted(set(wide_rows.values()))}")
print(f"  ширина карточки на экранах от 1366: {sorted(set(wide_rows.values()))}")

# А вот расстояние внутри строки на всём, чему хватает места, обязано
# совпадать до пикселя: на 2К оно было в полтора раза больше, чем на Full HD.
wide = {size: span for size, span in spans.items() if size[0] >= 1366}
if len(set(wide.values())) > 1:
    problems.append(f"название→прогресс гуляет: {sorted(set(wide.values()))}")
print(f"  название→прогресс на экранах от 1366: {sorted(set(wide.values()))}")

# Карточки титулов не вылезают за подложку. На 1024 две по пятьсот в неё
# просто не помещаются, а отмерялись они от краёв холста, а не от подложки.
print()
print("=== карточки титулов ===")

from data.python.achievements import Titles, CARD_RADIUS, CARD_WIDTH

for width, height in ((1024, 768), (1280, 720), (1366, 768), (1920, 1080),
                      (2560, 1440), (3840, 1080)):
    resize(width, height)
    board = Titles(canvas, 200, path)
    board.build()

    # Карточки рисуются, а не лежат спрайтами: спрашиваем их у экрана
    cards = [card for card, _colour, _radius in board.cards]
    outside = [rect for rect in cards if not board.panel.contains(rect)]

    # Скругление ужимается вместе с карточкой, иначе на низком холсте углы
    # остаются от полноразмерной
    share = {round(radius / card.width, 2) for card, _colour, radius in board.cards}

    print(f"  {width}x{height}: подложка {board.panel.width}x{board.panel.height}, "
          f"карточка {cards[0].width}x{cards[0].height}, скругление {share}"
          f"{f' — {len(outside)} вылезает за подложку' if outside else ''}")
    if outside:
        problems.append(f"{width}x{height}: карточки титулов вылезают за подложку")
    if len(share) != 1 or abs(share.pop() - CARD_RADIUS / CARD_WIDTH) > 0.01:
        problems.append(f"{width}x{height}: скругление карточек не по размеру")

# Кнопки карточек подсвечиваются под мышью, как все прочие кнопки игры: экран
# отбрасывал всё, кроме нажатия, и движение мыши до них не доходило.
#
# Кнопка есть только у открытого титула, а в свежем сохранении их нет —
# открываем первый прямо в базе
import sqlite3

with sqlite3.connect(os.path.join(path, "achievements.sqlite")) as con:
    first = con.execute("SELECT id FROM titles ORDER BY id").fetchone()[0]
    con.execute("UPDATE titles SET completed = 1 WHERE id = ?", (first,))

resize(1366, 768)
board = Titles(canvas, 200, path)
board.build()
buttons = [*board.apply_buttons, *board.remove_buttons]

if not buttons:
    problems.append("на титульной не нашлось ни одной кнопки — проверять нечего")
else:
    board.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=buttons[0].rect.center))
    under = [button.hover for button in buttons]

    board.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=(0, 0)))
    away = [button.hover for button in buttons]

    print(f"  кнопки титулов: {len(buttons)} шт., под мышью {sum(under)}, "
          f"мимо {sum(away)}")
    if not under[0] or sum(under) != 1 or any(away):
        problems.append(f"подсветка кнопок титульной: под мышью {under}, мимо {away}")

print()
print("=== галочки полосы прокрутки ===")

from data.python.draw import Scrollbar, SCROLL_ARROW, SCROLL_ARROW_DIM, scroll_width

#: Во сколько раз галочка должна быть длиннее своей глубины. Пропорция
#: большой галочки — один к трём с половиной — на клетке в восемнадцать
#: пикселей вырождается в дужку: глубины остаётся три пикселя при пере в
#: полтора, и стрелку в ней уже не прочитать.
STUBBY = 2.6

grown = {}
for height in (768, 1080, 1440):
    resize(1366, height)
    side = scroll_width(height)

    bar = Scrollbar()
    sheet = pygame.Surface((side, side * 3), pygame.SRCALPHA)
    cells = (pygame.Rect(0, 0, side, side), pygame.Rect(0, side * 2, side, side))

    bar.paint_arrow(sheet, cells[0], -1, True)
    bar.paint_arrow(sheet, cells[1], 1, False)

    bad = []
    for cell, name in zip(cells, ("живая", "тусклая")):
        ink = sheet.subsurface(cell).get_bounding_rect()
        shades = {sheet.get_at((x, y))[3] for x in range(cell.left, cell.right)
                  for y in range(cell.top, cell.bottom)}

        if not ink.height or ink.width / ink.height > STUBBY:
            bad.append(f"{name} {ink.width}x{ink.height} — площе {STUBBY:.1f} к одному")
        if len(shades) < 8:
            bad.append(f"{name}: ступеней прозрачности {len(shades)}")

    # Тусклая — правда тусклее живой, иначе гасить её незачем
    tones = []
    for cell in cells:
        spots = [sum(sheet.get_at((x, y))[:3]) / 3 for x in range(cell.left, cell.right)
                 for y in range(cell.top, cell.bottom) if sheet.get_at((x, y))[3] > 200]
        tones.append(max(spots) if spots else 0)

    if tones[1] >= tones[0]:
        bad.append(f"тусклая ярче живой: {tones[1]} против {tones[0]}")

    boxes = [sheet.subsurface(cell).get_bounding_rect() for cell in cells]
    grown[side] = boxes[0].size

    print(f"  холст {height}, клетка {side}: живая {boxes[0].size} яркостью {tones[0]:.0f}, "
          f"тусклая {boxes[1].size} яркостью {tones[1]:.0f}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)

# Полоса на высоком холсте шире, и галочка обязана расти вместе с ней: пока
# её размах стоял в пикселях, а не в долях клетки, на 1440 она оставалась
# такой же, как на 768, и терялась в широком жёлобе
cells = sorted(grown)
stuck = [f"клетка {big}: галочка {grown[big]} как при {small}"
         for small, big in zip(cells, cells[1:]) if grown[big][0] <= grown[small][0]]

print(f"  растёт с полосой: {', '.join(f'{side} -> {size}' for side, size in sorted(grown.items()))}"
      f"{' — ' + '; '.join(stuck) if stuck else ''}")
problems.extend(stuck)

print(f"  цвета: живая {SCROLL_ARROW}, погашенная {SCROLL_ARROW_DIM}")

# Курсор по карточкам достижений: без него не видно, где стоишь, — ни с
# клавиатуры, ни мышью. Клавиши водят его, а список едет следом.
print()
print("=== курсор в списке достижений ===")

from data.python.draw import HIGHLIGHT

resize(1366, 768)
board = Achievements(canvas, 200, path)
board.build()
canvas.fill((0, 0, 0))
board.paint()

# Мышь ставит курсор на карточку под собой
board.clock = type("Часы", (), {"get_time": lambda self: 16,
                                "tick": lambda self, fps=0: 16})()
board.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=board.card_rects[2].center))
mouse_put = board.cursor

# Рамка переезжает, а не появляется на новом месте: даём ей доехать, иначе
# спрашиваем её о том, чего она ещё не успела
for _ in range(30):
    board.move_lit(FRAME)
board.paint()

card = board.card_rects[board.cursor - board.row]
ringed = sum(1 for x in range(card.left, card.right)
             if tuple(canvas.get_at((x, card.top + 1))[:3]) == HIGHLIGHT)
plain = sum(1 for x in range(board.card_rects[0].left, board.card_rects[0].right)
            if tuple(canvas.get_at((x, board.card_rects[0].top + 1))[:3]) == HIGHLIGHT)

print(f"  мышь на третью карточку: курсор {mouse_put}; обведено {ringed} точек, "
      f"на первой {plain}")
if mouse_put != 2:
    problems.append(f"курсор не пошёл за мышью: {mouse_put}")
if ringed < card.width // 2:
    problems.append(f"карточка под курсором не обведена: {ringed} точек")
if plain:
    problems.append(f"обведена и карточка без курсора: {plain} точек")

# Курсор уходит за окно — список едет следом
board.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_END, mod=0, unicode=""))
end = (board.cursor, board.row, board.visible)

board.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_HOME, mod=0, unicode=""))
home = (board.cursor, board.row)

print(f"  End: курсор {end[0]}, список с {end[1]}, видно {end[2]}; "
      f"Home: курсор {home[0]}, список с {home[1]}")
if end[0] != len(board.achievements) - 1 or not end[1] <= end[0] < end[1] + end[2]:
    problems.append(f"End увёл курсор за окно: {end}")
if home != (0, 0):
    problems.append(f"Home не вернул в начало: {home}")


# Титулы с клавиатуры: стрелки ходят по сетке, Enter надевает и снимает.
# До этого экран не слушал ни одной клавиши — единственный такой в игре.
print()
print("=== титулы с клавиатуры ===")

from data.python.achievements import CARD_COLUMNS
from data.python.draw import HIGHLIGHT
from data.python.saves import get_values

resize(1366, 768)
board = Titles(canvas, 200, path)
board.build()
statistic = os.path.join(path, "statistic.json")


def stroke(key):
    board.handle(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=""))

    return board.cursor


walk = {"вправо": (pygame.K_RIGHT, 1),
        "вниз": (pygame.K_DOWN, 1 + CARD_COLUMNS),
        "влево": (pygame.K_LEFT, CARD_COLUMNS),
        "вверх": (pygame.K_UP, 0),
        "вверх на краю": (pygame.K_UP, 0),
        "влево на краю": (pygame.K_LEFT, 0)}

steps = []
for label, (key, wanted) in walk.items():
    got = stroke(key)
    if got != wanted:
        steps.append(f"{label}: карточка {got}, ждали {wanted}")

print(f"  ходьба по сетке из {len(board.cards)} карточек: "
      f"{'; '.join(steps) if steps else 'все шесть шагов на месте'}")
problems.extend(steps)

# Курсор идёт за мышью — иначе клавиатура и мышь спорили бы, где он стоит
board.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=board.cards[-1][0].center))
print(f"  мышь на последнюю карточку: курсор {board.cursor}")
if board.cursor != len(board.cards) - 1:
    problems.append(f"курсор не пошёл за мышью: {board.cursor}")

# Карточка под курсором обведена жёлтым: иначе с клавиатуры не видно, куда
# нажмёт Enter. Рамка сюда переезжает, а не появляется на месте, — даём ей
# доехать: спрашивать сразу после движения мыши бессмысленно.
board.clock = type("Часы", (), {"get_time": lambda self: 16,
                                "tick": lambda self, fps=0: 16})()
for _ in range(30):
    board.move_lit(FRAME)

canvas.fill((0, 0, 0))
board.paint()
card = board.cards[board.cursor][0]
lit = sum(1 for x in range(card.left, card.right)
          if tuple(canvas.get_at((x, card.top + 1))[:3]) == HIGHLIGHT)
plain = sum(1 for x in range(board.cards[0][0].left, board.cards[0][0].right)
            if tuple(canvas.get_at((x, board.cards[0][0].top + 1))[:3]) == HIGHLIGHT)

print(f"  обводка: под курсором {lit} жёлтых точек, на первой карточке {plain}")
if lit < card.width // 2:
    problems.append(f"карточка под курсором не обведена: {lit} точек")
if plain:
    problems.append(f"обведена и карточка без курсора: {plain} точек")

# Enter: закрытый титул не трогаем, открытый надеваем и снимаем
board.cursor = 1
board.actions[1] = None
stroke(pygame.K_RETURN)
locked = (board.done, str(get_values(statistic, "title")[0]))

board.actions[1] = "надеть"
stroke(pygame.K_RETURN)

# Титул в сохранении лежит числом, а снятый — словом «not»: сравниваем
# строками, иначе замер спорит сам с собой
worn = (board.outcome, str(get_values(statistic, "title")[0]))
number = str(board.titles[1][board.columns["id"]])

again = Titles(canvas, 200, path)
again.build()
again.cursor = 1
again.actions[1] = "снять"
again.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0, unicode=""))
taken = (again.outcome, str(get_values(statistic, "title")[0]))

print(f"  Enter: закрытый — экран {'закрылся' if locked[0] else 'на месте'}, титул "
      f"{locked[1]}; надеть — {worn}; снять — {taken}")
if locked[0] or locked[1] != "not":
    problems.append(f"Enter надел закрытый титул: {locked}")
if worn != ("replay", number):
    problems.append(f"Enter не надел титул: {worn}, ждали ('replay', {number!r})")
if taken != ("replay", "not"):
    problems.append(f"Enter не снял титул: {taken}")


# Клавиши прокрутки — общие на все списки игры. Строкой шага не обойтись:
# в списке достижений тридцать семь карточек, и по одной это тридцать семь
# нажатий. Гоняем каждый экран по всем четырём клавишам.
print()
print("=== клавиши прокрутки ===")

from data.python.menu import Instruction
from data.python.settings import About
from data.python.play import Play

resize(1366, 768)
lists = (("обучение", Instruction(canvas, 200, path)),
         ("титры", About(canvas, 200, os.path.join(path, "config.json"))),
         ("достижения", Achievements(canvas, 200, path)),
         ("задания", Play(canvas, 200, path)))

for name, page in lists:
    page.build()
    bar = page.scrollbar

    # У списка достижений клавиши водят курсор по карточкам, а список едет
    # следом; у текстовых экранов двигать нечего, кроме места чтения
    by_cursor = hasattr(page, "cursor") and hasattr(page, "card_rects")
    holder_of = page.text if hasattr(page, "text") and hasattr(page.text, "row") else page

    def where():
        return page.cursor if by_cursor else holder_of.row

    def press(key):
        page.handle(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=""))

        return where()

    page_step = max(1, bar.visible - 1)
    far = bar.total - 1 if by_cursor else bar.last()
    steps = {"End": (pygame.K_END, far),
             "Home": (pygame.K_HOME, 0),
             "PageDown": (pygame.K_PAGEDOWN, min(page_step, far)),
             "PageUp": (pygame.K_PAGEUP, 0)}

    bad = []
    for label, (key, wanted) in steps.items():
        got = press(key)
        if got != wanted:
            bad.append(f"{label}: строка {got}, ждали {wanted}")

    # Чужая клавиша ничего не двигает
    was = where()
    if press(pygame.K_F1) != was:
        bad.append(f"F1 сдвинула место с {was}")

    # А список едет за курсором: уйдя в конец, тот обязан остаться на виду
    if by_cursor:
        press(pygame.K_END)
        if not page.row <= page.cursor < page.row + bar.visible:
            bad.append(f"курсор {page.cursor} вне окна {page.row}.."
                       f"{page.row + bar.visible - 1}")

    print(f"  {name}: видно {bar.visible}, всего {bar.total}, последняя {bar.last()} — "
          f"{'; '.join(bad) if bad else 'все четыре клавиши на месте'}")
    problems.extend(f"{name}: {line}" for line in bad)

# Вкладки списка: «Все», «Выполненные», «Невыполненные». Полоса встаёт в
# пустое место между верхом подложки и первой карточкой — списку она не
# должна стоить ни пикселя: на 1366x768 у него нет запаса, три карточки
# держатся впритык.
print()
print("=== вкладки списка достижений ===")

from data.python.achievements import MIN_ROWS, TABS, TABS_EMPTY

#: Наименьший зазор от полосы вкладок до краёв подложки и до первой карточки
TABS_ROOM = 4

# Часть достижений выполняем — иначе во «Выполненных» смотреть не на что
with sqlite3.connect(os.path.join(path, "achievements.sqlite")) as con:
    con.execute("UPDATE achievements SET progress = 1 WHERE id <= 8")

tight, seen_cards = [], {}
for width in WIDTHS:
    for height in HEIGHTS:
        resize(width, height)
        page = Achievements(canvas, 200, path)
        page.build()

        gaps = ((page.tabs[0].top - page.panel.top, "до верха подложки"),
                (page.list_top - page.tabs[0].bottom, "до первой карточки"),
                (page.tabs[0].left - page.panel.left, "слева"),
                (page.panel.right - page.tabs[-1].right, "справа"))

        for gap, where in gaps:
            if gap < TABS_ROOM:
                tight.append(f"{width}x{height}: {where} {gap}")

        seen_cards[(width, height)] = page.visible

print(f"  полоса на {len(WIDTHS) * 4} размерах: "
      f"{'везде помещается' if not tight else tight}")
problems.extend(tight)

# Карточек всюду не меньше обещанных трёх — и вкладки их не отняли: полоса
# встала в пустое место над списком, а не подвинула его вниз. Меряем на всех
# размерах, а не на одном: на низком холсте три карточки держатся тем, что
# строка ужимается, и стоит порогу ужатия чуть подрасти — они молча станут
# двумя. Ровно так и вышло на 1280x720, когда он стал нативным.
short = [f"{width}x{height}: карточек {cards}"
         for (width, height), cards in seen_cards.items() if cards < MIN_ROWS]
print(f"  карточек не меньше {MIN_ROWS} на {len(seen_cards)} размерах: "
      f"{'да' if not short else short}")
problems.extend(short)

resize(1366, 768)
page = Achievements(canvas, 200, path)
page.build()

# Вкладка отбирает то, что обещает
counts = {}
for index, (title, _fits) in enumerate(TABS):
    page.open_tab(index)
    counts[title] = len(page.listed)

whole = len(page.achievements)
print(f"  отбор: {counts} из {whole}")
if counts["Все"] != whole:
    problems.append(f"«Все» показывает {counts['Все']} из {whole}")
if counts["Выполненные"] + counts["Невыполненные"] != whole:
    problems.append(f"вкладки не делят список: {counts}")
if not counts["Выполненные"] or not counts["Невыполненные"]:
    problems.append(f"вкладка пуста там, где не должна: {counts}")

# Доля выполненных считается по всем достижениям, а не по видимым: она про
# весь список, и от переключения вкладки меняться ей незачем
with sqlite3.connect(os.path.join(path, "achievements.sqlite")) as con:
    done, whole_db = con.execute(
        "SELECT sum(progress = 1), count(*) FROM achievements").fetchone()

truth = int(done / whole_db * 100)

on_tab = {}
for index, (title, _fits) in enumerate(TABS):
    page.open_tab(index)
    on_tab[title] = page.completed

print(f"  доля выполненных: {on_tab}, по базе {truth}%")
if set(on_tab.values()) != {truth}:
    problems.append(f"доля выполненных {on_tab}, а по базе {truth}%")

# Tab листает вкладки по кругу — как разделы настроек
page.open_tab(0)
walked = []
for _ in range(len(TABS) + 1):
    page.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB))
    walked.append(page.tab)

print(f"  Tab по кругу: {walked}")
if walked != [1, 2, 0, 1]:
    problems.append(f"Tab водит по вкладкам как {walked}")

# Пустая вкладка не роняет ни отрисовку, ни клавиши: список есть, а в нём
# ничего, и курсору не на чем стоять
with sqlite3.connect(os.path.join(path, "achievements.sqlite")) as con:
    con.execute("UPDATE achievements SET progress = 0")

page = Achievements(canvas, 200, path)
page.build()
page.open_tab(1)

for key in (pygame.K_DOWN, pygame.K_UP, pygame.K_END, pygame.K_PAGEDOWN):
    page.handle(pygame.event.Event(pygame.KEYDOWN, key=key))

canvas.fill((0, 0, 0))
page.paint()
empty_drawn = TABS_EMPTY.upper() != "" and page.listed == []

print(f"  пустая вкладка: достижений {len(page.listed)}, курсор {page.cursor}, "
      f"строка {page.row}")
if page.cursor != 0 or page.row != 0:
    problems.append(f"в пустой вкладке курсор {page.cursor}, строка {page.row}")
if not empty_drawn:
    problems.append("пустая вкладка не сказала, что она пуста")

# Прокрутка едет, а не прыгает. Проверяем три свойства сразу:
#
# — на переезде кадры разные: список правда движется, а не появляется на
#   новом месте одним скачком;
# — доехав, экран выглядит ровно так же, как собранный на этой строке сразу:
#   плавность — это про рисунок, а не про то, где список остановился;
# — путь не зависит от частоты кадров. На этом уже обжигались стрелка меню и
#   плашка награды: при ста двадцати кадрах они летели вчетверо быстрее, чем
#   при тридцати.
print()
print("=== прокрутка едет плавно ===")

import hashlib

from data.python.draw import Glide
from data.python.menu import Instruction
from data.python.settings import About

#: Кадр при шестидесяти в секунду и сколько их хватает, чтобы доехать
SETTLED = 60

resize(1366, 768)


def frame():
    """Отпечаток холста"""
    canvas.fill((0, 0, 0))
    page.paint()

    return hashlib.blake2b(pygame.image.tobytes(
        canvas.subsurface((0, 0, 1366, 768)), "RGB"), digest_size=8).hexdigest()


class Ticking:
    """Часы, которые всегда отдают один и тот же кадр.

    Настоящие в стенде стоят: `tick` им никто не зовёт, и `get_time` отдаёт
    ноль — экран бы не сдвинулся ни на пиксель.
    """

    def __init__(self, passed):
        self.passed = passed

    def get_time(self):
        return self.passed


def move(page, passed):
    """Провернуть кадр так же, как это делает цикл каркаса.

    Именно `update` экрана, а не сам переезд: рывок ползунка жил не в нём, а
    в том, что показ и полоса обновляются в разных местах. Дёргая переезд
    напрямую, проверка этого не увидела бы — и первая её редакция не видела.
    """
    page.clock = Ticking(passed)
    page.move_lit(FRAME)


def snap(page, row):
    """Поставить экран на строку без переезда — как после пересборки.

    Показ ставим до того, как провернём кадр: полоса прокрутки спрашивает
    место показа, и сделай мы наоборот — она запомнила бы прежнее.
    """
    page.show_row(row)
    (page.text.glide if hasattr(page, "text") and hasattr(page.text, "glide")
     else page.glide).snap(row)

    move(page, 0)


SCREENS = (("достижения", lambda: Achievements(canvas, 200, path)),
           ("обучение", lambda: Instruction(canvas, 200, path)),
           ("задание", lambda: Play(canvas, 200, path)),
           ("титры", lambda: About(canvas, 200,
                                   os.path.join(path, "config.json"))))

for title, make in SCREENS:
    page = make()
    page.build()

    page.show_row(3)
    moving = [frame() for _ in range(4) if not move(page, FRAME)]

    for _ in range(SETTLED):
        move(page, FRAME)
    arrived = frame()

    # Поставленный на ту же строку без переезда — с ним доехавший и должен
    # совпасть: плавность про рисунок в пути, а не про то, где он встанет
    page = make()
    page.build()
    snap(page, 3)
    at_once = frame()

    bad = []
    if len(set(moving)) != len(moving):
        bad.append("кадры переезда повторяются — список прыгает")
    if arrived != at_once:
        bad.append("доехавший экран не совпал с собранным сразу")

    print(f"  {title}: кадров в пути {len(set(moving))} из {len(moving)}, "
          f"доехал {'как надо' if arrived == at_once else 'не туда'}")
    problems.extend(f"{title}: {line}" for line in bad)

# Ползунок и текст не забегают вперёд. Рывок случается ровно на том кадре,
# где пришло событие: если сказать полосе не «где список сейчас», а «куда он
# поедет», ползунок прыгнет на цель и следующим кадром вернётся в путь. Ловим
# это тем, что место показа обязано двигаться в одну сторону — от того, где
# было, к тому, куда едет, — и ни разу не перескочить цель.
print()
print("=== ползунок не забегает вперёд списка ===")

for title, make in SCREENS:
    page = make()
    page.build()

    where = [page.scrollbar.thumb().y]
    for step_no in range(8):
        move(page, FRAME)
        if step_no == 0:
            page.show_row(3)          # событие приходит посреди кадров
        where.append(page.scrollbar.thumb().y)

    snap(page, 3)
    target = page.scrollbar.thumb().y

    bad = []
    if where != sorted(where):
        bad.append(f"ползунок ходит туда-обратно: {where}")
    if max(where) > target:
        bad.append(f"ползунок забежал за цель: {max(where)} против {target}")

    print(f"  {title}: ползунок шёл {where[0]} -> {where[-1]}, цель {target}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(f"{title}: {line}" for line in bad)

# Рамка титулов едет к выбранной карточке и лежит поверх всего, что на ней
# стоит. Карточки — сетка в два столбца, поэтому рамка ведётся по пикселям, а
# не по номеру: с конца ряда на начало следующего номер шагает на единицу, а
# рамка идёт влево и вниз.
print()
print("=== рамка титулов едет по сетке ===")

page = Titles(canvas, 200, path)
page.build()
page.clock = Ticking(FRAME)

#: Куда идём: последняя карточка — она в другом ряду и другом столбце
page.cursor = len(page.cards) - 1
goal = page.cards[page.cursor][0]

def ring_corner():
    """Левый верхний угол нарисованной рамки — по самому кадру.

    Спрашивать переезд бесполезно: он-то может ехать, а рамка — рисоваться
    по-прежнему на карточке. Первая редакция этой проверки так и делала и
    прыжок рамки не увидела.
    """
    canvas.fill((0, 0, 0))
    page.paint()

    lit = [(x, y)
           for y in range(page.panel.top, page.panel.bottom)
           for x in range(page.panel.left, page.panel.right, 4)
           if tuple(canvas.get_at((x, y))[:3]) == HIGHLIGHT]

    return (min(x for x, _y in lit), min(y for _x, y in lit)) if lit else (-1, -1)


way = [ring_corner()]
for _ in range(6):
    page.move_lit(FRAME)
    way.append(ring_corner())

for _ in range(SETTLED):
    page.move_lit(FRAME)
arrived = ring_corner()

print(f"  рамка шла {way[0]} -> {way[-1]}, доехала до {arrived}, карточка на "
      f"{goal.topleft}")

if len(set(way)) < 5:
    problems.append(f"рамка титулов перескакивает: {way}")
# Скруглённый угол: найденный левый край ниже и правее верхнего на радиус,
# поэтому сверяем не с самим углом, а с тем, что даёт поставленная сразу
page.ring_x.snap(goal.x)
page.ring_y.snap(goal.y)
at_once = ring_corner()

if arrived != at_once:
    problems.append(f"рамка титулов встала на {arrived}, "
                    f"а поставленная сразу — на {at_once}")

# И она поверх содержимого карточки: посередине, где стоят значок и подписи,
# рамка раньше ныряла под них
canvas.fill((0, 0, 0))
page.paint()

seen = sum(1 for x in range(goal.left, goal.right)
           if tuple(canvas.get_at((x, goal.top + 1))[:3]) == HIGHLIGHT)

print(f"  верх рамки виден на {seen} точках из {goal.width}")
if seen < goal.width // 2:
    problems.append(f"рамка титулов уходит под содержимое: {seen} точек")

# Вкладка не подменяется разом: уходящий список гаснет поверх пришедшего.
# Снимок для этого берётся прямо с холста — собрать прежний список заново
# нельзя, отбор уже сменился.
print()
print("=== вкладка достижений проявляется ===")

page = Achievements(canvas, 200, path)
page.build()
page.clock = Ticking(FRAME)

canvas.fill((0, 0, 0))
page.paint()
before = frame()

page.open_tab(1)
fading = [frame()]
for _ in range(3):
    page.move_lit(FRAME)
    fading.append(frame())

for _ in range(SETTLED):
    page.move_lit(FRAME)
arrived = frame()

# Собранный сразу на этой вкладке — с ним и должен совпасть доехавший
at_once = Achievements(canvas, 200, path)
at_once.tab = 1
at_once.build()
at_once.refilter()
page = at_once
plain = frame()

print(f"  кадров проявления {len(set(fading))} из {len(fading)}, "
      f"доехало {'как надо' if arrived == plain else 'не туда'}")

if before in fading:
    problems.append("вкладка сменилась разом: первый кадр совпал с прежним")
if len(set(fading)) != len(fading):
    problems.append("кадры проявления вкладки повторяются")
if arrived != plain:
    problems.append("доехав, вкладка не совпала с собранной сразу")

# Путь за одно и то же время одинаков при любой частоте кадров
paths = {}
for fps in (30, 60, 120):
    glide, step = Glide(), 1000 / fps
    for _ in range(round(200 / step)):
        glide.step(3, step)
    paths[fps] = round(glide.at, 3)

print(f"  за 200 мс доезжает до {paths} при 30, 60 и 120 кадрах")
if len(set(paths.values())) != 1:
    problems.append(f"путь зависит от частоты кадров: {paths}")

# Рамка выбранной карточки едет, а не перескакивает. Список под ней едет
# плавно, и прыгающая рамка рядом с этим особенно заметна.
print()
print("=== рамка карточки едет за курсором ===")

page = Achievements(canvas, 200, path)
page.build()
page.clock = Ticking(FRAME)
page.cursor = 2


def ring_y():
    """Где сейчас рамка — по самому кадру, а не по числу внутри экрана.

    Спрашивать переезд бесполезно: он-то как раз может ехать, а рисоваться
    рамка будет по-прежнему на месте выбранной карточки. Первая редакция
    этой проверки так и делала — и прыжок рамки прошёл мимо неё.
    """
    canvas.fill((0, 0, 0))
    page.paint()

    # Ищем по левому краю карточки: посередине рамка проходит под названием
    # достижения, и там её местами просто не видно. Найденное место ниже
    # верха рамки на скругление угла — постоянно, а нам важен ход, а не
    # абсолютная высота.
    # Середина карточки, а не край: рамка лежит поверх значка и названия, и
    # мерить надо там, где содержимое есть. По краю она видна всегда — даже
    # уйдя под содержимое, и проверка тогда ничего не значит.
    x = page.card_rects[0].centerx
    for y in range(page.list_top, page.list_tail):
        if tuple(canvas.get_at((x, y))[:3]) == HIGHLIGHT:
            return y - page.list_top

    return -1


places = [ring_y()]
for _ in range(6):
    page.move_lit(FRAME)
    places.append(ring_y())

for _ in range(SETTLED):
    page.move_lit(FRAME)
arrived = ring_y()

print(f"  рамка шла {places[0]} -> {places[-1]}, доехала до {arrived}")

if len(set(places)) < 5:
    problems.append(f"рамка перескакивает, а не едет: {places}")
# Ход только вниз — и заодно это ловит рамку, ушедшую под содержимое: пока
# она пролегала под значком и названием, посередине карточки её местами
# просто не было, и вместо верхнего края скан находил нижний. В покое такого
# не увидеть — там рамка обнимает край карточки, и закрывать её нечем.
if places != sorted(places):
    problems.append(f"рамка теряется под содержимым карточки или ходит "
                    f"туда-обратно: {places}")
# Доехав, рамка стоит там же, где встала бы поставленная сразу
page.cursor_at.snap(page.cursor)
at_once = ring_y()

if arrived != at_once:
    problems.append(f"доехав, рамка встала на {arrived}, "
                    f"а поставленная сразу — на {at_once}")



# Вкладка и полоса прокрутки под мышью не вспыхивают, а разгораются — тем же
# переездом, что и всё остальное на экране. Цвет снимаем с кадра: в самом
# экране его нет вовсе, он складывается при отрисовке.
print()
print("=== вкладки и полоса разгораются ===")

from data.python.draw import SCROLL_THUMB, SCROLL_THUMB_LIT

page = Achievements(canvas, 200, path)
page.build()
page.clock = Ticking(FRAME)
page.show_row(1)
page.glide.snap(1)

AWAY = (0, 0)


def look(pos, steps=SETTLED):
    """Навести мышь сюда, домотать кадры и вернуть снимок холста"""
    page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=pos))
    for _ in range(steps):
        page.move_lit(FRAME)

    canvas.fill((0, 0, 0))
    page.paint()

    return canvas.copy()


def warms(pos, rect, base, lit, name):
    """Место под мышью разгорается от `base` к `lit`, а не перескакивает"""
    cold = look(AWAY)
    hot = look(pos)
    spot = hottest(cold, hot, rect)

    ends = (tuple(cold.get_at(spot)[:3]), tuple(hot.get_at(spot)[:3]))
    if ends != (base, lit):
        problems.append(f"{name}: в покое {ends[0]} и под мышью {ends[1]}, "
                        f"а ждали {base} и {lit}")

    look(AWAY)
    page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=pos))

    steps = []
    for _ in range(3):
        page.move_lit(FRAME)
        canvas.fill((0, 0, 0))
        page.paint()
        steps.append(tuple(canvas.get_at(spot)[:3]))

    print(f"  {name}: {ends[0]} -> {steps} -> {ends[1]}")

    if any(colour in (base, lit) for colour in steps):
        problems.append(f"{name} перескакивает, а не разгорается: {steps}")
    if len(set(steps)) != len(steps):
        problems.append(f"{name}: цвета на переезде повторяются: {steps}")


warms(page.tabs[1].center, page.tabs[1], (128, 128, 128), HIGHLIGHT, "вкладка")
warms(page.scrollbar.thumb().center, page.scrollbar.thumb(),
      SCROLL_THUMB[:3], SCROLL_THUMB_LIT[:3], "ползунок")
warms(page.scrollbar.up.center, page.scrollbar.up,
      SCROLL_ARROW, HIGHLIGHT, "галочка полосы")


# Обводка не уходит за нижний край списка. Карточек рисуется на одну больше,
# чем видно, — запасная нужна переезду, — и стоит она под полосой выполнения,
# обрезанная вместе с ней. Пока мышь брала и её, курсор, уведённый вниз,
# перескакивал на достижение, которого на экране нет, и обводка уходила
# следом.
print()
print("=== обводка остаётся на экране ===")

page = Achievements(canvas, 200, path)
page.build()
page.clock = Ticking(FRAME)
canvas.fill((0, 0, 0))
page.paint()

area = page.list_area()
spare = page.card_rects[-1]
lowest = page.card_rects[page.visible - 1]


def ring_seen():
    """Видна ли обводка в области списка — по самому кадру"""
    canvas.fill((0, 0, 0))
    page.paint()

    return any(tuple(canvas.get_at((x, y))[:3]) == HIGHLIGHT
               for x in (lowest.centerx,)
               for y in range(area.top, area.bottom))


def look_at(rect):
    """Навести мышь на середину этой карточки и дать всему доехать"""
    page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=rect.center))
    for _ in range(SETTLED):
        page.move_lit(FRAME)


look_at(lowest)
under = page.cursor
seen = ring_seen()

look_at(spare)
below = page.cursor
still = ring_seen()

print(f"  карточек {len(page.card_rects)} при {page.visible} видимых; "
      f"на нижней курсор {under}, обводка {'видна' if seen else 'ПРОПАЛА'}")
print(f"  увели мышь ниже неё: курсор {below}, "
      f"обводка {'видна' if still else 'ПРОПАЛА'}")

if len(page.card_rects) <= page.visible:
    problems.append("запасной карточки нет — проверять нечего")
if under != page.visible - 1:
    problems.append(f"на нижней видимой карточке курсор {under}, "
                    f"а не {page.visible - 1}")
if not seen:
    problems.append("обводки не видно и на самой нижней карточке")
if below != under:
    problems.append(f"мышь ниже списка увела курсор с {under} на {below}")
if not still:
    problems.append("обводка ушла за нижний край списка")


# Уходящая вкладка проявляется поверх пришедшей, и снимок для этого берётся
# прямо с холста. Растяни окно, пока он едет, — и на новый холст лёг бы
# призрак прежней ширины: пересобранному экрану проявляться неоткуда.
print()
print("=== пересобранный экран не тянет за собой прежний ===")

from data.python.settings import Settings  # noqa: E402

for name, make in (("достижения", lambda: Achievements(canvas, 200, path)),
                   ("настройки", lambda: Settings(canvas, 200, path))):
    resize(1366, 768)
    page = make()
    page.build()
    page.clock = Ticking(FRAME)

    canvas.fill((0, 0, 0))
    page.paint()
    page.open_tab(1)          # снимок прежней вкладки взят, она поехала гаснуть

    # Пересобираем ровно так, как это делает каркас на растянутом окне
    resize(2048, 768)
    page.size = play.design_size()
    page.place_close()
    page.build()

    def shot(screen):
        """Отпечаток кадра этого экрана — на всю ширину холста"""
        canvas.fill((0, 0, 0))
        screen.paint()

        return hashlib.blake2b(pygame.image.tobytes(
            canvas.subsurface((0, 0, *screen.size)), "RGB"),
            digest_size=8).hexdigest()

    after = shot(page)

    # Тот же экран на той же вкладке, но без всякого проявления: вкладку
    # открываем той же дорогой — она заодно пересобирает отбор строк, —
    # а снимок уходящей снимаем руками
    plain = make()
    plain.build()
    plain.open_tab(1)
    plain.leaving_tab = None
    plain.build()
    fresh = shot(plain)

    print(f"  {name}: снимок прежней вкладки "
          f"{'снят' if page.leaving_tab is None else 'ОСТАЛСЯ'}, кадр "
          f"{'как у собранного сразу' if after == fresh else 'РАСХОДИТСЯ'}")

    if page.leaving_tab is not None:
        problems.append(f"{name}: снимок прежней вкладки пережил пересборку")
    if after != fresh:
        problems.append(f"{name}: пересобранный экран рисует не то же, что "
                        f"собранный сразу — тянет за собой прежний")

resize(1366, 768)

# Список под рукой может опуститься: ползунок держат мышью, а вкладку
# переключают клавишей. Пока ползунок об этом не спрашивал, игра падала на
# делении длины жёлоба на ноль строк.
print()
print("=== список опустел, пока тянули ползунок ===")

resize(1366, 768)
page = Achievements(canvas, 200, path)
page.build()

canvas.fill((0, 0, 0))
page.paint()

grabbed = page.scrollbar.press(page.scrollbar.thumb().center)
page.on_key(pygame.K_TAB) if hasattr(page, "on_key") else page.open_tab(1)

empty = len(page.listed)
try:
    led = page.scrollbar.drag(page.scrollbar.track.centery)
    fell = None
except Exception as trouble:  # noqa: BLE001 — ловим ровно падение
    led, fell = None, trouble

print(f"  взяли ползунок ({grabbed}), сменили вкладку: строк {empty}, "
      f"тянем — {fell if fell else led}")

if grabbed is None:
    problems.append("ползунок не взялся — тянуть нечего, проверка пустая")
if empty:
    problems.append(f"вкладка не опустела: строк {empty} — проверка пустая")
if fell is not None:
    problems.append(f"опустевший список роняет перетаскивание: {fell!r}")
if led is not None:
    problems.append(f"пустой список ведёт прокрутку на строку {led}")


# Ползунок не покидает свой жёлоб. Показ отстаёт от строки — на то и
# переезд, — и на смене вкладки оставался от прежнего, длинного списка:
# ползунок на долю секунды уезжал ниже жёлоба и возвращался.
print()
print("=== ползунок не уезжает из жёлоба ===")

with sqlite3.connect(os.path.join(path, "achievements.sqlite")) as con:
    con.execute("UPDATE achievements SET progress = 1 WHERE id <= 4")

resize(1366, 768)
page = Achievements(canvas, 200, path)
page.build()
page.clock = Ticking(FRAME)

canvas.fill((0, 0, 0))
page.paint()

page.show_row(page.rows_below())  # уехали в конец длинного списка
for _ in range(3):
    page.move_lit(FRAME)

away = []
for tab in (1, 0, 1):
    page.open_tab(tab)
    for _ in range(6):
        page.paint()
        thumb, track = page.scrollbar.thumb(), page.scrollbar.track
        if not track.contains(thumb):
            away.append((tab, tuple(thumb), tuple(track)))

        page.move_lit(FRAME)

print(f"  вкладки переключены трижды, ползунок вне жёлоба: {len(away)} раз"
      + (f" — {away[0]}" if away else ""))

if away:
    problems.append(f"ползунок уезжает из жёлоба на смене вкладки: {away[0]}")

sys.exit(report("экраны достижений", problems))
