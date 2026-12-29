"""Кнопки срабатывают по отпусканию мыши, а щёлкают на нажатии.

Нажатие только заряжает кнопку: игрок слышит ответ сразу, но действие
проходит, когда мышь отпустят там же, где нажали. Увёл её с кнопки — нажатие
взято назад. Так ведут себя кнопки везде, и промах по «Начать новую игру»
перестал быть приговором.

Проверяем каждую кнопку игры на четыре случая: нажатие не действует, но
звучит; отпускание на ней действует и второй раз не звучит; отпускание в
стороне не действует; отпускание без нажатия не действует.

Отдельно — стрелки, которые листают, пока их держат: они остаются на
нажатии, иначе повтору неоткуда было бы начаться. Заодно смотрим, что
отпускание не листает их второй раз.
"""
import json
import os
import random
import sqlite3
import sys

from harness import (Done, click_events, make_menu, report, resize,
                     set_events, start)

import pygame

from data.python import screen as screen_module
from data.python import custom_map as custom_map_module
from data.python import menu as menu_module
from data.python import play as play_module
from data.python import settings as settings_module

path, canvas = start({"mission": "8"})

from data.python.achievements import Achievements, Titles  # noqa: E402
from data.python.settings import About, Settings  # noqa: E402

# Кнопка на карточке титула бывает только у открытого титула: в эталонном
# сохранении не открыт ни один, и проверять было бы нечего
with sqlite3.connect(os.path.join(path, "achievements.sqlite")) as con:
    con.execute("""UPDATE titles SET completed = 1 WHERE id = 1""")

resize(1366, 768)

problems = []

#: Куда уводят мышь, чтобы взять нажатие назад: верхний левый угол пуст на
#: всех экранах — крестик стоит в правом
AWAY = (5, 5)

# Звуки считаем и по пути к файлу, и по объекту экрана: подтверждения играют
# через play_sound из модуля, а щелчки — через общий звук каркаса
sounds = []


def counted(_path):
    sounds.append("файл")


for module in (screen_module, settings_module, menu_module,
               custom_map_module, play_module):
    module.play_sound = counted


class Counter:
    """Вместо звука экрана: считает щелчки, а не играет их"""

    def play(self):
        sounds.append("щелчок")


def down(spot, button=1):
    """Нажатие в середину места"""
    return click_events(spot, button)[0]


def up(spot, button=1):
    """Отпускание в середине места"""
    return click_events(spot, button)[1]


def caught(make, module, *values):
    """Экран со своим циклом кадра, доведённый до первого кадра.

    Расстановка, задание и завершение крутят цикл прямо в __init__ и наружу
    себя не отдают: перехватываем их на отрисовке.
    """
    held, frames = {}, [0]

    def events():
        frames[0] += 1
        if frames[0] > 2:
            raise Done

        return []

    set_events(events, module)

    class Probe(make):
        def paint(self):
            held["page"] = self
            super().paint()

    try:
        Probe(canvas, 200, path, *values)
    except (Done, SystemExit):
        pass

    return held["page"]


def probe(name, make, aim, acted, feed=None):
    """Четыре случая на одно место: нажатие, отпускание, увод и пустой отпуск"""
    bad = []

    def start_page():
        page = make()
        page.sound = Counter()
        sounds.clear()

        return page, aim(page)

    give = feed if feed is not None else (lambda page, event: page.handle(event))

    # 1. Одного нажатия мало — но щёлкает оно сразу
    page, spot = start_page()
    give(page, down(spot))

    if acted(page):
        bad.append("сработало на нажатии")
    if not sounds:
        bad.append("нажатие не щёлкнуло")

    heard = len(sounds)

    # 2. Отпустили там же — вот теперь сработало, и второй раз не щёлкнуло
    give(page, up(spot))

    if not acted(page):
        bad.append("не сработало на отпускании")
    if len(sounds) > heard:
        bad.append(f"щёлкнуло дважды: {sounds}")

    # 3. Увели мышь с кнопки — нажатие взято назад
    page, spot = start_page()
    give(page, down(spot))
    give(page, up(AWAY))

    if acted(page):
        bad.append("сработало, хотя мышь увели с кнопки")

    # 4. Отпускание без нажатия: мышь могли нажать вне окна
    page, spot = start_page()
    give(page, up(spot))

    if acted(page):
        bad.append("сработало от одного отпускания")

    print(f"  {name}: {'; '.join(bad) if bad else 'по отпусканию'}")
    problems.extend(f"{name}: {one}" for one in bad)


print("=== кнопка ждёт отпускания ===")


def settings_page():
    page = Settings(canvas, 200, path)
    page.build()

    return page


def achievements_page():
    page = Achievements(canvas, 200, path)
    page.build()

    return page


def titles_page():
    page = Titles(canvas, 200, path)
    page.build()

    return page


#: Куда ушла ссылка: браузер подменён, но открыть его должны. Список
#: чистится с каждым новым экраном титров — иначе «сработало» осталось бы
#: от прошлого случая и следующий прошёл бы вхолостую
opened = []


def credits_page():
    opened.clear()
    page = About(canvas, 200, os.path.join(path, "config.json"))
    page.build()

    return page


def menu_page():
    frames = [0]

    def events():
        frames[0] += 1
        if frames[0] > 2:
            raise Done

        return []

    set_events(events, "menu")
    page = make_menu(canvas, 200, path)
    try:
        page.menu()
    except (Done, SystemExit):
        pass

    return page


def placing_page():
    """Расстановка с нерасставленным флотом"""
    return caught(custom_map_module.Customization, "custom_map", True)


def placed_page():
    """Расстановка с флотом, разложенным по полю"""
    page = placing_page()
    page.shuffle()
    page.paint()  # «В бой» оживает при отрисовке — по числу расставленных

    return page


def mission_page():
    page = play_module.Play(canvas, 200, path)
    page.build()

    return page


def over_page():
    return caught(play_module.GameOver, "play", False, 7, 0, 3)


# Ссылку открывают в браузере — подменяем его, но следим, что позвали
settings_module.webbrowser.open = lambda *a, **k: opened.append(a)

probe("настройки, «Разработчики»", settings_page,
      lambda page: page.developers, lambda page: page.outcome == "developers")

probe("настройки, раздел", settings_page,
      lambda page: page.tabs[1], lambda page: page.tab == 1)

probe("достижения, «Титулы»", achievements_page,
      lambda page: page.title_page, lambda page: page.outcome == "titles")

probe("достижения, вкладка", achievements_page,
      lambda page: page.tabs[1], lambda page: page.tab == 1)

probe("титулы, кнопка карточки", titles_page,
      lambda page: next(iter(page.apply_buttons)),
      lambda page: page.outcome == "replay")

probe("титры, «Сказать спасибо»", credits_page,
      lambda page: page.thank, lambda page: bool(opened))

probe("меню, кнопка в вырезе", menu_page,
      lambda page: page.frame, lambda page: page.outcome is not None)

probe("расстановка, кубик", placing_page,
      lambda page: page.shuffle_button,
      lambda page: page.placement.placed_count == 10)

probe("расстановка, «Сброс»", placed_page,
      lambda page: page.reset, lambda page: page.placement.placed_count == 0)

probe("расстановка, «В бой»", placed_page,
      lambda page: page.go, lambda page: page.done)

probe("задание, «Играть»", mission_page,
      lambda page: page.play, lambda page: page.done)

probe("завершение, кнопка", over_page,
      lambda page: page.row()[0], lambda page: page.done)

# После боя с ботом вторая кнопка — «Ещё раз»: следующая партия того же
# режима без меню. «На главное меню» уводит в меню, как прежде
rematch = over_page()
rematch.build()
captions = [button.caption for button in rematch.row()]
rematch.press(0, sound=False)
again_outcome = rematch.outcome
home = over_page()
home.build()
home.press(1, sound=False)
print(f"  завершение боя с ботом: кнопки {captions}, «Ещё раз» — {again_outcome!r}, "
      f"«На главное меню» — {home.outcome!r}")
if captions != [play_module.AGAIN_BOT, "На главное меню"] or again_outcome != "again" \
        or home.outcome is not None:
    problems.append(f"завершение боя с ботом: {captions}, {again_outcome!r}, {home.outcome!r}")

# Крестик закрывает не через handle: каркас спрашивает о нём отдельно
closed = []


def feed_close(page, event):
    closed.clear() if event.type == pygame.MOUSEBUTTONDOWN else None
    if page.closes(event):
        closed.append(event)
        page.on_close(event)


probe("крестик экрана", settings_page,
      lambda page: page.close_button, lambda _page: bool(closed),
      feed=feed_close)

# --- то, что осталось на нажатии -------------------------------------------

print()
print("=== стрелки листают нажатием ===")

# Стрелке нажатие и нужно: с него начинается повтор, пока её держат. Зато
# отпускание не должно листать её во второй раз — с ним стрелка шагала бы
# по два значения за клик
steps = []

page = settings_page()
page.tab = 1
page.build()
page.sound = Counter()

volume = page.shown().index("volume")
page.value_volume = was = len(page.values_volume) // 2
arrow = page.arrows["right_volume"]

page.handle(down(arrow))
by_press = page.value_volume
page.handle(up(arrow))

print(f"  настройки, стрелка значения: {was} -> {by_press} на нажатии, "
      f"{page.value_volume} после отпускания")
if by_press != was + 1:
    steps.append(f"стрелка значения не листает нажатием: {was} -> {by_press}")
if page.value_volume != by_press:
    steps.append(f"отпускание листнуло второй раз: {by_press} -> {page.value_volume}")

page = menu_page()
page.sound = Counter()
page.n = was = 0

page.handle(down(page.right_arrow))
by_press = page.n
page.handle(up(page.right_arrow))

print(f"  меню, стрелка карусели: {was} -> {by_press} на нажатии, "
      f"{page.n} после отпускания")
if by_press == was:
    steps.append(f"стрелка карусели не листает нажатием: осталась на {by_press}")
if page.n != by_press:
    steps.append(f"отпускание листнуло карусель второй раз: {by_press} -> {page.n}")

page = credits_page()
page.sound = Counter()
page.show_row(0)

page.handle(down(page.scrollbar.down))
by_press = page.row
page.handle(up(page.scrollbar.down))

print(f"  титры, галочка полосы: 0 -> {by_press} на нажатии, "
      f"{page.row} после отпускания")
if by_press == 0:
    steps.append("галочка полосы не листает нажатием")
if page.row != by_press:
    steps.append(f"отпускание листнуло полосу второй раз: {by_press} -> {page.row}")

problems.extend(steps)

# --- корабль отпускают где угодно ------------------------------------------

print()
print("=== корабль, отпущенный над кнопкой, не липнет к курсору ===")

# Нажатие по кнопке расстановки дальше в корабли не идёт — так было и
# раньше. А вот отпускание идти обязано: им корабль и ставят. Проглоти мы
# его над кнопкой ради «кнопка сработала» — корабль остался бы висеть на
# курсоре, и снять его было бы нечем
game = placing_page()
game.build()

for name, aim_button in (("«Сброс»", lambda: game.reset),
                         ("кубик", lambda: game.shuffle_button),
                         ("«В бой»", lambda: game.go)):
    ship = max(game.placement.ship_group, key=lambda one: one.length)
    was = game.placement.placed_count

    game.handle(down(ship.rect))
    took = ship.hover

    spot = getattr(aim_button(), "rect", aim_button())
    game.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=spot.center,
                                   rel=(0, 0), buttons=(1, 0, 0)))
    game.handle(up(spot))
    game.armed = None

    bad = []
    if not took:
        bad.append("корабль не взялся в руку")
    if ship.hover:
        bad.append("корабль остался висеть на курсоре")
    if game.placement.placed_count != was:
        bad.append(f"кнопка сработала: расставлено {game.placement.placed_count}")

    print(f"  отпустили над {name}: в руке {ship.hover}, расставлено "
          f"{game.placement.placed_count}{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(f"отпустили над {name}: {one}" for one in bad)

# --- боковая кнопка мыши «назад» ---------------------------------------------

# «Назад» на мыши закрывает экран, который закрывается по Esc, — и только: из
# игры она не выводит. Главное меню по Esc не закрывается, а выходит из игры,
# и там кнопка не делает ничего — даже не спрашивает, выходить ли.
#
# Проверяем настоящим путём: кладём нажатие в очередь и отдаём экрану его
# собственный цикл кадра, как в игре.
print()
print("=== боковая кнопка «назад» — только назад ===")

from data.python import window  # noqa: E402

side = []


def queue(*presses):
    """Положить в очередь нажатия так, как их делает игрок"""
    pygame.event.clear()
    for press in presses:
        for event in press:
            pygame.event.post(event)


BACK = [pygame.event.Event(kind, button=pygame.BUTTON_X1, pos=(300, 300))
        for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)]
ESC = [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="")]

# Отпускание боковой кнопки экрану не отдают: удержание стрелки обрывается на
# любом отпускании мыши
queue(BACK)
got = [(event.type, getattr(event, "button", getattr(event, "key", None)))
       for event in window.get_events()]

print(f"  из очереди вышло: {got}")
if got != [(pygame.MOUSEBUTTONDOWN, pygame.BUTTON_X1)]:
    side.append(f"«назад» дало {got}, а ждали одно нажатие — без отпускания")

