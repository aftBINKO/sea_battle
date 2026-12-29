"""Главный цикл `run.py`: куда ведёт каждый ответ меню.

Цикл раздаёт экраны и собирает их ответы, но до сих пор его не исполняла ни
одна проверка — стенд повторял его ветки руками, и повторение могло разойтись
с оригиналом молча. Здесь по настоящему циклу проходят подменённые экраны:
каждый отмечается в журнале и отвечает то, что велит сценарий. Заодно
проверяется таблица достижений, считаемых по сохранению, — она тоже жила
внутри `run()` и никем не проверялась.
"""
import json
import os
import sqlite3
import sys
import tempfile
import time
import types

from harness import Done, Quit, report, start

path, canvas = start({"mission": "5"})

import run

import pygame

from data.python import notify, window
from data.python import draw as drawing
from data.python.saves import get_setting, set_values

FPS = 200

#: Что цикл сделал: показал экран, выдал достижение, пересчитал сохранение
seen = []

#: Чем экраны отвечают: очередь на каждый, по ответу на вызов `menu()`.
#: Кончилась — экран закрывает игру, и проход на этом заканчивается.
answers = {}

#: Все заведённые экраны: (название, аргументы) — по ним видно, с чем цикл их
#: открыл и не завёл ли лишних
built = []

#: Сами меню: по ним видно, перенеслось ли место карусели на новое
menus = []

#: Кадр заставки, с которым открывали каждое показанное меню, по порядку
opened = []

#: Последний кадр подменной заставки
SPLASH_FRAME = "кадр заставки"


class Stub:
    """Подменённый экран: отмечается в журнале и отвечает по сценарию"""

    name = "экран"

    #: Экраны, которые работают в конструкторе (бой), а не в `menu()`
    silent = False

    def __init__(self, *args, **kwargs):
        self.args, self.kwargs = args, kwargs
        built.append((self.name, args, kwargs))

        if self.silent:
            self.ask()

    def ask(self):
        """Отметиться в журнале и ответить за игрока"""
        seen.append(self.name)

        queue = answers.get(self.name)
        if not queue:
            raise Done  # сценарий кончился — дальше цикл не ведём

        return queue.pop(0)

    def menu(self, *args, **kwargs):
        return self.ask()


class FakeMenu(Stub):
    """Главное меню; держит место карусели, как настоящее"""

    name = "меню"

    def __init__(self, *args, **kwargs):
        self.n = 0
        self.saw_screensaver = False
        menus.append(self)
        super().__init__(*args, **kwargs)

    #: Данные на заставке не сбрасывали
    wiped = None

    #: Кадр заставки, сквозь который меню проступает; None — встаёт разом
    veiled = None

    def screensaver(self):
        self.saw_screensaver = True
        return SPLASH_FRAME

    def show_through(self, frame):
        self.veiled = frame

    def menu(self, *args, **kwargs):
        # Какое меню показали и с каким кадром — то, что видит игрок
        opened.append(self.veiled)
        return super().menu(*args, **kwargs)

    def get_n(self):
        return self.n

    def set_n(self, n):
        self.n = n


class FakeSettings(Stub):
    name = "настройки"


class FakeAbout(Stub):
    name = "титры"


class FakeAchievements(Stub):
    name = "достижения"

    def set_progress(self, number, i, add=False, user=None):
        seen.append(f"награда {i}")


class FakeTitles(Stub):
    name = "титулы"


class FakeStatistic(Stub):
    name = "статистика"


class FakeInstruction(Stub):
    name = "обучение"


class FakePlay(Stub):
    name = "задание"


class FakeBattle(Stub):
    """Бой: партия идёт в конструкторе, ответа у него не спрашивают"""

    name = "бой"
    silent = True

    #: Чем кончилась партия — сценарий ставит перед проходом. Список — исходы
    #: партий по очереди: «Ещё раз» играет следующую сразу
    outcome = (True, "menu")

    def __init__(self, *args, **kwargs):
        outcome = FakeBattle.outcome
        if isinstance(outcome, list):
            outcome = outcome.pop(0)
        self.finished, self.ending = outcome
        super().__init__(*args, **kwargs)

    def ask(self):
        """Бой ничего не спрашивает: отмечаемся и идём дальше"""
        seen.append(self.name)


