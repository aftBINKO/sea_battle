"""Достижения за посещение экрана выдаются на входе, а не на выходе.

Смотрим не на базу, а на плашку: она поднимается в момент выдачи, значит
по ней видно, застал ли игрок награду на том экране, где её заработал.
"""
import os
import sys

from harness import SCREENS, Done, report, resize, start

import pygame

from data.python import notify as banner
from data.python import settings as settings_module, storage

# Эти достижения есть только в сборке для GameJolt, и подключить её модуль
# надо до start(): он же выбирает пакет эталонных сохранений
try:
    from data.python import gamejolt  # noqa: F401
except ImportError:
    gamejolt = None

#: Кого проверяем: экран, достижение и как его открыть
VISITS = (("статистика", 34, "Statistic"),
          ("обучение", 33, "Instruction"),
          ("титры", 35, "About"))

path, canvas = start({"mission": "5"})

frame = [0]
FRAMES = 30


def events():
    frame[0] += 1
    if frame[0] > FRAMES:
        raise Done

    return []


for name in SCREENS:
    __import__(f"data.python.{name}", fromlist=["x"]).get_events = events

from data.python.achievements import Achievements
from data.python.menu import Statistic, Instruction
from data.python.settings import About

fps = 200
achievements = Achievements(canvas, fps, path)


def award(number, i, add=False):
    return achievements.set_progress(number, i, add)


def credits_screen():
    """У ветки для GitHub титры не выдают достижений"""
    return About(canvas, fps, os.path.join(path, "config.json"), award)


def open_screen(kind):
    if kind == "Statistic":
        award(1, 34, True)
        Statistic(canvas, fps, path).menu()
    elif kind == "Instruction":
        award(1, 33, True)
        Instruction(canvas, fps, path).menu()
    else:
        credits_screen().menu()


if any(storage.progress(achievements.path_achievements, number) is None
       for _, number, _ in VISITS):
    print("  этих достижений в сборке нет — проверять нечего")
    sys.exit(0)

problems = []
for name, number, kind in VISITS:
    resize(1366)
    banner._push, banner._tick = None, None
    frame[0] = 0

    try:
        open_screen(kind)
    except (Done, SystemExit):
        pass

    # Плашка поднята, пока экран ещё открыт — значит выдали на входе
    raised = banner._push is not None
    print(f"  {name} (достижение {number}): "
          f"{'выдано на входе' if raised else 'НА ВЫХОДЕ ИЛИ ВОВСЕ НЕТ'}")
    if not raised:
        problems.append(name)

# Ссылки в титрах — в момент клика, а не при закрытии экрана
resize(1366)
banner._push, banner._tick = None, None
frame[0] = 0
clicked = [False]


def link_events():
    """Первым делом жмём на кнопку «Сказать спасибо»"""
    frame[0] += 1
    if frame[0] > FRAMES:
        raise Done

    if clicked[0]:
        return []

    clicked[0] = True
    return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(140, 265))]


# Цикл титров крутит общий каркас, поэтому подменяем события и в нём:
# подмены в одном лишь модуле экрана клик уже не доносит
from data.python import screen as screen_module

settings_module.get_events = link_events
screen_module.get_events = link_events
settings_module.webbrowser.open = lambda *a, **k: None  # браузер открывать незачем

banner._push = None
try:
    About(canvas, fps, os.path.join(path, "config.json"), award).menu()
except (Done, SystemExit):
    pass

by_click = banner._push is not None and banner._push["name"] == "Помощник"
print(f"  клик по «Сказать спасибо»: "
      f"{'достижение выдано сразу' if by_click else 'НЕ ВЫДАНО НА КЛИКЕ'}")
if not by_click:
    problems.append("ссылка в титрах")

sys.exit(report("достижения за посещение", problems))
