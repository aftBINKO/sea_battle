"""Достижение за режим даётся за сыгранную партию, а не за заход в него.

Три исхода: вышли с расстановки, вышли из боя, доиграли до конца. Флаг
finished у PlayWithBot должен подняться только в третьем.
"""
import sys

from harness import report, resize, set_events, start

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


def events():
    """Пока идёт расстановка — её события, дальше — события боя.

    Оба экрана крутит общий каркас, то есть источник событий у них один и
    тот же; развилка по тому, дошли ли уже до боя. Раньше бою события
    подменялись отдельно, через его собственный модуль, — после перевода
    боя на каркас он стал получать события расстановки и не закрывался.
    """
    return battle_events() if "self" in holder else place_events()


set_events(events, "custom_map", "play")

#: Экран завершения не запускаем, но записываем, с каким трофеем его звали:
#: достижение за режим выдаёт теперь он, а не главный цикл после закрытия
opened = []


class Ended:
    """Заглушка экрана завершения; бой спрашивает у неё, куда идти дальше"""

    outcome = None

    def __init__(self, *args, **values):
        opened.append(values.get("trophy"))


play.GameOver = Ended

#: Достижение за дошедшую до конца партию с ботом
TROPHY = 36

problems = []
for outcome, expected in (("выход с расстановки", False),
                          ("выход из боя", False),
                          ("партия доиграна", True)):
    plan[0], frame[0] = outcome, 0
    holder.clear()
    opened.clear()
    resize(1366)

    game = Probe(canvas, 200, path, 300, 3, True, None, "Игрок", trophy=TROPHY)
    ok = game.finished == expected and opened == ([TROPHY] if expected else [])

    print(f"  {outcome}: партия доиграна = {game.finished}, экран завершения "
          f"получил {opened}, ждали {expected} — {'верно' if ok else 'НЕВЕРНО'}")
    if not ok:
        problems.append(outcome)

sys.exit(report("достижения за режим", problems))
