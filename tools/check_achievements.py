"""Достижение за режим даётся за сыгранную партию, а не за заход в него.

Три исхода: вышли с расстановки, вышли из боя, доиграли до конца. Флаг
finished у PlayWithBot должен подняться только в третьем.
"""
import sys

from harness import report, resize, set_events, start

import pygame

from data.python import play
from data.python.achievements import on_recount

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

    game = holder["self"]
    if plan[0] == "партия доиграна" and not game.battle.hits_by_player:
        state = game.battle
        keep = tuple(state.ship_cells_bot[0][-1])
        state.open_cell_player.extend(tuple(cell) for ship in state.ship_cells_bot
                                      for cell in ship if tuple(cell) != keep)
        del state.ship_cells_bot[1:]
        state.hits_by_player = 19
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=game.layout_bot.cell_rect(*keep).center)]

    if game.over_at is not None:
        game.skipped = True  # паузу после выстрела проверяют отдельно
    elif game.battle.hits_by_player == 20:
        raise AssertionError("решающий выстрел не завершил бой")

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

# Экран завершения не запускаем; трофей должен прийти при записи итога.
recounted = []
on_recount(recounted.append)


class Ended:
    """Заглушка экрана завершения; бой спрашивает у неё, куда идти дальше"""

    outcome = None

    def __init__(self, *args, **values):
        pass


play.GameOver = Ended

#: Достижение за дошедшую до конца партию с ботом
TROPHY = 36

problems = []
for outcome, expected in (("выход с расстановки", False),
                          ("выход из боя", False),
                          ("партия доиграна", True)):
    plan[0], frame[0] = outcome, 0
    holder.clear()
    recounted.clear()
    resize(1366)

    game = Probe(canvas, 200, path, 300, 3, True, None, "Игрок", trophy=TROPHY)
    ok = game.finished == expected and recounted == ([TROPHY] if expected else [])

    print(f"  {outcome}: партия доиграна = {game.finished}, пересчёт "
          f"получил {recounted}, ждали {expected} — {'верно' if ok else 'НЕВЕРНО'}")
    if not ok:
        problems.append(outcome)

sys.exit(report("достижения за режим", problems))
