"""Окно и разрешения: пропорция, холст, место под подпись и память о размере.

Разрешение вне диапазона пропорций дало бы поля по краям, слишком длинная
подпись налезла бы на стрелку выбора, а высота холста должна попадать в одну
из двух, под которые свёрстаны экраны.

Здесь же две вещи про само окно: под какой монитор игра открывается в первый
раз и переживает ли перезапуск размер, до которого её растянули мышью.
"""
import os
import sys

from harness import click_events, report, start, switch_monitor

import pygame

from data.python import window
from data.python.window import (MAX_ASPECT, MIN_ASPECT, MIN_DESIGN_HEIGHT,
                                closest_size, design_height)
from data.python.assets import custom_font, get_font
from data.python.saves import SCREEN_SIZES, SETTING_VALUES

#: Между стрелками выбора: левая стоит на 450, правая на 900, значение с 500
LABEL_ROOM = 400

#: Насколько подпись пропорции может расходиться с настоящей. «21:9» —
#: расхожее название для 64:27, то есть для 2560x1080, и точным оно не было
#: никогда: 21/9 это 2.333, а на деле 2.370.
ASPECT_TOLERANCE = 0.05

switch_monitor()
path, canvas = start()
problems = []
font = get_font(custom_font(2), 50)

for size, aspect in SCREEN_SIZES.items():
    width, height = map(int, size.split("x"))
    ratio = width / height
    label = f"{size}, {aspect}"
    room = font.size(label)[0]

    bad = []
    if not MIN_ASPECT - 1e-9 <= ratio <= MAX_ASPECT:
        bad.append(f"пропорция {ratio:.3f} вне диапазона")
    left, right = (int(part) for part in aspect.split(":"))
    if abs(ratio - left / right) > ASPECT_TOLERANCE:
        bad.append(f"подпись {aspect} не совпадает с {ratio:.3f}")
    # Холст равен высоте экрана — растягивать картинку не приходится
    if design_height(height) != max(height, MIN_DESIGN_HEIGHT):
        bad.append(f"холст {design_height(height)} против экрана {height}")
    if room > LABEL_ROOM:
        bad.append(f"подпись {room} px не влезает в {LABEL_ROOM}")

    print(f"  {size:>9} {aspect:>5}: холст {design_height(height)}, подпись {room:3} px"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)

allowed, default = SETTING_VALUES["screensize"]
if default not in allowed:
    problems.append(f"исходное разрешение {default} не из списка")
print(f"\n  разрешений {len(allowed)}, исходное {default}")

# Какие разрешения игра рисует один к одному. Холст она заводит по самому
# высокому рабочему столу, а используемую часть подгоняет под окно; драйвер
# без окна сообщает рабочий стол 1024x768, поэтому холст подставляем сами.
#
#: Разрешения, которые игра масштабирует. Пусто: последним тут стояло
#: 1280x720, пока холст не научился опускаться до 720 — держал его экран
#: настроек, где строки наезжали на опасную зону.
SCALED = set()

print()
print("=== какие разрешения идут один к одному ===")
tallest = max(int(size.split("x")[1]) for size in SCREEN_SIZES)
window._canvas = pygame.Surface((round(tallest * MAX_ASPECT), tallest))

for size in SCREEN_SIZES:
    width, height = (int(part) for part in size.split("x"))
    window._window = pygame.display.set_mode((width, height))
    window._view = None
    window._fit_view()

    view = window._view
    one_to_one = view == (width, height)
    print(f"  {size:>9}: холст {view[0]}x{view[1]}"
          f"{'' if one_to_one else f' — масштаб {width / view[0]:.3f}'}")

    if one_to_one and size in SCALED:
        problems.append(f"{size} больше не масштабируется — убрать его из SCALED")
    elif not one_to_one and size not in SCALED:
        problems.append(f"{size} рисуется холстом {view[0]}x{view[1]}, "
                        f"а масштабироваться не должно")

