"""Подсказка по клавишам (F1) и геймпад.

Подсказка общая на всю игру: F1 открывает её на любом экране, любое нажатие
закрывает и дальше не идёт. Проверяем, что она есть у каждого экрана, влезает
в самый низкий холст и не пропускает под себя ни нажатия, ни удержания.

Геймпад экраны не знают: его кнопки окно переводит в клавиши. Проверяем
перевод кнопок и стика — живого геймпада у стенда нет, поэтому события
собираем такими, какими их присылает SDL, — и что экран слышит крестовину
как стрелку.
"""
import os
import sys

from harness import Done, make_menu, report, resize, set_events, start
from data.python.saves import get_setting  # noqa: E402

import pygame

path, canvas = start({"mission": "8"})

from data.python import window  # noqa: E402
from data.python.achievements import Achievements, Titles  # noqa: E402
from data.python.custom_map import Customization  # noqa: E402
from data.python.draw import draw_key_help, help_layout, HELP_GAP, HELP_PAD  # noqa: E402
from data.python.menu import Menu, Statistic, Instruction  # noqa: E402
from data.python.play import Play, GameOver, PlayWithBot  # noqa: E402
from data.python import screen as screen_module  # noqa: E402
from data.python.screen import Screen  # noqa: E402
from data.python.settings import Settings, About  # noqa: E402

problems = []
C = pygame


def key(code, kind=pygame.KEYDOWN, mod=0):
    return pygame.event.Event(kind, key=code, mod=mod, scancode=0, unicode="")


def pad(button, kind=pygame.CONTROLLERBUTTONDOWN):
    return pygame.event.Event(kind, button=button, instance_id=0)


def stick(axis, share):
    return pygame.event.Event(pygame.CONTROLLERAXISMOTION, axis=axis, instance_id=0,
                              value=round(share * window.STICK_RANGE))


def seen(event):
    """Во что превращает событие окно: (тип, клавиша, Shift) или None"""
    got = window.translate(event)
    if got is None:
        return None

    return (pygame.event.event_name(got.type), getattr(got, "key", None),
            bool(getattr(got, "mod", 0) & pygame.KMOD_SHIFT))


print("=== подсказка открывается и закрывается ===")

opened = seen(key(pygame.K_F1)), window.help_shown()
enter = seen(key(pygame.K_RETURN)), window.help_shown()
print(f"  F1: {opened}; Enter под подсказкой: {enter}")
if opened != (None, True):
    problems.append(f"F1 не открыл подсказку или ушёл экрану: {opened}")
if enter != (None, False):
    problems.append(f"Enter под подсказкой должен только закрыть её: {enter}")

seen(key(pygame.K_F1))
click = seen(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(5, 5))), \
    window.help_shown()
seen(key(pygame.K_F1))
again = seen(key(pygame.K_F1)), window.help_shown()
print(f"  клик под подсказкой: {click}; F1 второй раз: {again}")
if click != (None, False):
    problems.append(f"клик под подсказкой должен только закрыть её: {click}")
if again != (None, False):
    problems.append(f"второй F1 не закрыл подсказку: {again}")

print("=== у каждого экрана своя подсказка, и она влезает ===")

SCREENS = (Menu, Settings, About, Achievements, Titles, Statistic, Instruction,
           Play, Customization, PlayWithBot, GameOver)

#: Слова клавиатуры и мыши: с геймпадом их в подсказке быть не должно
KEYBOARD = ("Enter", "Esc", "Tab", "F1", "F11", "WASD", "Стрелки", "Backspace",
            "PgUp", "PgDn", "Home", "End", "Пробел", "пробел", "мыши", "кнопка", "Клик")

#: И наоборот — слова геймпада без него
PAD_WORDS = ("Крестовина", "стик", "Start")

for cls in SCREENS:
    fits, steady = [], True
    probe = cls.__new__(cls)  # страницы подсказки — поля класса, экран не нужен
    for gamepad in (False, True):
        window._gamepads.clear()
        if gamepad:
            window._gamepads[0] = object()
        pages = probe.help_pages()

        for width, height in ((1024, window.MIN_DESIGN_HEIGHT), (1366, 768), (1920, 1080)):
            resize(width, height)
            size = window.design_size()
            plates = [draw_key_help(canvas, size, pages, tab)[0] for tab in range(len(pages))]
            fits.extend(pygame.Rect(0, 0, *size).contains(plate) for plate in plates)
            steady = steady and len({tuple(plate) for plate in plates}) == 1

            # И текст — внутри подложки: прежде её ширину обрезали по холсту,
            # а длинная строка вылезала за край
            plate, _tabs, _title, font, _step, keys_width, _longest = help_layout(size, pages)
            widest = max(keys_width + HELP_GAP + font.size(what)[0]
                         for _name, rows, _foot in pages for _keys, what in rows)
            fits.append(widest <= plate.width - 2 * HELP_PAD)

        for name, rows, _foot in pages:
            words = PAD_WORDS if name != "Геймпад" else KEYBOARD
            keys = [one for one, _what in rows]
            stray = [one for one in keys if any(word in one for word in words)]
            own = [one for one in keys
                   if one not in ("B", "Start", "Левый стик", "F11", "F1", "WASD")
                   and not one.startswith("Esc,")]
            if stray:
                problems.append(f"{cls.__name__}, «{name}»: в подсказке чужое: {stray}")
            if not own:
                problems.append(f"{cls.__name__}, «{name}»: нет ни одной строки экрана")

        if gamepad:
            pad_pages = [name for name, _rows, _foot in pages]

            # Строка, где названа клавиша с кнопкой геймпада, на вкладку
            # геймпада попасть должна. Переводят по целым словам, и «Enter
            # поверх корабля» пропадал целиком: такого слова в словаре нет
            pad_what = {what for _keys, what in pages[0][1]}
            lost = [keys for keys, what in pages[-1][1]
                    if what not in pad_what
                    and any(word in screen_module.GAMEPAD_WORDS
                            for word in keys.replace(",", " ").split())]
            if lost:
                problems.append(f"{cls.__name__}: строки с кнопкой геймпада пропали "
                                f"с его вкладки: {lost}")
        else:
            key_pages = [name for name, _rows, _foot in pages]

    print(f"  {cls.__name__}: без геймпада {key_pages}, с ним {pad_pages}, "
          f"влезает {'везде' if all(fits) else fits}, "
          f"подложка {'не прыгает' if steady else 'ПРЫГАЕТ'}")
    if key_pages != ["Клавиши"] or pad_pages != ["Геймпад", "Клавиатура и мышь"]:
        problems.append(f"{cls.__name__}: вкладки подсказки {key_pages} и {pad_pages}")
    if not all(fits):
        problems.append(f"{cls.__name__}: подсказка не влезает в холст или текст вылезает "
                        f"за подложку {fits}")
    if not steady:
        problems.append(f"{cls.__name__}: подложка меняет размер от вкладки к вкладке")

