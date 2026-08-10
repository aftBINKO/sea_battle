"""Один код — две сборки: с модулем GameJolt и без него.

Различия между версиями держатся на двух вещах: есть ли data/python/gamejolt.py
и какая база достижений лежит в files.zip. Проверяем, что игра собирается и
работает в обеих конфигурациях, а не только в той, где модуль на месте.
"""
import importlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from harness import report

MODULE = Path("data/python/gamejolt.py")

#: Что запускаем внутри каждой сборки. Отдельным процессом: модуль либо
#: подключён, либо нет, в одном процессе так не переключить.
PROBE = """
import sys
sys.path.insert(0, "tools")
from harness import start
from data.python import storage

try:
    from data.python import gamejolt
except ImportError:
    gamejolt = None

path, canvas = start()
from data.python.achievements import Achievements
from data.python.menu import Menu

achievements = Achievements(canvas, 60, path)
player = gamejolt.sign_in() if gamejolt else None
nickname = player.username if player else ("Игрок" if gamejolt else None)
menu = Menu(canvas, 60, path, nickname, offline=gamejolt is not None and player is None)

from data.python.saves import version

print("модуль:", "есть" if gamejolt else "нет")
print("версия сохранений:", version())
print("вход:", "выполнен" if player else "офлайн")
print("метка offline:", "показана" if menu.offline else "скрыта")
print("ник в меню:", menu.nickname or "нет")
print("колонок в проверке базы:", len(storage.REQUIRED_COLUMNS))
print("достижений:", len(achievements.achievements))
print("выдача:", achievements.set_progress(1, 15, True, user=player))
print("несуществующее:", achievements.set_progress(1, 999, True, user=player))

# Каждому достижению нужна своя картинка: их набор различается вместе с
# базой, и как раз их легко забыть переложить в сборку
import os

missing = sorted(row[achievements.columns["image"]] for row in achievements.achievements
                 if not os.path.isfile(os.path.join("data", "img",
                                                    row[achievements.columns["image"]] or "")))
print("картинок нет:", ", ".join(missing) if missing else "все на месте")

# Титулы тоже со своими картинками
titles, columns = storage.fetch_titles(achievements.path_achievements)
lost = sorted(row[columns["image"]] for row in titles
              if not os.path.isfile(os.path.join("data", "img", row[columns["image"]] or "")))
print("картинок титулов нет:", ", ".join(lost) if lost else "все на месте")
"""


#: Сборка для GitHub с сохранением от GameJolt и наоборот
FOREIGN = """
import os, sys, tempfile, zipfile
sys.path.insert(0, "tools")
from harness import start
from data.python import window, saves, storage

# Чужая база: с достижениями, которых эта сборка не знает
save = tempfile.mkdtemp()
zipfile.ZipFile(os.path.join("data", "packages", "files_gamejolt.zip")).extractall(save)
before = len(storage.achievement_ids(os.path.join(save, "achievements.sqlite")))
saves.repair_saves(save, saves.package(), ("config.json", "achievements.sqlite", "statistic.json"))
after = len(storage.achievement_ids(os.path.join(save, "achievements.sqlite")))
print(f"чужая база подменена: {'да' if after != before else 'НЕТ'} ({before} -> {after})")

# Своя — остаётся вместе с прогрессом
save = tempfile.mkdtemp()
zipfile.ZipFile(saves.package()).extractall(save)
storage.set_progress(os.path.join(save, "achievements.sqlite"), 15, 1)
saves.repair_saves(save, saves.package(), ("config.json", "achievements.sqlite", "statistic.json"))
kept = storage.progress(os.path.join(save, "achievements.sqlite"), 15) == 1
print(f"своя база сохранена: {'да' if kept else 'НЕТ'}")
"""


def run_probe(label):
    probe = Path(tempfile.mkdtemp()) / "probe.py"
    probe.write_text(PROBE, encoding="utf-8")
    result = subprocess.run([sys.executable, "-X", "utf8", str(probe)],
                            capture_output=True, text=True, encoding="utf-8")
    print(f"  --- сборка {label} ---")
    for line in result.stdout.splitlines():
        if not line.startswith("pygame"):
            print(f"    {line}")
    if result.returncode:
        print(result.stderr[-800:])

    return result.returncode, result.stdout


problems = []

code, with_module = run_probe("для GameJolt")
if code:
    problems.append("сборка с модулем не работает")

# Прячем модуль и повторяем — так выглядит сборка для GitHub
hidden = Path(tempfile.mkdtemp()) / "gamejolt.py"
shutil.move(MODULE, hidden)
for cache in Path("data/python/__pycache__").glob("gamejolt.*"):
    cache.unlink()
try:
    code, without = run_probe("для GitHub")
    if code:
        problems.append("сборка без модуля не работает")
finally:
    shutil.move(hidden, MODULE)

for label, output, expect in (("с модулем", with_module,
                               ("модуль: есть", "колонок в проверке базы: 11",
                                "метка offline: показана", "ник в меню: Игрок")),
                              ("без модуля", without,
                               ("модуль: нет", "колонок в проверке базы: 9",
                                "метка offline: скрыта", "ник в меню: нет"))):
    for line in expect:
        if line not in output:
            problems.append(f"{label}: нет строки «{line}»")

if "выдача: True" not in with_module or "выдача: True" not in without:
    problems.append("достижение не выдалось")
if "несуществующее: None" not in with_module or "несуществующее: None" not in without:
    problems.append("несуществующее достижение не прошло молча")

for label, output in (("с модулем", with_module), ("без модуля", without)):
    for line in output.splitlines():
        if line.startswith("картинок") and "все на месте" not in line:
            problems.append(f"{label}: {line}")

# Сохранение от другой версии игры: папка у них общая, и база с чужими
# достижениями роняла экран на первой же недостающей картинке
probe = Path(tempfile.mkdtemp()) / "foreign.py"
probe.write_text(FOREIGN, encoding="utf-8")
result = subprocess.run([sys.executable, "-X", "utf8", str(probe)],
                        capture_output=True, text=True, encoding="utf-8")
print("  --- сохранение от другой версии ---")
for line in result.stdout.splitlines():
    if not line.startswith("pygame"):
        print(f"    {line}")
if "чужая база подменена: да" not in result.stdout:
    problems.append("чужая база не подменяется")
if "своя база сохранена: да" not in result.stdout:
    problems.append("своя база подменяется зря")

importlib.invalidate_caches()
sys.exit(report("две сборки из одного кода", problems))
