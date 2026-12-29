"""Заставка и переход из неё в меню.

Три вещи, которые на глаз проверить трудно:

- заставка идёт по часам, а не по кадрам игры. Когда-то на каждый кадр игры
  шёл кадр ролика: при 30 кадрах в секунду он тянулся вдвое дольше звука, при
  120 — кончался вдвое раньше и обрывал звук на главном ударе;
- Delete сбрасывает данные только удержанием, с полосой под надписью, и
  заставка ждёт, пока его держат. Раньше хватало случайного нажатия;
- меню проступает сквозь последний кадр заставки, а не встаёт разом.

Время подменяем: часы заставки и её Clock идут ровно на кадр за проход, так
что проверка не ждёт по-настоящему и не зависит от загрузки машины. Сцену
подменяем чёрной: рисунок стережёт check_splash_scene.py.
"""
import sys

from harness import TICK, Ticking, make_menu, report, resize, start

import pygame

from data.python import draw, menu as menu_module
from data.python.menu import RESET_HOLD, RESET_SHOWN, VEIL_TIME

path, canvas = start({"mission": "5"})
problems = []

#: Сколько идёт заставка проверки, мс
FILM_TIME = 4850

clock_now = [0.0]


class Scene:
    """Чёрная сцена; помнит, какие моменты у неё просили и под какое окно"""
    LENGTH = FILM_TIME

    def __init__(self, size, theme, shaking=True):
        self.sizes = [size]
        self.theme, self.shaking = theme, shaking
        self.moments = []
        scenes.append(self)

    def fit(self, size):
        if size != self.sizes[-1]:
            self.sizes.append(size)

    def draw(self, target, moment):
        self.moments.append(moment)
        target.fill((0, 0, 0), pygame.Rect((0, 0), self.sizes[-1]))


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


scenes, sounds, resets = [], [], []


def sound(_path):
    sounds.append(Sound())
    return sounds[-1]


menu_module.Splash = Scene
menu_module.get_sound = sound
menu_module.now = lambda: clock_now[0]
menu_module.play_sound = lambda *a, **k: None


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
    menu_module.keyboard_held = lambda key: key == pygame.K_BACKSPACE and backspace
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


# --- заставка идёт по часам -------------------------------------------------
print("=== заставка идёт по часам, а не по кадрам ===")
resize(1366)

for fps in (30, 60, 90, 120):
    scenes.clear()
    sounds.clear()
    page, frame, lasted, _ = splash(fps)
    moments = scenes[-1].moments
    calls = sounds[-1].calls
    print(f"  {fps} кадров/с: заставка {lasted:.0f} мс (сцена {FILM_TIME}), "
          f"кадров {len(moments)}; звук {calls}")

    # Допуск — кадр игры: конец узнают на следующем
    if not FILM_TIME <= lasted <= FILM_TIME + 1000 / fps + 1:
        problems.append(f"{fps} кадров/с: заставка шла {lasted:.0f} мс вместо {FILM_TIME}")
    if any(abs(moment - (i + 1) * 1000 / fps) > 1 for i, moment in enumerate(moments)):
        problems.append(f"{fps} кадров/с: сцену рисуют не на том моменте, что на часах")
    if calls != ["play", ("fadeout", VEIL_TIME)]:
        problems.append(f"{fps} кадров/с: звук обошёлся не так: {calls}")
    if frame is None or frame.get_size() != tuple(menu_module.design_size()):
        problems.append(f"{fps} кадров/с: заставка не отдала свой последний кадр")
    if page.wiped is not None:
        problems.append(f"{fps} кадров/с: данные сброшены без Delete")

# --- Delete сбрасывает данные только удержанием -----------------------------
print()
print("=== Delete — удержанием ===")


def light(shot, top, bottom):
    """Рамка и число светлых точек в полосе кадра; высоты — в долях"""
    strip = shot.subsurface(pygame.Rect(0, round(shot.get_height() * top), shot.get_width(),
                                        round(shot.get_height() * (bottom - top))))
    found = pygame.mask.from_threshold(strip, (255, 255, 255), (155, 155, 155, 255))
    rects = found.get_bounding_rects()
    return found.count(), rects[0].unionall(rects[1:]) if rects else pygame.Rect(0, 0, 0, 0)


def bar_pixels(shot):
    """Сколько светлого в полосе удержания: она под надписью, у самого низа"""
    return light(shot, 0.965, 1)[0]


def told(shot):
    """Надпись над полосой — точками: по ним и видно, та же она или другая"""
    height = shot.get_height()
    return pygame.image.tobytes(shot.subsurface(
        pygame.Rect(0, round(height * 0.9), shot.get_width(), round(height * 0.063))), "RGB")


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
      f"после сброса {full} пикселей; заставка {lasted:.0f} мс")
if len(resets) != 1 or abs(resets[0] - RESET_HOLD) > 2 * 1000 / 60:
    problems.append(f"удержание сбросило данные не так: {resets}")
if page.wiped is not True:
    problems.append(f"после сброса меню не знает о нём: wiped {page.wiped!r}")
if not 0.4 < half / max(1, full) < 0.6:
    problems.append(f"полоса не наливается: на середине {half}, после сброса {full}")