def award(number, i, add=False):
    seen.append(f"награда {i}")


def recount(trophy=None):
    seen.append("пересчёт")


def new_window(_path):
    """«Применить» пересоздаёт окно — отдаём другой холст, чтобы это было видно.

    Подменяем и холст самого модуля окна: тот, кто спросит его позже,
    должен получить новый, а не тот, что был при запуске.
    """
    seen.append("новое окно")
    window._canvas = windows[-1]

    return windows[-1], FPS


def stop():
    seen.append("перезапуск")
    raise Quit


#: С чем позвали перезапуск: (записать ли окно, куда открыться)
relaunches = []


def relaunch(remember=True, opening="settings"):
    """Перезапуск: игра закрывается и поднимается сама — отмечаем отдельно
    от простого выхода, чтобы было видно, что позвали именно его"""
    seen.append("поднялась заново")
    relaunches.append((remember, opening))
    raise Quit


def make(screen, fps):
    """То же, что `main_menu` в `run()`: меню строится на нынешнем окне"""
    return FakeMenu(screen, fps)


run.Settings, run.About = FakeSettings, FakeAbout
run.Achievements, run.Titles = FakeAchievements, FakeTitles
run.Statistic, run.Instruction = FakeStatistic, FakeInstruction
run.Play, run.PlayWithBot = FakePlay, FakeBattle
run.create_window, run.terminate, run.restart = new_window, stop, relaunch
run.open_discord = lambda: seen.append("discord")  # браузер стенд и так не откроет

#: С какой версией игра спросила GitHub о новой — по разу на запуск run()
update_checks = []
run.updates.start_check = update_checks.append
run.updates.open_release = lambda: seen.append("страница выпуска")

windows = [canvas]


def walk(plan, place=0, start=None):
    """Провести цикл по сценарию; вернуть журнал"""
    answers.clear()
    answers.update({name: list(queue) for name, queue in plan.items()})

    menus.clear()
    menu = FakeMenu(canvas, FPS)
    menu.set_n(place)

    # Заведённое до цикла в журнал не пишем: считаем только то, что он сделал
    # сам. Само меню в журнал попадёт, когда его спросят.
    seen.clear()
    built.clear()

    try:
        run.main_loop(canvas, FPS, path, menu, make, award, recount, lambda: "Игрок",
                      start=start)
    except (Done, Quit):
        pass

    return list(seen)


# Сложность и тему бой берёт из настроек — ставим известные
set_values(os.path.join(path, "config.json"),
           {"difficulty": "normal", "theme": "night"})

