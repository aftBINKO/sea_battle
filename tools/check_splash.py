"""Заставка и переход из неё в меню.

Три вещи, которые на глаз проверить трудно:

- ролик идёт по часам, а не по кадрам игры. Раньше на каждый кадр игры шёл
  кадр видео: при 30 кадрах в секунду ролик тянулся вдвое дольше звука, при
  120 — кончался вдвое раньше и обрывал звук на главном ударе;
- Delete сбрасывает данные только удержанием, с полосой под надписью ролика,
  и заставка ждёт, пока его держат. Раньше хватало случайного нажатия;
- меню проступает сквозь последний кадр заставки, а не встаёт разом.

Время подменяем: часы заставки и её Clock идут ровно на кадр за проход, так
что проверка не ждёт по-настоящему и не зависит от загрузки машины.
"""
import sys

import numpy

from harness import TICK, Ticking, make_menu, report, resize, start

import pygame

from data.python import draw, menu as menu_module
from data.python.menu import (RESET_HOLD, RESET_SHOWN, VEIL_TIME,
                              VIDEO_RATE)

path, canvas = start({"mission": "5"})
problems = []

#: Ролик проверки: столько кадров под VIDEO_RATE — четыре секунды, как настоящий
FILM_FRAMES = 4 * VIDEO_RATE
FILM_TIME = 1000 * FILM_FRAMES / VIDEO_RATE

clock_now = [0.0]


class Film:
    """Ролик из чёрных кадров; считает, сколько кадров из него достали"""

    def __init__(self, _path):
        self.left = FILM_FRAMES
        self.taken = 0

    def read(self):
        if self.left <= 0:
            return False, None
        self.left -= 1
        self.taken += 1
        return True, numpy.zeros((72, 128, 3), numpy.uint8)

    def grab(self):
        return self.read()[0]

    def get(self, _prop):
        return VIDEO_RATE


class Sound:
    """Звук заставки, который записывает, что с ним делали"""

    def __init__(self):
        self.calls = []

    def play(self):
        self.calls.append("play")

    def stop(self):
        self.calls.append("stop")

    def fadeout(self, ms):
        self.calls.append(("fadeout", ms))


films, sounds, resets = [], [], []


def film(path_video):
    films.append(Film(path_video))
    return films[-1]


def sound(_path):
    sounds.append(Sound())
    return sounds[-1]


menu_module.VideoCapture = film
menu_module.get_sound = sound
menu_module.now = lambda: clock_now[0]
menu_module.play_sound = lambda *a, **k: None

# Кадр ролика чёрный, и растягивать его во весь экран незачем: на четырёх
# тысячах кадров это двадцать секунд. Полосу и надписи игра рисует сама,
# поверх — их и меряем
menu_module.draw_cover = lambda surface, _source, size: surface.fill(
    (0, 0, 0), pygame.Rect((0, 0), size))


def view():
    """Видимая часть холста — холст заведён под самое широкое окно"""
    return canvas.subsurface(pygame.Rect((0, 0), menu_module.design_size()))


def splash(fps, delete=lambda t: False, fail=False, shots=(), pad=None, backspace=False):
    """Прогнать заставку при этой частоте кадров. delete(t) — держат ли
    Delete в момент t, мс; pad(t) — держат ли Y на геймпаде, None — геймпада
    нет; backspace — зажат ли клавиатурный Backspace. Вернуть меню,
    длительность и снимки кадров"""
    step = 1000 / fps
    clock_now[0] = 0.0
    taken = {}

    class Clock:
        def tick(self, _fps=0):
            clock_now[0] += step

        def get_time(self):
            return step

    def reset(*_args, **_kwargs):
        if fail:
            raise PermissionError("файл занят")
        resets.append(clock_now[0])

    def shown():
        # Снимаем кадр, когда заставка его показала, — по ближайшему времени
        for moment in shots:
            if moment not in taken and clock_now[0] >= moment:
                taken[moment] = view().copy()

    menu_module.key_held = lambda key: (key == pygame.K_DELETE and delete(clock_now[0])) \
        or (key == pygame.K_BACKSPACE and backspace)
    menu_module.buttons_held = lambda buttons: pad is not None \
        and pygame.CONTROLLER_BUTTON_Y in buttons and pad(clock_now[0])
    menu_module.gamepad_connected = lambda: pad is not None
    menu_module.reset_saves = reset
    menu_module.present = shown
    standing = pygame.time.Clock
    pygame.time.Clock = Clock
    try:
        page = make_menu(canvas, fps, path)
        page.fps = fps
        frame = page.screensaver()
    finally:
        pygame.time.Clock = standing

    return page, frame, clock_now[0], taken