window._gamepads.clear()

# Esc: там, где он закрывает экран, — общей строкой; в меню его нет
menu_esc = [keys for keys, _what in Screen.key_help(Menu) if keys.startswith("Esc,")]
battle_esc = [what for keys, what in Screen.key_help(PlayWithBot) if keys.startswith("Esc,")]
print(f"  Esc в меню общей строкой: {menu_esc}; в бою: {battle_esc}")
if menu_esc or battle_esc != [PlayWithBot.ESC_HELP]:
    problems.append("Esc в подсказке описан не тем, что он делает на экране")

print("=== под подсказкой экран стоит ===")

resize(1366, 768)
frames, heard = [0], {}


def through(*batches):
    """События по кадрам — тем же переводом, что и настоящие"""
    def events():
        frames[0] += 1
        if frames[0] > len(batches):
            raise Done

        return [event for event in map(window.translate, batches[frames[0] - 1])
                if event is not None]

    return events


class Watched(Settings):
    def paint(self):
        heard["page"] = self
        super().paint()


frames[0] = 0
set_events(through([key(pygame.K_DOWN)], [], [key(pygame.K_F1)], [key(pygame.K_DOWN)],
                   [], []), "settings")
page = Watched(canvas, 200, path)
try:
    page.menu()
except Done:
    pass

print(f"  стрелка под подсказкой: строка {page.cursor}, подсказка "
      f"{'открыта' if window.help_shown() else 'закрыта'}")
if page.cursor != 1:
    problems.append(f"стрелка под подсказкой дошла до экрана: строка {page.cursor}")
if window.help_shown():
    problems.append("стрелка не закрыла подсказку")

# Зажатая стрелка под открытой подсказкой не листает: экран за ней не виден
page.held, page.held_for = key(pygame.K_DOWN), 10 ** 6
window.translate(key(pygame.K_F1))
frames[0] = 0
set_events(through([], []), "settings")
try:
    page.menu()
except Done:
    pass
window.translate(key(pygame.K_F1))
print(f"  удержание под подсказкой: строка {page.cursor}, удержание {page.held}")
if page.held is not None:
    problems.append("удержание стрелки не сбросилось под подсказкой")

print("=== подсказка проявляется и гаснет ===")

from harness import TICK  # noqa: E402
from data.python import draw as draw_module  # noqa: E402
from data.python.screen import HELP_FADE  # noqa: E402

resize(1366, 768)
page = Settings(canvas, 200, path)
page.build()
HELP_FADE.snap(0)


def fade(frames):
    """Прокрутить кадры и вернуть, насколько подсказка проявилась по пути"""
    path_of = []
    for _ in range(frames):
        page.move_lit(TICK)
        path_of.append(round(HELP_FADE.at, 3))

    return path_of


window.translate(key(pygame.K_F1))
rising = fade(40)
window.translate(key(pygame.K_F1))
passes = window.translate(key(pygame.K_DOWN)) is not None
falling = fade(40)
print(f"  появление: {rising[:4]} … {rising[-1]}; исчезание: {falling[:4]} … {falling[-1]}; "
      f"пока гаснет, экран слышит клавиши: {passes}")
if not (0 < rising[0] < 1 and rising[-1] == 1 and rising == sorted(rising)):
    problems.append(f"подсказка не проявляется постепенно до конца: {rising[:6]}")
if not (0 < falling[0] < 1 and falling[-1] == 0 and falling == sorted(falling, reverse=True)):
    problems.append(f"подсказка не гаснет постепенно до конца: {falling[:6]}")
if not passes:
    problems.append("пока подсказка гаснет, нажатия до экрана не доходят")

# Анимации выключены — подсказка встаёт и уходит разом
draw_module.set_motion(False)
window.translate(key(pygame.K_F1))
instant_in = fade(1)
window.translate(key(pygame.K_F1))
instant_out = fade(1)
draw_module.set_motion(True)
print(f"  без анимаций: появилась за кадр до {instant_in}, ушла до {instant_out}")
if instant_in != [1] or instant_out != [0]:
    problems.append(f"без анимаций подсказка не встаёт и не уходит разом: "
                    f"{instant_in}, {instant_out}")

# Подложку собирают раз, а не каждый кадр: на проявлении кадров десятки
pages = page.help_pages()
first = draw_module.help_picture(page.size, pages, 0, None)
again = draw_module.help_picture(page.size, pages, 0, None)
print(f"  подложка собрана заново на тот же кадр: {first is not again}")
if first is not again:
    problems.append("подложку подсказки собирают заново каждый кадр")