real, frames = window.get_events, [0]


def counted():
    """Настоящие события, но не дольше двух десятков кадров"""
    frames[0] += 1
    if frames[0] > 20:
        raise Done

    return real()


class Left(Exception):
    """Игра вышла — вместо настоящего выхода, который погасил бы стенд"""


def leave(*_args, **_named):
    raise Left


screen_module.get_events = counted
menu_module.terminate = leave

# Экран настроек закрывается по ней сам
frames[0] = 0
queue(BACK)
try:
    Settings(canvas, 200, path).menu()
    closed = True
except Done:
    closed = False

print(f"  экран настроек по «назад»: {'закрылся' if closed else 'ОСТАЛСЯ ОТКРЫТ'}")
if not closed:
    side.append("экран настроек не закрылся по боковой кнопке «назад»")


def on_menu(*presses):
    """Главное меню с этими нажатиями: вышла ли игра и спрашивает ли выход"""
    frames[0] = 0
    queue(*presses)
    page = make_menu(canvas, 200, path)
    try:
        page.menu()
    except Done:
        return False, page.quitting
    except Left:
        return True, page.quitting

    return False, page.quitting


back_left, back_asks = on_menu(BACK)
back_twice, _asks = on_menu(BACK, BACK)

# Пара для сравнения: тем же путём Esc обязан спросить. Не спроси он — события
# до меню не доходят вовсе, и молчание кнопки ничего бы не значило
esc_left, esc_asks = on_menu(ESC)

print(f"  главное меню, «назад»: {'ВЫШЛИ' if back_left else 'остались'}, "
      f"{'СПРАШИВАЕТ' if back_asks else 'не спрашивает'}; дважды: "
      f"{'ВЫШЛИ' if back_twice else 'остались'}; Esc для сравнения "
      f"{'спрашивает' if esc_asks else 'НЕ СПРАШИВАЕТ'}")

if not esc_asks:
    side.append("Esc на главном меню не спросил о выходе — события до меню не "
                "доходят, проверять «назад» не на чем")
if back_left or back_twice:
    side.append("боковая кнопка «назад» вывела из игры — выходить должен только Esc")
if back_asks:
    side.append("боковая кнопка «назад» спросила о выходе из игры")

screen_module.get_events = real

# Удержание стрелки обрывается на любом отпускании мыши — поэтому отпускание
# обеих боковых кнопок до экрана не доходит. Держим левой стрелку громкости,
# задеваем «вперёд»: листание обязано продолжиться
held_page = Settings(canvas, 200, path)
held_page.tab = 1
held_page.build()
held_page.hold(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                  pos=held_page.arrows["right_volume"].center))

queue([pygame.event.Event(kind, button=pygame.BUTTON_X2, pos=(300, 300))
       for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)])
for event in window.get_events():
    held_page.hold(event)

kept = held_page.held is not None
print(f"  держим стрелку и задеваем «вперёд»: удержание {'живо' if kept else 'СОРВАЛОСЬ'}")
if not kept:
    side.append("нажатие боковой кнопки «вперёд» сорвало удержание стрелки")

problems.extend(side)

# --- прицел с клавиатуры в бою ----------------------------------------------

# Бой был единственным местом, где без мыши не сыграть. Теперь стрелки водят
# прицел по чужому полю, Enter и пробел стреляют — тем же путём, что и мышь.
print()
print("=== прицел с клавиатуры в бою ===")

from data.python.draw import CELL_POINTED  # noqa: E402


class Ended:
    """Экран завершения не запускаем"""
    outcome = None

    def __init__(self, *_args, **_named):
        pass


def key(code):
    return pygame.event.Event(pygame.KEYDOWN, key=code, mod=0, unicode="")


RealGameOver = play_module.GameOver  # строку итога проверяем на настоящем
play_module.GameOver = Ended
play_module.BOT_SHOT_DELAY = 10 ** 9  # бот молчит — стреляем только мы

aim_seen, fight = {}, {}
aiming = []


def footprint(game, spot):
    """Какие пиксели у клетки залиты серым подсветки — считая от её угла.

    Берём с запасом в пиксель на сторону: заливка, вылезшая на сетку, тоже
    отличала бы прицел от мыши
    """
    cell = game.layout_bot.cell_rect(*spot)
    grey = tuple(CELL_POINTED)

    return frozenset((x - cell.x, y - cell.y)
                     for x in range(cell.left - 1, cell.right + 1)
                     for y in range(cell.top - 1, cell.bottom + 1)
                     if tuple(canvas.get_at((x, y)))[:3] == grey)


def colours(game, spot):
    """Цвета внутри клетки"""
    cell = game.layout_bot.cell_rect(*spot).inflate(-2, -2)

    return {tuple(canvas.get_at((x, y)))[:3]
            for x in range(cell.left, cell.right) for y in range(cell.top, cell.bottom)}


def pointer_look(game, spot):
    """Мышь на клетке: её цвета с указателем и без него"""
    cell = next(one for one in game.all_sprites_2 if one.pos == spot)
    lit = colours(game, spot)

    cell.pointed = False
    game.paint()
    bare = colours(game, spot)
    cell.pointed = True
    game.paint()

    return lit, bare


def aim_look(game):
    """Прицел в кадре: серые пиксели клетки и её цвета с прицелом и без"""
    aim = game.aim
    marked, lit = footprint(game, aim), colours(game, aim)

    game.aim = None
    game.paint()
    bare = colours(game, aim)
    game.aim = aim
    game.paint()

    return marked, lit, bare


# Что жмём на каком кадре боя и что после этого смотрим
STEPS = [("первое «вправо»", [key(pygame.K_RIGHT)]),
         ("«вправо»", [key(pygame.K_RIGHT)]),
         ("шесть раз «влево»", [key(pygame.K_LEFT)] * 6),
         ("Enter", [key(pygame.K_RETURN)]),
         ("«вниз»", [key(pygame.K_DOWN)]),
         ("пробел", [key(pygame.K_SPACE)]),
         ("мышь по полю", (7, 7)),
         ("мышь на обстрелянной", (0, 5))]


def battle_events():
    fight["frame"] = fight.get("frame", 0) + 1
    game = fight.get("game")
    if game is None:
        if fight["frame"] == 3:
            return [key(pygame.K_SPACE)]
        if fight["frame"] == 5:
            return [key(pygame.K_RETURN)]
        if fight["frame"] > 40:
            raise Done
        return []

    step = fight.get("step", 0)

    # Прошлый шаг отработал и отрисован — снимаем, что вышло
    if step:
        name = STEPS[step - 1][0]
        aim_seen[name] = (game.aim, list(game.battle.open_cell_player),
                          None if game.aim is None else aim_look(game))
        if name == "мышь по полю":
            aim_seen["мышь"] = footprint(game, (7, 7))
        if name == "мышь на обстрелянной":
            aim_seen["мышь по отметке"] = pointer_look(game, (0, 5))

    if step == len(STEPS):
        raise Done

    fight["step"] = step + 1
    name, events = STEPS[step]
    game.battle.turn = 0  # ход наш — промах иначе отдал бы его боту

    if isinstance(events, tuple):
        spot = game.layout_bot.cell_rect(*events).center
        return [pygame.event.Event(pygame.MOUSEMOTION, pos=spot, rel=(0, 0),
                                   buttons=(0, 0, 0))]

    return events


set_events(battle_events, "custom_map", "play")


class Fight(play_module.PlayWithBot):
    def map_draw(self):
        fight["game"] = self
        super().map_draw()


try:
    Fight(canvas, 200, path, 300, 3, True, None, "Игрок")
except (Done, SystemExit):
    pass

start_cell = play_module.AIM_START
right = (start_cell[0] + 1, start_cell[1])
mouse_grey = aim_seen.pop("мышь", frozenset())
over_mark = aim_seen.pop("мышь по отметке", None)
for name, (aim, shots, look) in aim_seen.items():
    shown = "—" if look is None else f"серых пикселей {len(look[0])}, цветов {len(look[1])}"
    print(f"  {name}: прицел {aim}, выстрелы {shots}, {shown}")
print(f"  под мышью серых пикселей {len(mouse_grey)}")
if over_mark is not None:
    print(f"  мышь на обстрелянной: цветов {len(over_mark[0])}, "
          f"{'клетка изменилась' if over_mark[0] != over_mark[1] else 'клетка как была'}")
if over_mark is None or len(over_mark[0]) < 2 or over_mark[0] == over_mark[1]:
    aiming.append("мышь на обстрелянной клетке не подсвечивает её или закрыла отметку")


def seen(name):
    return aim_seen.get(name, (None, [], None))


# На нетронутой клетке прицел — ровно подсветка мыши: те же пиксели тем же
# серым. На обстрелянной — вуаль: отметка сквозь неё видна, и клетка другая,
# чем без прицела
first = seen("первое «вправо»")[2]
if first is None or not mouse_grey or first[0] != mouse_grey:
    aiming.append(f"прицел залит не так, как клетка под мышью: "
                  f"{0 if first is None else len(first[0])} серых пикселей против "
                  f"{len(mouse_grey)}")
shot = seen("Enter")[2]
if shot is None or len(shot[1]) < 2 or shot[1] == shot[2]:
    aiming.append("на обстрелянной клетке прицела не видно или он закрыл отметку: "
                  f"{None if shot is None else (len(shot[1]), shot[1] == shot[2])}")


if seen("первое «вправо»")[0] != start_cell:
    aiming.append(f"первое нажатие поставило прицел в {seen('первое «вправо»')[0]}, "
                  f"а ждали {start_cell} — встать, а не шагнуть")
if seen("«вправо»")[0] != right:
    aiming.append(f"«вправо» увело прицел в {seen('«вправо»')[0]}, ждали {right}")
if seen("шесть раз «влево»")[0] != (0, start_cell[1]):
    aiming.append(f"шесть раз «влево» — прицел в {seen('шесть раз «влево»')[0]}, "
                  f"а должен упереться в край поля")
# Первой встаёт отметка выстрела, а за ней — кольцо вокруг потопленного,
# если там стоял однопалубный: флот бота случаен, и такое выпадает
if seen("Enter")[1][:1] != [(0, start_cell[1])]:
    aiming.append(f"Enter выстрелил в {seen('Enter')[1]}, а ждали в клетку прицела")
if (0, start_cell[1] + 1) not in seen("пробел")[1]:
    aiming.append(f"пробел не выстрелил в клетку прицела: {seen('пробел')[1]}")
if seen("мышь по полю")[0] is not None:
    aiming.append("мышь двинулась, а клавиатурный прицел остался — подсветки две")

problems.extend(aiming)

print("=== уход из боя переспрашивают ===")

game = fight["game"]
leaving_bad = []
ESC_KEY = key(pygame.K_ESCAPE)
BACK_PRESS = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=screen_module.BACK_BUTTON,
                                pos=(5, 5))


def attempt(how, event):
    """Первое нажатие переспрашивает, второе уводит"""
    game.quitting = 0
    first, asked = game.closes(event), game.quitting
    second = game.closes(event)
    print(f"  {how}: первое {'увело' if first else 'спросило' if asked else 'промолчало'}, "
          f"второе {'увело' if second else 'не увело'}")
    if first or not asked or not second:
        leaving_bad.append(f"{how} посреди партии должен переспросить, а уйти вторым")


game.over_at = None
attempt("Esc", ESC_KEY)
attempt("«назад»", BACK_PRESS)

# Надпись уходит сама — и с ней ожидание второго нажатия
game.quitting = 0
game.closes(ESC_KEY)
game.move_lit(screen_module.AGAIN_WAIT + 1)
if game.quitting or game.closes(ESC_KEY):
    leaving_bad.append("ожидание второго Esc не кончилось за своё время")

# Ни одного выстрела — терять нечего, уходят сразу
shots = game.battle.open_cell_player, game.battle.open_cell_bot
game.battle.open_cell_player, game.battle.open_cell_bot = [], []
game.quitting = 0
if not game.closes(ESC_KEY):
    leaving_bad.append("до первого выстрела Esc переспрашивает — терять ещё нечего")
game.battle.open_cell_player, game.battle.open_cell_bot = shots

# Исход решён — уходить нельзя ничем: пропал бы экран завершения и опыт
game.over_at = pygame.time.get_ticks()
game.quitting = 0
decided = [game.closes(ESC_KEY), game.closes(ESC_KEY), game.closes(BACK_PRESS)]
print(f"  после решающего выстрела: {decided}")
if any(decided):
    leaving_bad.append("после решающего выстрела из боя можно уйти — исход партии пропал бы")
game.over_at = None

problems.extend(leaving_bad)

print("=== прицел помогает ниже «Сложного» ===")

helping_bad = []
SHIFT = pygame.KMOD_LSHIFT


def shift_key(code):
    return pygame.event.Event(pygame.KEYDOWN, key=code, mod=SHIFT, unicode="")


WOUNDED_THREE = [(3, 3), (4, 3)]


