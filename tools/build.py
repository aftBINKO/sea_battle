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

#: Что не нужно ни в одной сборке
SKIP = {".git", ".idea", ".venv", "output", "tools", "__pycache__",
        ".gj-credentials", ".gj-key"}

#: Что берёт только сборка для GameJolt: модуль, свой пакет сохранений и
#: картинки достижений, которых нет в наборе для GitHub
GAMEJOLT_ONLY = {Path("data/python/gamejolt.py"), Path("data/packages/files_gamejolt.zip")} | {
    Path(f"data/img/achievement_{number}.png") for number in range(31, 38)}

#: А это — только сборка для GitHub
GITHUB_ONLY = {Path("data/packages/files_github.zip")}


def build(platform, destination):
    """Разложить файлы сборки; вернуть, сколько скопировано"""
    only_theirs = GITHUB_ONLY if platform == "gamejolt" else GAMEJOLT_ONLY
    shutil.rmtree(destination, ignore_errors=True)

    copied = 0
    for source in Path(".").rglob("*"):
        if any(part in SKIP for part in source.parts) or not source.is_file():
            continue
        if source in only_theirs:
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

    return 0


if __name__ == "__main__":
    sys.exit(main())