# --- ролик идёт по часам --------------------------------------------------
print("=== ролик идёт по часам, а не по кадрам ===")
resize(1366)

for fps in (30, 60, 90, 120):
    films.clear()
    sounds.clear()
    page, frame, lasted, _ = splash(fps)
    taken = films[-1].taken
    calls = sounds[-1].calls
    print(f"  {fps} кадров/с: заставка {lasted:.0f} мс (ролик {FILM_TIME:.0f}), "
          f"кадров ролика достали {taken} из {FILM_FRAMES}; звук {calls}")

    # Допуск — кадр игры и кадр ролика: конец ролика узнают на следующем
    if abs(lasted - FILM_TIME) > 1000 / fps + 1000 / VIDEO_RATE + 1:
        problems.append(f"{fps} кадров/с: заставка шла {lasted:.0f} мс вместо {FILM_TIME:.0f}")
    if taken != FILM_FRAMES:
        problems.append(f"{fps} кадров/с: достали {taken} кадров ролика из {FILM_FRAMES}")
    if calls != ["play", ("fadeout", VEIL_TIME)]:
        problems.append(f"{fps} кадров/с: звук обошёлся не так: {calls}")
    if frame is None or frame.get_size() != tuple(menu_module.design_size()):
        problems.append(f"{fps} кадров/с: заставка не отдала свой последний кадр")
    if page.wiped is not None:
        problems.append(f"{fps} кадров/с: данные сброшены без Delete")

# --- Delete сбрасывает данные только удержанием -----------------------------
print()
print("=== Delete — удержанием ===")


