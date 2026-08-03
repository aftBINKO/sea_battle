"""Текст задания долистывается до последней строки на любой ширине.

Крутим колесо до упора и ищем на экране пиксели последней строки: строки
переносятся по ширине окна, поэтому на каждой ширине она своя.
"""
import os
import sys

from harness import Done, report, resize, start

import pygame
import pygame.surfarray as sa

from data.python import window, play
from data.python.assets import get_font
from data.python.saves import get_values

FONT = os.path.join("data", "fonts", "font_2.ttf")
MISSION_FILE = os.path.join("data", "missions", "mission_2.json")

path, canvas = start({"mission": "2"})
MISSION = get_values(MISSION_FILE, "mission")[0]

frame = [0]
WHEEL_DOWN = 5


def events():
    """Крутим колесо вниз, пока экран не упрётся"""
    frame[0] += 1
    if frame[0] > 200:
        raise Done

    return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=WHEEL_DOWN, pos=(10, 10))]


play.get_events = events


def wrap(text_frame, size):
    """Тот же перенос по ширине, что и на экране"""
    font = get_font(FONT, size)
    limit = text_frame.width - 2 * play.MISSION_PAD
    lines, words, i, running = [], MISSION.split(), 0, True
    while running:
        text = ""
        while True:
            try:
                if "\\n" in words[i]:
                    words[i] = words[i].strip("\\n")
                    break
                if text and font.size(text + words[i])[0] > limit:
                    break
                text, i = text + words[i] + " ", i + 1
            except IndexError:
                running = False
                break
        lines.append(text)

    return lines, font


problems = []
for width in (1024, 1200, 1366, 1700, 2048):
    resize(width)
    frame[0] = 0

    try:
        play.Play(canvas, 200, path).menu()
    except (Done, SystemExit):
        pass

    text_frame = play.mission_window(window.design_size())
    lines, font = wrap(text_frame, 22)
    text = font.render(lines[-1], True, (192, 192, 192))

    # Сравнивать надо с тем, что легло на чёрный фон: сама надпись
    # прозрачная, и её RGB без наложения ни с чем не совпадёт
    flat = pygame.Surface(text.get_size())
    flat.blit(text, (0, 0))
    target = sa.array3d(flat)

    found = False
    for y in range(text_frame.y, text_frame.bottom - text.get_height()):
        area = canvas.subsurface((text_frame.x + play.MISSION_PAD, y, *text.get_size())).copy()
        if (sa.array3d(area) == target).all():
            found = True
            break

    print(f"  ширина {width}: строк {len(lines)}, последняя "
          f"{'видна' if found else 'НЕ ДОЛИСТАЛАСЬ'}")
    if not found:
        problems.append(f"ширина {width}")

sys.exit(report("прокрутка задания", problems))