# Настоящим циклом кадра: угол экрана, куда подложка не достаёт, под
# подсказкой темнеет и светлеет постепенно — и на исчезании её ещё рисуют
from data.python import screen as screen_module  # noqa: E402

corner = pygame.Rect(0, 0, 40, 40)
shades = []
standing_present = screen_module.present
screen_module.present = lambda: shades.append(
    sum(pygame.transform.average_color(canvas, corner)[:3]))
HELP_FADE.snap(0)
frames[0] = 0
# Первый кадр — без подсказки: по нему и меряем светлый угол. F1 в первом
# же кадре успел бы его притемнить — подсказка проявляется в том же кадре
set_events(through(*([[], [key(pygame.K_F1)]] + [[]] * 30 + [[key(pygame.K_F1)]]
                     + [[]] * 30)), "settings")
page = Settings(canvas, 200, path)
page.clock = __import__("harness").Ticking(TICK)
try:
    page.menu()
except Done:
    pass
screen_module.present = standing_present

bright, dark = shades[0], min(shades)
darkening = shades[:shades.index(dark) + 1]
lightening = shades[shades.index(dark):]
steps_in = len(set(darkening)) - 1
steps_out = len(set(lightening)) - 1
print(f"  угол экрана: светлый {bright}, под подсказкой {dark}; ступеней к темноте "
      f"{steps_in}, обратно {steps_out}, в конце {shades[-1]}")
if steps_in < 4 or steps_out < 4:
    problems.append(f"экран под подсказкой меняется ступенями, а не плавно: "
                    f"{steps_in} и {steps_out}")
# Вернулся ли экран — сверяем с ним же, нарисованным без подсказки, а не с
# первым кадром: тот в общем прогоне порой расходился с последним на единицу
# яркости и без всякой подсказки
page.paint()
clean = sum(pygame.transform.average_color(canvas, corner)[:3])
if shades[-1] != clean:
    problems.append(f"после исчезания подсказки на экране остался её след: "
                    f"{shades[-1]} против {clean} без неё")

print("=== вкладки подсказки ===")

resize(1366, 768)
window._gamepads[0] = object()
pages = Settings.__new__(Settings).help_pages()


def drawn():
    """Нарисовать подсказку и отдать окну места вкладок — как цикл кадра"""
    _plate, spots = draw_key_help(canvas, window.design_size(), pages, window.help_tab())
    window.set_help_tabs(spots)

    return spots


window.translate(key(pygame.K_F1))
spots = drawn()
if len(spots) != 2:
    problems.append(f"с геймпадом у подсказки должно быть две вкладки, а их {len(spots)}")
    spots = [pygame.Rect(0, 0, 1, 1)] * 2  # дальше проверять всё равно нечего, но не падать
steps = []
for event in (key(pygame.K_TAB), key(pygame.K_TAB, mod=pygame.KMOD_LSHIFT),
              pad(C.CONTROLLER_BUTTON_RIGHTSHOULDER), pad(C.CONTROLLER_BUTTON_LEFTSHOULDER)):
    window.translate(event)
    steps.append((window.help_tab(), window.help_shown()))
print(f"  Tab, Shift+Tab, RB, LB: {steps}")
if steps != [(1, True), (0, True), (1, True), (0, True)]:
    problems.append(f"вкладки подсказки листаются не так: {steps}")

window.translate(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=spots[1].center))
clicked = window.help_tab(), window.help_shown()
window.translate(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(5, 5)))
missed = window.help_shown()
window.translate(key(pygame.K_F1))
remembered = window.help_tab()
window.translate(key(pygame.K_RETURN))
print(f"  клик по вкладке: {clicked}; клик мимо закрыл {not missed}; "
      f"открыли снова — вкладка {remembered}; Enter закрыл {not window.help_shown()}")
if clicked != (1, True) or missed or remembered != 1 or window.help_shown():
    problems.append("вкладку подсказки не открыть кликом, клик мимо её не закрыл "
                    "или выбранная вкладка забылась")

# Без геймпада вкладок нет, и Tab, как всякая клавиша, подсказку закрывает.
# Вкладки прошлого показа, с геймпадом, окно помнить не должно: Tab жмут
# раньше, чем подсказку успеют нарисовать заново, — сразу за F1
drawn()
window.translate(key(pygame.K_RETURN))
window._gamepads.clear()
window.translate(key(pygame.K_F1))
window.translate(key(pygame.K_TAB))
print(f"  без геймпада Tab закрыл подсказку: {not window.help_shown()}")
if window.help_shown():
    problems.append("без геймпада Tab под подсказкой её не закрыл")
    window.translate(key(pygame.K_F1))

print("=== геймпад ===")

BUTTONS = [("A", C.CONTROLLER_BUTTON_A, ("KeyDown", C.K_RETURN, False)),
           ("B", C.CONTROLLER_BUTTON_B, ("KeyDown", C.K_ESCAPE, False)),
           ("X", C.CONTROLLER_BUTTON_X, ("KeyDown", C.K_SPACE, False)),
           ("Y", C.CONTROLLER_BUTTON_Y, ("KeyDown", C.K_BACKSPACE, False)),
           ("LB", C.CONTROLLER_BUTTON_LEFTSHOULDER, ("KeyDown", C.K_TAB, True)),
           ("RB", C.CONTROLLER_BUTTON_RIGHTSHOULDER, ("KeyDown", C.K_TAB, False)),
           ("Back", C.CONTROLLER_BUTTON_BACK, ("KeyDown", C.K_ESCAPE, False)),
           ("вверх", C.CONTROLLER_BUTTON_DPAD_UP, ("KeyDown", C.K_UP, False)),
           ("вниз", C.CONTROLLER_BUTTON_DPAD_DOWN, ("KeyDown", C.K_DOWN, False)),
           ("влево", C.CONTROLLER_BUTTON_DPAD_LEFT, ("KeyDown", C.K_LEFT, False)),
           ("вправо", C.CONTROLLER_BUTTON_DPAD_RIGHT, ("KeyDown", C.K_RIGHT, False))]

