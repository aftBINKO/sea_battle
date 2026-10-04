"""Сюжетная партия возвращает к заданию, а не в главное меню.

Крестик с расстановки и из боя уводит игрока обратно к описанию миссии, и
экран задания при этом один и тот же объект — значит, текст должен остаться
прокрученным туда же, где его бросили. Со сменой миссии, наоборот, прокрутка
начинается заново, а кнопки пересобираются: у 8b режим `text`, кнопок нет.

Здесь же кнопки экрана завершения и пауза после решающего хода: экран
открывался тем же кадром, в котором появилась двадцатая отметка, — до
отрисовки поля, — и последний выстрел игрок не видел вовсе.

Заодно проверяем, что настоящий выход из игры остался выходом: раньше уход с
расстановки и закрытие окна бросали один и тот же SystemExit, и закрытое окно
игру не закрывало.
"""
import os
import sys

from harness import Done, click_events, report, resize, set_events, start

import pygame

from data.python import custom_map, play  # noqa: F401  (нужен для set_events)
from data.python.saves import set_values

path, canvas = start({"mission": "2"})
resize(1366)

statistic = os.path.join(path, "statistic.json")
problems = []


def escape():
    """Крестиком с экрана уходят сразу"""
    return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="")]


def nothing():
    return []


set_events(nothing, "custom_map", "play")

print("=== место в тексте задания ===")
mission = play.Play(canvas, 200, path)
mission.build()
for _ in range(5):
    mission.scroll(1)

was, anchor = mission.row, mission.anchor
mission.build()  # так экран пересобирается, когда в него возвращаются

print(f"  ушли со строки {was}, вернулись на {mission.row}")
if mission.row != was or mission.anchor != anchor:
    problems.append(f"вернулись на строку {mission.row} вместо {was}")