def aim_after(level, aim, *events, shots=WOUNDED_THREE, marks=()):
    """Куда встанет прицел после этих нажатий: на этом уровне, с этими
    выстрелами и пометками. На плаву трёхпалубный (3, 3)–(5, 3) и
    двухпалубный (8, 7)–(8, 8); по умолчанию ранен трёхпалубный"""
    game.difficulty = level
    game.battle.ship_cells_bot = [[(3, 3), (4, 3), (5, 3)], [(8, 7), (8, 8)]]
    game.battle.open_cell_player = list(shots)
    game.marks = set(marks)
    game.aim = aim
    game.unpoint()
    path_taken = []
    for event in events:
        game.on_key(event)
        path_taken.append(game.aim)
    return path_taken


TAB, BACK_TAB = key(pygame.K_TAB), shift_key(pygame.K_TAB)
cases = [
    # Лёгкий: только концы линии — (2, 3) и (5, 3). Первый Tab — к ближнему
    # от середины, дальше по кругу, Shift+Tab — назад
    ("лёгкий, Tab ×3 и Shift+Tab", aim_after(2, None, TAB, TAB, TAB, BACK_TAB),
     [(5, 3), (2, 3), (5, 3), (2, 3)]),
    # Пометка «здесь корабля нет» — клетка решена, Tab её обходит
    ("лёгкий, конец линии помечен", aim_after(2, None, TAB, TAB, marks=[(5, 3)]),
     [(2, 3), (2, 3)]),
    # Одно попадание — четыре стороны
    ("лёгкий, одно попадание", sorted(set(aim_after(2, (8, 9), TAB, TAB, TAB, TAB,
                                                    shots=[(8, 8)]))),
     [(7, 8), (8, 7), (8, 9), (9, 8)]),
    ("лёгкий, раненых нет", aim_after(2, (0, 0), TAB, shots=[(0, 5)]), [(0, 0)]),
    # Нормальный — все клетки вокруг, и по диагонали тоже
    ("нормальный, клеток у раненого", [len(set(aim_after(3, None, *[TAB] * 12)))], [10]),
    ("сложный, Tab", aim_after(4, (0, 0), TAB), [(0, 0)]),
    ("невозможный, Tab", aim_after(5, (0, 0), TAB), [(0, 0)]),
    # Стрелки ниже «Сложного» перешагивают обстрелянные клетки, на нём — нет
    ("нормальный, вправо ×2 через попадания", aim_after(3, (1, 3), *[key(pygame.K_RIGHT)] * 2),
     [(2, 3), (5, 3)]),
    ("сложный, вправо ×2", aim_after(4, (1, 3), *[key(pygame.K_RIGHT)] * 2), [(2, 3), (3, 3)]),
    ("нормальный, вправо — дальше всё обстреляно",
     aim_after(3, (7, 0), key(pygame.K_RIGHT), shots=[(8, 0), (9, 0)]), [(7, 0)]),
    # Shift — до края; ниже «Сложного» — до последней нетронутой
    ("сложный, Shift+вправо", aim_after(4, (0, 0), shift_key(pygame.K_RIGHT),
                                         shots=[(9, 0)]), [(9, 0)]),
    ("нормальный, Shift+вправо", aim_after(3, (0, 0), shift_key(pygame.K_RIGHT),
                                            shots=[(9, 0)]), [(8, 0)]),
    ("Shift+вверх у края", aim_after(4, (4, 0), shift_key(pygame.K_UP)), [(4, 0)]),
]
game.difficulty = 3
for name, got, wanted in cases:
    print(f"  {name}: {got}")
    if got != wanted:
        helping_bad.append(f"{name}: прицел {got}, ждали {wanted}")

rows_by_level = {level: [keys for keys, _what in (setattr(game, "difficulty", level)
                                                  or game.key_help())]
                 for level in (2, 3, 4)}
game.difficulty = 3
tab_rows = {level: "Tab, Shift+Tab" in rows for level, rows in rows_by_level.items()}
print(f"  строка про Tab в подсказке по уровням: {tab_rows}")
if tab_rows != {2: True, 3: True, 4: False}:
    helping_bad.append(f"строка про Tab в подсказке не на тех уровнях: {tab_rows}")

# Две стрелки сразу — прицел по диагонали. Держат ли поперечную, игра
# спрашивает устройства — здесь их заменяет список зажатых
held_now = set()
play_module.key_held = lambda code: code in held_now
UP, DOWN = pygame.K_UP, pygame.K_DOWN
LEFT, RIGHT = pygame.K_LEFT, pygame.K_RIGHT


def chord_run(level, aim, steps, shots=(), stale=False):
    """Прицел после нажатий: каждое — с тем, что в этот миг зажато.
    stale — первая стрелка нажата давно, и диагональ считают с места"""
    game.difficulty = level
    game.battle.ship_cells_bot = [[(3, 3), (4, 3), (5, 3)]]
    game.battle.open_cell_player = list(shots)
    game.marks = set()
    game.aim, game.chord = aim, (None, None, 0)
    landed = []
    for held, event in steps:
        if stale and game.chord[0] is not None:
            game.chord = (game.chord[0], game.chord[1], game.chord[2] - 10 * play_module.CHORD_WAIT)
        held_now.clear()
        held_now.update(held)
        game.on_key(event)
        landed.append(game.aim)
    held_now.clear()
    return landed


def repeat_key(code):
    return pygame.event.Event(pygame.KEYDOWN, key=code, mod=0, unicode="", repeat=True)


# Как на снимке Романа: над прицелом и справа всё обстреляно, свободна клетка
# наискосок. «Вверх» одна успевает улететь через обстрелянные, а «вправо»
# следом возвращает прицел на диагональ от клетки, где он стоял
COLUMN_SHOT = [(5, 4), (5, 3), (5, 2), (6, 5), (7, 5)]
chords = [
    ("нормальный: вверх, затем вправо следом",
     chord_run(3, (5, 5), [({UP}, key(UP)), ({UP, RIGHT}, key(RIGHT))], COLUMN_SHOT),
     [(5, 1), (6, 4)]),
    ("нормальный: вверх давно зажата, вправо",
     chord_run(3, (5, 5), [({UP}, key(UP)), ({UP, RIGHT}, key(RIGHT))], COLUMN_SHOT,
               stale=True),
     [(5, 1), (6, 0)]),
    ("сложный: вправо, затем вниз следом",
     chord_run(4, (0, 0), [({RIGHT}, key(RIGHT)), ({RIGHT, DOWN}, key(DOWN))]),
     [(1, 0), (1, 1)]),
    ("сложный: повтор вправо при зажатой вниз",
     chord_run(4, (2, 2), [({RIGHT, DOWN}, repeat_key(RIGHT))] * 2), [(3, 3), (4, 4)]),
    ("сложный: влево зажата, вправо — не диагональ",
     chord_run(4, (2, 2), [({LEFT, RIGHT}, key(RIGHT))]), [(3, 2)]),
    ("сложный: вниз зажата, Shift+вправо — до угла",
     chord_run(4, (0, 0), [({DOWN}, shift_key(RIGHT))]), [(9, 9)]),
    ("нормальный: наискосок всё обстреляно — стоит",
     chord_run(3, (0, 0), [({DOWN}, key(RIGHT))], [(1, 1), (2, 2), (3, 3), (4, 4), (5, 5),
                                                    (6, 6), (7, 7), (8, 8), (9, 9)]),
     [(0, 0)]),
]
# Пометки протягиванием: правая кнопка с ведением мыши, Backspace с ведением
# прицела. Режим — по первой клетке; обстрелянные пропускаем
def drag(kind, cell, button=pygame.BUTTON_RIGHT, buttons=(0, 0, 1)):
    spot = game.layout_bot.cell_rect(*cell).center
    if kind == pygame.MOUSEMOTION:
        return pygame.event.Event(kind, pos=spot, rel=(0, 0), buttons=buttons)
    return pygame.event.Event(kind, pos=spot, button=button)


DOWN_R, UP_R, MOVE = pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION
game.build()  # бой уже закрыт и клетки отпустил — мыши нужны клетки под ней
game.difficulty, game.marks, game.aim = 4, set(), None
game.battle.open_cell_player = [(2, 0)]


class Clicks:
    """Звук боя, который считает щелчки"""

    def __init__(self):
        self.count = 0

    def play(self):
        self.count += 1


real_sound, game.sound = game.sound, Clicks()
for event in (drag(DOWN_R, (0, 0)), drag(MOVE, (1, 0)), drag(MOVE, (2, 0)),
              drag(MOVE, (3, 0)), drag(UP_R, (3, 0)), drag(MOVE, (4, 0))):
    game.handle(event)
painted = sorted(game.marks)

# Протяжка молчит: щёлкает только первая клетка. Щелчок на каждую сливался в
# треск, стоило провести мышью по всему полю
game.marks, game.sound.count = set(), 0
game.handle(drag(DOWN_R, (0, 9)))
for column in range(1, 10):
    game.handle(drag(MOVE, (column, 9)))
game.handle(drag(UP_R, (9, 9)))
sweep = game.sound.count - 1, len(game.marks)
game.sound = real_sound
game.marks = set(painted)
print(f"  протяжка по всей строке: точек {sweep[1]}, щелчков сверх первого {sweep[0]}")
if sweep != (0, 10):
    helping_bad.append(f"протяжка по строке: щелчков сверх первого {sweep[0]}, точек {sweep[1]}")
for event in (drag(DOWN_R, (1, 0)), drag(MOVE, (0, 0)), drag(UP_R, (0, 0))):
    game.handle(event)
wiped = sorted(game.marks)
# Отпустили за окном: движение без зажатой правой кончает протяжку
for event in (drag(DOWN_R, (5, 5)), drag(MOVE, (6, 5), buttons=(0, 0, 0)), drag(MOVE, (7, 5))):
    game.handle(event)
lost_up = sorted(game.marks)

game.marks, game.aim = set(), (0, 9)
held_now.update({pygame.K_BACKSPACE})
game.on_key(key(pygame.K_BACKSPACE))
game.on_key(key(RIGHT))
held_now.clear()
game.on_key(key(RIGHT))
by_keys = sorted(game.marks)
print(f"  протяжка мышью: {painted}; обратно с помеченной: {wiped}; отпустили за окном: "
      f"{lost_up}; Backspace с прицелом: {by_keys}")
chords += [("протяжка мышью", painted, [(0, 0), (1, 0), (3, 0)]),
           ("протяжка снимает с помеченной", wiped, [(3, 0)]),
           ("протяжка без зажатой кнопки", lost_up, [(3, 0), (5, 5)]),
           ("протяжка Backspace с прицелом", by_keys, [(0, 9), (1, 9)])]

# Ниже «Нормального» игра сама ставит точки по диагоналям от попаданий —
# своим цветом. Снятую игроком не ставит снова; поставленная игроком — его
def shoot_at(cell):
    game.battle.turn = 0
    game.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=game.layout_bot.cell_rect(*cell).center))


def auto_run(level):
    game.difficulty = level
    game.board_bot = [[0] * 10 for _ in range(10)]
    for column in (4, 5, 6):
        game.board_bot[4][column] = 1
    game.battle.ship_cells_bot = [[(4, 4), (5, 4), (6, 4)]]
    game.battle.open_cell_player = []
    game.marks, game.auto_marks, game.unmarked = set(), set(), set()
    game.aim = None
    shoot_at((4, 4))
    return sorted(game.auto_marks)


one_hit = auto_run(2)
game.toggle_mark((3, 3))  # игрок снял игровую точку
game.toggle_mark((6, 3))  # и поставил свою туда, куда игра поставит свою
shoot_at((5, 4))
two_hits = sorted(game.auto_marks), (3, 3) in game.marks, (6, 3) in game.auto_marks