#: Что цикл должен показать на каждый ответ меню
SCENARIOS = (
    ("«Разработчики» не выпускают из настроек",
     {"меню": ["Settings"], "настройки": ["developers", None], "титры": [None]},
     ["меню", "настройки", "титры", "настройки", "пересчёт", "меню"]),

    ("«Применить» пересоздаёт окно и возвращает в меню",
     {"меню": ["Settings"], "настройки": ["apply"]},
     ["меню", "настройки", "новое окно", "пересчёт", "меню"]),

    ("смена разрешения в полноэкранном поднимает игру заново",
     {"меню": ["Settings"], "настройки": ["restart"]},
     ["меню", "настройки", "поднялась заново"]),

    ("крестик на настройках возвращает в меню",
     {"меню": ["Settings"], "настройки": [None]},
     ["меню", "настройки", "пересчёт", "меню"]),

    ("титульная открывается из достижений и возвращает туда же",
     {"меню": ["Achievements"], "достижения": ["titles", None],
      "титулы": ["back", None]},
     ["меню", "достижения", "титулы", "титулы", "достижения", "пересчёт", "меню"]),

    ("титулы из меню закрываются только пустым ответом",
     {"меню": ["Titles"], "титулы": ["back", None]},
     ["меню", "титулы", "титулы", "пересчёт", "меню"]),

    ("достижение за статистику выдаётся до открытия экрана",
     {"меню": ["Statistic"], "статистика": [None]},
     ["меню", "награда 34", "статистика", "пересчёт", "меню"]),

    ("достижение за обучение выдаётся до открытия экрана",
     {"меню": ["Instruction"], "обучение": [None]},
     ["меню", "награда 33", "обучение", "пересчёт", "меню"]),

    ("значок Discord открывает сервер, даёт достижение и оставляет в меню",
     {"меню": ["Discord"]},
     ["меню", "награда 32", "discord", "пересчёт", "меню"]),

    ("строка о новой версии открывает её страницу и оставляет в меню",
     {"меню": ["Update"]},
     ["меню", "страница выпуска", "пересчёт", "меню"]),

    ("бой с ботом идёт прямо из меню",
     {"меню": ["Play_With_Bot"]},
     ["меню", "бой", "пересчёт", "меню"]),

    ("ферма идёт прямо из меню",
     {"меню": ["Farm"]},
     ["меню", "бой", "пересчёт", "меню"]),

    ("крестик на задании уводит в главное меню",
     {"меню": ["Play"], "задание": [None]},
     ["меню", "задание", "пересчёт", "меню"]),

    # Пересчёт — до концовки: окно могут закрыть прямо на ней
    ("сдались — достижение сразу, и задание показывают заново, без боя",
     {"меню": ["Play"], "задание": ["replay", None]},
     ["меню", "задание", "пересчёт", "задание", "пересчёт", "меню"]),
)

problems = []

for note, plan, expected in SCENARIOS:
    FakeBattle.outcome = (True, "menu")
    got = walk(plan)
    print(f"  {note}: {' → '.join(got)}")
    if got != expected:
        problems.append(f"{note}: ждали {' → '.join(expected)}")

# Поднятая перезапуском игра открывается прямо в настройках, минуя меню, —
# и только в первый раз: выйдя из них, игрок попадает в обычное меню
got = walk({"настройки": [None]}, start="Settings")
print(f"  поднятая перезапуском — сразу настройки: {' → '.join(got)}")
if got != ["настройки", "пересчёт", "меню"]:
    problems.append(f"после перезапуска цикл открылся так: {' → '.join(got)}")

# Партия в сюжете: «Продолжить» с экрана завершения возвращает к заданию, а
# любой другой исход — в главное меню. Ответ задания уезжает в бой как есть,
# поэтому это кортеж аргументов
STORY = {"меню": ["Play"], "задание": [(300, 3), None]}

for note, outcome, expected in (
        ("«Продолжить» возвращает к заданию", (True, "mission"),
         ["меню", "задание", "бой", "задание", "пересчёт", "меню"]),
        ("проигранная партия уводит в меню", (True, "menu"),
         ["меню", "задание", "бой", "пересчёт", "меню"]),
        ("крестик из боя возвращает к заданию", (False, "menu"),
         ["меню", "задание", "бой", "задание", "пересчёт", "меню"])):
    FakeBattle.outcome = outcome
    got = walk(STORY)
    print(f"  {note}: {' → '.join(got)}")
    if got != expected:
        problems.append(f"{note}: ждали {' → '.join(expected)}")

