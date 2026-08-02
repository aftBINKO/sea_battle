"""Плашка с наградой видна на любом экране, а не только в меню.

Смотрим на окно ровно в момент показа кадра: экран, оборванный на середине
кадра, может успеть залить фон и стереть уже нарисованное.
"""
import os
import sys

from harness import Done, make_menu, patch_events, report, resize, start

import pygame

from data.python import main_functions as mf
from data.python.main_functions import notify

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
    ("расстановка", lambda: Customization(canvas, fps, path, True).bir()),
]

seen = [False]
_flip = pygame.display.flip


def flip(*args):
    if mf._window.get_at((mf.design_size()[0] // 2, 40))[:3] == mf.PUSH_COLOR:
        seen[0] = True

    _flip(*args)


pygame.display.flip = flip

problems = []
for name, make in screens:
    resize(1366)
    mf._push, mf._push_tick = None, None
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
mf._push, mf._push_tick = None, None
notify("Первый раз...", "achievement_1.png")

clock = pygame.time.Clock()
start_tick, seen[0] = pygame.time.get_ticks(), False


def spin(until):
    while pygame.time.get_ticks() - start_tick < until:
        canvas.fill((0, 0, 0))
        mf.present()
        clock.tick(200)


spin(1000)
arrived = seen[0]

spin(mf.PUSH_HOLD + 2000)
seen[0] = False  # смотрим только на то, что после срока показа
for _ in range(20):
    canvas.fill((0, 0, 0))
    mf.present()
    clock.tick(200)
left = not seen[0] and mf._push is None

print(f"  за первую секунду: {'приехала' if arrived else 'НЕ ПРИЕХАЛА'}; "
      f"после {mf.PUSH_HOLD / 1000:.0f} с показа: {'уехала' if left else 'ВСЁ ЕЩЁ ВИСИТ'}")
if not arrived or not left:
    problems.append("время показа")

# Поднимает её само достижение, и только когда оно выполнено
mf._push = None
achievements = Achievements(canvas, fps, path)
achievements.set_progress(0.5, 15)
half = mf._push is None
achievements.set_progress(1, 15)
done = mf._push is not None

print(f"  прогресс наполовину: {'молчит' if half else 'ПОКАЗАЛА ЗРЯ'}; "
      f"достижение выполнено: {'показала' if done else 'НЕ ПОКАЗАЛА'}")
if not half or not done:
    problems.append("плашка от достижения")

sys.exit(report("плашка с наградой", problems))
