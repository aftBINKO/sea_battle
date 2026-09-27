"""Случайные клики, клавиши и растягивания по всем экранам подряд.

Ищем падения — необработанные исключения на любом экране — и застрявшие
анимации: увели мышь, дали всему доехать, и кадр обязан замереть. Экран,
который дёргается сам по себе, тут и попадётся, на каком бы поводе он это
ни делал.

Сид и число кадров задаются аргументами: `python tools/fuzz.py 3 800`.
Третьим можно назвать экраны через запятую — `python tools/fuzz.py 1 400 бой`:
так прогон проверок раздаёт экраны по разным процессам и гоняет их разом.

Сид у каждого экрана свой — от общего сида и имени экрана. Прежде случайный
поток тянулся через все экраны подряд, и чтобы воспроизвести падение в бою,
приходилось прогонять десять экранов перед ним.
"""
import os
import random
import sys
import traceback

from harness import Done, Quit, WIDTHS, make_menu, patch_events, report, resize, start

import pygame

from data.python import window

SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 1
FRAMES = int(sys.argv[2]) if len(sys.argv) > 2 else 400

#: Какие экраны гонять; пусто — все
ONLY = [name for name in sys.argv[3].split(",") if name] if len(sys.argv) > 3 else []

random.seed(SEED)
path, canvas = start({"mission": "5", "XP": 4200, "games": 30,
                      "victories": 18, "defeats": 12})

KEYS = (pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_SPACE, pygame.K_UP, pygame.K_DOWN,
        pygame.K_LEFT, pygame.K_RIGHT, pygame.K_r, pygame.K_BACKSPACE, pygame.K_a)

frame = [0]


def events():
    """Случайный ввод; изредка тянем окно"""
    frame[0] += 1
    if frame[0] > FRAMES:
        raise Done

    if random.random() < 0.08:
        resize(random.choice(WIDTHS))

    # Изредка жмём F11. Зовём переключатель, а не шлём клавишу: события здесь
    # подменены, и до window.get_events, где эту клавишу ловят, они не доходят.
    # Режим экрана меняется на любом экране игры, и холст с вёрсткой обязаны
    # это пережить — хоть посреди партии, хоть с кораблём в руке
    if random.random() < 0.03:
        window.toggle_fullscreen()

    out = []
    for _ in range(random.randint(0, 3)):
        roll = random.random()
        position = (random.randrange(window.design_size()[0]), random.randrange(window.design_size()[1]))
        if roll < 0.45:
            # Клик — это нажатие и отпускание на одном месте: кнопки
            # срабатывают по второму, и одними нажатиями фаззер перестал бы
            # открывать экраны — он бы весь прогон просидел в меню.
            #
            # Изредка шлём половину клика: так проверяется и уведённое в
            # сторону нажатие, и отпускание, которому нажатия не было
            button = random.choice([1, 1, 1, 3, 4, 5])
            out.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button,
                                          pos=position))
            if random.random() < 0.8:
                out.append(pygame.event.Event(pygame.MOUSEBUTTONUP, button=button,
                                              pos=position))

        elif roll < 0.6:
            out.append(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=position))
        elif roll < 0.75:
            out.append(pygame.event.Event(pygame.MOUSEMOTION, pos=position, rel=(1, 1)))
        else:
            out.append(pygame.event.Event(pygame.KEYDOWN, key=random.choice(KEYS)))

    return out


patch_events(events)

from data.python.achievements import Achievements, Titles
from data.python.custom_map import Customization
from data.python.menu import Statistic, Instruction
from data.python.play import Play, GameOver, PlayWithBot
from data.python import menu as menu_module
from data.python import play as play_module
from data.python.settings import Settings, About

play_module.BOT_SHOT_DELAY = 0  # бот стреляет каждый кадр, а не раз в 450 мс

fps = 200

#: Живой экран последнего прохода — по нему и смотрим, замер ли он
holder = {}


def watched(make):
    """Тот же экран, только он запоминает себя, когда рисуется.

    Ловим на отрисовке, а не при создании: бой, с которого ушли крестиком
    ещё на расстановке, полей и клеток не заводит вовсе — рисовать в нём
    нечего, и замирать нечему.

    Главное меню стенд собирает готовой сборкой, а не классом: его берём
    как есть — оно рисуется всегда.
    """
    if not isinstance(make, type):
        def built(*values, **named):
            screen = make(*values, **named)
            holder["screen"] = screen

            return screen

        return built

    class Watched(make):
        def paint(self):
            holder["screen"] = self
            super().paint()

    return Watched