# Цвет: игровая точка синяя и на серой подсветке прицела — её обводит фон
game.aim = (5, 5)
game.over_at = None
game.paint()
dot = game.layout_bot.cell_rect(5, 5).center
radius = max(3, game.cell // 8)
blue = play_module.AUTO_MARK_ON_LIGHT if game.t[0] == (255, 255, 255) \
    else play_module.AUTO_MARK_ON_DARK
painted_dot = tuple(game.screen.get_at(dot))[:3]
halo = tuple(game.screen.get_at((dot[0] + radius + 1, dot[1])))[:3]
game.aim = None
normal_none = auto_run(3)
print(f"  авто-точки, лёгкий: после попадания {one_hit}; после второго {two_hits[0]}, "
      f"снятая вернулась {two_hits[1]}, своя стала игровой {two_hits[2]}; точка {painted_dot}, "
      f"обводка {halo}; нормальный: {normal_none}")
chords += [
    ("авто-точки после попадания", one_hit, [(3, 3), (3, 5), (5, 3), (5, 5)]),
    ("авто-точки после второго, снятая не вернулась, своя осталась своей", two_hits,
     ([(3, 5), (4, 3), (4, 5), (5, 3), (5, 5), (6, 5)], False, False)),
    ("авто-точка своим цветом с обводкой фоном", (painted_dot, halo),
     (tuple(blue), tuple(game.t[0])[:3])),
    ("авто-точек на нормальном нет", normal_none, []),
]
game.marks, game.auto_marks, game.unmarked = set(), set(), set()


# На «Обучении» и «Самом лёгком» точки встают и туда, куда не влезает ни
# один корабль на плаву. Здесь на плаву один двухпалубный, а угол (0, 0)
# зажат промахами (1, 0) и (0, 1) — ему там не лечь
def fit_run(level):
    game.difficulty = level
    game.board_bot = [[0] * 10 for _ in range(10)]
    game.board_bot[9][8] = game.board_bot[9][9] = 1
    game.battle.ship_cells_bot = [[(8, 9), (9, 9)]]
    game.battle.open_cell_player = [(1, 0), (0, 1)]
    game.marks, game.auto_marks, game.unmarked = set(), set(), set()
    game.auto_mark()
    return sorted(game.auto_marks)


fit_easiest, fit_easy = fit_run(1), fit_run(2)
print(f"  нет места кораблю: самый лёгкий {fit_easiest}, лёгкий {fit_easy}")
chords += [("нет места кораблю — точка на самом лёгком", fit_easiest, [(0, 0)]),
           ("нет места кораблю — на лёгком нет", fit_easy, [])]

# Главное — правило не ошибается: на сотнях случайных партий точка игры ни
# разу не встаёт на клетку корабля. Флот — как у бота, выстрелы — наугад,
# кольцо вокруг потопленных — как ставит игра
random_state = random.getstate()
random.seed(14)
wrong, helped = [], 0
for _ in range(400):
    board, ships = play_module.Bot(1, []).result()
    shots = set(random.sample([(x, y) for x in range(10) for y in range(10)],
                              random.randint(20, 80)))
    afloat = []
    for ship in ships:
        if all(tuple(cell) in shots for cell in ship):
            shots |= {(x + dx, y + dy) for x, y in ship for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                      if 0 <= x + dx <= 9 and 0 <= y + dy <= 9}
        else:
            afloat.append(ship)
    game.board_bot, game.battle.ship_cells_bot = board, afloat
    game.battle.open_cell_player = list(shots)
    game.marks, game.auto_marks, game.unmarked = set(), set(), set()
    game.difficulty = 1
    game.auto_mark()
    onto_ship = [cell for cell in game.auto_marks if board[cell[1]][cell[0]] == 1]
    if onto_ship:
        wrong.append(onto_ship)
    shot_set = set(game.battle.open_cell_player)
    diagonal = {(x + dx, y + dy) for x, y in shot_set if board[y][x] == 1
                for dx in (-1, 1) for dy in (-1, 1)}
    helped += bool(game.auto_marks - diagonal)
random.setstate(random_state)
print(f"  400 случайных партий: точка на корабле {len(wrong)} раз, правило о месте "
      f"сработало в {helped}")
chords += [("точка игры на клетке корабля", len(wrong), 0),
           ("правило о месте хоть раз сработало", helped > 0, True)]
game.marks, game.auto_marks, game.unmarked = set(), set(), set()

# Флот под полем: по длинам от длинных, потопленные — в конце своей длины.
# Ряд помещается под полем на любом окне и не шире самого поля
tally = play_module.fleet_tally([4, 3, 2, 2, 1])
places = []
for width, height in ((1024, window.MIN_DESIGN_HEIGHT), (1366, 768), (1920, 1080),
                      (2560, 1080), (2560, 1440)):
    resize(width, height)
    game.size = window.design_size()
    game.build()
    for layout in (game.layout, game.layout_bot):
        rects = [rect for rect, _alive in game.fleet_rects(layout, [4, 3, 3, 2, 2, 2, 1, 1, 1, 1])]
        row = rects[0].unionall(rects[1:])
        places.append(layout.rect.left <= row.left and row.right <= layout.rect.right
                      and row.top > layout.rect.bottom and row.bottom <= game.height)
resize(1366, 768)
game.size = window.design_size()
game.build()
print(f"  флот под полем: {tally}; ряд на месте {sum(places)} из {len(places)}")
chords += [("флот по длинам", tally,
            [[(4, True)], [(3, True), (3, False)], [(2, True), (2, True), (2, False)],
             [(1, True), (1, False), (1, False), (1, False)]]),
           ("ряд флота под полем на всех окнах", all(places), True)]

# Последний выстрел бота обведён — до следующего его выстрела. И рамка, и
# флот под полями — ниже «Сложного», как прочая помощь
game.over_at, game.battle.turn = None, 1
game.last_shot = -10 ** 9
delay, play_module.BOT_SHOT_DELAY = play_module.BOT_SHOT_DELAY, 0
game.battle.hits_by_player = game.battle.hits_by_bot = 0
game.bot_turn()
play_module.BOT_SHOT_DELAY = delay
fired = game.bot_last, game.battle.open_cell_bot[-1] if game.battle.open_cell_bot else None
game.battle.ship_cells_bot = [[(0, 0), (1, 0), (2, 0), (3, 0)]]


def help_seen(level):
    """Видны ли рамка выстрела бота и флот противника на этом уровне"""
    game.difficulty = level
    game.bot_last = (2, 3)
    game.paint()
    cell = game.layout.cell_rect(2, 3)
    frame = tuple(game.screen.get_at((cell.x + 1, cell.centery)))[:3] == tuple(game.t[1])[:3]
    first = game.fleet_rects(game.layout_bot, [4])[0][0]
    row = tuple(game.screen.get_at(first.center))[:3] == tuple(game.t[1])[:3]
    return frame, row


seen_levels = {level: help_seen(level) for level in (2, 3, 4, 5)}
game.difficulty, game.battle.turn = 3, 0
print(f"  бот выстрелил в {fired[1]}, рамка на {fired[0]}; рамка и флот по уровням: {seen_levels}")
chords += [("рамка на последнем выстреле бота", fired[0] is not None and fired[0] == tuple(fired[1]),
            True),
           ("рамка и флот только ниже «Сложного»", seen_levels,
            {2: (True, True), 3: (True, True), 4: (False, False), 5: (False, False)})]

# Потопленный корабль во флоте под полем гаснет переездом, а не разом. С
# выключенными анимациями — сразу
from data.python import draw as draw_module  # noqa: E402

full = [[(0, 0), (1, 0), (2, 0), (3, 0)], [(5, 5)]]
game.battle.ship_cells_bot = list(full)
game.fleet_fill["чужой"] = [draw_module.Glide(1) for _ in custom_map_module.FLEET]
game.move_lit(16)
game.battle.ship_cells_bot = [full[1]]  # четырёхпалубный потоплен
game.move_lit(16)
fading = game.fleet_fill["чужой"][0].at
for _ in range(120):
    game.move_lit(16)
faded = game.fleet_fill["чужой"][0].at
game.battle.ship_cells_bot = list(full)
game.fleet_fill["чужой"][0].snap(1)
draw_module.set_motion(False)
game.battle.ship_cells_bot = [full[1]]
game.move_lit(16)
instant = game.fleet_fill["чужой"][0].at
draw_module.set_motion(True)
print(f"  силуэт потопленного: через кадр {fading:.2f}, через две секунды {faded:.2f}, "
      f"без анимаций сразу {instant:.2f}")
chords += [("силуэт потопленного гаснет переездом",
            (0 < fading < 1, faded == 0, instant == 0), (True, True, True))]

# Поражение: поле держится дольше, и корабли противника проявляются. Победа —
# секунда, как прежде, и проявлять нечего
def held_after(bot_won, waited):
    """Открыт ли уже экран завершения спустя столько мс после решающего"""
    game.finished = False
    game.battle.hits_by_bot = 20 if bot_won else 5
    game.battle.hits_by_player = 5 if bot_won else 20
    game.over_at = pygame.time.get_ticks() - waited
    game.bot_turn()
    return game.finished


pauses = {"поражение 1,5 с": held_after(True, 1500), "поражение 3 с": held_after(True, 3000),
          "победа 1,5 с": held_after(False, 1500)}


def skipped_after(waited, event):
    """Пропустило ли это нажатие паузу после поражения спустя столько мс"""
    game.finished, game.done, game.skipped = False, False, False
    game.battle.hits_by_bot, game.battle.hits_by_player = 20, 5
    game.over_at = pygame.time.get_ticks() - waited
    game.handle(event)
    game.bot_turn()
    return game.finished


CLICK_EVENT = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(5, 5))
pauses.update({"клавиша через 1 с": skipped_after(1000, key(pygame.K_SPACE)),
               "клик через 1 с": skipped_after(1000, CLICK_EVENT),
               "клик через 0,3 с": skipped_after(300, CLICK_EVENT)})
game.skipped = False
game.finished = False
game.reveal.snap(0)
game.battle.hits_by_bot, game.over_at = 20, pygame.time.get_ticks()
game.move_lit(16)
revealing = game.reveal.at
game.reveal.snap(0)
game.battle.hits_by_bot, game.battle.hits_by_player = 5, 20
game.move_lit(16)
won_reveal = game.reveal.at
game.over_at, game.battle.hits_by_bot, game.battle.hits_by_player = None, 0, 0


def reveal_pixels(shown):
    """Цвета внутри ненайденной палубы и подбитой при таком проявлении"""
    game.battle.ship_cells_bot = [[(2, 6), (3, 6)]]
    game.battle.open_cell_player = [(3, 6)]
    game.reveal.snap(shown)
    game.done = False  # проверка паузы выше довела партию до экрана завершения
    game.paint()
    inside = [game.layout_bot.cell_rect(*cell).inflate(-12, -12).topleft
              for cell in ((2, 6), (3, 6))]
    return [tuple(game.screen.get_at(spot))[:3] for spot in inside]


(deck_hidden, hit_hidden), (deck_shown, hit_shown) = reveal_pixels(0), reveal_pixels(1)
game.reveal.snap(0)
covered = deck_shown != deck_hidden, hit_shown == hit_hidden
print(f"  проявление: ненайденная палуба {deck_hidden} -> {deck_shown}, подбитая "
      f"{hit_hidden} -> {hit_shown}")
chords += [("проявление заливает только ненайденные палубы", covered, (True, True))]
print(f"  экран завершения открыт: {pauses}; проявление после поражения через кадр "
      f"{revealing:.2f}, после победы {won_reveal:.2f}")
chords += [("пауза после поражения дольше", pauses,
            {"поражение 1,5 с": False, "поражение 3 с": True, "победа 1,5 с": True,
             "клавиша через 1 с": True, "клик через 1 с": True, "клик через 0,3 с": False}),
           ("корабли противника проявляются только после поражения",
            (0 < revealing, won_reveal), (True, 0))]

# Итог боя: выстрелы — только свои, без кольца вокруг потопленного, — и
# лучшая серия попаданий подряд
game.difficulty = 4
game.board_bot = [[0] * 10 for _ in range(10)]
for column in (4, 5, 6):
    game.board_bot[4][column] = 1
game.battle.ship_cells_bot = [[(4, 4), (5, 4), (6, 4)], [(0, 9)]]
game.battle.open_cell_player = []
game.shots = game.streak = game.best_streak = 0
for cell in ((4, 4), (5, 4), (0, 0), (6, 4)):  # попал, попал, мимо, попал и потопил
    shoot_at(cell)
counted = game.shots, game.best_streak, game.streak, len(game.battle.open_cell_player)
over = RealGameOver.__new__(RealGameOver)
over.summary, over.record = (34, 20, 6), False
summary_line = over.summary_text()
over.summary = (0, 0, 0)
no_shots = over.summary_text()

# Счётчики всех партий — в сохранении; в старом их нет, и с нуля
from data.python.menu import Statistic  # noqa: E402
from data.python.saves import set_statistic  # noqa: E402

counters_path = os.path.join(path, "statistic.json")
with open(counters_path, encoding="utf-8") as source:
    old_save = json.load(source)
old_save.pop("shots", None)
old_save.pop("hits", None)
# Рекорд — тоже: партии выше идут на случайном поле, и их серия оставалась в
# сохранении. Выпадало пять подряд — и рекорд ниже побить было уже нечем
old_save.pop("best_streak", None)
with open(counters_path, "w", encoding="utf-8") as target:
    json.dump(old_save, target)

numbers = Statistic.__new__(Statistic)
numbers.path_statistic = counters_path
numbers.path_achievements = os.path.join(path, "achievements.sqlite")
fresh_accuracy = numbers.rows()
set_statistic(counters_path, 10, key="shots")
set_statistic(counters_path, 4, key="hits")
counted_accuracy = numbers.rows()
print(f"  итог боя: выстрелов {counted[0]} (открыто клеток {counted[3]}), лучшая серия "
      f"{counted[1]}, текущая {counted[2]}; строка «{summary_line}», без выстрелов "
      f"«{no_shots}»; меткость в статистике: старое сохранение "
      f"{[row for row in fresh_accuracy if 'Меткость' in row]}, после "
      f"{[row for row in counted_accuracy if 'Меткость' in row]}")
chords += [("выстрелы и серии в бою", counted[:3], (4, 2, 1)),
           ("строка итога", (summary_line, no_shots),
            ("Выстрелов: 34, меткость 59%, лучшая серия: 6", "")),
           ("меткость в статистике", ("Меткость: —" in fresh_accuracy,
                                      "Меткость: 40%" in counted_accuracy), (True, True))]

# Рекорд серии: хранится за все партии, «новый рекорд!» — когда побит
# прежний. В самой первой партии о рекорде молчим
records = []
for streak in (3, 5, 2):
    finished = caught(RealGameOver, "play", False, 7, 0, 3, None, None, (10, 4, streak))
    records.append((finished.record, finished.summary_text().endswith("новый рекорд!")))