for name, button, wanted in BUTTONS:
    down, up = seen(pad(button)), seen(pad(button, C.CONTROLLERBUTTONUP))
    if down != wanted or up != ("KeyUp",) + wanted[1:]:
        problems.append(f"кнопка {name}: нажатие {down}, отпускание {up}, ждали {wanted}")
print(f"  кнопок проверено: {len(BUTTONS)}")

start_press = seen(pad(C.CONTROLLER_BUTTON_START)), window.help_shown()
closed_by_b = seen(pad(C.CONTROLLER_BUTTON_B)), window.help_shown()
print(f"  Start: {start_press}; B под подсказкой: {closed_by_b}")
if start_press != (None, True) or closed_by_b != (None, False):
    problems.append("Start не открывает подсказку или B её не закрывает")

LEFT_X, LEFT_Y = C.CONTROLLER_AXIS_LEFTX, C.CONTROLLER_AXIS_LEFTY
moves = [(LEFT_X, 0.6), (LEFT_X, 0.4), (LEFT_X, 0.8), (LEFT_X, 0.1), (LEFT_X, -0.9),
         (LEFT_X, 0), (LEFT_Y, -0.7), (LEFT_Y, 0.3), (LEFT_Y, 0.2)]
got = [seen(stick(axis, share)) for axis, share in moves]
wanted = [("KeyDown", C.K_RIGHT, False), None, None, ("KeyUp", C.K_RIGHT, False),
          ("KeyDown", C.K_LEFT, False), ("KeyUp", C.K_LEFT, False),
          ("KeyDown", C.K_UP, False), None, ("KeyUp", C.K_UP, False)]
print(f"  стик: {[None if one is None else pygame.key.name(one[1]) + ' ' + one[0] for one in got]}")
if got != wanted:
    problems.append(f"стик переводится не так: {got}")

gone = seen(pygame.event.Event(C.CONTROLLERDEVICEADDED, device_index=99))
lost = seen(pygame.event.Event(C.CONTROLLERDEVICEREMOVED, instance_id=99))
print(f"  подключение несуществующего и отключение неизвестного: {gone}, {lost}, "
      f"подключено {window.gamepad_connected()}")
if gone is not None or lost is not None or window.gamepad_connected():
    problems.append("подключение и отключение геймпада дошли до экрана или сломали учёт")

# Экран слышит крестовину как стрелку: карусель меню листается
frames[0] = 0
set_events(through([pad(C.CONTROLLER_BUTTON_DPAD_RIGHT)],
                   [pad(C.CONTROLLER_BUTTON_DPAD_RIGHT, C.CONTROLLERBUTTONUP)], []), "menu")
menu = make_menu(canvas, 200, path)
try:
    menu.menu()
except Done:
    pass
print(f"  крестовина вправо в меню: в вырезе {menu.n}, удержание {menu.held}")
if menu.n != 1 or menu.held is not None:
    problems.append(f"крестовина не листает меню как стрелка: {menu.n}, {menu.held}")

print("=== геймпад выдернули или окно ушло в фон ===")

REMOVED = pygame.event.Event(C.CONTROLLERDEVICEREMOVED, instance_id=0)
FOCUS_LOST = pygame.event.Event(C.WINDOWFOCUSLOST)
DOWN_PRESS = pad(C.CONTROLLER_BUTTON_DPAD_DOWN)

# Держали крестовину — выдернули геймпад: отпускание приходит само
cases = []
seen(DOWN_PRESS)
cases.append(("крестовина, выдернули", seen(REMOVED), ("KeyUp", C.K_DOWN, False)))

# Держали крестовину и нажали A — отпускается стрелка: удерживается она
seen(DOWN_PRESS)
seen(pad(C.CONTROLLER_BUTTON_A))
cases.append(("крестовина и A, выдернули", seen(REMOVED), ("KeyUp", C.K_DOWN, False)))

# Стик вправо, окно ушло в фон — SDL событий геймпада там не шлёт
seen(stick(LEFT_X, 0.9))
cases.append(("стик, окно в фоне", seen(FOCUS_LOST), ("KeyUp", C.K_RIGHT, False)))
cases.append(("ничего не держим, окно в фоне", seen(FOCUS_LOST), ("WindowFocusLost", None, False)))

# Стик перебросили с одной стороны на другую, не отпуская: держится новая
seen(stick(LEFT_X, 0.9))
seen(stick(LEFT_X, -0.9))
cases.append(("стик переброшен, выдернули", seen(REMOVED), ("KeyUp", C.K_LEFT, False)))
cases.append(("выдернули второй раз", seen(REMOVED), None))

# Перебросили и отпустили — держать больше нечего, и отключение молчит.
# Забудь окно прежнюю сторону, оно отпустило бы её, давно отпущенную
seen(stick(LEFT_X, 0.9))
seen(stick(LEFT_X, -0.9))
seen(stick(LEFT_X, 0))
cases.append(("стик переброшен и отпущен, выдернули", seen(REMOVED), None))

