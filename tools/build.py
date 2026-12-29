"""Собрать игру под платформу.

Версия для GameJolt — эксклюзив платформы: в ней есть ник игрока и свои
достижения. Всё различие держится на одном переключателе — лежит ли рядом
модуль data/python/gamejolt.py. Он же выбирает и пакет эталонных сохранений,
поэтому сборка сводится к тому, чтобы взять или не взять два файла.

    python tools/build.py github     — в output/github
    python tools/build.py gamejolt   — в output/gamejolt
"""
import shutil
import subprocess
import sys
from pathlib import Path

#: Приватный ключ игры. В сборку не едет ни при каких обстоятельствах: там его
#: прочитал бы всякий, кто её скачал, и мог бы писать в хранилище данных игры
#: и в таблицы рекордов. Подписывает запросы прокси — server/README.md.
#: Рядом с игрой ключ нужен только на своей машине, когда проверяешь правки.
KEY = Path(".gj-key")

#: Учётные данные игрока. Их кладёт рядом с игрой лаунчер GameJolt, у каждого
#: игрока свои — в сборку они не идут никогда.
CREDENTIALS = Path(".gj-credentials")

#: Что не нужно ни в одной сборке. `server` — это прокси, он живёт в облаке,
#: а не в игре
SKIP = {".git", ".github", ".idea", ".venv", "output", "tools", "server", "docs", "__pycache__",
        str(CREDENTIALS), str(KEY)}

#: Что берёт только сборка для GameJolt: модуль, свой пакет сохранений и
#: картинки достижений, которых нет в наборе для GitHub
GAMEJOLT_ONLY = {Path("data/python/gamejolt.py"), Path("data/packages/files_gamejolt.zip")} | {
    Path(f"data/img/achievement_{number}.png") for number in range(31, 38)}

#: А это — только сборка для GitHub
GITHUB_ONLY = {Path("data/packages/files_github.zip")}


def takes(source, platform):
    """Берёт ли эта сборка такой файл.

    Отдельной функцией, чтобы спросить можно было не копируя: сборка тянет
    сотню мегабайт, а вопрос «уедет ли ключ в открытую сборку» стоит уметь
    задавать дёшево.
    """
    if any(part in SKIP for part in source.parts):
        return False

    return source not in (GITHUB_ONLY if platform == "gamejolt" else GAMEJOLT_ONLY)


def listed(*options):
    """Файлы игры, какими их знает git"""
    names = subprocess.run(["git", "ls-files", "-z", *options], check=True,
                           capture_output=True).stdout.decode("utf-8")
    return [Path(name) for name in names.split("\0") if name]


def build(platform, destination):
    """Разложить файлы сборки; вернуть, сколько скопировано.

    Берём только то, что есть в git. Раньше брали всё, что лежало в папке, и
    в сборку уезжало случайное: рабочие файлы звукового редактора и чужой
    проект вместе с его историей.
    """
    shutil.rmtree(destination, ignore_errors=True)

    # Новый файл, который забыли добавить в git, пропал бы молча
    for source in listed("--others", "--exclude-standard", "run.py", "data"):
        print(f"  не в git, в сборку не взят: {source.as_posix()}")

    copied = 0
    for source in listed():
        if not source.is_file() or not takes(source, platform):
            continue

        target = destination / source
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        copied += 1

    return copied


def main():
    platform = sys.argv[1] if len(sys.argv) > 1 else ""
    if platform not in ("github", "gamejolt"):
        print(__doc__)
        return 1

    destination = Path("output") / platform
    copied = build(platform, destination)

    print(f"сборка {platform}: {copied} файлов в {destination}")
    for name in sorted(GAMEJOLT_ONLY | GITHUB_ONLY):
        print(f"  {name}: {'взят' if (destination / name).exists() else 'не взят'}")

    # Ключ в сборке — это утечка: его прочитает всякий, кто её скачает
    for name in (KEY, CREDENTIALS):
        if (destination / name).exists():
            print(f"\n  ОШИБКА: {name} попал в сборку — удалите её и почините build.py")
            return 1

    # Без прокси эксклюзивная сборка молча сидит офлайн, и по игре этого не
    # отличить от «нет сети»: скажем прямо здесь
    if platform == "gamejolt":
        if not gamejolt_proxy():
            print("\n  ВНИМАНИЕ: прокси не настроен — PROXY в data/python/gamejolt.py пуст.")
            print("  Такая сборка всегда будет офлайн: подписать запрос ей нечем,")
            print("  а ключ в игру не кладётся нарочно. Как поднять — server/README.md.")

        # Папка пересоздаётся с нуля, и всё, что положили в неё руками, при
        # пересборке пропадает
        print(f"\n  Для проверки входа положите {CREDENTIALS} обратно в {destination}:")
        print("  пересборка стёрла папку целиком.")

    return 0


def gamejolt_proxy():
    """Адрес прокси, прописанный в игре; пустая строка — не настроен.

    Читаем файл, а не импортируем модуль: он при подключении объявляет пакет
    сохранений и колонки базы на всю программу, а сборщику это ни к чему.
    """
    source = Path("data/python/gamejolt.py")
    if not source.is_file():
        return ""

    for line in source.read_text(encoding="utf-8").splitlines():
        if line.startswith("PROXY = "):
            return line.split("=", 1)[1].strip().strip('"\'')

    return ""


if __name__ == "__main__":
    sys.exit(main())
