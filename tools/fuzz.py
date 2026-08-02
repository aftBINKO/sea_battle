"""Случайные клики, клавиши и растягивания по всем экранам подряд.

Ищем не картинку, а падения: необработанные исключения на любом экране.
Сид и число кадров задаются аргументами: `python tools/fuzz.py 3 800`.
"""
import os
import random
import sys
import traceback

from harness import Done, Quit, WIDTHS, make_menu, patch_events, report, resize, start

import pygame

from data.python import main_functions as mf

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 1
FRAMES = int(sys.argv[2]) if len(sys.argv) > 2 else 400

random.seed(SEED)
path, canvas = start({"mission": "5", "XP": 4200, "games": 30,
                      "victories": 18, "defeats": 12})

KEYS = (pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_SPACE, pygame.K_UP, pygame.K_DOWN,
        pygame.K_LEFT, pygame.K_RIGHT, pygame.K_r, pygame.K_BACKSPACE, pygame.K_a)

frame = [0]


def events():
    """Случайный ввод; изредка тянем окно"""
    frame[0] += 1
    if frame[0] > FRAMES:
        raise Done

    if random.random() < 0.08:
        resize(random.choice(WIDTHS))

    out = []
    for _ in range(random.randint(0, 3)):
        roll = random.random()
        position = (random.randrange(mf.design_size()[0]), random.randrange(mf.design_size()[1]))
        if roll < 0.45:
            out.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                          button=random.choice([1, 1, 1, 3, 4, 5]), pos=position))
        elif roll < 0.6:
            out.append(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=position))
        elif roll < 0.75:
            out.append(pygame.event.Event(pygame.MOUSEMOTION, pos=position, rel=(1, 1)))
        else:
            out.append(pygame.event.Event(pygame.KEYDOWN, key=random.choice(KEYS)))

    return out


patch_events(events)

from data.python.achievements import Achievements, Titles
from data.python.custom_map import Customization
from data.python.menu import Statistic, Instruction
from data.python.play import Play, GameOver, PlayWithBot
from data.python import play as play_module
from data.python.settings import Settings, About

play_module.BOT_SHOT_DELAY = 0  # бот стреляет каждый кадр, а не раз в 450 мс

fps = 200
screens = [
    ("меню", lambda: make_menu(canvas, fps, path).menu()),
    ("настройки", lambda: Settings(canvas, fps, path).menu()),
    ("титры", lambda: About(canvas, fps, os.path.join(path, "config.json")).menu()),
    ("достижения", lambda: Achievements(canvas, fps, path).menu()),
    ("титулы", lambda: Titles(canvas, fps, path).menu()),
    ("статистика", lambda: Statistic(canvas, fps, path).menu()),
    ("обучение", lambda: Instruction(canvas, fps, path).menu()),
    ("задания", lambda: Play(canvas, fps, path).menu()),
    ("завершение", lambda: GameOver(canvas, fps, path, True, 14, 300, 3)),
    ("расстановка", lambda: Customization(canvas, fps, path, True).bir()),
    ("бой", lambda: PlayWithBot(canvas, fps, path, 300, 3, True, None, "Игрок")),
]

problems = []
for name, make in screens:
    frame[0] = 0
    resize(1366)
    runs = 0
    try:
        while True:  # экран закрылся от случайного Esc — открываем снова
            make()
            runs += 1
    except (Done, SystemExit, Quit):
        print(f"  {name}: {FRAMES} кадров, экран открывали {runs + 1} раз")
    except Exception as error:
        problems.append(f"{name}: {type(error).__name__}: {error}")
        print(f"  {name}: ПАДЕНИЕ {type(error).__name__}: {error}")
        traceback.print_exc()

sys.exit(report(f"случайный ввод (сид {SEED})", problems))
