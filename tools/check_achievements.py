"""Достижение за режим даётся за сыгранную партию, а не за заход в него.

Три исхода: вышли с расстановки, вышли из боя, доиграли до конца. Флаг
finished у PlayWithBot должен подняться только в третьем.
"""
import sys

from harness import report, resize, start

import pygame

from data.python import custom_map, play

path, canvas = start()

plan = [None]
frame = [0]
holder = {}


class Probe(play.PlayWithBot):
    """Ход партии теперь у экрана, а не в модуле — берём ссылку на экран"""

    def map_draw(self):
        holder["self"] = self
        super().map_draw()


def escape():
    return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)]


def place_events():
    """На расстановке: пробел раскладывает флот, Enter — в бой"""
    frame[0] += 1
    if plan[0] == "выход с расстановки":
        return escape()

    if frame[0] == 1:
        return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)]

    return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)]


def battle_events():
    if plan[0] == "выход из боя":
        return escape()

    if plan[0] == "партия доиграна" and "self" in holder:
        # все корабли противника потоплены
        holder["self"].battle.hits_by_player = 20

    return []


# Цикл расстановки крутит общий каркас — подменяем события и в нём.
# Бой пока со своим циклом, поэтому каркасу отдаём события расстановки.
from data.python import screen as screen_module

custom_map.get_events = place_events
screen_module.get_events = place_events
play.get_events = battle_events
play.GameOver = lambda *a, **k: None  # экран завершения не запускаем

problems = []
for outcome, expected in (("выход с расстановки", False),
                          ("выход из боя", False),
                          ("партия доиграна", True)):
    plan[0], frame[0] = outcome, 0
    holder.clear()
    resize(1366)

    game = Probe(canvas, 200, path, 300, 3, True, None, "Игрок")
    ok = game.finished == expected

    print(f"  {outcome}: достижение выдаётся = {game.finished}, ждали {expected} — "
          f"{'верно' if ok else 'НЕВЕРНО'}")
    if not ok:
        problems.append(outcome)

sys.exit(report("достижения за режим", problems))
