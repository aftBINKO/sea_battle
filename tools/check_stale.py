"""Сохранение пережило обновление игры, а база достижений изменилась.

Папка игрока переносится из версии в версию, а набор достижений и титулов
меняется вместе с игрой. Значит, в сохранении может оказаться номер, которого
в базе уже нет: надетый титул, которого не стало, или достижение, выданное
прежней версией. Экраны должны это пережить, а не падать на сборке.
"""
import os
import sys

from harness import make_menu, patch_events, report, resize, start

import pygame

from data.python import storage
from data.python.saves import set_values

path, canvas = start()
patch_events(lambda: [])
resize(1366)

from data.python.achievements import Achievements, Titles
from data.python.menu import Statistic

statistic = os.path.join(path, "statistic.json")
db = os.path.join(path, "achievements.sqlite")

#: Номер титула, которого в базе заведомо нет
GONE = "99"

problems = []

print("=== надетый титул, которого больше нет ===")
for worn in ("1", GONE, "not"):
    set_values(statistic, {"title": worn})

    for name, make in (("главное меню", lambda: make_menu(canvas, 200, path)),
                       ("статистика", lambda: Statistic(canvas, 200, path))):
        try:
            screen = make()
            screen.build()
            outcome = "собрался"
        except Exception as error:
            outcome = f"{type(error).__name__}: {error}"
            problems.append(f"{name} с титулом {worn}: {outcome}")

        print(f"  титул {worn!r}, {name}: {outcome}")

set_values(statistic, {"title": "not"})

# Достижение, которого в базе нет, прогресса не получает и игру не роняет
print()
print("=== достижение, которого нет в базе ===")
screen = Achievements(canvas, 200, path)
missing = max(storage.achievement_ids(db)) + 100

try:
    given = screen.set_progress(1, missing, True)
    print(f"  достижение {missing}: {'ВЫДАНО' if given else 'пропущено'}")
    if given:
        problems.append(f"достижение {missing} выдано, хотя его нет в базе")
except Exception as error:
    print(f"  достижение {missing}: {type(error).__name__}: {error}")
    problems.append(f"достижение {missing}: {error}")

# Титул, открывшийся при живом экране, появляется на нём после пересборки
print()
print("=== титул, открывшийся при живом экране ===")
with storage.connect(db) as con:
    con.execute("""UPDATE titles SET completed = 0""")

titles = Titles(canvas, 200, path)
titles.build()
before = sum(1 for row in titles.titles if row[titles.columns["completed"]] == 1)

with storage.connect(db) as con:
    con.execute("""UPDATE titles SET completed = 1 WHERE id = 1""")

titles.build()
after = sum(1 for row in titles.titles if row[titles.columns["completed"]] == 1)

print(f"  открытых титулов было {before}, после пересборки {after}")
if after != before + 1:
    problems.append(f"титулы не перечитались: было {before}, стало {after}")

# Под открытым титулом стоит дата, а не условие открытия: указание к
# действию, которое делать уже не надо. Без даты — просто «Открыт».
print()
print("=== что подписано под титулом ===")
with storage.connect(db) as con:
    con.execute("""UPDATE titles SET completed = 1 WHERE id IN (1, 3)""")
    con.execute("""UPDATE achievements SET progress = 1, date_of_completion = '10.08.2026'
WHERE title = 1""")

titles.build()
notes = dict(zip((row[0] for row in titles.text[1::2]),
                 (row[0] for row in titles.text[2::2])))

for name, note in notes.items():
    print(f"  {name}: {note!r}")

if notes.get("Победитель") != "Открыт 10.08.2026":
    problems.append(f"под открытым титулом с датой: {notes.get('Победитель')!r}")
if notes.get("Игрок") != "Открыт":
    problems.append(f"под открытым титулом без даты: {notes.get('Игрок')!r}")
if not str(notes.get("Каратель", "")).startswith("Выполните"):
    problems.append(f"под закрытым титулом: {notes.get('Каратель')!r}")

# Пустая таблица роняла экран достижений делением на ноль, а заводится он в
# главном цикле — игра не запускалась бы вовсе
print()
print("=== база без строк ===")
with storage.connect(db) as con:
    con.execute("""DELETE FROM achievements""")
    con.execute("""DELETE FROM titles""")

for name, make in (("достижения", lambda: Achievements(canvas, 200, path)),
                   ("титулы", lambda: Titles(canvas, 200, path))):
    try:
        screen = make()
        screen.build()
        outcome = "собрался"
    except Exception as error:
        outcome = f"{type(error).__name__}: {error}"
        problems.append(f"{name} на пустой базе: {outcome}")

    print(f"  {name}: {outcome}")

sys.exit(report("сохранение против базы", problems))