print()
print("=== смена задания ===")
for number, mode, buttons in (("5", "normal", 1), ("8", "choice", 2), ("8b", "text", 0)):
    set_values(statistic, {"mission": number})
    mission.build()

    found = sum(1 for button in (mission.play, mission.surrender) if button is not None)
    bad = []
    if mission.mode != mode:
        bad.append(f"режим {mission.mode} вместо {mode}")
    if found != buttons:
        bad.append(f"кнопок {found} вместо {buttons}")
    # Смотрим на слово, а не на строку: у короткого задания прокрутка и так
    # упирается в начало, и подмену там было бы не видно
    if mission.anchor != 0:
        bad.append(f"прокрутка осталась на слове {mission.anchor}")
    # Спрайт на экране один — крестик: кнопки рисуются, а не лежат в группе,
    # и от прошлого режима в ней ничего не остаётся
    if len(mission.sprites) != 1:
        bad.append(f"спрайтов {len(mission.sprites)} вместо одного крестика")

    print(f"  задание {number}: режим {mission.mode}, кнопок {found}, "
          f"строка {mission.row}, слово {mission.anchor}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)

    for _ in range(4):  # прокручиваем, чтобы следующая смена было что сбрасывать
        mission.scroll(1)

print()
print("=== кнопки на экране завершения ===")

# Прошлая проверка оставила в сохранении 8b, а экран завершения досчитывает
# номер задания: на конце сюжета его не трогают, но здесь мы играем со второго
set_values(statistic, {"mission": "2"})

held = {}
frame = [0]
aim = [None]


class Ending(play.GameOver):
    """Экран завершения нужен целиком: у него спрашивают, куда он ведёт"""

    def paint(self):
        held["self"] = self
        super().paint()


def press():
    """Жмём на кнопку, как только экран нарисовал первый кадр"""
    frame[0] += 1
    if frame[0] > 40:
        raise Done

    # Нажатием и отпусканием разом: кнопка срабатывает по отпусканию
    if frame[0] == 2 and "self" in held and aim[0] is not None:
        return click_events(aim[0](held["self"]))

    return []


set_events(press, "play")

CASES = (
    ("победа, «Продолжить»", True, "2", lambda s: s.again.rect.center, "mission"),
    ("поражение, «Повторить попытку»", False, "2", lambda s: s.again.rect.center, "mission"),
    ("победа, «На главное меню»", True, "2", lambda s: s.in_main_menu.rect.center, None),
    ("ферма: задания нет, «Ещё раз»", None, None, lambda s: s.again.rect.center, "again"),
)

for name, win, number, spot, expected in CASES:
    frame[0], aim[0] = 0, spot
    held.clear()
    set_values(statistic, {"mission": "2"})

    try:
        Ending(canvas, 200, path, win, 14, 300, 3, mission=number)
    except (Done, SystemExit):
        pass

    over = held["self"]
    bad = []
    if over.outcome != expected:
        bad.append(f"{name}: исход {over.outcome!r} вместо {expected!r}")
    # Вторая кнопка есть всегда: у задания она ведёт к нему, без задания —
    # в следующую партию того же режима
    wanted_caption = (play.AGAIN_BOT if number is None
                      else play.AGAIN_WIN if win else play.AGAIN_LOSS)
    if over.again is None or over.again.caption != wanted_caption:
        bad.append(f"{name}: кнопка {over.again and over.again.caption!r}, "
                   f"ждали {wanted_caption!r}")
    # И кнопки не налезают друг на друга
    if over.again is not None and over.again.rect.colliderect(over.in_main_menu.rect):
        bad.append(f"{name}: кнопки наезжают друг на друга")

    print(f"  {name}: кнопка {over.again!r}, исход {over.outcome!r}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)

set_events(nothing, "custom_map", "play")

print()
print("=== рамка активного поля ===")

# Рамка идёт ровно по обычной рамке поля и той же толщины. Своя, потолще и с
# отступом наружу, налезала на подписи строк и столбцов: между сеткой и ними
# места нет.
from data.python.draw import BOARD_BORDER

play.BOT_SHOT_DELAY = 10 ** 9  # ход остаётся за игроком
board, positions = play.Bot(3, [[0] * 10 for _ in range(10)]).result()


class Ready:
    """Расстановку подменяем готовым полем"""

    left = False

    def __init__(self, *args, **values):
        pass

    def result(self):
        return board, [list(ship) for ship in positions]


class Silent:
    outcome = None

    def __init__(self, *args, **values):
        pass


standing = play.Customization, play.GameOver
play.Customization, play.GameOver = Ready, Silent

seen = {}


class Framed(play.PlayWithBot):
    def map_draw(self):
        seen["self"] = self
        super().map_draw()


spins = [0]


def idle():
    spins[0] += 1
    if spins[0] > 6:
        raise Done

    return []


set_events(idle, "play")
canvas.fill((0, 0, 0))
try:
    Framed(canvas, 200, path, 300, 3, False, None, "Андрей")
except (Done, SystemExit):
    pass

fight = seen["self"]

# Рамка хода не вспыхивает, а разгорается: даём ей доехать, иначе поймаем
# её на полпути и сверим полусветлый цвет с полным
for _ in range(80):
    fight.move_lit(16)

canvas.fill((0, 0, 0))
fight.paint()

for name, layout, want in (("чужое (ходим мы)", fight.layout_bot, play.TURN_COLOR),
                           ("своё", fight.layout, fight.t[1])):
    edge = layout.rect.inflate(BOARD_BORDER * 2, BOARD_BORDER * 2)
    got = tuple(canvas.get_at((edge.centerx, edge.y + 1))[:3])

    print(f"  {name}: рамка {got}")
    if got != tuple(want):
        problems.append(f"{name}: рамка {got}, ждали {tuple(want)}")

# Зелёного не должно быть в полосах, где стоят подписи строк и столбцов.
# Саму рамку из полос исключаем: она законно занимает свои четыре пикселя.
grid = fight.layout_bot
letters = pygame.Rect(grid.x - grid.label, grid.y,
                      grid.label - BOARD_BORDER, grid.size)
numbers = pygame.Rect(grid.x, grid.y - grid.label,
                      grid.size, grid.label - BOARD_BORDER)

for name, band in (("буквы слева", letters), ("числа сверху", numbers)):
    stained = sum(1 for y in range(band.y, band.bottom, 2)
                  for x in range(band.x, band.right, 2)
                  if tuple(canvas.get_at((x, y))[:3]) == tuple(play.TURN_COLOR))

    print(f"  {name}: зелёных точек {stained}")
    if stained:
        problems.append(f"рамка залезла на подписи ({name}): {stained} точек")

play.Customization, play.GameOver = standing

print()
print("=== пауза после решающего хода ===")

# Экран завершения открывался тем же кадром, в котором появилась двадцатая
# отметка, — до отрисовки поля. Решающий ход игрок не видел вовсе.
play.BOT_SHOT_DELAY = 0
board, positions = play.Bot(3, [[0] * 10 for _ in range(10)]).result()


class Placed:
    """Расстановку подменяем готовым полем"""

    left = False

    def __init__(self, *args, **values):
        pass

    def result(self):
        return board, [list(ship) for ship in positions]


opened = []


class Timed:
    """Экран завершения не запускаем, только засекаем, когда его открыли"""

    outcome = None

    def __init__(self, *args, **values):
        opened.append(pygame.time.get_ticks())


standing = custom_map.Customization, play.GameOver
play.Customization, play.GameOver = Placed, Timed

battle = {}


class Shooting(play.PlayWithBot):
    def map_draw(self):
        battle["self"] = self
        super().map_draw()


cells = [(column, row) for column in range(10) for row in range(10)]
shots = [0]
decided = [None]
drawn = [0]

#: Какое поле обведено на каждом ходу и осталась ли рамка после развязки
framed = {"свой ход": set(), "ход бота": set(), "после развязки": set()}


def fire():
    """Стреляем подряд, пока флот противника не кончится"""
    shots[0] += 1
    if shots[0] > 2000:
        raise Done

    game = battle.get("self")
    if game is None:
        return []

    # Побеждает кто успел: бот стреляет каждый кадр, а игрок раз в свой ход.
    # Держать поле надо после любого решающего выстрела, чьим бы он ни был
    over = 20 in (game.battle.hits_by_player, game.battle.hits_by_bot)
    if over and decided[0] is None:
        decided[0] = pygame.time.get_ticks()

    # Рамка стоит вокруг того поля, по которому сейчас ходят
    active = game.active_board()
    where = ("нет" if active is None else
             "чужое" if active is game.layout_bot else "своё")
    if over:
        framed["после развязки"].add(where)
    elif game.battle.turn % 2 == 0:
        framed["свой ход"].add(where)
    else:
        framed["ход бота"].add(where)

    if over:
        drawn[0] += 1
        return []

    if game.battle.turn % 2 == 0 and cells:
        cell = game.layout_bot.cell_rect(*cells.pop(0))
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=cell.center)]

    return []


