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

from harness import Done, report, resize, set_events, start

import pygame

from data.python import play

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


set_events(events, "play")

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
    if bottom > game.window.bottom - game.pad:
        bad.append(f"последняя строка на {bottom}, окно кончается "
                   f"на {game.window.bottom - game.pad}")

    print(f"  ширина {width}: строк {len(game.wrapped)}, влезает {game.lines}, "
          f"долистали до {game.row} — {'; '.join(bad) if bad else 'до конца'}")
    problems.extend(bad)

# Прочитанное место переживает изменение размера окна. Номером строки его не
# удержать: другая ширина переносит текст иначе, и прокрутка уносилась к
# началу. Держим слово, на котором стоит верхняя строка, — и здесь же следим,
# чтобы оно не отползало от растягивания туда-сюда.
print()
print("=== место чтения переживает изменение размера ===")

resize(1366)
frame[0] = 0
try:
    Probe(canvas, 200, path).menu()
except (Done, SystemExit):
    pass

game = holder["self"]
for _ in range(len(game.wrapped)):
    game.scroll(-1)
for _ in range(5):
    game.scroll(1)

anchor = game.anchor
words = game.wrapped[game.row]

for width in (2048, 1024, 1700, 1366):
    resize(width)
    game.size = play.design_size()
    game.build()

    where = "" if game.anchor == anchor else f"якорь {game.anchor} вместо {anchor}"
    print(f"  ширина {width}: строка {game.row}, якорь {game.anchor} "
          f"{'— ' + where if where else '— на месте'}")
    if where:
        problems.append(where)

if game.wrapped[game.row] != words:
    problems.append(f"вернулись к 1366, а строка другая: {game.wrapped[game.row]!r}")
print(f"  вернулись к 1366: {game.wrapped[game.row][:40]!r}")

# Полоса прокрутки: стрелки, жёлоб и ползунок. Заодно считаем щелчки — по
# ним игрок и понимает, что нажатие дошло; на упоре щёлкать не за что.
print()
print("=== полоса прокрутки ===")

resize(1366)
game.size = play.design_size()
game.build()
game.show_row(0)  # предыдущая проверка оставила прокрутку не в начале

clicks = [0]
game.sound = type("Клик", (), {"play": lambda self: clicks.__setitem__(0, clicks[0] + 1)})()

last = max(0, len(game.wrapped) - game.lines)


def press(pos, button=1, kind=pygame.MOUSEBUTTONDOWN):
    game.handle(pygame.event.Event(kind, button=button, pos=pos))


def expect(what, row, sound=True):
    heard = clicks[0]
    clicks[0] = 0

    bad = []
    if game.row != row:
        bad.append(f"{what}: строка {game.row} вместо {row}")
    if bool(heard) != sound:
        bad.append(f"{what}: щелчков {heard}, ожидали {'один' if sound else 'ни одного'}")

    print(f"  {what}: строка {game.row}, щелчков {heard}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)


if not game.scrollable():
    problems.append("полоса прокрутки не появилась там, где текст не помещается")
else:
    press(game.up.center)
    expect("стрелка вверх в самом начале", 0, sound=False)

    press(game.down.center)
    expect("стрелка вниз", 1)

    press(game.up.center)
    expect("стрелка вверх", 0)

    press((game.track.centerx, game.thumb().bottom + 2))
    expect("жёлоб ниже ползунка", min(game.lines, last))

    press((game.track.centerx, game.thumb().y - 2))
    expect("жёлоб выше ползунка", 0)

    press(game.thumb().center)
    expect("взяли ползунок", 0)

    game.handle(pygame.event.Event(pygame.MOUSEMOTION,
                                   pos=(game.track.centerx, game.track.bottom)))
    expect("потянули ползунок вниз", last, sound=False)

    press(game.thumb().center, kind=pygame.MOUSEBUTTONUP)
    game.handle(pygame.event.Event(pygame.MOUSEMOTION,
                                   pos=(game.track.centerx, game.track.y)))
    expect("отпустили и повели мышь", last, sound=False)

    game.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN, mod=0, unicode=""))
    expect("клавиша вниз в самом конце", last, sound=False)

    game.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP, mod=0, unicode=""))
    expect("клавиша вверх", last - 1)

sys.exit(report("прокрутка задания", problems))