record_row = [row for row in numbers.rows() if row.startswith("Рекорд серии")]
print(f"  рекорд серии по партиям 3, 5, 2: {records}; в статистике {record_row}")
chords += [("рекорд серии", (records, record_row),
            ([(False, False), (True, True), (False, False)], ["Рекорд серии: 5"]))]

play_module.key_held = lambda code: False
game.difficulty = 3
for name, got, wanted in chords:
    print(f"  {name}: {got}")
    if got != wanted:
        helping_bad.append(f"{name}: вышло {got}, ждали {wanted}")

problems.extend(helping_bad)

print("=== расстановка с клавиатуры ===")

placing = []
clicks = []
custom_map_module.play_sound = lambda *_args: clicks.append(1)

page = placing_page()
page.build()  # цикл кадра, уходя, отпустил спрайты — собираем их заново
state = page.placement
for cell in state.cell_group:
    cell.point((-1, -1))  # мышь не над полем — корабль встаёт посередине


def press(code):
    """Клавиша тем же путём, что в цикле кадра: сперва спрашивают, не уход ли"""
    event = key(code)
    if page.closes(event):
        return True

    page.handle(event)
    return False


def hand():
    ship = page.keyed
    return None if ship is None else (ship.length, ship.flip, page.key_cell)


def look(name):
    print(f"  {name}: в руке {hand()}, тень {state.aim} на {len(state.aimed)} кл., "
          f"поставлено {state.placed_count}, щелчков {len(clicks)}")


start_cell = custom_map_module.AIM_START
press(pygame.K_RIGHT)
look("первое «вправо»")
if hand() != (4, False, start_cell) or len(state.aimed) != 4 or state.aim != "пусто":
    placing.append(f"первая стрелка должна взять четырёхпалубный в {start_cell} с жёлтой "
                   f"тенью, а вышло {hand()}, тень {state.aim} на {len(state.aimed)}")

clicks.clear()
for _ in range(9):
    press(pygame.K_RIGHT)
look("девять раз «вправо»")
if hand() != (4, False, (6, start_cell[1])) or len(clicks) != 6 - start_cell[0]:
    placing.append(f"корабль должен упереться в край целиком на поле и молча: {hand()}, "
                   f"щелчков {len(clicks)}")

press(pygame.K_SPACE)
for _ in range(9):
    press(pygame.K_DOWN)
look("пробел и вниз до упора")
if hand() != (4, True, (6, 6)):
    placing.append(f"повёрнутый корабль встал в {hand()}, ждали поперёк в (6, 6)")

for _ in range(3):
    press(pygame.K_TAB)
look("трижды Tab — через однопалубный")
press(pygame.K_TAB)
look("Tab по кругу")
if hand() != (4, True, (6, 6)):
    placing.append(f"Tab по кругу вернул {hand()} — поворот потерялся на однопалубном?")

# Shift+Tab — обратно: к большему, а с четырёхпалубного по кругу к одному
SHIFT_TAB = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB, mod=pygame.KMOD_LSHIFT,
                               unicode="")
lengths = []
for event in (SHIFT_TAB, SHIFT_TAB, key(pygame.K_TAB), SHIFT_TAB, SHIFT_TAB, SHIFT_TAB):
    page.handle(event)
    lengths.append(page.keyed.length)
look("Shift+Tab, Shift+Tab, Tab и трижды Shift+Tab")
print(f"    длины по очереди: {lengths}")
if lengths != [1, 2, 1, 2, 3, 4]:
    placing.append(f"Shift+Tab листает корабли не назад: {lengths}, ждали [1, 2, 1, 2, 3, 4]")

left = press(pygame.K_ESCAPE)
look("Esc")
if left or hand() is not None or state.aimed:
    placing.append("Esc с кораблём на стрелках должен вернуть его в панель, а не увести")
if not press(pygame.K_ESCAPE):
    placing.append("второй Esc, с пустой рукой, с расстановки не увёл")
page.left = False

# Весь флот стрелками — в раскладку, заданную здесь, а не случайную: ниже
# Backspace снимает пятый с конца корабль, и он должен стоять вертикально —
# горизонтальный совпал бы с боком по умолчанию и поломку не показал бы
fleet = [[(0, 0), (1, 0), (2, 0), (3, 0)],
         [(5, 0), (6, 0), (7, 0)], [(0, 2), (0, 3), (0, 4)],
         [(9, 0), (9, 1)], [(2, 2), (3, 2)], [(5, 2), (5, 3)],
         [(7, 2)], [(9, 3)], [(2, 5)], [(4, 6)]]
check = custom_map_module.Placement()
for cells in fleet:
    assert check.free(cells), f"раскладка проверки нарушает правила: {cells}"
    check.occupy(cells)
press(pygame.K_RETURN)
touched = 0
for cells in sorted(fleet, key=len, reverse=True):
    # Длин четыре, и Tab обходит их по кругу — больше четырёх нажатий значит,
    # что такого корабля в панели нет: проверка иначе крутилась бы вечно
    for _ in range(4):
        if page.keyed is None or page.keyed.length == len(cells):
            break
        press(pygame.K_TAB)
    if page.keyed is None or page.keyed.length != len(cells):
        placing.append(f"не взять стрелками корабль длиной {len(cells)}: в руке {hand()}")
        break
    if (len(cells) > 1 and cells[0][0] == cells[1][0]) != page.keyed.flip:
        press(pygame.K_SPACE)
    page.key_move(cells[0], sound=False)

    # Сперва вплотную к уже поставленному, не накрывая его, — Enter должен
    # промолчать. Накрытый корабль Enter поднимает: это проверено ниже
    touching = next(((column, row) for row in range(10) for column in range(10)
                     if page.key_move((column, row), sound=False) is None
                     and not state.free(page.key_cells())
                     and not any(state.board[one_row][one_column]
                                 for one_column, one_row in page.key_cells())), None)
    if touching is not None:
        touched += 1
        before = len(clicks), state.placed_count, page.keyed
        press(pygame.K_RETURN)
        if (len(clicks), state.placed_count, page.keyed) != before:
            placing.append(f"Enter поставил корабль вплотную к соседу в {touching}")
            break
    page.key_move(cells[0], sound=False)

    press(pygame.K_RETURN)
look("весь флот стрелками")
if touched != len(fleet) - 1:
    placing.append(f"Enter вплотную к соседу проверен {touched} раз из {len(fleet) - 1}")
if sorted(map(sorted, state.placed_cells)) != sorted(map(sorted, fleet)):
    placing.append("флот встал не туда, куда его вели стрелками")
if hand() is not None:
    placing.append(f"после десятого корабля в руке остался {hand()}")

# Backspace снимает последний поставленный корабль в руку — там же и тем же
# боком; Enter ставит его обратно
#
# Флот ставили от больших к малым, и последние четыре — однопалубные: у них
# бока нет. Снимаем пять, чтобы в руке оказался двухпалубный, а снятые до
# него однопалубные ушли в панель
last = state.placed_cells[-5]
lifted = (len(last), last[0][0] == last[1][0], last[0])
for _ in range(5):
    press(pygame.K_BACKSPACE)
look("пять раз Backspace")
if hand() != lifted or state.placed_count != 5 or sorted(state.aimed) != sorted(last):
    placing.append(f"Backspace должен был взять в руку {lifted}, а вышло {hand()}, "
                   f"поставлено {state.placed_count}")
press(pygame.K_RETURN)
look("Enter обратно")
if state.placed_count != 6 or sorted(state.placed_cells[-1]) != sorted(last):
    placing.append(f"снятый Backspace корабль не встал обратно: поставлено "
                   f"{state.placed_count}")

# Backspace раз за разом очищает поле до конца: снятый последним корабль в
# руке на поле не остаётся — следующее нажатие уводит в панель и его
for _ in range(state.placed_count):
    press(pygame.K_BACKSPACE)
lifted_all = state.placed_count, hand() is not None
press(pygame.K_BACKSPACE)
print(f"  Backspace до пустого поля: поставлено {lifted_all[0]}, в руке ещё корабль "
      f"{lifted_all[1]}; ещё Backspace — в руке {hand()}, поставлено {state.placed_count}")
if lifted_all != (0, True) or hand() is not None or state.placed_count:
    placing.append("последний снятый корабль остался в руке на поле — поле не опустело")
page.shuffle()  # флот снова полный — дальше с ним идут в бой

closed = []
page.close = lambda: closed.append(1)
press(pygame.K_RETURN)
if not closed:
    placing.append("Enter с расставленным флотом не повёл в бой")

# Мышь: движение корабль на стрелках не трогает, нажатие возвращает в панель
page.build()
page.rebuild_fleet()
press(pygame.K_DOWN)
ship, spot = page.keyed, page.keyed.rect.copy()
page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=page.layout.cell_rect(8, 8).center,
                               rel=(0, 0), buttons=(0, 0, 0)))
grey = sum(tuple(cell.image.get_at((2, 2)))[:3] == tuple(CELL_POINTED)[:3]
           for cell in state.cell_group)
look("мышь двинулась")
if ship.rect != spot or page.keyed is not ship:
    placing.append("движение мыши сдвинуло корабль на стрелках")
if grey:
    placing.append("под мышью серая клетка, хотя говорит тень корабля на стрелках")

window.toggle_fullscreen()
page.build()
look("F11")
if hand() != (4, False, start_cell) or len(state.aimed) != 4:
    placing.append(f"после F11 корабль на стрелках не там: {hand()}")
window.toggle_fullscreen()
page.build()

page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(5, 5)))
page.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(5, 5)))
look("нажали мышью")
if hand() is not None or any(one.hover for one in state.ship_group):
    placing.append("нажатие мыши не вернуло корабль со стрелок в панель")

# Правая кнопка поворачивает корабль в руке, как пробел, — и на мыши, и на
# стрелках. С пустой рукой она не делает ничего: корабль в панели не крутится
def right_click(spot):
    page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=pygame.BUTTON_RIGHT,
                                   pos=spot))
    page.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, button=pygame.BUTTON_RIGHT,
                                   pos=spot))


mouse_ship = page.spare()
right_click(mouse_ship.rect.center)
turned = [one.length for one in state.ship_group if one.flip]
print(f"  правая кнопка по кораблю в панели: повёрнуто {turned}")
if turned:
    placing.append(f"правая кнопка повернула корабли, которых никто не держит: {turned}")

press(pygame.K_DOWN)
right_click((5, 5))
column = {cell[0] for cell in state.aimed}
look("правая кнопка при корабле на стрелках")
if hand() is None or not hand()[1] or len(column) != 1:
    placing.append(f"правая кнопка не повернула корабль на стрелках: {hand()}")
press(pygame.K_ESCAPE)

# Корабль в мышиной руке стрелки не перехватывают, а правая кнопка — крутит
page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=mouse_ship.rect.center))
right_click(mouse_ship.rect.center)
print(f"  правая кнопка при корабле на мыши: поперёк {mouse_ship.flip}, "
      f"в руке {mouse_ship.hover}")
if not mouse_ship.flip or not mouse_ship.hover:
    placing.append("правая кнопка не повернула корабль на мыши или выбила его из руки")
press(pygame.K_RIGHT)
press(pygame.K_RETURN)
look("стрелка при корабле на мыши")
if hand() is not None or not mouse_ship.hover:
    placing.append("стрелка отобрала корабль у мыши")

# Esc с кораблём на мыши возвращает его в панель — как и со стрелок, — а
# уходит с экрана только вторым нажатием. Корабль повёрнут правой кнопкой:
# в панель он ложится тем боком, каким там лежал
home = (mouse_ship.old_x, mouse_ship.old_y)
left = press(pygame.K_ESCAPE)
print(f"  Esc при корабле на мыши: ушли {left}, в руке {mouse_ship.hover}, "
      f"поперёк {mouse_ship.flip}, тень на {len(state.aimed)} кл.")
if left or mouse_ship.hover or mouse_ship.flip or state.aimed \
        or mouse_ship.rect.topleft != home:
    placing.append("Esc при корабле на мыши должен вернуть его в панель, а не увести")
if not press(pygame.K_ESCAPE):
    placing.append("второй Esc, с пустой рукой, с расстановки не увёл")

# Правая кнопка по кораблю на поле поворачивает его вокруг головы, не
# поднимая. Не влезает — стоит и краснеет, молча
page.build()
page.rebuild_fleet()
page.place_fleet(fleet)
clicks.clear()


def ship_at(cells):
    return next(one for one in state.ship_group if one.cells == cells)


two = ship_at([(2, 2), (3, 2)])
second_deck = page.layout.cell_rect(3, 2).center
page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=second_deck, rel=(0, 0),
                               buttons=(0, 0, 0)))
right_click(second_deck)
turned_ok = two.cells == [(2, 2), (2, 3)] and two.flip and state.board[3][2] \
    and not state.board[2][3] and [(2, 2), (2, 3)] in state.placed_cells

# Кликнули по второй палубе — повёрнутый корабль ушёл из-под мыши, и
# обводки на нём быть не должно
if two.pointed:
    placing.append("корабль повернулся из-под мыши, а обводка осталась на нём")
