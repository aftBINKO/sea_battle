"""Достижения за посещение экрана выдаются на входе, а не на выходе.

Смотрим не на базу, а на плашку: она поднимается в момент выдачи, значит
по ней видно, застал ли игрок награду на том экране, где её заработал.
"""
import os
import sys

from harness import (SCREENS, Done, click_events, report, resize, set_events,
                     start)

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


holder = {}


class ProbeAbout(About):
    """Титры, которые говорят, куда они положили свои кнопки"""

    def build(self):
        super().build()
        holder["page"] = self


def link_events():
    """Первым делом жмём на кнопку «Сказать спасибо».

    Место кнопки спрашиваем у самого экрана: вбитые числа устарели, стоило
    титрам переехать на общую подложку, и проверка стала жать в пустоту.
    """
    frame[0] += 1
    if frame[0] > FRAMES:
        raise Done

    if clicked[0] or "page" not in holder:
        return []

    clicked[0] = True

    # Нажатием и отпусканием разом: значок срабатывает по отпусканию
    return click_events(holder["page"].thank)


set_events(link_events, "settings")
settings_module.webbrowser.open = lambda *a, **k: None  # браузер открывать незачем

banner._push = None
try:
    ProbeAbout(canvas, fps, os.path.join(path, "config.json"), award).menu()
except (Done, SystemExit):
    pass

by_click = banner._push is not None and banner._push["name"] == "Помощник"
print(f"  клик по «Сказать спасибо»: "
      f"{'достижение выдано сразу' if by_click else 'НЕ ВЫДАНО НА КЛИКЕ'}")
if not by_click:
    problems.append("ссылка в титрах")

# Достижения, считаемые по сохранению, — на экране завершения партии, а не
# по возвращении в главное меню. Плашка «Press F» за первое поражение
# выезжала именно там, потому что счёт пересчитывали в конце главного цикла.
from data.python import play as play_module
from data.python.achievements import on_recount
from data.python.saves import get_values, set_statistic, set_values

#: Достижение за одно поражение — то самое «Press F»
PRESS_F = 25

#: Достижение за дошедшую до конца партию с ботом
BOT_GAME = 36

statistic = os.path.join(path, "statistic.json")
asked = []


def recount(trophy=None):
    """Заглушка вместо `run.count_progress`: смотрим только, с каким трофеем
    её позвали. Саму таблицу достижений по сохранению проверяет check_loop"""
    asked.append(trophy)

    if trophy is not None:
        award(1, trophy, True)

    award(int(get_values(statistic, "defeats")[0]), PRESS_F)


on_recount(recount)

seen = []


class ProbeOver(play_module.GameOver):
    """Экран завершения; смотрим, поднята ли плашка к первому кадру"""

    def paint(self):
        seen.append(banner._push is not None)
        super().paint()


for number in (PRESS_F, BOT_GAME):
    if storage.progress(achievements.path_achievements, number) is not None:
        storage.set_progress(achievements.path_achievements, number, 0)

set_values(statistic, {"defeats": 0})

resize(1366)
banner._push, banner._tick = None, None
frame[0] = 0

try:
    ProbeOver(canvas, fps, path, False, 7, 0, 3, trophy=BOT_GAME)
except (Done, SystemExit):
    pass

raised = bool(seen) and seen[0]
print(f"  завершение партии (достижение {PRESS_F}): "
      f"{'выдано на экране' if raised else 'ПОСЛЕ ЕГО ЗАКРЫТИЯ ИЛИ ВОВСЕ НЕТ'}")
if not raised:
    problems.append("завершение партии")

print(f"  трофей режима доехал до экрана завершения: {asked}")
if asked != [BOT_GAME]:
    problems.append(f"трофей режима: экран получил {asked}, ждали [{BOT_GAME}]")

sys.exit(report("достижения за посещение", problems))
