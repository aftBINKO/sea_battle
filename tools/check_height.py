"""Экраны собираются на высотах холста, под которые их не верстали.

Вёрстку подбирали руками под 768 и 1080, а подложки под них и нарисованы.
Остальное считается: 1440 даёт нативные 2K вместо растянутого Full HD, 720 —
нативное 1280x720. Берём обе крайние высоты, выше нарисованных и ниже: низкая
опаснее, на ней содержимое, заданное числами, занимает больше места, чем на
той, под которую его подбирали. Подложки берутся от ближайшей нарисованной и
тянутся, вёрстка считается по двум подобранным точкам. Проверяем, что ничего
не падает и кадр не остаётся пустым — точные координаты там иные, и это
нормально.
"""
import os
import sys

from harness import Done, patch_events, report, start

import pygame

from data.python import window
from data.python.saves import set_values

#: Высоты, под которые не верстали, и разрешения, которые их дают
HEIGHTS = ((1440, "2560x1440"), (720, "1280x720"))

path, canvas = start({"XP": 4200, "games": 30, "victories": 18, "defeats": 12,
                      "mission": "5"})

frame = [0]


def events():
    frame[0] += 1
    if frame[0] > 3:
        raise Done
    return []


patch_events(events)

from data.python.achievements import Achievements, Titles
from data.python.menu import Statistic, Instruction
from data.python.play import GameOver, Play
from data.python.settings import Settings, About

SCREENS = (
    ("статистика", lambda: Statistic(canvas, 200, path).menu()),
    ("обучение", lambda: Instruction(canvas, 200, path).menu()),
    ("титры", lambda: About(canvas, 200, os.path.join(path, "config.json")).menu()),
    ("достижения", lambda: Achievements(canvas, 200, path).menu()),
    ("титулы", lambda: Titles(canvas, 200, path).menu()),
    ("настройки", lambda: Settings(canvas, 200, path).menu()),
    ("задания", lambda: Play(canvas, 200, path).menu()),
    ("завершение", lambda: GameOver(canvas, 200, path, True, 14, 300, 3)),
)

problems = []

for HEIGHT, screensize in HEIGHTS:
    # Подменять design_height не нужно: обе высоты обычные, окно такого
    # разрешения само их и получает
    set_values(os.path.join(path, "config.json"),
               {"theme": "day", "screensize": screensize, "screenmode": "fullscreen"})
    canvas, _ = window.create_window(path)

    size = window.design_size()
    print(f"\n=== холст {size[0]}x{size[1]} ===")

    if size[1] != HEIGHT:
        problems.append(f"холст {size[1]}, а не {HEIGHT}")

    for name, make in SCREENS:
        frame[0] = 0
        canvas.fill((0, 0, 0))

        try:
            make()
        except (Done, SystemExit):
            pass
        except Exception as error:
            problems.append(f"{HEIGHT}, {name}: {type(error).__name__}: {error}")
            print(f"  {name}: ПАДЕНИЕ {type(error).__name__}: {error}")
            continue

        # Экран должен занять холст, а не оставить его чёрным: пустой кадр
        # означает, что вёрстка уехала за край.
        view = canvas.subsurface((0, 0, *size))
        filled = pygame.transform.average_color(view)[:3]
        if sum(filled) == 0:
            problems.append(f"{HEIGHT}, {name}: пустой кадр")
            print(f"  {name}: ПУСТОЙ КАДР")
        else:
            print(f"  {name}: рисуется")

        if os.environ.get("SHOT_DIR"):
            pygame.image.save(view, os.path.join(os.environ["SHOT_DIR"],
                                                 f"{name}-{HEIGHT}.png"))

# Ресурсы, которые подбираются по высоте холста, должны находиться на каждой
# высоте. Заставку на 1440 как раз потеряли: имя файла складывалось из высоты,
# а ролика с такой высотой нет.
print()
print("=== ресурсы под каждую высоту ===")
from data.python.menu import nearest_video
from data.python.assets import by_height

# Проверяем все высоты, какие даёт список разрешений, а не только те,
# под которые рисовали: холст теперь равен высоте экрана
from data.python.saves import SCREEN_SIZES

for height in sorted({window.design_height(int(s.split('x')[1])) for s in SCREEN_SIZES}):
    video = os.path.join("data", "video", f"screensaver{nearest_video(height)}.mp4")
    if not os.path.exists(video):
        problems.append(f"высота {height}: нет заставки {video}")
    print(f"  {height}: заставка {os.path.basename(video)} "
          f"{'есть' if os.path.exists(video) else 'НЕ НАЙДЕНА'}")

    for name in ("mat_2", "mat_3", "mat_5"):
        try:
            by_height(name, height)
        except Exception as error:
            problems.append(f"высота {height}: подложка {name} — {error}")
            print(f"  {height}: подложка {name} — НЕ НАЙДЕНА")

sys.exit(report("высоты холста " + " и ".join(str(h) for h, _ in HEIGHTS), problems))
