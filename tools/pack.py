"""Собрать игру в приложение под ту систему, на которой запущен скрипт.

    python tools/pack.py github      — в output/release
    python tools/pack.py gamejolt

Чужую систему собрать нельзя: PyInstaller кладёт внутрь Python и библиотеки
той машины, где работает. Поэтому все три собирает GitHub, каждую на своей, —
.github/workflows/release.yml, — а этим же скриптом можно собрать и у себя.
Нужны зависимости из tools/requirements-pack.txt, а для установщика — ещё
Inno Setup 7; без него на Windows выйдет один архив.

Готовая игра тут же запускается — без окна и со своим сохранением. Сборка, в
которой забыли файл или библиотеку, падает только при запуске, и узнать об
этом лучше здесь, чем от игроков.
"""
import os
import platform as machine
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import build

NAME = "Sea Battle"

#: Черновики сборки. Не output/github и не output/gamejolt: там копии игры
#: для ручной проверки, и рядом с ними лежат учётные данные GameJolt
WORK = Path("build")

RELEASE = Path("output/release")

#: Сколько ждать, пока собранная игра дойдёт до меню, с: заставка идёт пять,
#: а первый запуск на чужой машине бывает неспешным
SMOKE_WAIT = 60

#: И сколько после этого смотреть, что она не упала уже в меню
SMOKE_STAY = 3

#: Записка в архив для Mac: без неё игрок упрётся в предупреждение и решит,
#: что игра сломана
MAC_NOTE = """Как запустить Sea Battle на Mac

Игра бесплатная, и подписи Apple у неё нет, поэтому в первый раз Mac
откажется её открывать. Это нужно сделать один раз:

1. Перенесите Sea Battle в «Программы».
2. Откройте её двойным щелчком. Mac скажет, что не может проверить игру, —
   закройте это окно.
3. Откройте «Системные настройки», раздел «Конфиденциальность и
   безопасность». Внизу будет строка про Sea Battle и кнопка «Всё равно
   открыть».

Дальше игра открывается обычным двойным щелчком.

Версия для Mac пробная. Нашли ошибку — напишите нам в Discord, ссылка есть
в главном меню.
"""


def version():
    """Номер версии — тот же, что показывает игра"""
    source = Path("data/python/saves.py").read_text(encoding="utf-8")
    return re.search(r'^_version = "([\d.]+)"', source, re.M).group(1)


def system():
    """Как назвать систему в имени файла"""
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        # Процессор — в имени: приложение для одного на другом либо не
        # откроется, либо пойдёт через переводчик
        return "mac-apple" if machine.machine() == "arm64" else "mac-intel"
    return "linux"


def pack(edition):
    """Собрать приложение; вернуть папку с ним, а на Mac — само приложение"""
    sources = WORK / f"{edition}-sources"
    build.build(edition, sources)
    for name in (build.KEY, build.CREDENTIALS):
        if any(sources.rglob(name.name)):
            raise SystemExit(f"{name} попал в сборку — это утечка")

    done = WORK / edition
    shutil.rmtree(done, ignore_errors=True)
    # Работает сборщик из папки с исходниками, а не из корня проекта: свою
    # рабочую папку он тоже обыскивает, и в версию для GitHub оттуда приезжал
    # модуль GameJolt
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
                    "--distpath", str(done.resolve()),
                    "--workpath", str((WORK / f"{edition}-work").resolve()),
                    str(Path(__file__).resolve().with_name("game.spec"))],
                   cwd=sources, env={**os.environ, "GAME_SOURCES": str(sources.resolve()),
                                     "GAME_VERSION": version()}, check=True)

    return done / (f"{NAME}.app" if sys.platform == "darwin" else NAME)


def program(place):
    """Что запускать в собранной игре"""
    if sys.platform == "darwin":
        return place / "Contents" / "MacOS" / NAME
    return place / (f"{NAME}.exe" if sys.platform == "win32" else NAME)


def entered(home):
    """Дошла ли игра до меню: сразу после заставки она выдаёт достижение за
    вход, и видно это в сохранении. Папку версия для GameJolt зовёт по-своему"""
    base = next(home.glob("*/achievements.sqlite"), None)
    if base is None:
        return False
    try:
        # Только на чтение: игра в эту секунду может писать туда сама
        link = sqlite3.connect(f"{base.resolve().as_uri()}?mode=ro", uri=True, timeout=1)
        try:
            return link.execute("SELECT progress FROM achievements WHERE id = 1").fetchone()[0] >= 1
        finally:
            link.close()
    except sqlite3.Error:
        return False