# Начали держать под конец — заставка ждёт, пока доналивается, и ещё
# держит надпись о сбросе
resets.clear()
late = FILM_TIME - 500
page, _frame, lasted, shots = splash(60, delete=lambda t: t >= late, shots=(FILM_TIME + 300,))
wanted = late + RESET_HOLD + RESET_SHOWN
print(f"  начали держать за 0,5 с до конца: сброс в {resets} мс, заставка {lasted:.0f} мс "
      f"(ждали около {wanted:.0f})")
if len(resets) != 1:
    problems.append("удержание, начатое под конец заставки, оборвалось вместе с ней")
if not light(shots[FILM_TIME + 300], 0.9, 0.963)[0]:
    problems.append("заставка кончилась, Delete держат, а надпись о том, что будет, погасла")
if abs(lasted - wanted) > 3 * 1000 / 60:
    problems.append(f"заставка после сброса шла {lasted:.0f} мс, ждали {wanted:.0f}")

# Начали под конец и бросили — заставка кончается, как только отпустили
resets.clear()
page, _frame, lasted, _shots = splash(60, delete=lambda t: late <= t < late + 1000)
print(f"  начали под конец и бросили: сброшено {len(resets)}, заставка {lasted:.0f} мс")
if resets or abs(lasted - (late + 1000)) > 2 * 1000 / 60:
    problems.append(f"брошенное под конец удержание: сброс {resets}, заставка {lasted:.0f} мс")

# Файл занят — не падаем, а говорим, что не вышло: и не то же, что при удаче
done = told(splash(60, delete=lambda t: True, shots=(2000,))[3][2000])
page, _frame, _lasted, shots = splash(60, delete=lambda t: True, fail=True, shots=(1000, 2000))
failed, asked = told(shots[2000]), told(shots[1000])
print(f"  файл занят: wiped {page.wiped!r}, своя надпись {'есть' if failed not in (done, asked) else 'НЕТ'}")
if len({failed, done, asked}) != 3:
    problems.append("просьба держать, удачный сброс и неудачный подписаны одинаково")
if page.wiped is not False:
    problems.append(f"сброс, которому не отдали файл, кончился так: {page.wiped!r}")

# Геймпад: удержанный Y сбрасывает так же, как Delete. Клавиатурный
# Backspace — нет: Y и есть Backspace, но в надписи сказано про DEL. На Mac
# эта клавиша и подписана Delete, там сбрасывает и она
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
if bool(by_backspace) != (sys.platform == "darwin"):
    problems.append(f"клавиатурный Backspace на заставке: сброс в {by_backspace}")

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

# Надпись говорит и про Y — только с геймпадом, она длиннее. К концу заставки
# гаснет: сквозь последний кадр проступает меню, а там сбрасывать нечем
wide = {}
for pad in (None, lambda t: False):
    page, last, _lasted, shots = splash(60, pad=pad, shots=(2000,))
    wide[pad is not None] = light(shots[2000], 0.9, 0.963)[1].width
    if light(last, 0.9, 1)[0]:
        problems.append("надпись про сброс осталась на последнем кадре и поедет в меню")
print(f"  ширина надписи: без геймпада {wide[False]}, с геймпадом {wide[True]}")
if not wide[False] or wide[True] < wide[False] * 1.05:
    problems.append(f"про Y надпись не говорит: ширина {wide}")

# После сброса итог один и тот же, чем бы ни сбросили
page, _frame, _lasted, shots = splash(60, pad=lambda t: True, shots=(2000,))
if told(shots[2000]) != done:
    problems.append("после сброса с геймпада надпись не та, что с клавиатуры")

# Картинок заставки нет — сразу в меню, а не падать
def broken(*_args, **_kwargs):
    raise FileNotFoundError("afanasy.webp")


menu_module.Splash = broken
page, frame, lasted, _shots = splash(60)
menu_module.Splash = Scene
print(f"  без картинок: кадр {frame!r}, прошло {lasted:.0f} мс")
if frame is not None or lasted:
    problems.append("без картинок заставка не уступила место меню")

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

# Полоса и надпись — на экране при любой ширине, посередине и не у края
for width, height in ((1024, 768), (2560, 1080), (3840, 1080)):
    resize(width, height)
    page, _frame, _lasted, shots = splash(60, delete=lambda t: True, pad=lambda t: False,
                                          shots=(750,))
    seen = bar_pixels(shots[750])
    count, text = light(shots[750], 0.9, 0.963)
    page, _frame, _lasted, late_shots = splash(60, delete=lambda t: True, fail=True, shots=(2000,))
    longest = light(late_shots[2000], 0.9, 0.963)[1]
    size = shots[750].get_width()
    print(f"  {width}x{height}: полоса на середине — {seen} пикселей; надпись {text}, "
          f"самая длинная {longest}")
    if not seen:
        problems.append(f"{width}x{height}: полосы удержания на экране нет")
    for one in (text, longest):
        if not one.width or one.left < size * 0.02 or one.right > size * 0.98 \
                or abs(one.centerx - size / 2) > 4:
            problems.append(f"{width}x{height}: надпись не посередине или у края: {one}")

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
if scenes[-1].sizes[-1] != grown["size"]:
    problems.append(f"сцена не узнала о новом размере окна: {scenes[-1].sizes}")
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
