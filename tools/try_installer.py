"""Поставить 1.3, поиграть, обновиться до новой версии и удалить её.

Всё настоящее: установщик 1.3 — со страницы выпусков, новый — только что
собранный. Поэтому и гоняется только на одноразовой машине GitHub: на своей
это снесло бы установленную игру и испортило сохранение.
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import winreg
import zipfile
from pathlib import Path

import pack

KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{C8E139E3-2A02-4635-B882-E9438F5958C5}_is1"
QUIET = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]

problems = []


def expect(what, right):
    print(f"  {'да ' if right else 'НЕТ'}  {what}")
    if not right:
        problems.append(what)


def installed(root, view=0):
    """Запись о программе в реестре: папка и деинсталлятор; None — нет"""
    try:
        with winreg.OpenKey(root, KEY, access=winreg.KEY_READ | view) as key:
            return {name: winreg.QueryValueEx(key, name)[0].strip('"')
                    for name in ("InstallLocation", "UninstallString", "DisplayVersion")}
    except FileNotFoundError:
        return None


def old_one():
    return (installed(winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY)
            or installed(winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY))


def silently(program, *options):
    code = subprocess.run([str(program), *QUIET, *options], timeout=300).returncode
    if code:
        raise SystemExit(f"{program} вернул {code}")


def gone(path):
    """Деинсталлятор доубирает за собой уже после выхода — даём ему время"""
    for _ in range(50):
        if not Path(path).exists():
            return True
        time.sleep(0.2)
    return False


def progress(save):
    statistic = json.loads((save / "statistic.json").read_text(encoding="utf-8"))
    with sqlite3.connect(save / "achievements.sqlite") as base:
        done = {row[0] for row in base.execute("SELECT id FROM achievements WHERE progress >= 1")}
    return statistic, done


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        print(__doc__)
        return 1

    setup = pack.RELEASE / f"SeaBattle-{pack.version()}-windows-setup.exe"
    temp = Path(os.environ["RUNNER_TEMP"])

    print("=== 1.3 со своим сохранением ===")
    subprocess.run(["gh", "release", "download", "v1.3", "--pattern", "Setup.exe", "--dir", str(temp),
                    "--clobber", "--repo", os.environ["GITHUB_REPOSITORY"]], check=True)
    silently(temp / "Setup.exe", f"/LOG={temp / 'old.log'}")
    before = old_one()
    print(f"  стоит: {before}")
    if before is None:
        raise SystemExit("1.3 не нашлась в реестре: номер программы у неё другой")
    old_folder = Path(before["InstallLocation"])

    # Папку сохранения у системы спрашиваем той же функцией, что и игра
    sys.path.insert(0, os.getcwd())
    from data.python.place import saves_home
    save = Path(saves_home()) / pack.NAME
    save.mkdir(parents=True, exist_ok=True)
    packages = list(old_folder.rglob("files.zip"))
    print(f"  эталон 1.3: {packages}")
    zipfile.ZipFile(packages[0]).extractall(save)
    statistic = json.loads((save / "statistic.json").read_text(encoding="utf-8"))
    statistic.update(XP=1234, games=42, victories=30, defeats=12, mission="5")
    (save / "statistic.json").write_text(json.dumps(statistic), encoding="utf-8")
    base = sqlite3.connect(save / "achievements.sqlite")
    base.execute("UPDATE achievements SET progress = 1 WHERE id IN (3, 7, 9)")
    base.commit()
    base.close()
    kept = {file.name: file.read_bytes() for file in save.iterdir() if file.is_file()}

    print("=== обновление ===")
    silently(setup, f"/LOG={temp / 'new.log'}")
    now = installed(winreg.HKEY_CURRENT_USER)
    print(f"  стоит: {now}")
    expect("прежняя версия убрана из списка программ", old_one() is None)
    expect("прежняя папка убрана", gone(old_folder / "Sea Battle.exe"))
    if now is None:
        raise SystemExit("новая версия не установилась")
    expect("номер новой версии", now["DisplayVersion"] == pack.version())
    folder = Path(now["InstallLocation"])
    game = folder / f"{pack.NAME}.exe"
    expect("программа на месте", game.is_file())
    menu = Path(os.environ["APPDATA"], r"Microsoft\Windows\Start Menu\Programs", "Sea Battle.lnk")
    expect("ярлык в меню «Пуск»", menu.is_file())
    expect("сохранение установщик не тронул",
           kept == {file.name: file.read_bytes() for file in save.iterdir() if file.is_file()})

    print("=== первый запуск со старым сохранением ===")
    running = subprocess.Popen([str(game)], cwd=temp, env={
        **os.environ, "SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy"})
    for _ in range(pack.SMOKE_WAIT * 5):
        if running.poll() is not None or pack.entered(save.parent):
            break
        time.sleep(0.2)
    time.sleep(pack.SMOKE_STAY)
    expect("игра дошла до меню и работает", running.poll() is None and pack.entered(save.parent))
    running.kill()
    running.wait()
    statistic, done = progress(save)
    print(f"  {statistic}, достижения {sorted(done)}")
    expect("партии и задание на месте", (statistic["games"], statistic["victories"], statistic["defeats"],
                                         statistic["mission"]) == (42, 30, 12, "5"))
    expect("опыт не убавился", statistic["XP"] >= 1234)
    expect("достижения на месте", {3, 7, 9} <= done)
    expect("журнала падения нет", not list(save.glob("crash*.log")))

    print("=== та же версия поверх себя и удаление ===")
    stale = folder / "_internal" / "остаток прошлой версии.txt"
    stale.write_text("", encoding="utf-8")
    silently(setup)
    expect("остатков прошлой сборки нет", not stale.exists())
    expect("программа на месте", game.is_file())
    silently(now["UninstallString"])
    expect("после удаления папки игры нет", gone(folder))
    expect("ярлыка нет", gone(menu))
    expect("записи о программе нет", installed(winreg.HKEY_CURRENT_USER) is None)
    expect("сохранение осталось", progress(save)[0]["games"] == 42)

    for log in ("old.log", "new.log"):
        if problems and (temp / log).is_file():
            shutil.copy(temp / log, pack.RELEASE / log)

    print("\nобновление с 1.3:", "НЕ ПРОЙДЕНО — " + "; ".join(problems) if problems else "пройдено")
    return bool(problems)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
