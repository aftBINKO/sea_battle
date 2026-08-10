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

from harness import Done, report, resize, set_events, start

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

    if frame[0] == 2 and clicking[0] and "button" in holder:
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=holder["button"].rect.center)]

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

sys.exit(report("повторное открытие экрана", problems))