def step(screen):
    """Один кадр экрана — тем же ходом, каким его гоняет каркас"""
    screen.move_lit(16)
    canvas.fill((0, 0, 0))
    screen.paint()


def shot(screen):
    """Кадр — и его содержимое, чтобы сравнить с соседним"""
    step(screen)

    return pygame.image.tobytes(canvas, "RGB")


def frozen(screen):
    """Замирает ли экран: увели мышь, дали доехать, сняли два кадра подряд.

    На это время останавливаем то, что движется не само по себе, а по делу:
    выстрелы бота — это ход партии, а стрелка под каруселью качается всё
    время, пока меню открыто, и замереть не должна вовсе.

    Кадр гоняем целиком, вместе с отрисовкой: часть экранов считает в ней
    подсветку кнопок, и без отрисовки она так и осталась бы вчерашней.
    """
    play_module.BOT_SHOT_DELAY = 10 ** 9
    swinging, menu_module.arrow_offset = menu_module.arrow_offset, lambda: 0

    screen.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=(0, 0), rel=(0, 0),
                                     buttons=(0, 0, 0)))
    # Доезжают без снимков: снимок — это весь холст в байты, и на четырёхстах
    # кадрах он съедал половину прогона экрана, а сравниваются всё равно
    # только два последних кадра
    for _ in range(400):
        step(screen)

    first, second = shot(screen), shot(screen)

    play_module.BOT_SHOT_DELAY = 0
    menu_module.arrow_offset = swinging

    return first == second


screens = [
    ("меню", lambda: watched(make_menu)(canvas, fps, path).menu()),
    ("настройки", lambda: watched(Settings)(canvas, fps, path).menu()),
    ("титры", lambda: watched(About)(canvas, fps,
                                 os.path.join(path, "config.json")).menu()),
    ("достижения", lambda: watched(Achievements)(canvas, fps, path).menu()),
    ("титулы", lambda: watched(Titles)(canvas, fps, path).menu()),
    ("статистика", lambda: watched(Statistic)(canvas, fps, path).menu()),
    ("обучение", lambda: watched(Instruction)(canvas, fps, path).menu()),
    ("задания", lambda: watched(Play)(canvas, fps, path).menu()),
    ("завершение", lambda: watched(GameOver)(canvas, fps, path, True, 14, 300, 3)),
    ("расстановка", lambda: watched(Customization)(canvas, fps, path, True).result()),
    ("бой", lambda: watched(PlayWithBot)(canvas, fps, path, 300, 3, True, None,
                                     "Игрок")),
]

problems = []

# Названный экран, которого нет, — ошибка, а не пустой прогон: переименуй
# кто-нибудь экран в списке, и прогон проверок гонял бы ничего, отчитываясь
# «пройдено»
unknown = [name for name in ONLY if name not in dict(screens)]
if unknown:
    problems.append(f"таких экранов нет: {unknown}")

for name, make in screens:
    if ONLY and name not in ONLY:
        continue

    random.seed(f"{SEED}:{name}")
    frame[0] = 0
    holder.clear()  # экран прошлого прохода уже закрыт и спрайты отпустил
    resize(1366)
    runs = 0
    try:
        while True:  # экран закрылся от случайного Esc — открываем снова
            make()
            runs += 1
    except (Done, SystemExit, Quit):
        print(f"  {name}: {FRAMES} кадров, экран открывали {runs + 1} раз")
    except Exception as error:
        problems.append(f"{name}: {type(error).__name__}: {error}")
        print(f"  {name}: ПАДЕНИЕ {type(error).__name__}: {error}")
        traceback.print_exc()

    screen = holder.get("screen")
    if screen is None:
        problems.append(f"{name}: экран не поймался — замирать нечему")
        continue

    try:
        still = frozen(screen)
    except Exception as error:  # noqa: BLE001 — падение на успокоении тоже ошибка
        problems.append(f"{name}: на успокоении {type(error).__name__}: {error}")
        print(f"  {name}: ПАДЕНИЕ НА УСПОКОЕНИИ {type(error).__name__}: {error}")
        traceback.print_exc()
        continue

    print(f"  {name}: после ввода {'замер' if still else 'ДЁРГАЕТСЯ'}")
    if not still:
        problems.append(f"{name}: кадр меняется сам по себе после ввода")

title = f"сид {SEED}" + (f", {', '.join(ONLY)}" if ONLY else "")
sys.exit(report(f"случайный ввод ({title})", problems))