# Настоящему монитору поля не достаются. Пропорцию холста держат в пределах
# MIN_ASPECT..MAX_ASPECT, и за нижним пределом холст выходит шире окна, а
# потом ужимается в него целиком: на 5:4 это были поля по 32 пикселя сверху и
# снизу. Перечислены формы, которые правда встречаются, — от самой узкой
# (1280x1024) до сверхширокой.
print()
print("=== настоящему монитору не достаётся полей ===")

REAL_MONITORS = ((1280, 1024, "5:4"), (1024, 768, "4:3"), (1600, 1200, "4:3"),
                 (1280, 800, "16:10"), (1920, 1200, "16:10"),
                 (1280, 720, "16:9"), (1920, 1080, "16:9"), (2560, 1440, "16:9"),
                 (2560, 1080, "21:9"), (3440, 1440, "21:9"), (5120, 1440, "32:9"))

for width, height, shape in REAL_MONITORS:
    window._window = pygame.display.set_mode((width, height))
    window._view = None
    window._fit_view()
    view = window._view

    # Холст вписывается в окно целиком, сохраняя пропорцию: где он не равен
    # окну, там по краям и остаются поля
    scale = min(width / view[0], height / view[1])
    bars = (height - round(view[1] * scale)) // 2

    print(f"  {width}x{height} {shape:>5}: холст {view[0]}x{view[1]}"
          f"{'' if not bars else f' — поля по {bars} сверху и снизу'}")
    if view != (width, height):
        problems.append(f"монитору {width}x{height} ({shape}) достаётся холст "
                        f"{view[0]}x{view[1]}, а не его собственный")