# Курки листают страницей: правый вниз, левый вверх, с тем же зазором, что
# у стика. Зажатый курок при отключении отпускается сам, как стрелка
RIGHT_T, LEFT_T = C.CONTROLLER_AXIS_TRIGGERRIGHT, C.CONTROLLER_AXIS_TRIGGERLEFT
cases.append(("правый курок нажат", seen(stick(RIGHT_T, 0.6)), ("KeyDown", C.K_PAGEDOWN, False)))
cases.append(("правый курок чуть отпущен", seen(stick(RIGHT_T, 0.4)), None))
cases.append(("правый курок отпущен", seen(stick(RIGHT_T, 0.1)), ("KeyUp", C.K_PAGEDOWN, False)))
cases.append(("левый курок нажат", seen(stick(LEFT_T, 0.9)), ("KeyDown", C.K_PAGEUP, False)))
cases.append(("левый курок, выдернули", seen(REMOVED), ("KeyUp", C.K_PAGEUP, False)))

for name, got, wanted in cases:
    print(f"  {name}: {got}")
    if got != wanted:
        problems.append(f"{name}: пришло {got}, ждали {wanted}")

# И экран правда перестаёт листать
page = Settings(canvas, 200, path)
page.build()
for event in (DOWN_PRESS, REMOVED):
    event = window.translate(event)
    if event is not None:
        page.hold(event)
print(f"  удержание на экране после отключения: {page.held}")
if page.held is not None:
    problems.append("выдернутый геймпад оставил на экране зажатую стрелку")


# Держат ли клавишу — спрашивают сами устройства: удержанный Backspace на
# расстановке так узнаёт, что Y отпустили, даже если отпускания не пришло
class Pad:
    """Геймпад, у которого зажаты названные кнопки"""

    def __init__(self, *pressed):
        self.pressed = pressed

    def get_button(self, button):
        return button in self.pressed


class Pulled:
    """Геймпад, который выдернули, пока его спрашивали"""

    def get_button(self, _button):
        raise pygame.error("выдернут")


held_cases = []
for name, pads, wanted in (("Y зажат", [Pad(C.CONTROLLER_BUTTON_Y)], True),
                           ("зажат A", [Pad(C.CONTROLLER_BUTTON_A)], False),
                           ("выдернутый и с Y", [Pulled(), Pad(C.CONTROLLER_BUTTON_Y)], True),
                           ("только выдернутый", [Pulled()], False),
                           ("геймпада нет", [], False)):
    window._gamepads.clear()
    window._gamepads.update(enumerate(pads))
    got = window.key_held(C.K_BACKSPACE)
    held_cases.append((name, got))
    if got != wanted:
        problems.append(f"держат ли Backspace, «{name}»: {got}, ждали {wanted}")
window._gamepads.clear()
print(f"  держат ли Backspace: {held_cases}")


# Стрелку держат и через WASD, и наклоном левого стика: диагональ прицела в
# бою спрашивает, зажата ли поперечная, и должна их видеть
class Pressed(tuple):
    """Клавиатура, на которой зажата клавиша на месте W. По коду клавиши
    настоящая обёртка ищет через раскладку — здесь такой клавиши нет"""

    def __getitem__(self, key):
        return False if key >= len(self) else tuple.__getitem__(self, key)


real_pressed, real_focused = pygame.key.get_pressed, pygame.key.get_focused
pygame.key.get_pressed = lambda: Pressed(place == C.KSCAN_W for place in range(512))
pygame.key.get_focused = lambda: True
by_wasd = window.key_held(C.K_UP), window.key_held(C.K_DOWN)
pygame.key.get_pressed, pygame.key.get_focused = real_pressed, real_focused

window._stick[C.CONTROLLER_AXIS_LEFTX] = 1
by_stick = window.key_held(C.K_RIGHT), window.key_held(C.K_LEFT)
window._stick.clear()
print(f"  W держит «вверх» {by_wasd[0]}, «вниз» {by_wasd[1]}; стик вправо держит «вправо» "
      f"{by_stick[0]}, «влево» {by_stick[1]}")
if by_wasd != (True, False) or by_stick != (True, False):
    problems.append(f"стрелка через WASD или стик не видна как зажатая: {by_wasd}, {by_stick}")

print("=== правый стик листает длинные тексты ===")

RIGHT_Y = C.CONTROLLER_AXIS_RIGHTY


def tilt(share):
    """Наклонить правый стик; вернуть, во что окно его перевело"""
    return window.translate(stick(RIGHT_Y, share))


# Стик клавишей не становится: он задаёт скорость. В мёртвой зоне — покой,
# вниз — положительная, до упора — самая большая
rates = {}
for share in (0.2, 0.5, 1.0, -1.0):
    swallowed = tilt(share)
    rates[share] = round(window.scroll_rate(), 2)
    if swallowed is not None:
        problems.append(f"правый стик стал событием {swallowed}")
print(f"  строк в секунду по наклону: {rates}")
if rates[0.2] or not 0 < rates[0.5] < rates[1.0] == window.SCROLL_FASTEST \
        or rates[-1.0] != -window.SCROLL_FASTEST:
    problems.append(f"скорость правого стика не растёт с наклоном: {rates}")


class Frames:
    """Часы экрана, у которых каждый кадр идёт столько, сколько скажут"""

    def __init__(self, length):
        self.length = length

    def get_time(self):
        return self.length


reading = Instruction(canvas, 200, path)
reading.build()
reading.clock = Frames(100)
menu_page = Menu.__new__(Menu)
Screen.__init__(menu_page, canvas, 200)
menu_page.clock = Frames(100)

tilt(1.0)
first = reading.stick_scrolled()
steps = [len(first)] + [len(reading.stick_scrolled()) for _ in range(4)]
keys = {(event.key, event.repeat) for event in first}
menu_steps = menu_page.stick_scrolled()
start_row = reading.text.row
for event in first:
    reading.handle(event)
