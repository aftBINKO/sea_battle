"""Снимок экранов: печатает хеш холста по ширинам.

Нужен, чтобы сверять отрисовку до и после правки: экран крутится заданное
число кадров, затем с холста снимается контрольная сумма. Хеш обязан
совпасть с прежним коммитом — иначе вёрстка поехала.

Экраны с анимацией, привязанной ко времени, здесь непригодны: их хеш
меняется от запуска к запуску. Такие отмечены ниже.
"""
import hashlib
import os
import sys

from harness import Done, make_menu, patch_events, resize, start
from data.python.saves import set_values

import pygame

from data.python import window

path, canvas = start({"XP": 4200, "games": 30, "victories": 18, "defeats": 12,
                      "mission": "5"})

# Тему закрепляем: при "by_time_of_day" фон меняется с дневного на ночной по
# часам, и хеши четырёх экранов зависели бы от того, когда их сняли.
set_values(os.path.join(path, "config.json"), {"theme": "day"})

# Сигнальный фонарь в меню мигает по часам с запуска: попади снимок меню на
# передачу, хеш зависел бы от того, сколько шёл прогон. Держим его в покое
from data.python import menu as menu_module  # noqa: E402

menu_module.signal_state = lambda: None

frame = [0]
FRAMES = 3

#: Ширина окна и его высота. Холст равен высоте экрана, поэтому высот здесь
#: несколько: 768 и 1080 подобраны вручную, 1200 и 1440 считаются по ним, и
#: правка вёрстки легко чинит одну высоту, ломая другую.
VIEWS = ((1024, 768), (1366, 768), (2048, 768),
         (1600, 1080), (1920, 1080), (2560, 1080),
         (1920, 1200), (2560, 1440))


def events():
    return []


patch_events(events)

# Останавливаемся не на событиях, а перед показом кадра: иначе экран,
# который рисует часть кадра до разбора событий и часть после, попадает
# в снимок недорисованным. Здесь холст всегда полон.
from harness import SCREENS as SCREEN_MODULES

_present = window.present


def counted_present():
    frame[0] += 1
    if frame[0] > FRAMES:
        raise Done
    _present()


for _name in SCREEN_MODULES:
    __import__(f"data.python.{_name}", fromlist=["x"]).present = counted_present

from data.python.achievements import Achievements, Titles
from data.python.menu import Statistic, Instruction
from data.python.play import GameOver, Play
from data.python.settings import Settings, About
from data.python import menu as menu_module

# Стрелка под кнопками меню качается по времени, и хеш от этого
# разный от запуска к запуску. Замораживаем её на месте.
menu_module.arrow_offset = lambda: 0


class SteadyClock:
    """Часы, у которых каждый кадр длится ровно столько же.

    Настоящие отдают то, сколько кадр занял на самом деле, — и всё, что
    считается от времени, выходит разным от запуска к запуску: счёт на экране
    завершения набегает то на столько, то на столько. Заодно и ждать не
    заставляют: снимок гонит кадры так быстро, как получится.
    """

    #: Столько же, сколько при шестидесяти кадрах в секунду
    TICK = 16

    def get_time(self):
        return self.TICK

    def tick(self, fps=0):
        return self.TICK


pygame.time.Clock = SteadyClock


class VideoTab(Settings):
    """Настройки, открытые на втором разделе.

    Разделы верстаются по-разному — в одном две строки, в другом шесть, — и
    хеш первого о втором ничего не говорит.
    """

    def __init__(self, *values):
        super().__init__(*values)
        self.tab = 1
        self.build()


SCREENS = (
    ("статистика", lambda: Statistic(canvas, 200, path).menu()),
    ("обучение", lambda: Instruction(canvas, 200, path).menu()),
    ("титры", lambda: About(canvas, 200, os.path.join(path, "config.json")).menu()),
    ("достижения", lambda: Achievements(canvas, 200, path).menu()),
    ("титулы", lambda: Titles(canvas, 200, path).menu()),
    ("настройки", lambda: Settings(canvas, 200, path).menu()),
    ("настройки, видео", lambda: VideoTab(canvas, 200, path).menu()),
    ("задания", lambda: Play(canvas, 200, path).menu()),
    ("завершение", lambda: GameOver(canvas, 200, path, True, 14, 300, 3)),
    ("меню", lambda: make_menu(canvas, 200, path).menu()),
)

only = sys.argv[1:]

# Экран завершения при каждом создании дописывает опыт и партии в сохранение,
# а меню и статистика показывают их. Из-за этого хеш зависел бы от того,
# сколько экранов и видов отрисовали до него. Возвращаем сохранение в
# исходное перед каждым экраном.
STATISTIC = os.path.join(path, "statistic.json")
with open(STATISTIC, encoding="utf-8") as source:
    PRISTINE = source.read()


def reset_save():
    with open(STATISTIC, "w", encoding="utf-8") as target:
        target.write(PRISTINE)


for name, make in SCREENS:
    if only and name not in only:
        continue

    for width, height in VIEWS:
        resize(width, height)
        frame[0] = 0
        reset_save()
        canvas.fill((0, 0, 0))  # чтобы в хеш не попало нарисованное прошлым экраном
        try:
            make()
        except (Done, SystemExit):
            pass

        canvas_width, canvas_height = window.design_size()
        view = canvas.subsurface((0, 0, canvas_width, canvas_height))
        digest = hashlib.sha256(pygame.image.tobytes(view, "RGB")).hexdigest()[:16]
        print(f"  {name:11} {width}x{height}: {digest}")