print(f"  правая кнопка по двухпалубному на поле: {two.cells}, поперёк {two.flip}, "
      f"щелчков {len(clicks)}")
if not turned_ok or len(clicks) != 1:
    placing.append(f"корабль на поле не повернулся правой кнопкой: {two.cells}")

four = ship_at([(0, 0), (1, 0), (2, 0), (3, 0)])
clicks.clear()
right_click(four.rect.center)
red = tuple(four.hull().get_at((2, 2)))
print(f"  четырёхпалубный вниз упрётся в соседа: {four.cells}, краснеет {four.refused} мс, "
      f"корпус {red}, щелчков {len(clicks)}")
if four.cells != [(0, 0), (1, 0), (2, 0), (3, 0)] or four.flip or clicks:
    placing.append("корабль повернулся туда, где ему нет места, или щёлкнул")
if not four.refused or red != tuple(custom_map_module.SHIP_CROSSED):
    placing.append("корабль, которому не дали повернуться, не покраснел")
page.move_lit(custom_map_module.REFUSE_FLASH + 1)
if four.refused or four.hull() is not four.image:
    placing.append("корабль, которому не дали повернуться, не вернул свой цвет")

one = ship_at([(7, 2)])
right_click(one.rect.center)
right_click(page.layout.cell_rect(8, 8).center)
print(f"  однопалубный и пустая клетка: {one.cells}, краснеет {one.refused}, "
      f"щелчков {len(clicks)}")
if one.refused or clicks or sorted(map(sorted, state.placed_cells)) != sorted(
        map(sorted, [ship.cells for ship in state.ship_group if ship.installed_map])):
    placing.append("правая кнопка по однопалубному или мимо кораблей что-то сделала")

# С кораблём на стрелках правая кнопка по кораблю на поле крутит тот, по
# которому кликнули, а не корабль в руке. Корабль в руке после этого
# смотрит на поле заново: повёрнутый встал вплотную — тень краснеет
page.build()
page.rebuild_fleet()
# Без двух однопалубных: один берём в руку, а второй, на (2, 5), соседствовал
# бы с рукой и до поворота
page.place_fleet([cells for cells in fleet if cells not in ([(4, 6)], [(2, 5)])])
press(pygame.K_DOWN)
page.key_move((3, 4), sound=False)
in_hand, before = page.keyed, state.aim
two = ship_at([(2, 2), (3, 2)])
right_click(two.rect.center)
print(f"  правая кнопка по кораблю на поле при корабле на стрелках: кликнутый {two.cells}, "
      f"в руке {in_hand.length}-палубный поперёк {in_hand.flip}, тень {before} -> {state.aim}")
if two.cells != [(2, 2), (2, 3)] or page.keyed is not in_hand:
    placing.append("правая кнопка по кораблю на поле повернула не его, а корабль в руке")
if (before, state.aim) != ("пусто", "рядом"):
    placing.append(f"тень корабля в руке не пересчиталась после поворота соседа: "
                   f"{before} -> {state.aim}")
press(pygame.K_ESCAPE)

# Enter, когда корабль на стрелках накрыл ровно один стоящий, поднимает
# стоящий в руку — там же и тем же боком, — а тот, что держали, уходит в
# панель. Накрыл два — не делает ничего
page.build()
page.rebuild_fleet()
page.place_fleet([cells for cells in fleet if cells != [(4, 6)]])
press(pygame.K_DOWN)
single = page.keyed
page.key_move((0, 3), sound=False)  # середина вертикального трёхпалубного
clicks.clear()
press(pygame.K_RETURN)
single_home = (not single.hover and not single.installed_map
               and single.rect.topleft == (single.old_x, single.old_y))
look("Enter поверх трёхпалубного")
if hand() != (3, True, (0, 2)) or state.placed_count != 8 or len(clicks) != 1 \
        or state.aim != "пусто" or sorted(state.aimed) != [(0, 2), (0, 3), (0, 4)]:
    placing.append(f"Enter поверх стоящего корабля не поднял его на его же место: "
                   f"в руке {hand()}, поставлено {state.placed_count}, тень {state.aim}")
if not single_home:
    placing.append("корабль, который держали, не вернулся в панель после подъёма стоящего")

press(pygame.K_RETURN)
look("Enter — поставили обратно")
if [(0, 2), (0, 3), (0, 4)] not in map(sorted, state.placed_cells) \
        or state.placed_count != 9 or hand() != (1, False, (0, 2)):
    placing.append(f"поднятый корабль не встал обратно: поставлено {state.placed_count}, "
                   f"в руке {hand()}")

# Следующий корабль берётся в руку поверх только что поставленного, и второй
# Enter подряд его не поднимает: лишнее нажатие не снимает корабль с поля. Рука
# ушла и вернулась — поднимает
clicks.clear()
press(pygame.K_RETURN)
double = hand(), state.placed_count, len(clicks)
press(pygame.K_DOWN)
press(pygame.K_UP)
press(pygame.K_RETURN)
again = hand(), state.placed_count
print(f"  второй Enter подряд: в руке {double[0]}, поставлено {double[1]}, щелчков {double[2]}; "
      f"рука ушла и вернулась, Enter: в руке {again[0]}, поставлено {again[1]}")
if double != ((1, False, (0, 2)), 9, 0):
    placing.append(f"второй Enter подряд поднял только что поставленный корабль: {double}")
if again != ((3, True, (0, 2)), 8):
    placing.append(f"рука ушла и вернулась, а Enter не поднял корабль под ней: {again}")
press(pygame.K_RETURN)  # обратно: дальше флот тот же

# Четырёхпалубный — лёжа через двухпалубный (2, 2) и стоячий (5, 2)
page.key_move((1, 0), sound=False)
press(pygame.K_RETURN)
page.key_move((2, 2), sound=False)
before = hand(), state.placed_count, sorted(map(sorted, state.placed_cells))
clicks.clear()
press(pygame.K_RETURN)
look("Enter поверх двух кораблей")
if before[0] != (4, False, (2, 2)) \
        or (hand(), state.placed_count, sorted(map(sorted, state.placed_cells))) != before \
        or clicks:
    placing.append(f"Enter поверх двух кораблей что-то сделал: было {before[:2]}, "
                   f"стало {hand()}, {state.placed_count}")
press(pygame.K_ESCAPE)

# Весь флот на поле — стрелки водят рамку по стоящим кораблям, Enter поднимает
# обведённый. Первая стрелка ставит рамку на корабль у мыши, дальше — к соседу
# в ту сторону; в сторону, где никого, рамка стоит молча
page.build()
page.rebuild_fleet()
page.place_fleet(fleet)
mouse_at = page.layout.cell_rect(7, 3).center
for cell in state.cell_group:
    cell.point(mouse_at)


def framed():
    return None if page.picked is None else sorted(page.picked.cells)


clicks.clear()
walk = []
for code in (pygame.K_RIGHT, pygame.K_RIGHT, pygame.K_RIGHT, pygame.K_UP):
    press(code)
    walk.append((pygame.key.name(code), framed(), len(clicks)))
page.paint()
frame_spot = page.picked.drawn()[1]
edge = tuple(page.screen.get_at((frame_spot.x + 1, frame_spot.centery)))[:3]
print(f"  рамка по флоту: {walk}; край рамки {edge}")
if [one[1:] for one in walk] != [([(7, 2)], 1), ([(9, 3)], 2), ([(9, 3)], 2),
                                  ([(9, 0), (9, 1)], 3)]:
    placing.append(f"рамка ходит по стоящим кораблям не так: {walk}")
if edge != tuple(custom_map_module.HIGHLIGHT)[:3]:
    placing.append(f"рамки на корабле не видно: край {edge}")

left = press(pygame.K_ESCAPE)
print(f"  Esc при рамке: ушли {left}, рамка {framed()}")
if left or page.picked is not None:
    placing.append("Esc при рамке должен погасить её, а не увести с экрана")

# Shift со стрелкой ведёт рамку от соседа к соседу до последнего в ту сторону
page.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT, mod=pygame.KMOD_LSHIFT,
                               unicode=""))
far_left = framed()
press(pygame.K_ESCAPE)
print(f"  Shift+влево от корабля у мыши: рамка на {far_left}")
if far_left != [(0, 2), (0, 3), (0, 4)]:
    placing.append(f"Shift+стрелка не довела рамку до последнего корабля: {far_left}")

# Пробел под рамкой поворачивает обведённый корабль на месте, а не
# перемешивает флот. Не влезает — краснеет и стоит
others = sorted(sorted(cells) for cells in state.placed_cells if cells != [(2, 2), (3, 2)])
page.picked = ship_at([(2, 2), (3, 2)])
press(pygame.K_SPACE)
turned = sorted(page.picked.cells) if page.picked is not None else None
kept = sorted(sorted(cells) for cells in state.placed_cells
              if sorted(cells) != [(2, 2), (2, 3)]) == others
press(pygame.K_SPACE)
back = sorted(page.picked.cells) if page.picked is not None else None

# Флот перемешался — четырёхпалубного на месте нет, и проверять отказ не на чем
page.picked = next((one for one in state.ship_group
                    if one.cells == [(0, 0), (1, 0), (2, 0), (3, 0)]), None)
refused = (0, None)
if page.picked is not None:
    press(pygame.K_SPACE)
    refused = page.picked.refused, sorted(page.picked.cells)
page.move_lit(custom_map_module.REFUSE_FLASH + 1)
press(pygame.K_ESCAPE)

# Дальше проверки рамки ждут тот же флот и мышь там же — даже если пробел
# его перемешал
page.rebuild_fleet()
page.place_fleet(fleet)
for cell in state.cell_group:
    cell.point(mouse_at)
print(f"  пробел под рамкой: двухпалубный {turned}, остальной флот на месте {kept}, "
      f"второй пробел — {back}; четырёхпалубный краснеет {refused[0]} мс, клетки {refused[1]}")
if turned != [(2, 2), (2, 3)] or not kept or back != [(2, 2), (3, 2)]:
    placing.append(f"пробел под рамкой не повернул корабль на месте: {turned}, флот цел {kept}, "
                   f"обратно {back}")
if not refused[0] or refused[1] != [(0, 0), (1, 0), (2, 0), (3, 0)]:
    placing.append(f"пробел под рамкой повернул корабль, которому нет места: {refused}")

press(pygame.K_RIGHT)
press(pygame.K_RETURN)
look("рамка и Enter")
if hand() != (1, False, (7, 2)) or state.placed_count != 9 or page.picked is not None:
    placing.append(f"Enter не поднял корабль под рамкой: в руке {hand()}, "
                   f"поставлено {state.placed_count}")
press(pygame.K_RETURN)
if state.placed_count != 10 or hand() is not None:
    placing.append(f"поднятый из-под рамки не встал обратно: {state.placed_count}, {hand()}")

# Без мыши над полем рамка встаёт там, где последний раз была рука: поправил
# трёхпалубный наверху — следующая стрелка обводит его, а не корабль у середины
for cell in state.cell_group:
    cell.point((-1, -1))
press(pygame.K_RIGHT)
press(pygame.K_UP)
fixed = framed()
press(pygame.K_RETURN)
press(pygame.K_RETURN)
press(pygame.K_RIGHT)
print(f"  рамка после правки: правили {fixed}, стрелка обвела {framed()}")
if fixed != [(5, 0), (6, 0), (7, 0)] or framed() != fixed:
    placing.append(f"после правки рамка ушла от поправленного корабля: {fixed} -> {framed()}")


def outlined(ship):
    """Обведён ли корабль на кадре: край его рисунка жёлтый"""
    page.paint()
    spot = ship.drawn()[1]
    return tuple(page.screen.get_at((spot.x + 1, spot.centery)))[:3] \
        == tuple(custom_map_module.HIGHLIGHT)[:3]


# Пока горит рамка, мышь не обводит другой корабль: выделение одно
under_mouse = ship_at([(2, 2), (3, 2)])
page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=under_mouse.rect.center,
                               rel=(0, 0), buttons=(0, 0, 0)))
both = outlined(page.picked), outlined(under_mouse)
press(pygame.K_ESCAPE)
mouse_only = outlined(under_mouse)
print(f"  рамка и мышь на другом корабле: рамка видна {both[0]}, обводка мыши {both[1]}; "
      f"рамку погасили — обводка мыши {mouse_only}")
if both != (True, False) or not mouse_only:
    placing.append(f"рамка и обводка под мышью: {both}, без рамки {mouse_only}")

press(pygame.K_RIGHT)
page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=AWAY))
page.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=AWAY))
by_mouse = page.picked
press(pygame.K_RIGHT)
page.handle(key(pygame.K_TAB))
by_tab = page.picked
press(pygame.K_RIGHT)
page.rebuild_fleet()
page.move_lit(16)
by_reset = page.picked
print(f"  рамку погасили: мышь {by_mouse is None}, Tab {by_tab is None}, "
      f"сброс {by_reset is None}")
if by_mouse is not None or by_tab is not None or by_reset is not None:
    placing.append("рамка осталась после мыши, другой клавиши или сброса")

# Shift со стрелкой ведёт корабль в руке к краю поля — целиком на поле
for cell in state.cell_group:
    cell.point((-1, -1))