set_events(fire, "play")
try:
    Shooting(canvas, 200, path, 300, 3, False, None, "Андрей")
except (Done, SystemExit):
    pass

play.Customization, play.GameOver = standing
held_for = opened[0] - decided[0] if opened and decided[0] is not None else 0

print(f"  держали поле {held_for} мс, кадров после решающего хода {drawn[0]}")
if held_for < play.GAME_OVER_PAUSE * 0.9:
    problems.append(f"после решающего хода держали {held_for} мс "
                    f"вместо {play.GAME_OVER_PAUSE}")
if drawn[0] < 2:
    problems.append("поле с решающим ходом ни разу не нарисовали")

for when, want in (("свой ход", "чужое"), ("ход бота", "своё"), ("после развязки", "нет")):
    seen = framed[when]
    print(f"  {when}: обведено {sorted(seen) or ['—']}")
    if seen != {want}:
        problems.append(f"{when}: обведено {sorted(seen)}, ждали {want!r}")
# Экран завершения с клавиатуры. Прежде Enter отдавали каркасу, и тот
# закрывал экран мимо кнопок — то есть всегда в главное меню, даже когда
# рядом стояло «Продолжить».
print()
print("=== экран завершения с клавиатуры ===")

plan = [[]]


def strokes():
    """Нажимаем клавиши, как только экран нарисовал первый кадр"""
    frame[0] += 1
    if frame[0] > 40:
        raise Done

    if frame[0] == 2 and "self" in held:
        return [pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="")
                for key in plan[0]]

    return []


set_events(strokes, "play")


def played(mission, keys):
    """Экран завершения, по которому прошлись этими клавишами"""
    frame[0], plan[0] = 0, list(keys)
    held.clear()
    try:
        Ending(canvas, 200, path, True, 14, 300, 3, mission=mission)
    except (Done, SystemExit):
        pass

    return held["self"]


