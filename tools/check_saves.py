"""Где лежит сохранение и что происходит с чужим.

Папка у обеих версий называется одинаково: у версии с GitHub она в
«Документах», у эксклюзивной — в AppData. Раньше место было общим, поэтому
проверяем и переезд: прогресс игрока, который обновляется, должен уехать за
ним, а сохранение соседней версии остаться нетронутым.
"""
import os
import sys
import tempfile
import zipfile

from harness import report

from data.python import gamejolt, storage

PACKAGES = os.path.join("data", "packages")


def scenario(name, seed=None, occupied=False):
    """Разложить папки и спросить у версии для GameJolt, где её сохранение"""
    home = tempfile.mkdtemp()
    shared = os.path.join(home, "Documents", "Sea Battle")
    os.environ["APPDATA"] = os.path.join(home, "AppData")

    if seed:
        os.makedirs(shared)
        zipfile.ZipFile(os.path.join(PACKAGES, seed)).extractall(shared)
        storage.set_progress(os.path.join(shared, "achievements.sqlite"), 15, 1)

    if occupied:
        own = os.path.join(os.environ["APPDATA"], "Sea Battle")
        os.makedirs(own)
        zipfile.ZipFile(os.path.join(PACKAGES, "files_gamejolt.zip")).extractall(own)

    path = gamejolt.save_directory(shared)
    achievements = os.path.join(path, "achievements.sqlite")
    took = os.path.isfile(achievements)

    return {
        "name": name,
        "в AppData": path.startswith(os.environ["APPDATA"]),
        "сохранение есть": took,
        "прогресс перенесён": took and storage.progress(achievements, 15) == 1,
        "общая папка цела": not seed or os.path.isfile(
            os.path.join(shared, "achievements.sqlite")),
    }


problems = []
cases = (
    # что было в общей папке -> что должно получиться
    (scenario("в общей папке сохранение этой же версии", seed="files_gamejolt.zip"),
     {"в AppData": True, "сохранение есть": True, "прогресс перенесён": True,
      "общая папка цела": True}),
    (scenario("в общей папке сохранение соседней версии", seed="files_github.zip"),
     {"в AppData": True, "сохранение есть": False, "прогресс перенесён": False,
      "общая папка цела": True}),
    (scenario("общей папки нет"),
     {"в AppData": True, "сохранение есть": False, "прогресс перенесён": False,
      "общая папка цела": True}),
    (scenario("своя папка уже заведена", seed="files_gamejolt.zip", occupied=True),
     {"в AppData": True, "сохранение есть": True, "прогресс перенесён": False,
      "общая папка цела": True}),
)

for got, expected in cases:
    bad = [f"{key}: {got[key]} вместо {value}"
           for key, value in expected.items() if got[key] != value]
    print(f"  {got['name']}: {'; '.join(bad) if bad else 'как задумано'}")
    problems.extend(bad)

# Версия для GitHub своего места не меняет — там gamejolt.py просто нет
print("  версия с GitHub: папка остаётся в «Документах» (модуля нет — менять некому)")

sys.exit(report("где лежит сохранение", problems))