moved = reading.text.row - start_row
tilt(-1.0)
up = {event.key for event in reading.stick_scrolled()}
seen(REMOVED)
after_unplug = window.scroll_rate(), reading.stick_scrolled()
print(f"  до упора вниз, кадры по 100 мс: строк {steps}, клавиши {keys}, текст сдвинулся на "
      f"{moved}; вверх — {up}; в меню — {menu_steps}; выдернули — скорость "
      f"{after_unplug[0]}, строк {len(after_unplug[1])}")
if steps != [4, 3, 3, 3, 3] or keys != {(C.K_DOWN, True)}:
    problems.append(f"правый стик листает не так: {steps}, {keys}")
if moved != len(first):
    problems.append(f"обучение от правого стика сдвинулось на {moved} из {len(first)}")
if up != {C.K_UP}:
    problems.append(f"правый стик вверх шлёт {up}")
if menu_steps:
    problems.append("правый стик листает экран, который не список")
if after_unplug != (0, []):
    problems.append(f"выдернутый геймпад оставил правый стик наклонённым: {after_unplug}")

# Кадр в минуту — так меряют часы экрана, открытого тем же объектом после
# титулов: первый тик считает время с прошлого захода. Стик не должен унести
# текст на тысячу восемьсот строк
reading.clock = Frames(60_000)
tilt(1.0)
long_frame = len(reading.stick_scrolled())
seen(REMOVED)
print(f"  кадр в минуту при наклоне до упора: строк {long_frame}")
if long_frame != 4:
    problems.append(f"долгий кадр унёс текст правым стиком на {long_frame} строк")

window._gamepads[0] = object()
pad_rows = {cls.__name__: any(keys == "Правый стик" for keys, _what in cls.__new__(cls)
                              .help_pages()[0][1])
            for cls in SCREENS}
window._gamepads.clear()
print(f"  строка о правом стике на вкладке «Геймпад»: {pad_rows}")
wanted_rows = {cls.__name__: cls.STICK_SCROLLS for cls in SCREENS}
if pad_rows != wanted_rows or sum(pad_rows.values()) != 4:
    problems.append(f"строка о правом стике не там: {pad_rows}")

print("=== надписи «нажми ещё раз» называют и B ===")

from data.python import menu as menu_module  # noqa: E402
from data.python import play as play_module  # noqa: E402

written = []
standing_blit = menu_module.blit_text


def recorded(surface, font, text, *args, **named):
    written.append(text)
    return standing_blit(surface, font, text, *args, **named)


menu_module.blit_text = recorded
hints = {}
for gamepad in (False, True):
    window._gamepads.clear()
    if gamepad:
        window._gamepads[0] = object()
    menu = make_menu(canvas, 200, path)
    menu.build()
    menu.quitting = 1000
    written.clear()
    menu.paint()
    menu_text = next((text for text in written if "выйти из игры" in text), None)

    battle = PlayWithBot.__new__(PlayWithBot)
    battle.measure()
    battle.screen, battle.t = canvas, ((0, 0, 0), (255, 255, 255))
    texts = []
    font = battle.font
    battle.font = type("Запись", (), {
        "render": lambda self, text, *args: (texts.append(text), font.render(text, *args))[1],
        "size": lambda self, text: font.size(text)})()
    battle.paint_leave_hint()
    hints[gamepad] = (menu_text, texts[0] if texts else None)
menu_module.blit_text = standing_blit
window._gamepads.clear()

for gamepad, (menu_text, battle_text) in hints.items():
    print(f"  {'с геймпадом' if gamepad else 'без геймпада'}: «{menu_text}»; «{battle_text}»")
    wanted = "Esc или B" if gamepad else "Esc ещё"
    for where, text in (("меню", menu_text), ("бой", battle_text)):
        if text is None or wanted not in text or (not gamepad and " B " in text):
            problems.append(f"{where}, {'с геймпадом' if gamepad else 'без геймпада'}: "
                            f"надпись «{text}» не называет {wanted}")

print("=== заставка не открывает подсказку ===")

import numpy  # noqa: E402


class Film:
    """Ролик из трёх чёрных кадров — вместо настоящей заставки"""

    def __init__(self, _path):
        self.left = 3

    def read(self):
        self.left -= 1
        if self.left < 0:
            return False, None
        return True, numpy.zeros((72, 128, 3), numpy.uint8)

    def grab(self):
        return self.read()[0]

    def get(self, _prop):
        return 0  # частоты файл не назвал — заставка возьмёт свою


standing_capture = menu_module.VideoCapture
menu_module.VideoCapture = Film
frames[0] = 0
set_events(through([key(pygame.K_F1)], [], [], [], []), "menu")
menu = make_menu(canvas, 200, path)
seen_before = window.help_seen()
window._help_seen = False
try:
    menu.screensaver()
except Done:
    pass
menu_module.VideoCapture = standing_capture
marked = window.help_seen()
window._help_seen = seen_before
print(f"  F1 на заставке — подсказка после неё "
      f"{'открыта' if window.help_shown() else 'закрыта'}, "
      f"{'отмечена увиденной' if marked else 'увиденной не отмечена'}")
if window.help_shown():
    problems.append("F1 на заставке открыл подсказку, и она вылезет в меню")
    window.translate(key(pygame.K_F1))
if marked:
    problems.append("F1 на заставке отметил подсказку увиденной, хотя её не показали, — "
                    "меню так и не скажет про F1")

print("=== вибрация в бою ===")


class Pad:
    """Геймпад, который записывает толчки, а не вибрирует"""

    def __init__(self):
        self.kicks = []

    def rumble(self, low, high, length):
        self.kicks.append((low, high, length))


class Ended:
    """Экран завершения не запускаем"""
    outcome = None

    def __init__(self, *_args, **_named):
        pass


pad_device = Pad()
window._gamepads.clear()
window._gamepads[0] = pad_device
play_module.GameOver = Ended
play_module.BOT_SHOT_DELAY = 0
fight, kicks = {}, {}