# Концовка сюжета ведёт к разработчикам: кнопкой — всегда, уход крестиком —
# в первый раз. После них — главное меню. С обычной миссии крестик к ним не
# ведёт, сколько бы раз ни уходили
statistic_path = os.path.join(path, "statistic.json")
ENDING = {"меню": ["Play"], "задание": [None], "титры": [None]}
ending_cases = []
for note, mission, plan, expected in (
        ("кнопка «Разработчики» на концовке", "8a",
         {"меню": ["Play"], "задание": ["developers"], "титры": [None]},
         ["меню", "задание", "титры", "пересчёт", "меню"]),
        ("первый уход крестиком с концовки", "8b", ENDING,
         ["меню", "задание", "титры", "пересчёт", "меню"]),
        ("второй уход крестиком с концовки", "8b", ENDING,
         ["меню", "задание", "пересчёт", "меню"]),
        ("кнопка и после первого раза", "8b",
         {"меню": ["Play"], "задание": ["developers"], "титры": [None]},
         ["меню", "задание", "титры", "пересчёт", "меню"]),
        ("крестик с обычной миссии", "5", ENDING,
         ["меню", "задание", "пересчёт", "меню"])):
    # Кнопка тоже показывает разработчиков и ставит флажок — перед «первым
    # уходом крестиком» его снимаем, как у только что дошедшего до конца
    if note in ("кнопка «Разработчики» на концовке", "первый уход крестиком с концовки"):
        with open(statistic_path, encoding="utf-8") as source:
            fresh = json.load(source)
        fresh.pop(run.ENDING_SHOWN_KEY, None)
        with open(statistic_path, "w", encoding="utf-8") as target:
            json.dump(fresh, target)
    set_values(statistic_path, {"mission": mission})
    got = walk({name: list(queue) for name, queue in plan.items()})
    about = [item for item in built if item[0] == "титры"]
    ending_cases.append(note)
    print(f"  {note}: {' → '.join(got)}")
    if got != expected:
        problems.append(f"{note}: ждали {' → '.join(expected)}")
    if about and len(about[0][1]) < 4:
        problems.append(f"{note}: разработчикам не передали выдачу достижений")
set_values(statistic_path, {"mission": "5"})

# «Ещё раз» с экрана завершения — следующая партия того же режима сразу, без
# меню; любой другой исход, и крестик с расстановки тоже, — в меню
for note, mode, outcomes, expected, trophy in (
        ("«Ещё раз» после боя с ботом — следующая партия без меню", "Play_With_Bot",
         [(True, "again"), (True, "again"), (True, None)],
         ["меню", "бой", "бой", "бой", "пересчёт", "меню"], 36),
        ("«Ещё раз» после фермы — тоже без меню", "Farm",
         [(True, "again"), (True, None)],
         ["меню", "бой", "бой", "пересчёт", "меню"], 37),
        ("крестик с расстановки после «Ещё раз» — в меню", "Play_With_Bot",
         [(True, "again"), (False, None)],
         ["меню", "бой", "бой", "пересчёт", "меню"], 36)):
    FakeBattle.outcome = list(outcomes)
    got = walk({"меню": [mode]})
    trophies = {item[2].get("trophy") for item in built if item[0] == "бой"}
    print(f"  {note}: {' → '.join(got)}; трофеи партий {trophies}")
    if got != expected or trophies != {trophy}:
        problems.append(f"{note}: ждали {' → '.join(expected)}, трофей {trophy}")

# Задание на весь заход в сюжет — одно: крестик из боя возвращает к тому же
# тексту, прокрученному туда, где его бросили
FakeBattle.outcome = (True, "mission")
walk({"меню": ["Play"], "задание": [(300, 3), (300, 3), None]})
missions = [item for item in built if item[0] == "задание"]
print(f"  экранов задания на три показа: {len(missions)}")
if len(missions) != 1:
    problems.append(f"задание завели {len(missions)} раз вместо одного")

# Сложность из настроек доезжает до боя: «Нормально» — третий уровень и
# десять минут на партию
FakeBattle.outcome = (True, "menu")
walk({"меню": ["Play_With_Bot"]})
battle = [item for item in built if item[0] == "бой"][0]
timer, level = battle[1][3], battle[1][4]
print(f"  бой с ботом на «Нормально»: уровень {level}, таймер {timer}, "
      f"трофей {battle[2].get('trophy')}, имя {battle[2].get('name')!r}")
if (timer, level, battle[2].get("trophy")) != (600, 3, 36):
    problems.append(f"бой с ботом: уровень {level}, таймер {timer}, "
                    f"трофей {battle[2].get('trophy')}")

walk({"меню": ["Farm"]})
farm = [item for item in built if item[0] == "бой"][0]
print(f"  ферма: таймер {farm[1][3]!r}, трофей {farm[2].get('trophy')}")
if (farm[1][3], farm[2].get("trophy")) != ("Farm", 37):
    problems.append(f"ферма: таймер {farm[1][3]!r}, трофей {farm[2].get('trophy')}")