for label, mission, wanted in (("после задания", "2", ["Продолжить", "На главное меню"]),
                               ("после фермы", None, ["Ещё раз", "На главное меню"])):
    bad = []

    # Стрелки ходят по кнопкам и упираются в края
    page = played(mission, [pygame.K_RIGHT, pygame.K_RIGHT])
    captions = [button.caption for button in page.row()]
    if captions != wanted:
        bad.append(f"кнопки {captions}, ждали {wanted}")
    if page.cursor != len(captions) - 1:
        bad.append(f"вправо встала на {page.cursor} из {len(captions)}")

    page = played(mission, [pygame.K_RIGHT, pygame.K_LEFT, pygame.K_LEFT])
    if page.cursor:
        bad.append(f"влево не дошла до края: {page.cursor}")

    # Enter нажимает ту кнопку, на которой стоят, а не закрывает мимо них
    first = played(mission, [pygame.K_RETURN]).outcome
    last = played(mission, [pygame.K_RIGHT, pygame.K_RETURN]).outcome

    want_first = "mission" if mission is not None else "again"
    if first != want_first:
        bad.append(f"Enter на первой кнопке дал {first!r}, ждали {want_first!r}")
    if last is not None:
        bad.append(f"Enter на последней дал {last!r}, ждали None")

    print(f"  {label}: {captions}; Enter на первой {first!r}, на последней {last!r}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)

# Кнопка под курсором подсвечена: иначе с клавиатуры не видно, куда нажмёт Enter
page = played("2", [])
page.paint()
lit = [button.hover for button in page.row()]

print(f"  подсветка кнопок: {lit}")
if lit != [True, False]:
    problems.append(f"подсвечена не та кнопка: {lit}")



print()
print("=== уход с расстановки ===")
set_events(escape, "custom_map", "play")

game = play.PlayWithBot(canvas, 200, path, 300, 3, True, None, "Андрей")
left = not game.finished and not hasattr(game, "board")

print(f"  крестик на расстановке: партия {'не начата' if left else 'НАЧАЛАСЬ'}, "
      f"доиграна = {game.finished}")
if not left:
    problems.append("уход с расстановки не отменил партию")

# Концовка: одна кнопка «Разработчики» по середине, Enter её нажимает, сведений
# о сложности и награде нет — боя здесь нет. Подсказка F1 говорит про неё, а
# не про «Играть» и «Сдаться»
print()
print("=== концовка ведёт к разработчикам ===")
ending_bad = []
for number in ("8a", "8b"):
    set_values(statistic, {"mission": number})
    ending = play.Play(canvas, 200, path)
    ending.build()
    captions = [button.caption for button in ending.choices()]
    centred = bool(captions) and abs(ending.choices()[0].rect.centerx - ending.size[0] // 2) <= 1
    ending.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0, unicode=""))
    keys = [keys for keys, _what in ending.key_help()]
    enter = dict(ending.key_help()).get("Enter")
    print(f"  {number}: кнопки {captions}, по середине {centred}, Enter — {ending.outcome!r}; "
          f"F1: Enter — «{enter}», стрелки вбок {'есть' if any(k.startswith('Влево') for k in keys) else 'нет'}")
    if captions != [play.DEVELOPERS] or not centred or ending.outcome != "developers":
        ending_bad.append(f"концовка {number}: {captions}, по середине {centred}, "
                          f"Enter — {ending.outcome!r}")
    if any(key.startswith("Влево") for key in keys) or "Разработчики" not in (enter or ""):
        ending_bad.append(f"подсказка F1 на концовке {number}: {ending.key_help()}")

# На обычной миссии и на выборе — по-прежнему «Играть» и «Сдаться»
for number, wanted in (("2", ["Играть"]), ("8", ["Сдаться", "Играть"])):
    set_values(statistic, {"mission": number})
    story = play.Play(canvas, 200, path)
    story.build()
    got = [button.caption for button in story.choices()]
    if got != wanted:
        ending_bad.append(f"миссия {number}: кнопки {got}, ждали {wanted}")
set_values(statistic, {"mission": "2"})
problems.extend(ending_bad)

# Этот случай последний: terminate() гасит pygame, и дальше стенду делать нечего
print()
print("=== закрытие окна ===")
set_events(lambda: [pygame.event.Event(pygame.QUIT)], "custom_map", "play")

closed = False
try:
    play.PlayWithBot(canvas, 200, path, 300, 3, True, None, "Андрей")
except SystemExit:
    closed = True

print(f"  окно закрыли во время расстановки: "
      f"{'игра вышла' if closed else 'ИГРА ПРОДОЛЖИЛАСЬ'}")
if not closed:
    problems.append("закрытое окно не закрыло игру")

sys.exit(report("возврат к заданию", problems))