def smoke(place, edition):
    """Запустить собранную игру и дождаться меню; вернуть беду или None"""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        # Рабочая папка чужая: двойной щелчок на Mac и ярлыки Linux запускают
        # игру не из её папки, и картинки она должна найти сама
        game = subprocess.Popen([str(program(place).resolve())], cwd=home,
                                env={**os.environ, "SEA_BATTLE_HOME": home,
                                     "SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy"})
        try:
            started = time.monotonic()
            while game.poll() is None and not entered(Path(home)):
                # Папку сохранения версии зовут по-разному — по ней и видно,
                # та ли собралась. Чужая ещё и не нашла бы свой эталон
                if any((folder.name == NAME) != (edition == "github") for folder in Path(home).iterdir()):
                    return "собралась не та версия: перепутан модуль GameJolt"
                if time.monotonic() - started > SMOKE_WAIT:
                    return f"за {SMOKE_WAIT} с не дошла до меню"
                time.sleep(0.2)
            waited = time.monotonic() - started
            if game.poll() is None:
                time.sleep(SMOKE_STAY)
            for log in Path(home).glob("*/crash*.log"):
                return log.read_text(encoding="utf-8")
            if game.poll() is not None:
                return f"закрылась сама, код {game.poll()}"
        finally:
            if game.poll() is None:
                game.kill()
                game.wait(timeout=10)

    print(f"  запуск: до меню за {waited:.1f} с, не упала")
    return None


def archive(place, edition):
    """Сложить приложение в архив — так его и скачают"""
    RELEASE.mkdir(parents=True, exist_ok=True)
    suffix = "" if edition == "github" else f"-{edition}"
    target = RELEASE / f"SeaBattle-{version()}-{system()}{suffix}"

    if sys.platform == "darwin":
        # Своим архиватором Mac: обычный zip теряет ссылки внутри приложения,
        # и оно перестаёт открываться
        target = target.with_name(target.name + ".zip")
        target.unlink(missing_ok=True)
        folder = place.parent / f"{NAME} {version()}"
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir()
        subprocess.run(["ditto", str(place), str(folder / place.name)], check=True)
        (folder / "Как запустить.txt").write_text(MAC_NOTE, encoding="utf-8")
        subprocess.run(["ditto", "-c", "-k", "--keepParent", str(folder), str(target)], check=True)
    elif sys.platform == "win32":
        target = Path(shutil.make_archive(str(target), "zip", place.parent, place.name))
    else:  # zip забыл бы, что программу разрешено запускать
        target = target.with_name(target.name + ".tar.gz")
        with tarfile.open(target, "w:gz") as file:
            file.add(place, place.name)

    return target


def compiler():
    """Где Inno Setup 7; None — не установлен"""
    places = [os.environ.get("ISCC"), shutil.which("ISCC")]
    places += [Path(os.environ[root], "Inno Setup 7", "ISCC.exe")
               for root in ("ProgramFiles", "ProgramFiles(x86)") if root in os.environ]
    if "LOCALAPPDATA" in os.environ:
        places.append(Path(os.environ["LOCALAPPDATA"], "Programs", "Inno Setup 7", "ISCC.exe"))
    return next((place for place in places if place and Path(place).is_file()), None)


def installer(place):
    """Собрать установщик для Windows; None — нечем"""
    tool = compiler()
    if tool is None:
        return None

    name = f"SeaBattle-{version()}-windows-setup"
    subprocess.run([str(tool), "/Qp", f"/DVersion={version()}", f"/DGame={place.resolve()}",
                    f"/DOutput={RELEASE.resolve()}", f"/DName={name}",
                    str(Path(__file__).with_name("installer") / "setup.iss")], check=True)
    return RELEASE / f"{name}.exe"


def megabytes(path):
    files = [path] if path.is_file() else [f for f in path.rglob("*") if f.is_file() and not f.is_symlink()]
    return sum(f.stat().st_size for f in files) / 2 ** 20


def main():
    edition = sys.argv[1] if len(sys.argv) > 1 else ""
    if edition not in ("github", "gamejolt"):
        print(__doc__)
        return 1

    place = pack(edition)
    print(f"сборка {edition} {version()}, {system()}: {megabytes(place):.0f} МБ в {place}")

    trouble = smoke(place, edition)
    if trouble:
        print(f"\n  ОШИБКА: собранная игра не работает — {trouble}")
        return 1

    target = archive(place, edition)
    print(f"  архив: {target}, {megabytes(target):.0f} МБ")

    # Версию для GameJolt ставит его приложение, установщик ей ни к чему
    if sys.platform == "win32" and edition == "github":
        setup = installer(place)
        print(f"  установщик: {setup}, {megabytes(setup):.0f} МБ" if setup
              else "  установщик не собран: нет Inno Setup 7")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
