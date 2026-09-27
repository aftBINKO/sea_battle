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
import os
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

sys.exit(report("нажатие и отпускание", problems))