# Первый запуск открывается во весь экран под нынешний монитор: берём самое
# большое из разрешений, какое в него влезает. Прежде игра начиналась окном
# 1366x768 независимо от экрана.
print()
print("=== подбор под монитор при первом запуске ===")
for desktop, want in (((1920, 1080), "1920x1080"),
                      ((2560, 1440), "2560x1440"),
                      ((1366, 768), "1366x768"),
                      ((1920, 1200), "1920x1200"),
                      ((3840, 2160), "2560x1440"),   # больше нашего списка
                      ((1280, 1024), "1280x1024"),   # 5:4 — своё, с тех пор
                                                     # как оно есть в списке
                      ((800, 600), "1024x768")):     # не влезает ничего
    got = closest_size(list(SCREEN_SIZES), desktop)
    width, height = (int(part) for part in got.split("x"))

    bad = []
    if got != want:
        bad.append(f"{desktop[0]}x{desktop[1]}: подобрали {got}, ждали {want}")
    # Просить у монитора больше, чем он умеет, незачем — кроме случая, когда
    # в него не влезает даже наименьшее из наших разрешений
    if (width > desktop[0] or height > desktop[1]) and desktop >= (1024, 768):
        bad.append(f"{desktop[0]}x{desktop[1]}: окно {got} шире монитора")

    print(f"  монитор {desktop[0]}x{desktop[1]}: окно {got}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)

# И режим при этом полноэкранный: безрамочное окно ниже монитора оставило бы
# по краям полосы рабочего стола
import tempfile

from data.python.saves import extract_files, get_values, package
from data.python.window import match_desktop

fresh = tempfile.mkdtemp(prefix="sea-battle-first-")
extract_files(package(), fresh, a=True)
first = os.path.join(fresh, "config.json")

match_desktop(first, list(SCREEN_SIZES))
mode, size = get_values(first, "screenmode", "screensize")

print(f"  первый запуск: режим {mode}, разрешение {size}")
if mode != "fullscreen":
    problems.append(f"первый запуск в режиме {mode}, ждали fullscreen")

# Восстановление настроек — тот же случай: режим с разрешением взялись бы из
# эталона, то есть окном 1366x768 на любом мониторе. Игра должна понять, что
# их потеряли, и подобрать заново.
print()
print("=== после восстановления настроек ===")

from data.python.saves import repair_saves, set_values

FILES = ("config.json", "achievements.sqlite", "statistic.json")


def spoiled(make):
    """Свежая папка сохранения, которую портят перед проверкой"""
    folder = tempfile.mkdtemp(prefix="sea-battle-repair-")
    extract_files(package(), folder, a=True)
    make(os.path.join(folder, "config.json"))

    return folder


CASES = (
    ("всё цело", lambda config: None, False),
    ("конфиг испорчен", lambda config: open(config, "w").write("{"), True),
    ("конфига нет", os.unlink, True),
    ("сброшен режим экрана",
     lambda config: set_values(config, {"screenmode": "чтоугодно"}), True),
    ("сброшена только тема",
     lambda config: set_values(config, {"theme": "чтоугодно"}), False),
)

for name, spoil, want in CASES:
    _broken, lost = repair_saves(spoiled(spoil), package(), FILES)

    print(f"  {name}: настройки экрана {'потеряны' if lost else 'на месте'}")
    if lost is not want:
        problems.append(f"{name}: потеряны = {lost}, ждали {want}")

# Размер, до которого игрок растянул окно мышью, переживает перезапуск.
# Настройкой он не задаётся и потому никуда не попадал: окно каждый раз
# открывалось прежним.
print()
print("=== размер окна помнится между запусками ===")

import pygame

from data.python import window
from data.python.saves import get_setting, set_values

config = os.path.join(path, "config.json")


def restart():
    """Как новый процесс: состояние модуля с прошлого запуска не наследуется"""
    window._window, window._screenmode = None, None
    window.create_window(path)

    return window._window.get_size()


set_values(config, {"screenmode": "window"})
opened = restart()

window._window = pygame.display.set_mode((1700, 1000), pygame.RESIZABLE)
pygame.display.set_window_position((120, 60))
window.remember_window()

saved = get_setting(config, window.WINDOW_SIZE_KEY, "нет")
spot = get_setting(config, window.WINDOW_SPOT_KEY, "нет")
again = restart()

print(f"  впервые {opened[0]}x{opened[1]}, растянули до 1700x1000 и сдвинули на "
      f"120,60 — записали {saved} и {spot}, после перезапуска {again[0]}x{again[1]}")
if saved != "1700x1000":
    problems.append(f"записали размер {saved} вместо 1700x1000")
if spot != "120,60":
    problems.append(f"записали место {spot} вместо 120,60")
if again != (1700, 1000):
    problems.append(f"после перезапуска окно {again}, ждали (1700, 1000)")

for value, want in (("400x300", window.MIN_WINDOW_SIZE), ("мусор", window.DEFAULT_WINDOW_SIZE)):
    set_values(config, {window.WINDOW_SIZE_KEY: value})
    got = restart()

    print(f"  из записи {value!r} вышло {got[0]}x{got[1]}")
    if got != tuple(want):
        problems.append(f"из {value!r} вышло {got}, ждали {tuple(want)}")

# Самое малое окно рисуется один к одному. Ужать его ниже холста значило бы
# показывать картинку, ужатую системой, — то самое мыло, ради которого высоту
# холста и опускали до 720. Ужать его выше холста тоже незачем: игрок не смог
# бы дотянуть окно до размера, который рисуется правильно.
print()
print("=== самое малое окно ===")

smallest = window.fit_window_size(1, 1)
window._window = pygame.display.set_mode(smallest, pygame.RESIZABLE)
window._fit_view()
view = window.design_size()

print(f"  меньше {smallest[0]}x{smallest[1]} не ужать, холст при этом "
      f"{view[0]}x{view[1]}")
if smallest != tuple(window.MIN_WINDOW_SIZE):
    problems.append(f"тянули в единицу, вышло {smallest}, "
                    f"ждали {tuple(window.MIN_WINDOW_SIZE)}")
if view != smallest:
    problems.append(f"на окне {smallest} холст {view} — картинка масштабируется")
if window.MIN_WINDOW_SIZE[1] != MIN_DESIGN_HEIGHT:
    problems.append(f"окно ужимается до {window.MIN_WINDOW_SIZE[1]}, "
                    f"а холст до {MIN_DESIGN_HEIGHT}")

# Без рамки размер берётся у монитора, а не из настройки. Иначе выбранное
# разрешение меньше монитора оставляло по краям полосы рабочего стола, а
# строка разрешения обещала бы то, чего в этом режиме не бывает.
print()
print("=== без рамки — во весь монитор ===")

desktop = window.desktop_size()
biggest = max(SCREEN_SIZES, key=lambda size: int(size.split("x")[0]))
smallest_size = min(SCREEN_SIZES, key=lambda size: int(size.split("x")[0]))

for size in (smallest_size, biggest):
    set_values(config, {"screenmode": "noframe", "screensize": size})
    got = restart()

    print(f"  в настройках {size} — окно {got[0]}x{got[1]}")
    if got != desktop:
        problems.append(f"без рамки при {size} окно {got}, а монитор {desktop}")

# Разрешение спрашивают только там, где его правда выбирают
from data.python.settings import Settings  # noqa: E402

for mode, spins in (("window", False), ("noframe", False), ("fullscreen", True)):
    set_values(config, {"screenmode": mode, "screensize": biggest})
    page = Settings(canvas, 200, path)
    _caption, value, *_colors = page.texts()["screensize"]

    print(f"  {mode}: разрешение показано как {value!r}, крутится "
          f"{page.adjustable('screensize')}")
    if page.adjustable("screensize") != spins:
        problems.append(f"в режиме {mode} разрешение крутится "
                        f"{page.adjustable('screensize')}, ждали {spins}")
    if spins and value in Settings.SIZE_INSTEAD.values():
        problems.append(f"в режиме {mode} вместо разрешения подпись {value!r}")
    if not spins and value != page.size_instead:
        problems.append(f"в режиме {mode} разрешение подписано {value!r}")

# Окно, развёрнутое кнопкой системы, — это не размер: система помнит, каким
# оно было до разворота, и возвращает туда по щелчку. Поэтому у него свой
# ключ, а размер и место при этом не перезаписываются: иначе прежнее окно
# потерялось бы и возвращаться стало бы некуда.
print()
print("=== развёрнутое окно ===")

set_values(config, {window.WINDOW_SIZE_KEY: "1700x1000",
                    window.WINDOW_SPOT_KEY: "120,60"})
window._window = pygame.display.set_mode((1700, 1000), pygame.RESIZABLE)
window._screenmode = "window"

# Событие разворота приходит от системы; стенду её не спросить, поэтому
# гоним его через тот же get_events, что разбирает окно в игре
pygame.event.post(pygame.event.Event(pygame.WINDOWMAXIMIZED))
window.get_events()
grew = window._maximized

# В развёрнутом окне игрок его не двигал: размер и место должны уцелеть
window._window = pygame.display.set_mode((1920, 1040), pygame.RESIZABLE)
window.remember_window()

kept_size = get_setting(config, window.WINDOW_SIZE_KEY, "нет")
kept_spot = get_setting(config, window.WINDOW_SPOT_KEY, "нет")
flag = window.saved_window_max(config)

print(f"  развернули: флаг {grew}, записано {flag}; размер и место уцелели: "
      f"{kept_size} и {kept_spot}")
if not grew:
    problems.append("событие разворота не запомнилось")
if not flag:
    problems.append("развёрнутое окно не записалось в сохранение")
if (kept_size, kept_spot) != ("1700x1000", "120,60"):
    problems.append(f"развёрнутое окно затёрло свой прежний размер: "
                    f"{kept_size} и {kept_spot}")

# Отвлёкся ли игрок от окна. Спрашивают это из чужого потока — отметка сессии
# на GameJolt, — а разбирает событие главный, поэтому флаг живёт в окне.
# Свёрнутое считаем забытым наравне с потерявшим фокус.
for event, expected in ((pygame.WINDOWFOCUSLOST, False),
                        (pygame.WINDOWFOCUSGAINED, True),
                        (pygame.WINDOWMINIMIZED, False),
                        (pygame.WINDOWRESTORED, True)):
    pygame.event.post(pygame.event.Event(event))
    window.get_events()

    got = window.focused()
    print(f"  {pygame.event.event_name(event)}: смотрят в окно — {got}")
    if got != expected:
        problems.append(f"после {pygame.event.event_name(event)} фокус {got}")

# Свернули обратно — записывается снова размер, и флаг гаснет
pygame.event.post(pygame.event.Event(pygame.WINDOWRESTORED))
window.get_events()
window._window = pygame.display.set_mode((1500, 900), pygame.RESIZABLE)
pygame.display.set_window_position((80, 40))
window.remember_window()

print(f"  свернули обратно: флаг {window.saved_window_max(config)}, размер "
      f"{get_setting(config, window.WINDOW_SIZE_KEY, 'нет')}")
if window.saved_window_max(config):
    problems.append("флаг разворота не погас после возврата к окну")
if get_setting(config, window.WINDOW_SIZE_KEY, "нет") != "1500x900":
    problems.append("после возврата к окну размер не записался")

# Место с чужого монитора не должно увести окно за край — вместе с
# заголовком, за который его двигают. Мониторов несколько — раскладку их
# система не сообщает, и записи доверяем как есть.
print()
print("=== место окна и края экрана ===")

standing = pygame.display.get_desktop_sizes
# Проверяем прежний запасной путь: реальные мониторы Windows к этим
# подставным размерам рабочего стола отношения не имеют.
standing_monitors = window.monitor_rects
window.monitor_rects = lambda: []
WINDOW = (1500, 900)

for desktops, spot, want in ((((1920, 1080),), (120, 60), (120, 60)),
                             (((1920, 1080),), (-40, -10), (0, 0)),
                             (((1920, 1080),), (5000, 5000), (420, 180)),
                             (((1920, 1080), (1920, 1080)), (-1800, 100), (-1800, 100))):
    pygame.display.get_desktop_sizes = lambda sizes=desktops: list(sizes)
    got = window.visible_spot(*spot, WINDOW)

    print(f"  мониторов {len(desktops)}, записано {spot} -> {got}")
    if got != want:
        problems.append(f"место {spot} при {len(desktops)} мониторах: {got}, ждали {want}")

pygame.display.get_desktop_sizes = standing
window.monitor_rects = standing_monitors

# Кнопка «Восстановить настройки» в опасной зоне подменяет config.json
# эталонным сама, не через repair_saves, — режим она подбирает тоже сама
print()
print("=== кнопка «Восстановить настройки» ===")

from harness import set_events
from data.python import settings as settings_module

#: Чем кончилась кнопка: перезапуском или простым выходом
endings = []


def leave(remember=True):
    """Настоящий выход, только без гашения pygame: стенду он нужен живым"""
    if remember:
        window.remember_window()


def relaunch(remember=True):
    endings.append("перезапуск")
    leave(remember)


def close(remember=True):
    endings.append("выход")
    leave(remember)


settings_module.restart, settings_module.terminate = relaunch, close
set_events(lambda: [], "settings")

# Играем в растянутом окне: его размер и место лежат в том же файле, что и
# настройки, и запись их при выходе переживала восстановление
window._window = pygame.display.set_mode((1700, 1000), pygame.RESIZABLE)
window._screenmode = "window"
window.remember_window()

set_values(config, {"screenmode": "window", "screensize": "1280x720", "theme": "night"})
before = get_values(config, "screenmode", "screensize")
kept = (get_setting(config, window.WINDOW_SIZE_KEY, "нет"),
        get_setting(config, window.WINDOW_SPOT_KEY, "нет"))

danger = settings_module.Settings(canvas, 200, path)
danger.build()
for event in click_events(danger.recovery_settings, button=3):
    danger.handle(event)

after = get_values(config, "screenmode", "screensize", "theme")
left = (get_setting(config, window.WINDOW_SIZE_KEY, "нет"),
        get_setting(config, window.WINDOW_SPOT_KEY, "нет"))

print(f"  было {before[0]} {before[1]} -> стало {after[0]} {after[1]}, тема {after[2]}")
print(f"  окно было записано как {kept[0]} {kept[1]}, после кнопки {left[0]} {left[1]}")
if after[0] != "fullscreen":
    problems.append(f"после кнопки режим {after[0]}, ждали fullscreen")
if left != ("нет", "нет"):
    problems.append(f"после кнопки окно осталось записанным как {left}")
if after[2] != SETTING_VALUES["theme"][1]:
    problems.append(f"после кнопки тема {after[2]}, а настройки должны быть эталонными")

# Восстановленные настройки читаются при запуске — игра поднимается заново
# сама, а не закрывается в ожидании, что игрок запустит её снова
print(f"  кнопка кончилась: {endings}")
if endings != ["перезапуск"]:
    problems.append(f"«Восстановить настройки» кончилась не перезапуском: {endings}")

# --- полный экран по F11 ----------------------------------------------------

# F11 уводит в полный экран и обратно в окно. Ловится клавиша в get_events —
# там же, где переводятся координаты мыши, — поэтому проверяем не сам
# переключатель, а настоящий путь: кладём событие в очередь и спрашиваем
# события так, как их спрашивает каждый экран.
print()
print("=== F11 уводит в полный экран и обратно ===")

#: Разрешение, выставленное в настройках: в полный экран уходят именно им
FULL_SIZE = "1280x720"

set_values(config, {"screenmode": "window", "screensize": FULL_SIZE})
canvas, _fps = window.create_window(path)
held = canvas


def press_f11():
    """Нажать F11 так, как её нажимает игрок: событием в очереди"""
    pygame.event.clear()
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F11,
                                         mod=0, unicode=""))
    passed = window.get_events()

    return get_values(config, "screenmode")[0], passed