# Место в карусели переносится на заново заведённое меню: игрок возвращается
# из экрана на тот же пункт, с которого ушёл
walk({"меню": ["Statistic"], "статистика": [None]}, place=5)
carried = [screen.n for screen in menus]
print(f"  место в карусели по заново заведённым меню: {carried}")
if len(carried) < 2 or set(carried) != {5}:
    problems.append(f"место в карусели: {carried}, ждали пятёрку в каждом")

# Меню строится на том окне, что дали: после «Применить» — на новом
windows.append(canvas.copy())
walk({"меню": ["Settings"], "настройки": ["apply"]})
print(f"  меню после «Применить» строится на новом окне: "
      f"{'да' if menus[-1].args[0] is windows[-1] else 'НЕТ'}")
if menus[-1].args[0] is not windows[-1]:
    problems.append("после «Применить» меню осталось на прежнем окне")

# Достижения, считаемые по сохранению. Таблица тоже жила внутри `run()`, и
# проверить её было неоткуда: стенд повторял из неё две строки своими руками
statistic = os.path.join(path, "statistic.json")
set_values(statistic, {"XP": 0, "mission": "4", "games": "10", "victories": "1",
                       "defeats": "0", "impossible_levels": "0"})

given = []
run.count_progress(path, lambda number, i, add=False: given.append((i, number)), 36)

#: Что засчитано целиком: трофей режима, три пройденных задания, десять партий
#: и одна победа
done = sorted(i for i, number in given if number >= 1)
print(f"  по сохранению (задание 4, партий 10, побед 1): засчитаны {done}")
if done != [6, 7, 8, 15, 16, 20, 36]:
    problems.append(f"по сохранению засчитаны {done}, ждали [6, 7, 8, 15, 16, 20, 36]")

#: Недобранное идёт долей, а не нулём — по ней рисуется полоса выполнения
part = dict(given).get(17)
print(f"  сто партий из десяти сыгранных: {part}")
if part != 0.1:
    problems.append(f"доля за сто партий: {part}, ждали 0.1")

# Сам `run()` — от разворачивания сохранения до входа в цикл. Папку игрока
# подменяем: проверки его сохранений не трогают, и сюда игра положит своё.
# Вход в GameJolt гасим — сеть в проверке ни к чему.
home = tempfile.mkdtemp(prefix="sea-battle-home-")
run.ctypes = types.SimpleNamespace(
    create_unicode_buffer=lambda *a: types.SimpleNamespace(value=home),
    wintypes=types.SimpleNamespace(MAX_PATH=260),
    windll=types.SimpleNamespace(
        shell32=types.SimpleNamespace(SHGetFolderPathW=lambda *a: 0)))

run.Menu, run.gamejolt = FakeMenu, None

seen.clear()
menus.clear()
answers.clear()  # первое же обращение к меню закончит проход

try:
    run.run()
except (Done, Quit):
    pass

started = os.path.isfile(os.path.join(home, "Sea Battle", "config.json"))
print(f"  запуск игры: сохранение развёрнуто — {'да' if started else 'НЕТ'}, "
      f"дошли до {' → '.join(seen) or 'ничего'}")
if not started or "меню" not in seen:
    problems.append("запуск игры не доходит до главного цикла")

# Ошибки фоновых потоков — вход и сверка с GameJolt — уходят в журнал
import threading  # noqa: E402

from data.python import support  # noqa: E402

# Сборка для GitHub при запуске спрашивает, не вышла ли новая версия, — со
# своей версией
from data.python.saves import version as saves_version  # noqa: E402

print(f"  сборка для GitHub спросила о новой версии: {update_checks}")
if update_checks != [saves_version()]:
    problems.append(f"сборка для GitHub спросила о новой версии не так: {update_checks}")

hooked = threading.excepthook is support.thread_crash
threading.excepthook = threading.__excepthook__
print(f"  ошибки фоновых потоков пишутся в журнал: {'да' if hooked else 'НЕТ'}")
if not hooked:
    problems.append("run() не ставит обработчик ошибок фоновых потоков")

