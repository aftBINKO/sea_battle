"""Собрать игру под платформу.

Версия для GameJolt — эксклюзив платформы: в ней есть ник игрока и свои
достижения. Всё различие держится на одном переключателе — лежит ли рядом
модуль data/python/gamejolt.py. Он же выбирает и пакет эталонных сохранений,
поэтому сборка сводится к тому, чтобы взять или не взять два файла.

    python tools/build.py github     — в output/github
    python tools/build.py gamejolt   — в output/gamejolt
"""
import shutil
import sys
from pathlib import Path

#: Приватный ключ игры. Он подписывает запросы к GameJolt от её имени, и без
#: него эксклюзивная версия всегда сидит офлайн: `sign_in` без ключа в сеть не
#: ходит вовсе. В сборку для GitHub он попасть не должен ни при каких
#: обстоятельствах — там его увидит кто угодно.
KEY = Path(".gj-key")

#: Учётные данные игрока. Их кладёт рядом с игрой лаунчер GameJolt, у каждого
#: игрока свои — в сборку они не идут никогда.
CREDENTIALS = Path(".gj-credentials")

#: Что не нужно ни в одной сборке
SKIP = {".git", ".idea", ".venv", "output", "tools", "__pycache__",
        str(CREDENTIALS)}

#: Что берёт только сборка для GameJolt: модуль, свой пакет сохранений,
#: приватный ключ и картинки достижений, которых нет в наборе для GitHub
GAMEJOLT_ONLY = {Path("data/python/gamejolt.py"), Path("data/packages/files_gamejolt.zip"),
                 KEY} | {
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


def build(platform, destination):
    """Разложить файлы сборки; вернуть, сколько скопировано"""
    shutil.rmtree(destination, ignore_errors=True)

    copied = 0
    for source in Path(".").rglob("*"):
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

    # Без ключа эксклюзивная сборка молча сидит офлайн, и по игре этого не
    # отличить от «нет сети»: скажем прямо здесь
    if platform == "gamejolt" and not (destination / KEY).exists():
        print(f"\n  ВНИМАНИЕ: {KEY} в проекте нет, и сборка уйдёт без него.")
        print("  Такая игра всегда будет офлайн: без ключа запрос к GameJolt")
        print("  не подписать. Положите ключ в корень проекта — он в .gitignore.")

    if platform == "github" and (destination / KEY).exists():
        print(f"\n  ОШИБКА: {KEY} попал в открытую сборку — удалите её и почините build.py")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
