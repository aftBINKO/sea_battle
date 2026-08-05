"""Снимок экранов статистики и обучения: печатает хеш холста по ширинам.

Нужен, чтобы сверять отрисовку до и после правки: экран крутится заданное
число кадров, затем с холста снимается контрольная сумма.
"""
import hashlib
import sys

from harness import Done, patch_events, resize, start

import pygame

path, canvas = start({"XP": 4200, "games": 30, "victories": 18, "defeats": 12,
                      "mission": "5"})

frame = [0]
FRAMES = 3


def events():
    frame[0] += 1
    if frame[0] > FRAMES:
        raise Done
    return []


patch_events(events)

from data.python.menu import Statistic, Instruction

for name, make in (("статистика", Statistic), ("обучение", Instruction)):
    for width in (1024, 1366, 2048):
        resize(width)
        frame[0] = 0
        try:
            make(canvas, 200, path).menu()
        except (Done, SystemExit):
            pass

        view = canvas.subsurface((0, 0, width, 768))
        digest = hashlib.sha256(pygame.image.tobytes(view, "RGB")).hexdigest()[:16]
        print(f"  {name:11} {width}: {digest}")
