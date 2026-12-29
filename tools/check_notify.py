"""Плашка с наградой видна на любом экране, а не только в меню.

Смотрим на окно ровно в момент показа кадра: экран, оборванный на середине
кадра, может успеть залить фон и стереть уже нарисованное.
"""
import os
import sys

from harness import Done, make_menu, patch_events, report, resize, start

import pygame

from data.python import window
from data.python import notify as banner
from data.python.notify import notify

FRAMES = 120

path, canvas = start({"mission": "5"})
frame = [0]


def events():
    frame[0] += 1
    if frame[0] > FRAMES:
        raise Done

    return []


patch_events(events)

from data.python.achievements import Achievements, Titles
from data.python.custom_map import Customization
from data.python.menu import Statistic, Instruction
from data.python.play import Play, GameOver
from data.python.settings import Settings, About

fps = 200
screens = [
    ("меню", lambda: make_menu(canvas, fps, path).menu()),
    ("настройки", lambda: Settings(canvas, fps, path).menu()),
    ("титры", lambda: About(canvas, fps, os.path.join(path, "config.json")).menu()),
    ("достижения", lambda: Achievements(canvas, fps, path).menu()),
    ("титулы", lambda: Titles(canvas, fps, path).menu()),
    ("статистика", lambda: Statistic(canvas, fps, path).menu()),
    ("обучение", lambda: Instruction(canvas, fps, path).menu()),
    ("задания", lambda: Play(canvas, fps, path).menu()),
    ("завершение", lambda: GameOver(canvas, fps, path, True, 14, 300, 3)),
    ("расстановка", lambda: Customization(canvas, fps, path, True).result()),
]

seen = [False]
_flip = pygame.display.flip


def flip(*args):
    if window._window.get_at((window.design_size()[0] // 2, 40))[:3] == banner.COLOR:
        seen[0] = True

    _flip(*args)


pygame.display.flip = flip

problems = []
for name, make in screens:
    resize(1366)
    banner._push, banner._tick = None, None
    frame[0], seen[0] = 0, False

    notify("Первый раз...", "achievement_1.png")
    try:
        make()
    except (Done, SystemExit):
        pass

    print(f"  {name}: плашка {'видна' if seen[0] else 'НЕ ВИДНА'}")
    if not seen[0]:
        problems.append(name)

# Приезжает, висит положенное время и уезжает сама
resize(1366)
banner._push, banner._tick = None, None
notify("Первый раз...", "achievement_1.png")

clock = pygame.time.Clock()
start_tick, seen[0] = pygame.time.get_ticks(), False


def spin(until):
    while pygame.time.get_ticks() - start_tick < until:
        canvas.fill((0, 0, 0))
        window.present()
        clock.tick(200)


spin(1000)
arrived = seen[0]

spin(banner.HOLD + 2000)
seen[0] = False  # смотрим только на то, что после срока показа
for _ in range(20):
    canvas.fill((0, 0, 0))
    window.present()
    clock.tick(200)
left = not seen[0] and banner._push is None

print(f"  за первую секунду: {'приехала' if arrived else 'НЕ ПРИЕХАЛА'}; "
      f"после {banner.HOLD / 1000:.0f} с показа: {'уехала' if left else 'ВСЁ ЕЩЁ ВИСИТ'}")
if not arrived or not left:
    problems.append("время показа")

# Награды одного мига сходятся в одну плашку: за первую сюжетную победу
# разом дают «Пролог», «В путь» и «Время обеда», за сотую партию — до
# одиннадцати. Порознь их не прочитать, да и событие у них одно.
banner._push, banner._tick = None, None
del banner._waiting[:]

notify("Награда 1", "achievement_1.png", number=7)
alone = dict(banner._push)

for i in range(2, 12):
    notify(f"Награда {i}", "achievement_1.png", number=i)

batch = dict(banner._push)
expected = f"{banner.BATCH_NAME}: 11"

print(f"  одна награда: {alone['name']!r}, значок {alone['image']!r}")
print(f"  одиннадцать разом: {batch['name']!r}, значок {batch['image']!r}, "
      f"открывает {batch['number']}, в очереди {len(banner._waiting)}")

if alone["name"] != "Награда 1" or alone["image"] is None:
    problems.append("одна награда показывается не своим именем")
if batch["name"] != expected:
    problems.append(f"пачка: {batch['name']!r} вместо {expected!r}")
if batch["image"] is not None:
    problems.append("у пачки остался значок одного из достижений")
if batch["number"] != 7:
    problems.append(f"пачка открывает {batch['number']}, а не первую из наград")
if banner._waiting:
    problems.append("одномоментные награды попали в очередь вместо счётчика")

# А та, что пришла к уже читаемой плашке, ждёт очереди: подменять надпись
# под читающим нельзя — так и было, стоило зайти в статистику и сразу в
# обучение
banner._push, banner._tick = None, None
del banner._waiting[:]

notify("Первая", "achievement_1.png", number=7)
banner._push["stage"], banner._push["offset"] = "hold", 0.0
notify("Поздняя", "achievement_2.png", number=3)

print(f"  поверх читаемой: на экране {banner._push['name']!r}, "
      f"в очереди {len(banner._waiting)}")
if banner._push["name"] != "Первая" or len(banner._waiting) != 1:
    problems.append(f"плашку подменили: {banner._push['name']!r}")

# Уехала — накопившаяся выходит своим именем
banner._push["stage"], banner._push["offset"] = "out", float(-banner.SIZE[1])
banner.draw(canvas, window.design_size())

single = dict(banner._push) if banner._push else {}
print(f"  после неё: {single.get('name')!r}, значок {single.get('image')!r}")
if single.get("name") != "Поздняя" or single.get("count") != 1:
    problems.append(f"одна накопившаяся вышла как {single.get('name')!r}")

# А несколько накопившихся — счётчиком, и список открывается на первой
banner._push, banner._tick = None, None
del banner._waiting[:]

notify("Первая", "achievement_1.png", number=7)
banner._push["stage"], banner._push["offset"] = "hold", 0.0
for i, number in enumerate((3, 5, 9), start=2):
    notify(f"Поздняя {i}", "achievement_2.png", number=number)

banner._push["stage"], banner._push["offset"] = "out", float(-banner.SIZE[1])
banner.draw(canvas, window.design_size())

queued = dict(banner._push) if banner._push else {}
print(f"  три накопившихся: {queued.get('name')!r}, открывает {queued.get('number')}")
if queued.get("name") != f"{banner.BATCH_NAME}: 3":
    problems.append(f"очередь: {queued.get('name')!r} вместо счётчика на три")
if queued.get("number") != 3:
    problems.append(f"очередь открывает {queued.get('number')}, а не первую из накопленных")

# Поднимает её само достижение, и только когда оно выполнено
banner._push = None
achievements = Achievements(canvas, fps, path)
achievements.set_progress(0.5, 15)
half = banner._push is None
achievements.set_progress(1, 15)
done = banner._push is not None

print(f"  прогресс наполовину: {'молчит' if half else 'ПОКАЗАЛА ЗРЯ'}; "
      f"достижение выполнено: {'показала' if done else 'НЕ ПОКАЗАЛА'}")
if not half or not done:
    problems.append("плашка от достижения")

# Клик по плашке ведёт на экран достижений, и до экрана под ней не доходит
opened = []
banner.on_achievements(opened.append)
banner._push, banner._tick = None, None
notify("Первый раз...", "achievement_1.png", number=1)
banner.draw(canvas, window.design_size())
banner._push["offset"], banner._push["stage"] = 0.0, "hold"

played = []
_play = banner.play_sound


def traced_play(name):
    played.append(name)

    return _play(name)


banner.play_sound = traced_play

plate = banner.push_rect()
pygame.event.clear()  # в очереди лежит всё, что накопили прошлые экраны
pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=plate.center))
pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                     pos=(plate.centerx, plate.bottom + 200)))
passed = window.get_events()