def bot_fires(game, cell):
    """Бот стреляет сюда — тем же ходом, каким стреляет всегда"""
    standing = game.bot.shoot

    def shoot(shots):
        shots.append(cell)  # как настоящий выстрел: он пишет себя в список
        return cell

    game.bot.shoot = shoot
    game.battle.turn, game.last_turn, game.last_shot = 1, 1, 0
    game.bot_turn()
    game.bot.shoot = standing
    game.battle.turn = game.last_turn = 0


def kicked(name, act):
    pad_device.kicks.clear()
    act()
    kicks[name] = list(pad_device.kicks)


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

    mine = [ship for ship in game.battle.ship_cells_player if len(ship) > 1]
    singles = [ship for ship in game.battle.ship_cells_player if len(ship) == 1]
    theirs = [ship for ship in game.battle.ship_cells_bot if len(ship) == 1]
    water = next((column, row) for row in range(10) for column in range(10)
                 if not game.board[row][column])

    kicked("попали", lambda: bot_fires(game, mine[0][0]))
    kicked("потопили", lambda: bot_fires(game, singles[0][0]))
    kicked("промах", lambda: bot_fires(game, water))

    spot = game.layout_bot.cell_rect(*theirs[0][0]).center
    kicked("потопил ты", lambda: game.handle(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=spot)))

    window.set_rumble(False)
    kicked("выключена", lambda: bot_fires(game, mine[0][1]))
    window.set_rumble(True)

    # Под подсказкой бот не стреляет, а закроют её — пауза перед выстрелом
    # начнётся заново, а не выйдет сразу
    window.translate(key(pygame.K_F1))
    game.battle.turn, game.last_turn, game.last_shot = 1, 1, 0
    shots = len(game.battle.open_cell_bot)
    game.bot_turn()
    under_help = len(game.battle.open_cell_bot) - shots
    waited = pygame.time.get_ticks() - game.last_shot
    window.translate(key(pygame.K_F1))
    game.bot_turn()
    after_help = len(game.battle.open_cell_bot) - shots
    fight["help"] = (under_help, waited, after_help)
    game.battle.turn = game.last_turn = 0

    # Пометки «здесь корабля нет»: правой кнопкой по клетке чужого поля и
    # Backspace на клетке прицела; на обстрелянной — не ставятся
    def right_click(cell):
        game.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=3,
                                       pos=game.layout_bot.cell_rect(*cell).center))

    empty = next((column, row) for row in range(10) for column in range(10)
                 if (column, row) not in game.battle.open_cell_player)
    shot = game.battle.open_cell_player[0]
    right_click(empty)
    put = empty in game.marks
    game.paint()
    dot = tuple(canvas.get_at(game.layout_bot.cell_rect(*empty).center))[:3]
    right_click(empty)
    taken_off = empty not in game.marks
    right_click(shot)
    on_shot = shot in game.marks
    game.aim = empty
    game.handle(key(pygame.K_BACKSPACE))
    by_key = empty in game.marks
    fight["marks"] = (put, dot == tuple(game.t[1]), taken_off, on_shot, by_key)
    raise Done


set_events(battle_events, "custom_map", "play")


class Fight(PlayWithBot):
    def map_draw(self):
        fight["game"] = self
        super().map_draw()


try:
    Fight(canvas, 200, path, 300, 3, True, None, "Игрок")
except (Done, SystemExit):
    pass

marks = fight.get("marks")
print(f"  пометки: правой кнопкой поставилась, точка видна, вторым кликом снялась, "
      f"на обстрелянной, Backspace на прицеле — {marks}")
if marks != (True, True, True, False, True):
    problems.append(f"пометки на чужом поле работают не так: {marks}")

under_help, waited, after_help = fight.get("help", (None, None, None))
print(f"  под подсказкой бот выстрелил {under_help} раз, пауза перед выстрелом началась "
      f"{waited} мс назад; подсказку закрыли — выстрелов {after_help}")
if under_help != 0 or waited is None or waited > 100:
    problems.append(f"под подсказкой бот стреляет или его пауза не начинается заново: "
                    f"{under_help}, {waited}")
if after_help != 1:
    problems.append(f"подсказку закрыли, а бот так и не выстрелил: {after_help}")

wanted = {"попали": [play_module.RUMBLE_HIT], "потопили": [play_module.RUMBLE_SUNK],
          "промах": [], "потопил ты": [play_module.RUMBLE_SANK], "выключена": []}
for name, got in kicks.items():
    print(f"  {name}: {got}")
if kicks != wanted:
    problems.append(f"толчки в бою не те: {kicks}, ждали {wanted}")

# Настройка «Вибрация геймпада» выключает её сразу, по «Применить»
page = Settings(canvas, 200, path)
page.build()
page.value_rumble = page.values_rumble.index(False)
page.apply()
off = window._rumble
page.value_rumble = page.values_rumble.index(True)
page.apply()
print(f"  «Вибрация геймпада: Выкл» и «Применить» — вибрация {'есть' if off else 'выключена'}, "
      f"строка в разделе «Геймплей»: {'rumble' in page.TABS[0][1]}")
if off or not window._rumble or "rumble" not in page.TABS[0][1]:
    problems.append("настройка вибрации не выключает её или её нет в «Геймплее»")
window._gamepads.clear()

print("=== плашка о подключённом геймпаде ===")

from data.python import notify as notify_module  # noqa: E402


class Device:
    """Геймпад, который SDL «открыл»"""

    name = "Проверочный геймпад"

    def __init__(self, index):
        self.index = index

    def as_joystick(self):
        return type("Джойстик", (), {"get_instance_id": lambda _self: 7})()


standing_controller = window.controller.Controller
window.controller.Controller = Device
notify_module._push, notify_module._waiting[:] = None, []