# Заставку показывают один раз, до цикла, и на том же меню, что открывается
# первым: иначе игрок увидел бы её при каждом возвращении в меню
shown = sum(1 for screen in menus if screen.saw_screensaver)
print(f"  заставку показали {shown} раз на {len(menus)} меню")
if shown != 1 or not menus[0].saw_screensaver:
    problems.append(f"заставку показали {shown} раз")

# Сквозь кадр заставки проступает то меню, которое показали, — и только на
# первом круге. Кадр сперва отдавали меню, собранному в run(), а цикл на
# каждом круге строит своё: показанное меню кадра не получало, и переход
# выходил мгновенным. Проверка тогда смотрела, что кадр отдали, а не кому
menus.clear()
opened.clear()
answers.update({"меню": ["Statistic"], "статистика": [None]})
try:
    run.run()
except (Done, Quit):
    pass

print(f"  кадр заставки у показанных меню по кругам: {opened}")
if opened[:1] != [SPLASH_FRAME]:
    problems.append(f"первое показанное меню открылось без кадра заставки: {opened[:1]}")
if len(opened) < 2 or any(frame is not None for frame in opened[1:]):
    problems.append(f"кадр заставки всплывает и на следующих кругах: {opened}")


# Сбросили данные на заставке — игра поднимается заново, сразу в главное
# меню: сохранение и настройки читаются при запуске. Подбор режима под
# монитор теперь проверяет check_window_audit на самой заставке, здесь
# проверяем перезапуск без записи размеров старого окна.
class WipingMenu(FakeMenu):
    def screensaver(self):
        self.wiped = True
        return super().screensaver()


run.Menu = WipingMenu
menus.clear()
opened.clear()
relaunches.clear()
answers.clear()
try:
    run.run()
except (Done, Quit):
    pass
run.Menu = FakeMenu

print(f"  сброс на заставке: перезапуск {relaunches}, меню открыто {len(opened)} раз")
if relaunches != [(False, "menu")]:
    problems.append(f"после сброса на заставке игра не поднялась заново в меню: {relaunches}")
if opened:
    problems.append("после сброса на заставке старая копия игры успела открыть меню")

# Поднятая перезапуском игра заставку не показывает — её только что видели —
# и открывается, куда просили: из настроек — в них, со сброса — в меню
for place, wanted in (("settings", "настройки"), ("menu", "меню")):
    os.environ[window.RESTART_ENV] = place
    menus.clear()
    opened.clear()
    seen.clear()
    answers.clear()
    try:
        run.run()
    except (Done, Quit):
        pass
    del os.environ[window.RESTART_ENV]

    splashed = any(screen.saw_screensaver for screen in menus)
    first = next((name for name in seen if name in ("меню", "настройки")), None)
    print(f"  запуск после перезапуска в «{place}»: заставка "
          f"{'ПОКАЗАНА' if splashed else 'нет'}, первым открыт экран «{first}»")
    if splashed:
        problems.append(f"поднятая перезапуском в «{place}» игра снова показала заставку")
    if first != wanted:
        problems.append(f"поднятая перезапуском в «{place}» игра открылась в «{first}»")

# Настройка анимаций доезжает до draw и при запуске, а не только по
# «Применить»: выключив её, игрок закрывает игру, и открыться она обязана
# уже без движения. Заодно видно, что чинилка сохранений её не сбрасывает:
# в список известных значений эта настройка не входит, как vsync и
# сглаживание.
print()
print("=== выключенные анимации доживают до следующего запуска ===")

drawing.set_motion(True)
set_values(os.path.join(home, "Sea Battle", "config.json"), {"animation": False})

answers.clear()
seen.clear()
menus.clear()

try:
    run.run()
except (Done, Quit):
    pass

kept = get_setting(os.path.join(home, "Sea Battle", "config.json"), "animation", True)
print(f"  запуск с выключенными анимациями: draw.MOTION {drawing.MOTION}, "
      f"в сохранении {kept}")

if kept:
    problems.append("чинилка сохранений сбросила настройку анимаций")
if drawing.MOTION:
    problems.append("запуск игры не спросил настройку анимаций")

drawing.set_motion(True)