print(f"  клик по плашке: {'открыл достижения ' + str(opened) if opened else 'НИЧЕГО НЕ ОТКРЫЛ'}, "
      f"до экрана дошли события {[event.type for event in passed]}")
if (opened != [1] or [event.type for event in passed] !=
        [window.OVERLAY_RETURNED, pygame.MOUSEBUTTONDOWN]
        or plate.collidepoint(passed[-1].pos)):
    problems.append("клик по плашке")
if banner.push_rect() is not None:
    problems.append("плашка осталась после клика")

clicked = banner.CLICK in played
print(f"  звук клика: {'сыграл' if clicked else 'НЕ СЫГРАЛ'}")
if not clicked:
    problems.append("звук клика")

banner.play_sound = _play

# И список открывается на том достижении, которое получено
achievements = Achievements(canvas, fps, path)
number = achievements.achievements[3][achievements.columns["id"]]
row = achievements.row_of(number)
print(f"  достижение {number} — строка {row} из {len(achievements.achievements)}")
if row != min(3, achievements.rows_below()):
    problems.append("список открывается не на том достижении")


# Заход в достижения прямо с игрового экрана и возврат обратно. Здесь
# нужен настоящий get_events — перехват клика живёт в нём.
from data.python import play as play_module
from harness import SCREENS

for module_name in SCREENS:  # и вложенному экрану достижений тоже
    __import__(f"data.python.{module_name}", fromlist=["x"]).get_events = window.get_events
frames = [0]
_present = window.present


def counted_present():
    """Страховка от зависания, если экран не закроется"""
    frames[0] += 1
    if frames[0] > 300:
        raise Done

    _present()


play_module.present = counted_present
visited = []


def escape():
    return pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)


def open_and_return(number):
    visited.append(number)
    pygame.event.post(escape())  # закрыть вложенный экран
    Achievements(canvas, fps, path).menu(focus=number)
    pygame.event.post(escape())  # и вернуться из внешнего


banner.on_achievements(open_and_return)
banner._push, banner._tick = None, None
notify("Первый раз...", "achievement_1.png", number=1)
banner.draw(canvas, window.design_size())
banner._push["offset"], banner._push["stage"] = 0.0, "hold"

pygame.event.clear()
pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                     pos=banner.push_rect().center))
returned = False
try:
    Play(canvas, fps, path).menu()
    returned = True
except Done:
    pass

print(f"  с экрана заданий: {'зашли в достижения ' + str(visited) if visited else 'НЕ ЗАШЛИ'}, "
      f"{'вернулись обратно' if returned else 'НЕ ВЕРНУЛИСЬ'}")
if visited != [1] or not returned:
    problems.append("заход с игрового экрана")

sys.exit(report("плашка с наградой", problems))