added = seen(pygame.event.Event(C.CONTROLLERDEVICEADDED, device_index=0))
plate = notify_module._push
seen(pygame.event.Event(C.CONTROLLERDEVICEADDED, device_index=0))  # SDL повторил
print(f"  подключили: экрану {added}, плашка «{plate and plate['name']}» — "
      f"«{plate and plate['subtitle']}», награда {plate and plate['award']}, "
      f"в очереди {len(notify_module._waiting)}")
if added is not None or plate is None or plate["subtitle"] != notify_module.GAMEPAD_NOTE \
        or plate["award"] or notify_module._waiting:
    problems.append("о подключённом геймпаде нет плашки, она наградная или повторилась")

# Значка у плашки нет — надпись стоит по середине, а не у левого края
plate["offset"], plate["stage"], plate["until"] = 0, "hold", 10 ** 12
canvas.fill((0, 0, 0))
notify_module.draw(canvas, window.design_size())
box = notify_module.push_rect()
columns = [x for x in range(box.left, box.right)
           if any(canvas.get_at((x, y))[:3] == (255, 255, 255)
                  for y in range(box.top, box.bottom, 2))]
middle = (columns[0] + columns[-1]) / 2 if columns else None
print(f"  надпись: {columns[0] if columns else None}…{columns[-1] if columns else None}, "
      f"середина {middle} при середине плашки {box.centerx}")
if middle is None or abs(middle - box.centerx) > 3:
    problems.append(f"надпись на плашке о геймпаде не по середине: {middle} против {box.centerx}")

spot = notify_module.push_rect().center
if notify_module.click(spot):
    problems.append("клик по плашке о геймпаде что-то открыл, а должен уйти экрану")

# Награда, пришедшая, пока плашка о геймпаде выезжает, в пачку с ней не
# сходится — ждёт своей очереди и идёт своей плашкой
notify_module.notify("Проверка", number=1)
queued = [one["award"] for one in notify_module._waiting]
notify_module._show_waiting()
after = notify_module._push
print(f"  награда во время плашки: в очереди {queued}, следом — «{after and after['name']}», "
      f"пачкой {after and after['count']}")
if queued != [True] or after is None or after["name"] != "Проверка" or after["count"] != 1:
    problems.append("награда смешалась с плашкой о геймпаде")

# Сообщения не копятся: из нескольких подряд на экране и в очереди остаётся
# одно — последнее. Сперва — плашка о геймпаде ещё на экране
notify_module._push, notify_module._waiting[:] = None, []
for number in range(1, 4):
    notify_module.gamepad_added(f"Геймпад {number}")
on_screen = notify_module._push and notify_module._push["name"]
waiting = len(notify_module._waiting)

# Затем — пока на экране награда: сообщение ждёт, но одно, последнее
notify_module._push, notify_module._waiting[:] = None, []
notify_module.notify("Проверка", number=1)
for number in range(1, 4):
    notify_module.gamepad_added(f"Геймпад {number}")
behind = [one["name"] for one in notify_module._waiting]

# И уезжающую плашку не переписываем — новая встаёт за ней
notify_module._push, notify_module._waiting[:] = None, []
notify_module.gamepad_added("Геймпад 1")
notify_module._push["stage"] = "out"
notify_module.gamepad_added("Геймпад 2")
leaving = notify_module._push["name"], [one["name"] for one in notify_module._waiting]

print(f"  три подключения подряд: на экране «{on_screen}», в очереди {waiting}; "
      f"за наградой {behind}; за уезжающей {leaving}")
if on_screen != "Геймпад 3" or waiting:
    problems.append(f"плашки о геймпаде копятся: на экране «{on_screen}», в очереди {waiting}")
if behind != ["Геймпад 3"]:
    problems.append(f"за наградой ждут не одна последняя плашка о геймпаде: {behind}")
if leaving != ("Геймпад 1", ["Геймпад 2"]):
    problems.append(f"уезжающую плашку переписали или новая потерялась: {leaving}")

notify_module._push, notify_module._waiting[:] = None, []
window.controller.Controller = standing_controller
window._gamepads.clear()

print("=== меню подсказывает про F1, пока её не открывали ===")

written.clear()
menu_module.blit_text = recorded
window._help_seen = False


def menu_hint():
    written.clear()
    page = make_menu(canvas, 200, path)
    page.build()
    page.paint()

    return next((text for text in written
                 if text in (menu_module.HELP_HINT, menu_module.HELP_HINT_PAD)), None)


keyboard_hint = menu_hint()
window._gamepads[0] = object()
pad_hint = menu_hint()
window._gamepads.clear()

# Одного нажатия мало: «видели» — это когда подсказку нарисовали. Открываем
# её на настоящем экране, кадр держим, закрываем
frames[0] = 0
set_events(through([key(pygame.K_F1)], [], [key(pygame.K_RETURN)], []), "settings")
try:
    Settings(canvas, 200, path).menu()
except Done:
    pass
after_help = menu_hint()
stored = get_setting(os.path.join(path, "config.json"), window.HELP_SEEN_KEY, False)
menu_module.blit_text = standing_blit
print(f"  до F1: «{keyboard_hint}»; с геймпадом: «{pad_hint}»; после F1: {after_help}, "
      f"в config.json запомнено {stored}")
if keyboard_hint != menu_module.HELP_HINT or pad_hint != menu_module.HELP_HINT_PAD:
    problems.append(f"меню не подсказывает про F1: «{keyboard_hint}», «{pad_hint}»")
if after_help is not None or not stored:
    problems.append("открыв подсказку, меню продолжает о ней напоминать или не запомнило")

sys.exit(report("подсказка по клавишам и геймпад", problems))
