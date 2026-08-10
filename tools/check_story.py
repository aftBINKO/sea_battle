"""Сюжетная партия возвращает к заданию, а не в главное меню.

Крестик с расстановки и из боя уводит игрока обратно к описанию миссии, и
экран задания при этом один и тот же объект — значит, текст должен остаться
прокрученным туда же, где его бросили. Со сменой миссии, наоборот, прокрутка
начинается заново, а кнопки пересобираются: у 8b режим `text`, кнопок нет.

Заодно проверяем, что настоящий выход из игры остался выходом: раньше уход с
расстановки и закрытие окна бросали один и тот же SystemExit, и закрытое окно
игру не закрывало.
"""
import os
import sys

from harness import Done, report, resize, set_events, start

import pygame

from data.python import custom_map, play  # noqa: F401  (нужен для set_events)
from data.python.saves import set_values

path, canvas = start({"mission": "2"})
resize(1366)

statistic = os.path.join(path, "statistic.json")
problems = []


def escape():
    """Крестиком с экрана уходят сразу"""
    return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="")]


def nothing():
    return []


set_events(nothing, "custom_map", "play")

print("=== место в тексте задания ===")
mission = play.Play(canvas, 200, path)
mission.build()
for _ in range(5):
    mission.scroll(1)

was, anchor = mission.row, mission.anchor
mission.build()  # так экран пересобирается, когда в него возвращаются

print(f"  ушли со строки {was}, вернулись на {mission.row}")
if mission.row != was or mission.anchor != anchor:
    problems.append(f"вернулись на строку {mission.row} вместо {was}")

print()
print("=== смена задания ===")
for number, mode, buttons in (("5", "normal", 1), ("8", "choice", 2), ("8b", "text", 0)):
    set_values(statistic, {"mission": number})
    mission.build()

    found = sum(1 for button in (mission.play, mission.surrender) if button is not None)
    bad = []
    if mission.mode != mode:
        bad.append(f"режим {mission.mode} вместо {mode}")
    if found != buttons:
        bad.append(f"кнопок {found} вместо {buttons}")
    # Смотрим на слово, а не на строку: у короткого задания прокрутка и так
    # упирается в начало, и подмену там было бы не видно
    if mission.anchor != 0:
        bad.append(f"прокрутка осталась на слове {mission.anchor}")
    # Спрайтов ровно столько же: крестик и кнопки нового режима
    if len(mission.sprites) != buttons + 1:
        bad.append(f"спрайтов {len(mission.sprites)} вместо {buttons + 1}")

    print(f"  задание {number}: режим {mission.mode}, кнопок {found}, "
          f"строка {mission.row}, слово {mission.anchor}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)

    for _ in range(4):  # прокручиваем, чтобы следующая смена было что сбрасывать
        mission.scroll(1)

print()
print("=== кнопки на экране завершения ===")

# Прошлая проверка оставила в сохранении 8b, а экран завершения досчитывает
# номер задания: на конце сюжета его не трогают, но здесь мы играем со второго
set_values(statistic, {"mission": "2"})

held = {}
frame = [0]
aim = [None]


class Ending(play.GameOver):
    """Экран завершения нужен целиком: у него спрашивают, куда он ведёт"""

    def paint(self):
        held["self"] = self
        super().paint()


def press():
    """Жмём на кнопку, как только экран нарисовал первый кадр"""
    frame[0] += 1
    if frame[0] > 40:
        raise Done

    if frame[0] == 2 and "self" in held and aim[0] is not None:
        return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=aim[0](held["self"]))]

    return []


set_events(press, "play")

CASES = (
    ("победа, «Продолжить»", True, "2", lambda s: s.again_rect.center, "mission"),
    ("поражение, «Повторить попытку»", False, "2", lambda s: s.again_rect.center, "mission"),
    ("победа, «На главное меню»", True, "2", lambda s: s.in_main_menu.rect.center, None),
    ("ферма: задания нет", None, None, None, None),
)

for name, win, number, spot, expected in CASES:
    frame[0], aim[0] = 0, spot
    held.clear()
    set_values(statistic, {"mission": "2"})

    try:
        Ending(canvas, 200, path, win, 14, 300, 3, mission=number)
    except (Done, SystemExit):
        pass

    over = held["self"]
    bad = []
    if over.outcome != expected:
        bad.append(f"{name}: исход {over.outcome!r} вместо {expected!r}")
    # У партии без задания кнопки возврата быть не должно
    if (over.again is None) != (number is None):
        bad.append(f"{name}: кнопка {over.again!r} при задании {number!r}")
    # И кнопки не налезают друг на друга
    if over.again_rect is not None and over.again_rect.colliderect(over.in_main_menu.rect):
        bad.append(f"{name}: кнопки наезжают друг на друга")

    print(f"  {name}: кнопка {over.again!r}, исход {over.outcome!r}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)

set_events(nothing, "custom_map", "play")

print()
print("=== уход с расстановки ===")
set_events(escape, "custom_map", "play")

game = play.PlayWithBot(canvas, 200, path, 300, 3, True, None, "Андрей")
left = not game.finished and not hasattr(game, "board")

print(f"  крестик на расстановке: партия {'не начата' if left else 'НАЧАЛАСЬ'}, "
      f"доиграна = {game.finished}")
if not left:
    problems.append("уход с расстановки не отменил партию")

# Этот случай последний: terminate() гасит pygame, и дальше стенду делать нечего
print()
print("=== закрытие окна ===")
set_events(lambda: [pygame.event.Event(pygame.QUIT)], "custom_map", "play")

closed = False
try:
    play.PlayWithBot(canvas, 200, path, 300, 3, True, None, "Андрей")
except SystemExit:
    closed = True

print(f"  окно закрыли во время расстановки: "
      f"{'игра вышла' if closed else 'ИГРА ПРОДОЛЖИЛАСЬ'}")
if not closed:
    problems.append("закрытое окно не закрыло игру")

sys.exit(report("возврат к заданию", problems))