def bar_pixels(shot):
    """Сколько светлых пикселей внизу кадра: ролик чёрный, светлое — полоса"""
    bottom = shot.subsurface(pygame.Rect(0, shot.get_height() * 3 // 4,
                                         shot.get_width(), shot.get_height() // 4))
    raw = pygame.image.tobytes(bottom, "RGB")
    return sum(1 for i in range(0, len(raw), 3) if raw[i] > 200)


# Подержали секунду и отпустили — ничего не сбросили, полоса пропала
resets.clear()
page, _frame, lasted, shots = splash(
    60, delete=lambda t: 500 <= t < 1500, shots=(1000, 2500))
growing, gone = bar_pixels(shots[1000]), bar_pixels(shots[2500])
print(f"  держали секунду: сброшено {len(resets)} раз, полоса {growing} → {gone} пикселей")
if resets or page.wiped is not None:
    problems.append("Delete, удержанный меньше положенного, сбросил данные")
if not growing or gone:
    problems.append(f"полоса удержания не видна или не ушла: {growing} → {gone}")

# Держат с самого начала — сброс один раз и ровно по сроку
resets.clear()
page, _frame, lasted, shots = splash(60, delete=lambda t: True, shots=(750, 1600))
half, full = bar_pixels(shots[750]), bar_pixels(shots[1600])
print(f"  держат всё время: сброс в {resets} мс, полоса на середине {half}, "
      f"после сброса {full} пикселей (с надписью); заставка {lasted:.0f} мс")
if len(resets) != 1 or abs(resets[0] - RESET_HOLD) > 2 * 1000 / 60:
    problems.append(f"удержание сбросило данные не так: {resets}")
if page.wiped is not True:
    problems.append(f"после сброса меню не знает о нём: wiped {page.wiped!r}")
if not half or full <= half:
    problems.append(f"полоса не наливается: на середине {half}, после сброса {full}")

# Начали держать под конец ролика — заставка ждёт, пока доналивается, и ещё
# держит надпись о сбросе
resets.clear()
late = FILM_TIME - 500
page, _frame, lasted, _shots = splash(60, delete=lambda t: t >= late)
wanted = late + RESET_HOLD + RESET_SHOWN
print(f"  начали держать за 0,5 с до конца: сброс в {resets} мс, заставка {lasted:.0f} мс "
      f"(ждали около {wanted:.0f})")
if len(resets) != 1:
    problems.append("удержание, начатое под конец ролика, оборвалось вместе с ним")
if abs(lasted - wanted) > 3 * 1000 / 60:
    problems.append(f"заставка после сброса шла {lasted:.0f} мс, ждали {wanted:.0f}")

# Начали под конец и бросили — заставка кончается, как только отпустили
resets.clear()
page, _frame, lasted, _shots = splash(60, delete=lambda t: late <= t < late + 1000)
print(f"  начали под конец и бросили: сброшено {len(resets)}, заставка {lasted:.0f} мс")
if resets or abs(lasted - (late + 1000)) > 2 * 1000 / 60:
    problems.append(f"брошенное под конец удержание: сброс {resets}, заставка {lasted:.0f} мс")

# Файл занят — не падаем, а говорим, что не вышло
page, _frame, _lasted, shots = splash(60, delete=lambda t: True, fail=True, shots=(2000,))
print(f"  файл занят: wiped {page.wiped!r}, надпись {'есть' if bar_pixels(shots[2000]) else 'НЕТ'}")
if page.wiped is not False:
    problems.append(f"сброс, которому не отдали файл, кончился так: {page.wiped!r}")

# Геймпад: удержанный Y сбрасывает так же, как Delete. Клавиатурный
# Backspace — нет: Y и есть Backspace, но в ролике сказано про DEL
resets.clear()
page, _frame, _lasted, _shots = splash(60, pad=lambda t: True)
by_pad = list(resets)
resets.clear()
page, _frame, _lasted, _shots = splash(60, backspace=True)
by_backspace = list(resets)
resets.clear()
page, _frame, _lasted, _shots = splash(60, pad=lambda t: 500 <= t < 1500)
short_pad = list(resets)
print(f"  Y держат всё время: сброс в {by_pad}; Y секунду — {short_pad}; "
      f"Backspace на клавиатуре — {by_backspace}")
if len(by_pad) != 1 or abs(by_pad[0] - RESET_HOLD) > 2 * 1000 / 60:
    problems.append(f"удержанный Y на геймпаде сбросил данные не так: {by_pad}")
if short_pad:
    problems.append("Y, удержанный меньше положенного, сбросил данные")
if by_backspace:
    problems.append("клавиатурный Backspace на заставке сбросил данные")

# Кнопки перекрываются на 50 мс, но ни одну не держат полторы секунды.
# Смена кнопки должна сбрасывать отсчёт даже без паузы между удержаниями.
for first, second in (
    (lambda t: 100 <= t < 1000, lambda t: 950 <= t < 1800),
    (lambda t: 950 <= t < 1800, lambda t: 100 <= t < 1000),
    (lambda t: 100 <= t < 900, lambda t: 100 <= t < 1000),
):
    resets.clear()
    splash(60, delete=first, pad=second)
    if resets:
        problems.append(f"Delete и Y сложили время удержаний: сброс в {resets[0]:.0f} мс")

# При совместном начале достаточно спокойно держать обе кнопки.
resets.clear()
splash(60, delete=lambda t: True, pad=lambda t: True)
if len(resets) != 1 or not 1450 <= resets[0] <= 1550:
    problems.append(f"совместное удержание Delete и Y: сбросы {resets}")

resets.clear()
splash(60, delete=lambda t: 100 <= t < 1000, pad=lambda t: 600 <= t < 2700)
if len(resets) != 1 or not 2450 <= resets[0] <= 2550:
    problems.append(f"Y после отпускания Delete должен отсчитать 1,5 с заново: сбросы {resets}")

# Подсказка про Y — только с геймпадом: строкой над надписью ролика. Ролик
# чёрный, надпись его не рисуется — светлое над полосой и есть строка
for pad, wanted in ((None, False), (lambda t: False, True)):
    page, _frame, _lasted, shots = splash(60, pad=pad, shots=(300,))
    told = bar_pixels(shots[300])
    print(f"  геймпад {'есть' if pad else 'нет'}: строка про Y — {told} пикселей")
    if bool(told) != wanted:
        problems.append(f"строка про Y {'есть' if told else 'нет'}, а геймпад "
                        f"{'подключён' if pad else 'не подключён'}")

# После сброса строка про Y уходит: на её месте итог
page, _frame, _lasted, shots = splash(60, pad=lambda t: True, shots=(2000,))
after_pad = bar_pixels(shots[2000])
print(f"  после сброса с геймпада светлого {after_pad}, с клавиатуры {full}")
if after_pad != full:
    problems.append(f"после сброса строка про Y осталась: светлого {after_pad}, а не {full}")

# Сама кнопка: buttons_held спрашивает геймпады, а не клавиатуру
from data.python import window  # noqa: E402


class Pad:
    def __init__(self, pressed):
        self.pressed = pressed

    def get_button(self, button):
        return button in self.pressed


standing_pads = dict(window._gamepads)
window._gamepads.clear()
window._gamepads[1] = Pad({pygame.CONTROLLER_BUTTON_Y})
y_held = window.buttons_held([pygame.CONTROLLER_BUTTON_Y])
x_held = window.buttons_held([pygame.CONTROLLER_BUTTON_X])
window._gamepads.clear()
nobody = window.buttons_held([pygame.CONTROLLER_BUTTON_Y])
window._gamepads.update(standing_pads)
print(f"  buttons_held: Y на геймпаде {y_held}, X {x_held}, без геймпада {nobody}")
if (y_held, x_held, nobody) != (True, False, False):
    problems.append(f"buttons_held отвечает не так: {(y_held, x_held, nobody)}")

# Полоса — на экране при любой ширине: на очень широком окне кадр срезан
# снизу вместе с надписью ролика, и полоса упирается в край, а не уходит за него
for width, height in ((1024, 768), (2560, 1080), (3840, 1080)):
    resize(width, height)
    page, _frame, _lasted, shots = splash(60, delete=lambda t: True, shots=(750,))
    seen = bar_pixels(shots[750])

    # Надпись ролика срезана — игра пишет её сама; не срезана — не дублирует
    page, _frame, _lasted, shots = splash(60, shots=(300,))
    own = bar_pixels(shots[300])
    cropped = width / height > 2
    print(f"  {width}x{height}: полоса на середине — {seen} пикселей; своя надпись "
          f"без Delete — {own} пикселей ({'кадр срезан' if cropped else 'надпись ролика видна'})")
    if not seen:
        problems.append(f"{width}x{height}: полосы удержания на экране нет")
    if bool(own) != cropped:
        problems.append(f"{width}x{height}: своя надпись про DEL {'есть' if own else 'нет'}, "
                        f"а надпись ролика {'срезана' if cropped else 'видна'}")

    # С геймпадом своя надпись говорит и про Y — «DEL или Y», она длиннее
    if cropped:
        page, _frame, _lasted, shots = splash(60, pad=lambda t: False, shots=(300,))
        with_pad = bar_pixels(shots[300])
        print(f"    с геймпадом своя надпись — {with_pad} пикселей")
        if with_pad <= own:
            problems.append(f"{width}x{height}: своя надпись с геймпадом не говорит про Y")

# Окно сменило размер посреди заставки — мышью или F11. Полоса встаёт по
# нынешнему окну, а не по тому, что было, когда меню собирали: иначе после
# F11 с 1366×768 она висела бы на высоте 749 из 1080 — посреди кадра
resize(1366)
grown = {}


def grow_midway():
    if clock_now[0] >= 500 and not grown:
        resize(1920, 1080)
        grown["size"] = menu_module.design_size()
    elif clock_now[0] >= 1000 and "shot" not in grown:
        grown["shot"] = view().copy()


menu_module.present = grow_midway
clock_now[0] = 0
standing = pygame.time.Clock


class GrowClock:
    def tick(self, _fps=0):
        clock_now[0] += 1000 / 60

    def get_time(self):
        return 1000 / 60


pygame.time.Clock = GrowClock
menu_module.key_held = lambda key: key == pygame.K_DELETE
try:
    page = make_menu(canvas, 60, path)
    page.screensaver()
finally:
    pygame.time.Clock = standing

shot = grown["shot"]
bottom = shot.subsurface(pygame.Rect(0, shot.get_height() * 9 // 10,
                                     shot.get_width(), shot.get_height() // 10))
raw = pygame.image.tobytes(bottom, "RGB")
low = sum(1 for i in range(0, len(raw), 3) if raw[i] > 200)
print(f"  окно выросло посреди удержания до {grown['size']}: у нижнего края "
      f"светлых пикселей {low}")
if not low:
    problems.append("после смены размера окна полоса удержания не у нижнего края")
resize(1366)

# --- меню проступает сквозь кадр заставки ------------------------------------
print()
print("=== меню проступает сквозь кадр заставки ===")
resize(1366)


def veiled_menu():
    page = make_menu(canvas, 60, path)
    page.build()
    red = pygame.Surface(page.size)
    red.fill((255, 0, 0))
    page.show_through(red)
    return page


def redness(page):
    page.paint()
    r, g, b = canvas.get_at((page.size[0] // 2, page.size[1] // 3))[:3]
    return r - (g + b) / 2


# Красное мерим от самого меню, а не от нуля: тема «по времени суток» днём
# кладёт закатную фотографию, и та же точка без всякого кадра красновата.
# Проверка падала днём и проходила ночью
plain = make_menu(canvas, 60, path)
plain.build()
base = redness(plain)


# Первый кадр меню считает время от создания меню — вместе с заставкой. В
# таяние его не берём: иначе кадр пропадал бы, не успев показаться
page = veiled_menu()
page.move_lit(4000)
first = redness(page)

steps = []
while page.veil is not None and len(steps) < 200:
    page.move_lit(TICK)
    steps.append(redness(page))

lasted = len(steps) * TICK
falling = all(later <= earlier + 1 for earlier, later in zip(steps, steps[1:]))
middle = steps[len(steps) // 2] if steps else 0  # растаял на первом же кадре — шагов нет
print(f"  первый кадр после долгой заставки: красного {first:.0f}; растаял за {lasted} мс "
      f"(ждали {VEIL_TIME}), гаснет {'ровно' if falling else 'СКАЧКАМИ'}, "
      f"в середине {middle:.0f}")
if first < 240:
    problems.append(f"кадр заставки растаял на первом кадре меню: красного {first:.0f}")
if abs(lasted - VEIL_TIME) > TICK:
    problems.append(f"кадр заставки таял {lasted} мс вместо {VEIL_TIME}")
if not falling:
    problems.append("кадр заставки гаснет не монотонно")
# В середине таяния кадр виден наполовину: доля пути от фона до сплошного
# красного — около половины, на любом фоне
share = (middle - base) / (255 - base) if base < 255 else 0
if not 0.3 < share < 0.7:
    problems.append(f"в середине таяния кадр не полупрозрачен: виден на {share:.2f} "
                    f"(красного {middle:.0f} при фоне {base:.0f})")
if abs(redness(page) - base) > 2:
    problems.append(f"растаявший кадр заставки остался на меню: {redness(page):.0f} "
                    f"при фоне {base:.0f}")

# Без анимаций — меню сразу, как раньше
draw.set_motion(False)
page = veiled_menu()
print(f"  анимации выключены: кадр заставки {'есть' if page.veil is not None else 'нет'}")
if page.veil is not None:
    problems.append("при выключенных анимациях меню всё равно проступает")
draw.set_motion(True)

# Ушли в режим посреди таяния — вернувшись, кадр не дотаивает
page = veiled_menu()
page.move_lit(TICK)
page.choose(sound=False)
print(f"  ушли в режим посреди таяния: кадр {'остался' if page.veil is not None else 'брошен'}")
if page.veil is not None:
    problems.append("кадр заставки пережил уход в режим и всплывёт по возвращении")

# Окно сменило размер — кадр бросаем, а не тянем
page = veiled_menu()
page.move_lit(TICK)
resize(1600, 900)
page.size = menu_module.design_size()
page.build()
page.move_lit(TICK)
print(f"  окно сменило размер: кадр {'остался' if page.veil is not None else 'брошен'}")
if page.veil is not None:
    problems.append("кадр заставки пережил смену размера окна")

# --- сквозь кадр проступает то меню, которое показали ------------------------

# Кадр заставки сперва отдавали меню, собранному в run(), а главный цикл
# каждый круг строит своё — показанное кадра не получало, и меню вставало
# разом. Все проверки выше это пропустили: они звали show_through сами.
# Здесь идём настоящим путём — главный цикл, настоящее меню, его собственный
# кадровый цикл — и смотрим на кадры, которые ушли на экран
print()
print("=== кадр заставки на настоящем пути: главный цикл → меню ===")

sys.path.insert(0, ".")
import run as game  # noqa: E402
from data.python import screen as screen_module  # noqa: E402
from harness import Done, patch_events  # noqa: E402

resize(1366)
size = menu_module.design_size()
red = pygame.Surface(size)
red.fill((255, 0, 0))

FRAMES = 12
reds = []


def presented():
    """Кадр ушёл на экран — запоминаем, сколько в нём красного"""
    r, g, b = canvas.get_at((size[0] // 2, size[1] // 3))[:3]
    reds.append(r - (g + b) / 2)


def events():
    if len(reds) >= FRAMES:
        raise Done
    return []


def ticking_menu(screen, fps):
    """Меню главного цикла — на ровных часах: под нагрузкой настоящие часы
    отдают кадры по сотне миллисекунд, и кадр успевал растаять до замера"""
    page = make_menu(screen, fps, path)
    page.clock = Ticking(TICK)
    return page


screen_module.present = presented
patch_events(events)
game.Settings = game.Achievements = lambda *a, **k: None

try:
    game.main_loop(canvas, 60, path, make_menu(canvas, 60, path), ticking_menu,
                   lambda *a, **k: None, lambda *a, **k: None, lambda: "Игрок",
                   splash=red)
except Done:
    pass

print(f"  красного в кадрах меню: {[round(one) for one in reds]}")
if not reds or reds[0] < 240:
    problems.append(f"первый кадр меню — без кадра заставки: красного {reds[:1]}")
elif reds[-1] >= reds[0] or reds[-1] <= 0:
    problems.append(f"кадр заставки на показанном меню не тает: {reds}")

sys.exit(report("заставка и переход в меню", problems))