press(pygame.K_DOWN)
edges = []
for code in (pygame.K_RIGHT, pygame.K_DOWN, pygame.K_LEFT, pygame.K_UP):
    page.handle(pygame.event.Event(pygame.KEYDOWN, key=code, mod=pygame.KMOD_LSHIFT,
                                   unicode=""))
    edges.append(page.key_cell)
press(pygame.K_ESCAPE)
print(f"  Shift+стрелки с четырёхпалубным: {edges}")
if edges[0][0] != 6 or edges[1][1] != 9 or edges[2][0] != 0 or edges[3][1] != 0:
    placing.append(f"Shift+стрелки не довели корабль до краёв поля: {edges}")

# Сброс стирает флот сразу, а Backspace, пока поле пусто, возвращает его. И
# клавишей R, и кнопкой «Сброс»
page.build()
page.rebuild_fleet()
page.place_fleet(fleet)
whole = sorted(map(sorted, state.placed_cells))
restored = []


def press_reset():
    """Нажать и отпустить «Сброс» мышью"""
    for event in click_events(page.reset):
        page.handle(event)
    page.armed = None


for name, wipe in (("R", lambda: press(pygame.K_r)), ("«Сброс»", press_reset)):
    wipe()
    wiped = state.placed_count
    press(pygame.K_BACKSPACE)
    back = sorted(map(sorted, state.placed_cells)) == whole
    restored.append((name, wiped, state.placed_count, back))
print(f"  сброс и Backspace: {restored}")
for name, wiped, count, back in restored:
    if wiped or count != 10 or not back:
        placing.append(f"{name} и Backspace: стёрто до {wiped}, вернулось {count}, "
                       f"тот же флот {back}")

# Поставили после сброса хоть один корабль — Backspace снимает его, а не
# возвращает стёртое: иначе стёр бы только что поставленное
press(pygame.K_r)
press(pygame.K_DOWN)
press(pygame.K_RETURN)
page.move_lit(16)
press(pygame.K_ESCAPE)  # следующий корабль, взятый на стрелки, — обратно в панель
press(pygame.K_BACKSPACE)
print(f"  сброс, поставили один, Backspace: поставлено {state.placed_count}, "
      f"в руке {hand()}")
if state.placed_count != 0 or hand() is None or hand()[0] != 4:
    placing.append(f"после сброса и одного поставленного Backspace сделал не то: "
                   f"поставлено {state.placed_count}, в руке {hand()}")

# Поле снова пустое — но флот до сброса уже забыт: поставленный корабль
# перечеркнул сброс, и ещё один Backspace ничего не возвращает
press(pygame.K_BACKSPACE)
print(f"  и ещё Backspace: поставлено {state.placed_count}")
if state.placed_count:
    placing.append("Backspace вернул флот, стёртый сбросом, хотя после сброса уже ставили")
press(pygame.K_ESCAPE)

# Кубик отменяется: Backspace сразу после него возвращает прежнюю расстановку
# — и только её, не запуская стирание удержанием. Тронули флот после кубика
# — Backspace снимает корабль, как обычно. С пустого поля отменять нечего
page.rebuild_fleet()
page.place_fleet(fleet[:5])
page.move_lit(16)
manual = page.fleet_now()
press(pygame.K_SPACE)
shuffled_count = state.placed_count
press(pygame.K_BACKSPACE)
undone = state.placed_count, page.fleet_now() == manual, page.wipe_for

# Кубик кладёт флот плотно, и бывает, что ни одному кораблю не повернуться:
# тогда флот не тронут, и Backspace честно отменяет кубик — проверка падала
# так примерно раз из восьми. Бросаем кубик, пока поворот не удастся
for _ in range(50):
    press(pygame.K_SPACE)
    before_turn = page.fleet_now()
    for ship in [one for one in state.ship_group if one.length > 1]:
        page.turn_ship(ship)
        if page.fleet_now() != before_turn:
            break
    if page.fleet_now() != before_turn:
        break
press(pygame.K_BACKSPACE)
touched = state.placed_count
press(pygame.K_ESCAPE)

page.rebuild_fleet()
page.before_reset = None
press(pygame.K_SPACE)
press(pygame.K_BACKSPACE)
from_empty = state.placed_count
press(pygame.K_ESCAPE)
print(f"  кубик и Backspace: после кубика {shuffled_count}, вернулось {undone[0]}, та же "
      f"расстановка {undone[1]}, удержание {undone[2]}; тронули после кубика — "
      f"Backspace оставил {touched}; кубик с пустого поля — {from_empty}")
if shuffled_count != 10 or undone != (5, True, None):
    placing.append(f"Backspace после кубика не вернул прежнюю расстановку: {undone}")
if touched != 9:
    placing.append(f"после кубика флот тронули, а Backspace сделал не то: {touched}")
if from_empty != 9:
    placing.append(f"кубик с пустого поля, Backspace: {from_empty}, ждали снятый корабль")

# Колесо крутит корабль в руке — и на мыши, и на стрелках, а стоящий на поле
# не трогает: прокрутка тачпада вертела бы флот без спроса
page.rebuild_fleet()
page.place_fleet([cells for cells in fleet if cells != [(4, 6)]])


def wheel(spot, button=pygame.BUTTON_WHEELDOWN):
    page.wheeled = None  # каждый зубец здесь — отдельный жест, на Mac тоже
    page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button, pos=spot))
    page.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, button=button, pos=spot))


two = ship_at([(2, 2), (3, 2)])
wheel(two.rect.center)
standing_still = two.cells == [(2, 2), (3, 2)] and not two.flip
page.rebuild_fleet()
press(pygame.K_DOWN)
wheel((5, 5), pygame.BUTTON_WHEELUP)
keyed_turned = page.keyed is not None and page.keyed.flip
press(pygame.K_ESCAPE)
mouse_ship = page.spare()
page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=mouse_ship.rect.center))
wheel(mouse_ship.rect.center)
mouse_turned = mouse_ship.flip and mouse_ship.hover
print(f"  колесо: стоящий на поле не тронут {standing_still}, на стрелках повернулся "
      f"{keyed_turned}, на мыши повернулся {mouse_turned}")
if not (standing_still and keyed_turned and mouse_turned):
    placing.append("колесо не крутит корабль в руке или вертит стоящие на поле")
press(pygame.K_ESCAPE)

# Флот, с которым ушли в бой, в следующей расстановке встаёт на пустое поле
# одним Backspace. Сброс пустого поля его не стирает, испорченный — не берём
page.rebuild_fleet()
page.place_fleet(fleet)
page.close = lambda: None
press(pygame.K_RETURN)  # в бой — флот запоминается

statistic = os.path.join(path, "statistic.json")
page = placing_page()
page.build()
state = page.placement
press(pygame.K_r)  # сброс пустого поля
press(pygame.K_BACKSPACE)
next_battle = sorted(map(sorted, state.placed_cells)) == sorted(map(sorted, fleet))
print(f"  следующая партия, R и Backspace на пустом поле: поставлено {state.placed_count}, "
      f"тот же флот {next_battle}")
if state.placed_count != 10 or not next_battle:
    placing.append("Backspace на пустом поле не вернул флот прошлой партии")

# Флот прошлой партии лежит в том же файле, что и статистика. Экран
# статистики читал файл целиком по порядку и после первого же боя падал:
# «too many values to unpack (expected 8, got 9)»
from data.python.menu import Statistic  # noqa: E402

numbers = Statistic.__new__(Statistic)
numbers.path_statistic = statistic
numbers.path_achievements = os.path.join(path, "achievements.sqlite")
try:
    after_battle = len(numbers.rows())
except ValueError as error:
    after_battle = str(error)
print(f"  статистика после боя, когда в сохранении лежит флот: строк {after_battle}")
if not isinstance(after_battle, int):
    placing.append(f"экран статистики падает после боя: {after_battle}")

# Ctrl+Z — то же, что Backspace, и по месту клавиши: в русской раскладке «я»
CTRL_Z = pygame.event.Event(pygame.KEYDOWN, key=ord("я"), mod=pygame.KMOD_LCTRL,
                            scancode=pygame.KSCAN_Z, unicode="")
page.handle(CTRL_Z)
print(f"  Ctrl+Z: поставлено {state.placed_count}, в руке {hand()}")
if state.placed_count != 9 or hand() is None:
    placing.append(f"Ctrl+Z не снял последний корабль: поставлено {state.placed_count}")
press(pygame.K_ESCAPE)

# R — тоже по месту клавиши: «к» русской раскладки сбрасывает флот, а буква R,
# которую чужая раскладка поставила на другую клавишу, — нет
page.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r, mod=0,
                               scancode=pygame.KSCAN_O, unicode=""))
elsewhere = state.placed_count
page.handle(pygame.event.Event(pygame.KEYDOWN, key=ord("к"), mod=0,
                               scancode=pygame.KSCAN_R, unicode=""))
russian = state.placed_count
print(f"  буква R на чужом месте: поставлено {elsewhere}; «к» на месте R: {russian}")
if elsewhere != 9:
    placing.append("буква R на месте другой клавиши сбросила флот")
if russian != 0:
    placing.append("«к» на месте R, в русской раскладке, флот не сбросила")

# Удержанный Backspace — на геймпаде Y — убирает весь флот, и «Сброс» при этом
# наливается. Стёртым запоминается весь флот, вместе с кораблём, которое сняло
# первое нажатие. Отпустили раньше, подсказка открылась, устройство говорит, что
# кнопку уже не держат, или держат Ctrl+Z — флот стоит
holding = [True]
custom_map_module.key_held = lambda _key: holding[0]
helping = [False]
custom_map_module.help_shown = lambda: helping[0]
HOLD, QUIET = custom_map_module.WIPE_HOLD, custom_map_module.WIPE_QUIET


def refleet():
    page.rebuild_fleet()
    page.place_fleet(fleet)
    page.move_lit(16)


def tint():
    """Цвет «Сброса» у левого края, изнутри рамки: налит ли он"""
    page.paint()
    rect = page.reset.rect
    return tuple(page.screen.get_at((rect.x + 8, rect.centery)))[:3]


