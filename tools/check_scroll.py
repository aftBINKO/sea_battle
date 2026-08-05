"""Текст задания долистывается до последней строки на любой ширине.

Крутим колесо до упора и проверяем два свойства: прокрутка дошла до конца
списка строк, и последняя строка при этом лежит внутри окна задания, а не
уехала под приборную панель. Строки переносятся по ширине окна, поэтому на
каждой ширине их число своё.

Раньше проверка искала пиксели последней строки на холсте, сравнивая их с
надписью, положенной на чёрный фон. Работало это лишь потому, что стенд
обрывал кадр между отрисовкой текста и отрисовкой панели: в полном кадре
фон под текстом уже не чёрный.
"""
import sys

from harness import Done, report, resize, start

import pygame

from data.python import play
from data.python import screen as screen_module

path, canvas = start({"mission": "2"})

frame = [0]
WHEEL_DOWN = 5
FRAMES = 200


def events():
    """Крутим колесо вниз, пока экран не упрётся"""
    frame[0] += 1
    if frame[0] > FRAMES:
        raise Done

    return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=WHEEL_DOWN, pos=(10, 10))]


# Цикл заданий крутит общий каркас, поэтому события подменяем и в нём
play.get_events = events
screen_module.get_events = events

holder = {}


class Probe(play.Play):
    """Экран нужен целиком: у него спрашивают, докуда он долистался"""

    def paint(self):
        holder["self"] = self
        super().paint()


problems = []
for width in (1024, 1200, 1366, 1700, 2048):
    resize(width)
    frame[0] = 0

    try:
        Probe(canvas, 200, path).menu()
    except (Done, SystemExit):
        pass

    game = holder["self"]
    # Докуда вообще можно долистать; на широком окне текст влезает целиком
    last = max(0, len(game.wrapped) - game.lines)

    # Где окажется последняя строка при полной прокрутке
    bottom = game.offset + len(game.wrapped) * game.size_text

    bad = []
    if game.row != last:
        bad.append(f"долистали до {game.row} из {last}")
    if bottom > game.window.bottom - play.MISSION_PAD:
        bad.append(f"последняя строка на {bottom}, окно кончается "
                   f"на {game.window.bottom - play.MISSION_PAD}")

    print(f"  ширина {width}: строк {len(game.wrapped)}, влезает {game.lines}, "
          f"долистали до {game.row} — {'; '.join(bad) if bad else 'до конца'}")
    problems.extend(bad)

sys.exit(report("прокрутка задания", problems))