# Список, который открывает плашка с наградой, заведён один раз на весь
# запуск игры, а окно после «Применить» создаётся заново. Замкнись он на
# прежний холст — список рисовался бы на поверхности, которой никто не
# показывает: картинка замирает, а игра живёт и ест нажатия.
window._canvas = pygame.Surface((320, 240))  # «Применить» после запуска

answers.clear()
answers.update({"достижения": [None]})  # список закрылся крестиком
built.clear()
seen.clear()

notify._open_achievements(1)  # так плашка зовёт список

opened = [args for name, args, _ in built if name == "достижения"]
print(f"  список из плашки строится на нынешнем окне: "
      f"{'да' if opened and opened[-1][0] is window._canvas else 'НЕТ'}")
if not opened:
    problems.append("плашка не открыла список достижений")
elif opened[-1][0] is not window._canvas:
    problems.append("список из плашки открылся на прежнем окне")

# Плашка зовёт список из разбора событий любого экрана, и занятая другой
# программой база роняла бы игру посреди боя


class BusyAchievements(FakeAchievements):
    def __init__(self, *_args):
        raise sqlite3.OperationalError("database is locked")


run.Achievements = BusyAchievements
try:
    notify._open_achievements(1)
    print("  занятая база: список из плашки не открылся, игра идёт дальше")
except sqlite3.OperationalError:
    problems.append("занятая база уронила игру при открытии списка из плашки")
finally:
    run.Achievements = FakeAchievements

# Вход в GameJolt идёт своим потоком, параллельно заставке. Пока он висел в
# главном, окно было открыто и не отвечало: без сети запрос ждёт своих пяти
# секунд, и столько же потом ждала синхронизация — десять секунд немого окна.
print("\n=== вход в GameJolt не держит запуск ===")

marks = {}
workers = []


def track_worker(*args, **kwargs):
    worker = threading.Thread(*args, **kwargs)
    workers.append(worker)
    return worker


def finish_workers():
    # Смена заглушки до конца сверки подсовывала старому потоку чужой
    # класс GameJolt. Traceback иногда доходил до уже закрывающегося stderr.
    for worker in workers:
        worker.join(timeout=3)
        if worker.is_alive():
            problems.append("поток GameJolt не завершился в проверке")
    workers.clear()


real_thread, run.Thread = run.Thread, track_worker


class SlowGameJolt:
    """Сборка GameJolt, у которой сеть отвечает не сразу"""

    DELAY = 0.4

    @staticmethod
    def read_credentials(filename=None):
        """Ник рядом с игрой: по нему запуск решает, чьи пометки «есть на
        GameJolt» показывать, — ещё до входа и без сети"""
        return "BINKO", "токен"

    @staticmethod
    def sign_in():
        marks["вход начался"] = time.perf_counter()
        time.sleep(SlowGameJolt.DELAY)
        marks["вход кончился"] = time.perf_counter()

        return types.SimpleNamespace(username="BINKO")

    @staticmethod
    def sync(_path, _player):
        marks["синхронизация"] = time.perf_counter()
        time.sleep(SlowGameJolt.DELAY)

    @staticmethod
    def save_directory(shared):
        return shared

    class Session:
        def __init__(self, _player):
            pass

        def open(self):
            pass


class TimedMenu(FakeMenu):
    """Меню, которое отмечает, когда пошла заставка"""

    def screensaver(self):
        marks["заставка"] = time.perf_counter()
        super().screensaver()


run.gamejolt, run.Menu = SlowGameJolt, TimedMenu
run.Achievements = FakeAchievements

seen.clear()
menus.clear()
answers.clear()
github_checks = len(update_checks)

started = time.perf_counter()
try:
    run.run()
except (Done, Quit):
    pass

# Сборку для GameJolt обновляет его приложение — GitHub она не спрашивает
print(f"  сборка для GameJolt спросила GitHub о новой версии: "
      f"{'ДА' if len(update_checks) > github_checks else 'нет'}")
if len(update_checks) > github_checks:
    problems.append("сборка для GameJolt спрашивает GitHub о новой версии")

reached_menu = time.perf_counter() - started