refleet()
plain = tint()
press(pygame.K_BACKSPACE)
lifted_first = state.placed_count
page.move_lit(QUIET // 2)
quiet = tint()
page.move_lit(HOLD - QUIET // 2 - 50)
poured = tint()
page.move_lit(60)
wiped = state.placed_count, len(page.before_reset or ())
press(pygame.K_BACKSPACE)
page.move_lit(HOLD * 2)
restored_all = state.placed_count, sorted(map(sorted, state.placed_cells)) == sorted(
    map(sorted, fleet))
print(f"  удержание Backspace: снял до {lifted_first}, «Сброс» {plain} -> {quiet} в начале "
      f"-> {poured} под конец; стёрто до {wiped[0]}, запомнено {wiped[1]}; Backspace вернул "
      f"{restored_all[0]}, тот же флот {restored_all[1]}")
if lifted_first != 9 or wiped != (0, 10):
    placing.append(f"удержанный Backspace не убрал весь флот: снял до {lifted_first}, "
                   f"стёрто до {wiped[0]}, запомнено {wiped[1]}")
if restored_all != (10, True):
    placing.append(f"после удержанного Backspace флот вернулся не весь: {restored_all}")
if quiet != plain or poured == plain:
    placing.append(f"«Сброс» наливается не так: в начале {quiet}, под конец {poured}, "
                   f"без удержания {plain}")

stopped = []
for name, stop in (("отпустили", lambda: page.handle(pygame.event.Event(
        pygame.KEYUP, key=pygame.K_BACKSPACE, mod=0, unicode=""))),
                   ("устройство не держит", lambda: holding.__setitem__(0, False)),
                   ("открыли подсказку", lambda: helping.__setitem__(0, True)),
                   ("Ctrl+Z", None)):
    refleet()
    holding[0], helping[0] = True, False
    if stop is None:
        page.handle(CTRL_Z)
    else:
        press(pygame.K_BACKSPACE)
        page.move_lit(HOLD // 2)
        stop()
    page.move_lit(HOLD * 2)
    stopped.append((name, state.placed_count))
    press(pygame.K_ESCAPE)
holding[0], helping[0] = True, False
print(f"  удержание прервано: {stopped}")
for name, count in stopped:
    if count != 9:
        placing.append(f"удержание Backspace прервано ({name}), а флот стёрт: {count}")

# Испорченный флот в сохранении — не берём: там корабли внахлёст
from data.python.saves import set_values  # noqa: E402

# Длины кораблей те же, а трёхпалубный залез на четырёхпалубный: отсеять
# такой флот может только проверка соседства, а не счёт кораблей
set_values(statistic, {custom_map_module.LAST_FLEET_KEY:
                       [fleet[0], [[3, 0], [4, 0], [5, 0]]] + fleet[2:]})
broken = custom_map_module.last_fleet(statistic)
set_values(statistic, {custom_map_module.LAST_FLEET_KEY: "не флот"})
garbage = custom_map_module.last_fleet(statistic)
print(f"  испорченный флот в сохранении: {broken}, мусор: {garbage}")
if broken is not None or garbage is not None:
    placing.append("из испорченного сохранения флот встал бы на поле")

problems.extend(placing)

print("=== WASD — те же стрелки ===")

wasd = []


def letter(kind, scancode, code):
    """Клавиша, какой её отдаёт SDL: место на клавиатуре и что на ней написано"""
    return pygame.event.Event(kind, key=code, scancode=scancode, mod=0, unicode="")


# Узнаём по месту, а не по букве: в русской раскладке та же клавиша — «ц»
LETTERS = [("W", pygame.KSCAN_W, pygame.K_w, pygame.K_UP),
           ("A", pygame.KSCAN_A, pygame.K_a, pygame.K_LEFT),
           ("S", pygame.KSCAN_S, pygame.K_s, pygame.K_DOWN),
           ("D", pygame.KSCAN_D, pygame.K_d, pygame.K_RIGHT),
           ("Ц на месте W", pygame.KSCAN_W, ord("ц"), pygame.K_UP),
           ("R — не стрелка", pygame.KSCAN_R, pygame.K_r, pygame.K_r),
           ("Enter цифрового блока", pygame.KSCAN_KP_ENTER, pygame.K_KP_ENTER,
            pygame.K_RETURN)]

for name, scancode, code, wanted in LETTERS:
    queue([letter(kind, scancode, code) for kind in (pygame.KEYDOWN, pygame.KEYUP)])
    got = [event.key for event in window.get_events()]
    print(f"  {name}: {[pygame.key.name(one) for one in got]}")
    if got != [wanted, wanted]:
        wasd.append(f"{name} дала {got}, ждали нажатие и отпускание {pygame.key.name(wanted)}")

# Экран слышит D как «вправо»: карусель меню листается, а удержание
# начинается нажатием и кончается отпусканием буквы — как у стрелки
D_KEY = (pygame.KSCAN_D, pygame.K_d)
seen_wasd, frames = {}, [0]


def lettered():
    frames[0] += 1
    if frames[0] == 1:
        queue([letter(pygame.KEYDOWN, *D_KEY)])
    elif frames[0] == 3:
        seen_wasd["держат"] = seen_wasd["меню"].held
        queue([letter(pygame.KEYUP, *D_KEY)])
    elif frames[0] == 5:
        seen_wasd["отпустили"] = seen_wasd["меню"].held
        raise Done

    return real()


class Lettered(menu_module.Menu):
    def paint(self):
        seen_wasd["меню"] = self
        super().paint()


set_events(lettered, "menu")
page = Lettered(canvas, 200, path, "Игрок", offline=True)
try:
    page.menu()
except Done:
    pass

held_key = getattr(seen_wasd.get("держат"), "key", None)
print(f"  D в меню: в вырезе {page.n}, держат {held_key and pygame.key.name(held_key)}, "
      f"после отпускания {seen_wasd.get('отпустили')}")
if page.n != 1:
    wasd.append(f"D не пролистала карусель: в вырезе {page.n}")
if held_key != pygame.K_RIGHT or seen_wasd.get("отпустили") is not None:
    wasd.append("удержание D не начинается или не кончается, как у стрелки")

# Q на главном меню выходит сразу — тоже по месту клавиши, а не по букве.
# На AZERTY буква Q стоит на месте A, и там она — «влево», а не выход
QUITS = [("Q", pygame.K_q, pygame.KSCAN_Q, True),
         ("Й на месте Q", ord("й"), pygame.KSCAN_Q, True),
         ("буква Q на месте A", pygame.K_q, pygame.KSCAN_A, False)]

for name, code, scancode, wanted in QUITS:
    frames[0] = 0

    def pressed(press=letter(pygame.KEYDOWN, scancode, code)):
        frames[0] += 1
        if frames[0] == 1:
            queue([press])
        elif frames[0] > 3:
            raise Done

        return real()

    set_events(pressed, "menu")
    try:
        make_menu(canvas, 200, path).menu()
        quit_game = False
    except Left:
        quit_game = True
    except Done:
        quit_game = False

    print(f"  {name}: {'игра вышла' if quit_game else 'игра осталась'}")
    if quit_game != wanted:
        wasd.append(f"{name}: {'вышла' if quit_game else 'не вышла'} из игры, "
                    f"ждали {'выхода' if wanted else 'что останется'}")

problems.extend(wasd)

print("=== мышь ушла из окна ===")

# Подсветку ведёт движение мыши, а за краем окна его нет: уход из окна
# экранам отдаётся движением мимо всего. С зажатой кнопкой — нет: так тащат
# корабль и ползунок
leave = pygame.event.Event(pygame.WINDOWLEAVE)
queue([leave])
got = [(pygame.event.event_name(event.type), getattr(event, "pos", None))
       for event in window.get_events()]
print(f"  ушла с отпущенной кнопкой: {got}")
if len(got) != 1 or got[0][0] != "MouseMotion" or not (got[0][1][0] < 0 and got[0][1][1] < 0):
    problems.append(f"уход мыши из окна не стал движением за край холста: {got}")

standing_pressed = window.pygame.mouse.get_pressed
window.pygame.mouse.get_pressed = lambda *_args, **_named: (True, False, False)
queue([leave])
got = [pygame.event.event_name(event.type) for event in window.get_events()]
window.pygame.mouse.get_pressed = standing_pressed
print(f"  ушла с зажатой кнопкой: {got}")
if "MouseMotion" in got:
    problems.append("уход мыши из окна с зажатой кнопкой сбил бы перетаскивание")

page = settings_page()
page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=page.developers.rect.center,
                               rel=(0, 0), buttons=(0, 0, 0)))
before = page.developers.hover
queue([leave])
for event in window.get_events():
    page.handle(event)
print(f"  кнопка под мышью: горела {before}, после ухода мыши {page.developers.hover}")
if not before or page.developers.hover:
    problems.append("кнопка осталась подсвеченной, когда мышь ушла из окна")

print("=== задание с выбором — клавиатурой ===")

# Сдача пишет в сохранение ветку сюжета: подменяем запись, иначе проверка
# увела бы общее сохранение на 8b
surrendered = []
standing_statistic = play_module.set_statistic
play_module.set_statistic = lambda _path, value, **_named: surrendered.append(value)
choosing = []


def lit(page):
    """Какая кнопка подсвечена в кадре"""
    page.paint()
    return [button.caption for button in page.choices() if button.hover]


page = mission_page()
page.sound = Counter()
sounds.clear()
print(f"  сначала подсвечена: {lit(page)}")
if lit(page) != ["Играть"]:
    choosing.append(f"сначала должна быть подсвечена «Играть», а подсвечено {lit(page)}")

page.handle(key(pygame.K_BACKSPACE))
if page.done or surrendered:
    choosing.append("Backspace по-прежнему сдаёт миссию")

page.handle(key(pygame.K_RIGHT))
edge = len(sounds)
page.handle(key(pygame.K_LEFT))
print(f"  «влево»: подсвечена {lit(page)}, щелчков у края {edge}, после шага {len(sounds)}")
if lit(page) != ["Сдаться"] or edge or len(sounds) != 1:
    choosing.append(f"«влево» должна перейти на «Сдаться» со щелчком, у края — молча: "
                    f"{lit(page)}, щелчков {edge} и {len(sounds)}")

page.handle(key(pygame.K_RETURN))
print(f"  Enter на «Сдаться»: ушли {page.done}, сдача {surrendered}")
if not page.done or surrendered != ["8b"]:
    choosing.append(f"Enter на «Сдаться» не сдал миссию: ушли {page.done}, {surrendered}")

surrendered.clear()
page = mission_page()
page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=page.surrender.rect.center,
                               rel=(0, 0), buttons=(0, 0, 0)))
mouse_lit = lit(page)
page.handle(key(pygame.K_RIGHT))
page.handle(key(pygame.K_RETURN))
print(f"  мышь на «Сдаться»: подсвечена {mouse_lit}; «вправо» и Enter: ушли {page.done}, "
      f"сдача {surrendered}")
if mouse_lit != ["Сдаться"]:
    choosing.append(f"курсор не пошёл за мышью: подсвечено {mouse_lit}")
if not page.done or surrendered:
    choosing.append("«вправо» и Enter должны были начать миссию, а не сдать её")

play_module.set_statistic = standing_statistic
problems.extend(choosing)

print("=== кнопки с клавиатуры ===")

reach = []

# Достижения: вниз с последней карточки — на «Титульную», Enter жмёт её
page = achievements_page()
page.sound = Counter()
page.handle(key(pygame.K_END))
page.handle(key(pygame.K_DOWN))
page.paint()
on_titles = page.on_button and page.title_page.hover
page.handle(key(pygame.K_DOWN))
stays = page.on_button
page.handle(key(pygame.K_UP))
back = not page.on_button and not page.title_page.hover
page.handle(key(pygame.K_DOWN))
page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=AWAY, rel=(0, 0), buttons=(0, 0, 0)))
mouse_took = not page.on_button
page.handle(key(pygame.K_DOWN))
page.handle(key(pygame.K_RETURN))
print(f"  достижения: на кнопке {on_titles}, ниже стоит {stays}, вверх назад {back}, "
      f"мышь забрала {mouse_took}, Enter -> {page.outcome}")
if not (on_titles and stays and back and mouse_took) or page.outcome != "titles":
    reach.append("до «Титульной» в достижениях не дойти стрелками или Enter её не жмёт")

# Настройки: строки идут по кругу через «Разработчики», а «Применить» —
# только когда есть что применять
page = settings_page()
page.sound = Counter()
rows = [index for index, name in enumerate(page.shown()) if page.adjustable(name)]
for _ in rows:
    page.handle(key(pygame.K_DOWN))
page.paint()
on_developers = page.focus is page.developers and page.developers.hover
unlit = page.caption_colour(page.cursor, page.shown()[page.cursor], (255, 255, 255))
page.handle(key(pygame.K_DOWN))
wrapped = page.focus is None and page.cursor == rows[0]
page.handle(key(pygame.K_UP))
up_to_button = page.focus is page.developers
page.handle(key(pygame.K_UP))
up_to_row = page.focus is None and page.cursor == rows[-1]
print(f"  настройки: после строк — «Разработчики» {on_developers}, строка погасла "
      f"{unlit == (255, 255, 255)}, дальше по кругу {wrapped}, вверх на кнопку "
      f"{up_to_button}, ещё вверх на строку {up_to_row}")
if not (on_developers and wrapped and up_to_button and up_to_row) \
        or unlit != (255, 255, 255):
    reach.append("по кругу настроек «Разработчики» не встают после строк")

page.cursor = rows[0]
page.handle(key(pygame.K_RIGHT))  # правка — «Применить» оживает и встаёт в круг
page.cursor = rows[-1]
page.handle(key(pygame.K_DOWN))
page.handle(key(pygame.K_DOWN))
on_apply = page.focus is page.apply_button
print(f"  настройки с правкой: за «Разработчиками» — «Применить» {on_apply}")
if not on_apply:
    reach.append("с неприменённой правкой «Применить» не встаёт в круг стрелок")

page = settings_page()
page.handle(key(pygame.K_UP))  # с первой строки вверх — на кнопку
page.handle(key(pygame.K_RETURN))
print(f"  настройки: Enter на «Разработчиках» -> {page.outcome}")
if page.outcome != "developers":
    reach.append(f"Enter на «Разработчиках» ведёт в {page.outcome!r}, а не к титрам")

# Титры: стрелки вбок ходят по ссылкам, Enter открывает — а не закрывает
page = credits_page()
page.sound = Counter()
sounds.clear()
page.handle(key(pygame.K_RIGHT))
first = page.lit_link
page.handle(key(pygame.K_LEFT))
edge = len(sounds)
page.handle(key(pygame.K_RIGHT))
page.handle(key(pygame.K_RIGHT))
page.paint()
thank_lit = page.thank.hover and page.lit_link is None
enter_closes = page.closes(key(pygame.K_RETURN))
page.handle(key(pygame.K_RETURN))
print(f"  титры: первая справа — discord {first is page.discord}, щелчков у края "
      f"{edge - 1}, «Спасибо» подсвечена {thank_lit}, Enter закрыл {enter_closes}, "
      f"открыто {[one[0] for one in opened]}")
if first is not page.discord or edge != 1 or not thank_lit or enter_closes \
        or [one[0] for one in opened] != ["https://boosty.to/aftbinko"]:
    reach.append("по ссылкам титров стрелками не пройти или Enter их не открывает")

page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=AWAY, rel=(0, 0), buttons=(0, 0, 0)))
if page.link_focus is not None or not page.closes(key(pygame.K_RETURN)):
    reach.append("без выбранной ссылки Enter в титрах перестал закрывать экран")

problems.extend(reach)

print("=== Shift+Tab — раздел назад ===")

for name, make, count in (("настройки", settings_page, len(Settings.TABS)),
                          ("достижения", achievements_page, None)):
    page = make()
    count = count or len(page.tabs)
    page.handle(SHIFT_TAB)
    back = page.tab
    page.handle(key(pygame.K_TAB))
    ahead = page.tab
    print(f"  {name}: Shift+Tab с первого — {back}, Tab следом — {ahead} (разделов {count})")
    if back != count - 1 or ahead != 0:
        problems.append(f"{name}: Shift+Tab увёл в раздел {back}, а Tab следом — в {ahead}; "
                        f"ждали {count - 1} и 0")

sys.exit(report("нажатие и отпускание", problems))