ways = []
for step, wanted in (("из окна", "fullscreen"),
                     ("из полного экрана", "window")):
    mode, passed = press_f11()
    ways.append((step, mode, len(passed), window._window.get_size()))

    print(f"  {step}: режим {mode}, окно {window._window.get_size()}, "
          f"до экрана дошло событий {len(passed)}")

    if mode != wanted:
        problems.append(f"F11 {step}: режим {mode}, ждали {wanted}")
    if passed:
        problems.append(f"F11 {step}: до экрана дошло {len(passed)} событий — "
                        f"клавиша должна оставаться в get_events")

    # Холст экранам отдан один раз, и подменять его нельзя: они рисуют в него
    # из своих полей, а F11 жмут посреди партии
    if window._canvas is not held:
        problems.append(f"F11 {step}: холст подменили — открытые экраны "
                        f"остались бы рисовать в прежнюю поверхность")

# В полный экран уходим тем разрешением, что стоит в настройках. Если до
# полного экрана дело не дошло вовсе, про это уже сказано выше — здесь молчим,
# а не падаем на пустом списке
full = next((size for _step, mode, _passed, size in ways if mode == "fullscreen"), None)
if full is not None and full != tuple(map(int, FULL_SIZE.split("x"))):
    problems.append(f"F11 открыл полный экран размером {full}, а в настройках "
                    f"{FULL_SIZE}")

# Из безрамочного — тоже в полный экран, а не обратно в окно
set_values(config, {"screenmode": "noframe"})
window.create_window(path)
mode, _passed = press_f11()

print(f"  из безрамочного: режим {mode}")
if mode != "fullscreen":
    problems.append(f"F11 из безрамочного: режим {mode}, ждали fullscreen")

sys.exit(report("окно и разрешения", problems))
