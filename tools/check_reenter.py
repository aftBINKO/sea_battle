"""Экран, открытый повторно тем же объектом, ждёт нового ввода.

`run.py` держит настройки и достижения живыми весь заход в них и открывает
после каждого возврата из подменю. Каркас, закрывшись, оставлял в себе исход
прошлого закрытия — и второй заход возвращал его сразу, не дожидаясь ни
одного события. На деле это значило, что из титров нельзя выйти назад в
настройки: они открывались снова и снова.

Заодно проверяем, что достижение за посещение выдаётся при открытии экрана,
а не при создании объекта: титры `run.py` заводит заранее, ещё до входа в
настройки.
"""
import os
import sys

from harness import (Done, Ticking, click_events, hottest, report, resize,
                     set_events, start)

import pygame

from data.python.achievements import Achievements
from data.python.settings import About, Settings

path, canvas = start()
resize(1366)

problems = []
holder = {}
frame = [0]
clicking = [True]


def events():
    """Один раз кликаем по кнопке, дальше молчим"""
    frame[0] += 1
    if frame[0] > 30:
        raise Done

    # Нажатием и отпусканием разом: кнопка срабатывает по отпусканию, а
    # событий за кадр экран разбирает сколько дадут
    if frame[0] == 2 and clicking[0] and "button" in holder:
        return click_events(holder["button"])

    return []


set_events(events, "settings", "achievements")


class ProbeSettings(Settings):
    def paint(self):
        holder["button"] = self.developers
        super().paint()


class ProbeAchievements(Achievements):
    def paint(self):
        holder["button"] = self.title_page
        super().paint()


for name, make, expected in (("настройки", lambda: ProbeSettings(canvas, 200, path), "developers"),
                             ("достижения", lambda: ProbeAchievements(canvas, 200, path), "titles")):
    holder.clear()
    screen = make()

    clicking[0], frame[0] = True, 0
    try:
        first = screen.menu()
    except Done:
        first = "(не закрылся)"

    clicking[0], frame[0] = False, 0
    try:
        second = screen.menu()
        stuck = True
    except Done:
        second, stuck = "(остался открыт)", False

    print(f"  {name}: с кликом -> {first!r}, без клика -> {second!r}")
    if first != expected:
        problems.append(f"{name}: клик дал {first!r}, ждали {expected!r}")
    if stuck:
        problems.append(f"{name}: второй заход вернулся сам, без события")

# Место в списке достижений переживает поход на титульную. Из главного меню
# туда ходят тем же объектом, поэтому достаточно не сбрасывать строку; с
# плашки экран каждый раз новый, и run.py переносит на него номер достижения.
holder.clear()
clicking[0] = False

page = ProbeAchievements(canvas, 200, path)
frame[0] = 0
try:
    page.menu()
except Done:
    pass

page.show_row(9)
was, mark = page.row, page.top_achievement()

frame[0] = 0
try:
    page.menu()
except Done:
    pass

print(f"  тем же объектом: было {was}, стало {page.row}")
if page.row != was:
    problems.append(f"тем же объектом: список отмотался с {was} на {page.row}")

fresh = ProbeAchievements(canvas, 200, path)
frame[0] = 0
try:
    fresh.menu(focus=mark)
except Done:
    pass

print(f"  новым объектом по достижению {mark}: строка {fresh.row}")
if fresh.top_achievement() != mark:
    problems.append(f"новым объектом: наверху {fresh.top_achievement()}, ждали {mark}")

# Достижение за титры — при открытии экрана, не при создании объекта
given = []
About(canvas, 200, os.path.join(path, "config.json"), lambda *values: given.append(values))
print(f"  титры: при создании объекта выдано {given or 'ничего'}")
if given:
    problems.append(f"титры: достижение выдано в конструкторе — {given}")

# Пока экран закрыт, мышь ходит по другим экранам, а событий о том ему никто
# не пришлёт. Открывшись, он спрашивает указатель сам — иначе светил бы там,
# где тот стоял в прошлый заход.
print()
print("=== открытый заново экран светит по нынешней мыши ===")

from data.python import screen as framework  # noqa: E402
from data.python.draw import HIGHLIGHT  # noqa: E402

pointer = [(0, 0)]
framework.mouse_spot = lambda: pointer[0]

turns = [0]


def two_frames():
    """Заход длиной в пару кадров"""
    turns[0] += 1
    if turns[0] > 2:
        raise Done

    return []


set_events(two_frames, "settings")

page = Settings(canvas, 200, path)
page.build()

canvas.fill((0, 0, 0))
page.paint()

tab = page.tabs[1]
SPOT = (tab.centerx, tab.centery)


def shot():
    """Кадр экрана"""
    canvas.fill((0, 0, 0))
    page.paint()

    return canvas.copy()


# Заход первый: мышь стоит на закрытом разделе
pointer[0] = SPOT
turns[0] = 0
try:
    page.menu()
except (Done, SystemExit):
    pass

# Подсветку разделов настройки двигают в update, а не в move_lit — гоняем
# оба, как это делает каркас
page.clock = Ticking(16)
for _ in range(60):
    page.move_lit(16)

under = shot()

# Ушли, увели мышь и открыли заново — тем же объектом
pointer[0] = (5, 5)
turns[0] = 0
try:
    page.menu()
except (Done, SystemExit):
    pass

# Подсветку разделов настройки двигают в update, а не в move_lit — гоняем
# оба, как это делает каркас
page.clock = Ticking(16)
for _ in range(60):
    page.move_lit(16)

away = shot()

# Точку для замера ищем по самому кадру: где именно лежит пиксель буквы,
# закрашенный целиком, заранее не известно — края сглажены
spot = hottest(away, under, tab)
under, away = tuple(under.get_at(spot)[:3]), tuple(away.get_at(spot)[:3])

print(f"  мышь на разделе {under}, вернулись без неё {away}")

if under != HIGHLIGHT:
    problems.append(f"экран открылся с мышью на разделе, а тот {under} "
                    f"вместо {HIGHLIGHT}: указателя при открытии не спросили")
if away == HIGHLIGHT:
    problems.append("экран открылся с подсветкой там, где мыши уже нет")

sys.exit(report("повторное открытие экрана", problems))
