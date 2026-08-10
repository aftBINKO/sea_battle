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

sys.exit(report("сохранение против базы", problems))