print(f"  до меню {reached_menu:.2f} с при задержке сети {SlowGameJolt.DELAY} с")
print(f"  заставка пошла через {marks.get('заставка', 0) - started:.2f} с, "
      f"вход кончился через {marks.get('вход кончился', 0) - started:.2f} с")

# Заставка обязана начаться раньше, чем кончится вход, — иначе они идут по
# очереди, а не разом
if marks.get("заставка", 0) >= marks.get("вход кончился", 0):
    problems.append("заставка ждёт входа — они идут по очереди")

# И синхронизация не задерживает меню: она уходит в фон
if reached_menu > 2 * SlowGameJolt.DELAY:
    problems.append(f"до меню {reached_menu:.2f} с — сеть держит запуск")

finish_workers()

# Вход, который не удался с первого раза, повторяется: сети могло не быть при
# запуске, а появиться через минуту. Раньше игра оставалась офлайн до конца
# сеанса — без ника и без сессии.
print()
print("=== вход повторяется, если не вышел сразу ===")

tries = []


class Offline(SlowGameJolt):
    """Площадка, до которой дозвонились только с третьего раза"""

    @staticmethod
    def sign_in():
        tries.append(time.perf_counter())

        return types.SimpleNamespace(username="BINKO") if len(tries) >= 3 else None

    @staticmethod
    def read_credentials(filename=None):
        return "BINKO", "токен"


run.gamejolt = Offline
run.SIGN_IN_RETRY = 0.05
run.SIGN_IN_WAIT = 0.02  # ждать входа не будем: он ещё не удался

names = []


class NamedMenu(FakeMenu):
    """Меню, которое запоминает, с каким ником его собрали.

    Отвечает не мгновенно: без этого цикл пролетает весь сценарий за доли
    миллисекунды, и повторам входа просто некогда случиться — а проверять
    надо именно то, что ник появляется по ходу игры.
    """

    def __init__(self, *args, **kwargs):
        names.append(args[3] if len(args) > 3 else None)
        super().__init__(*args, **kwargs)

    def ask(self):
        time.sleep(run.SIGN_IN_RETRY * 1.5)

        return super().ask()


run.Menu = NamedMenu

seen.clear()
menus.clear()
answers.clear()
answers.update({"меню": ["Statistic"] * 5, "статистика": [None] * 5})

try:
    run.run()
except (Done, Quit):
    pass

print(f"  попыток входа: {len(tries)}; ники меню по порядку: {names}")

if len(tries) < 3:
    problems.append(f"вход не повторялся: попыток {len(tries)}")
if "BINKO" not in names:
    problems.append(f"ник так и не появился: {names}")
if names and names[0] != "Игрок":
    problems.append(f"до входа меню звало игрока «{names[0]}», а не «Игрок»")

finish_workers()

# Входить не с чем — ждать нечего. Меню ждёт события «вход решился», а поток
# взводил его только на удачном входе: без учётных данных он молча уходил, и
# ожидание выбирало все свои секунды. Игрок видел их как зависший последний
# кадр заставки — она кончилась, а мышь ещё не показана.
print()
print("=== без учётных данных запуск не ждёт входа ===")


class NoCredentials(SlowGameJolt):
    """Сборка для GameJolt, рядом с которой нет файла учётки"""

    @staticmethod
    def sign_in():
        return None

    @staticmethod
    def read_credentials(filename=None):
        return None, None


#: Столько ждёт меню. Берём заметную величину: с нулём проверка прошла бы и
#: на сломанном коде
WAIT = 1.5

run.gamejolt, run.Menu = NoCredentials, FakeMenu
run.SIGN_IN_WAIT = WAIT

seen.clear()
menus.clear()
answers.clear()

started = time.perf_counter()
try:
    run.run()
except (Done, Quit):
    pass

waited = time.perf_counter() - started
print(f"  запуск без учётки занял {waited:.2f} с при ожидании входа {WAIT} с")

if waited >= WAIT:
    problems.append(f"без учётных данных запуск ждал {waited:.2f} с — ожидание входа не снято")

finish_workers()
run.Thread = real_thread

sys.exit(report("главный цикл", problems))
