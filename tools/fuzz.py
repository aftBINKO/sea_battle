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
        pygame.K_LEFT, pygame.K_RIGHT, pygame.K_r, pygame.K_BACKSPACE, pygame.K_a,
        pygame.K_TAB, pygame.K_KP_ENTER, pygame.K_HOME, pygame.K_END, pygame.K_PAGEUP,
        pygame.K_PAGEDOWN, pygame.K_F1)

#: Буквы, которые игра узнаёт по месту на клавиатуре, — с тем, что на них
#: написано в латинской и в русской раскладке. Q здесь нет: на главном меню
#: она выходит из игры, и прогон меню кончался бы на первом же её нажатии
LETTERS = ((pygame.KSCAN_W, pygame.K_w, ord("ц")), (pygame.KSCAN_A, pygame.K_a, ord("ф")),
           (pygame.KSCAN_S, pygame.K_s, ord("ы")), (pygame.KSCAN_D, pygame.K_d, ord("в")),
           (pygame.KSCAN_R, pygame.K_r, ord("к")),  # сброс на расстановке
           # Цифры верхнего ряда: меню ставит ими режим в вырез — тоже по месту
           *((getattr(pygame, f"KSCAN_{number}"), ord(str(number)), ord(str(number)))
             for number in range(1, 9)))


def random_key():
    """Нажатие клавиши: обычной, буквы по месту или Tab с Shift и без"""
    roll = random.random()
    if roll < 0.25:
        scancode, *codes = random.choice(LETTERS)
        return pygame.event.Event(pygame.KEYDOWN, key=random.choice(codes),
                                  scancode=scancode, mod=0)

    mod = pygame.KMOD_LSHIFT if random.random() < 0.3 else 0
    return pygame.event.Event(pygame.KEYDOWN, key=random.choice(KEYS), mod=mod)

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
            button = random.choice([1, 1, 1, 3, 4, 5, pygame.BUTTON_X1, pygame.BUTTON_X2])
            out.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=button,
                                          pos=position))
            if random.random() < 0.8:
                out.append(pygame.event.Event(pygame.MOUSEBUTTONUP, button=button,
                                              pos=position))

        elif roll < 0.6:
            out.append(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=position))
        elif roll < 0.73:
            out.append(pygame.event.Event(pygame.MOUSEMOTION, pos=position, rel=(1, 1)))
        elif roll < 0.74:
            out.append(pygame.event.Event(pygame.WINDOWLEAVE))
        elif roll < 0.75:
            # Окно ушло в фон — с зажатой крестовиной игра отпускает её сама
            out.append(pygame.event.Event(pygame.WINDOWFOCUSLOST))
        elif roll < 0.8:
            # Отпускание стрелки: им кончается удержание
            out.append(pygame.event.Event(pygame.KEYUP, key=random.choice(KEYS[3:7]), mod=0))
        elif roll < 0.85:
            # Геймпад: кнопка или наклон стика. Его окно переводит в клавиши —
            # тем же переводом, что и ниже
            if random.random() < 0.7:
                kind = random.choice([pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP])
                out.append(pygame.event.Event(kind, button=random.choice(list(window.GAMEPAD)),
                                              instance_id=0))
            else:
                out.append(pygame.event.Event(
                    pygame.CONTROLLERAXISMOTION, instance_id=0,
                    axis=random.choice(list(window.STICK) + list(window.TRIGGERS)
                                       + [window.SCROLL_AXIS]),
                    value=random.randint(-window.STICK_RANGE, window.STICK_RANGE)))
        else:
            out.append(random_key())

    # Тем же переводом, что и настоящие события: WASD в стрелки, цифровой
    # Enter в обычный, уход мыши из окна в движение за край. Без него всё
    # это до экранов не доходило бы вовсе
    return [event for event in map(window.translate, out) if event is not None]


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


class Ready(Customization):
    """Расстановка, которая открывается с уже расставленным флотом.

    Бою нужна дорога через неё, а случайными нажатиями флот теперь почти не
    расставить: стрелки и Enter берут корабль в руку, пробел его крутит, а
    «назад» уводит с экрана. Саму расстановку гоняет свой прогон — здесь
    она лишь дорога в бой.
    """

    def build(self):
        super().build()
        if self.placement.placed_count == 0:
            self.shuffle()


def fought():
    """Бой с расстановкой, которая пускает в него сразу.

    Уровень — по сиду: помощь в бою разная на разных уровнях (синие точки
    и правило о месте — только до «Лёгкого», рамка и флот под полями — ниже
    «Сложного»), а с постоянным «Нормальным» половина её не гонялась вовсе
    """
    standing = play_module.Customization
    play_module.Customization = Ready
    level = random.randint(0, 5)
    print(f"  бой на уровне {level}")
    try:
        return watched(PlayWithBot)(canvas, fps, path, 300, level, True, None, "Игрок")
    finally:
        play_module.Customization = standing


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
    ("бой", lambda: fought()),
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
