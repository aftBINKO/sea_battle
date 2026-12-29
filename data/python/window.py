import ctypes
from ctypes import wintypes
import warnings

import pygame
import sys
import math
import os
import subprocess

from pygame._sdl2 import controller

from .assets import load_image, play_sound, set_sound_volume, solid
from .place import on_mac
from .saves import get_setting, get_values, refresh_config, set_values, version
from .support import restart_failed


def terminate(remember=True):
    """Стандартная функция для безопасного выхода.

    `remember=False` — уходим, не записывая размер и место окна: восстановление
    настроек только что вернуло config.json эталонным, и запись поверх него
    оставила бы окно ровно таким, каким его и просили не оставлять.
    """
    if remember:
        try:
            remember_window()
        except OSError:
            pass  # окно всё равно закрывается

    pygame.quit()
    sys.exit()


#: Метка в окружении перезапущенной игры: её подняли заново, поэтому заставку
#: она не показывает. Значение — куда открыться: в настройки или в меню
RESTART_ENV = "SEA_BATTLE_RESTARTED"
RESTART_PLACES = ("settings", "menu")


def restart_command():
    """Чем поднять игру заново: тем же Python и тем же файлом. Собранная в
    один exe — самим exe, без имени скрипта"""
    if getattr(sys, "frozen", False):
        return [sys.executable, *sys.argv[1:]]
    return [sys.executable, *sys.argv]


def restart(remember=True, launch=None, opening="settings"):
    """Закрыться и тут же подняться заново — в настройки или в главное меню.

    Нужен там, где новое вступает в силу только при запуске: разрешение
    полноэкранного режима SDL на живом окне не меняет, а восстановленные
    настройки и новая игра должны прочитаться с чистого листа. Прежде игра
    просто закрывалась, и запускать её снова игрок должен был сам.

    `opening` — куда открыться: из настроек — обратно в них, со сброса на
    заставке — в главное меню. Не поднялась — говорим об этом и уходим с
    кодом ошибки: окна уже нет, и игрок запустит игру сам. `launch` — для
    проверок, вместо настоящего запуска
    """
    if remember:
        try:
            remember_window()
        except OSError:
            pass  # окно всё равно закрывается
    pygame.quit()

    # Последнее — для собранной игры: без него сборщик принял бы новую копию
    # за помощника уходящей и отдал ей её окружение
    try:
        (launch or subprocess.Popen)(restart_command(), cwd=os.getcwd(),
                                     env={**os.environ, RESTART_ENV: opening,
                                          "PYINSTALLER_RESET_ENVIRONMENT": "1"})
    except OSError as error:
        restart_failed(error)
        sys.exit(1)

    sys.exit()


def restarted():
    """Куда открыться поднятой перезапуском игре: "settings" или "menu";
    None — это обычный запуск"""
    place = os.environ.get(RESTART_ENV)
    return place if place in RESTART_PLACES else None


def set_volume(percent):
    """Общая громкость игры, в процентах.

    Каналам микшера её ставить бесполезно: играющий звук задаёт каналу свою
    собственную громкость, затирая выставленную. Поэтому громкость идёт
    самим звукам — они все проходят через кэш в assets.
    """
    level = min(max(percent, 0), 100) / 100
    set_sound_volume(level)

    if pygame.mixer.get_init():
        pygame.mixer.music.set_volume(level)


def fit_window_size(width, height):
    """Размер окна, укладывающийся в пределы, которые держит вёрстка.

    Ниже наименьшего не пускаем, за пропорции 4:3…32:9 тоже: тогда холст
    всегда той же формы, что окно, и чёрных полей не бывает. Округляем в
    сторону допуска, а не к ближайшему — округление к ближайшему оставляло
    пропорцию по-прежнему за пределом.
    """
    width = max(width, MIN_WINDOW_SIZE[0])
    height = max(height, MIN_WINDOW_SIZE[1])

    if width / height > MAX_ASPECT:
        width = math.floor(height * MAX_ASPECT)
    elif width / height < MIN_ASPECT:
        height = math.floor(width / MIN_ASPECT)

    return width, height


def remember_window():
    """Запомнить, до чего игрок растянул окно и куда его поставил.

    Ни размер, ни место оконного режима настройкой не задаются, поэтому и не
    попадали никуда: при следующем запуске окно открывалось прежним и там,
    где его положит система. Пишем при выходе и при смене режима, а не на
    каждое движение мыши: за одно перетаскивание событий приходят десятки.
    """
    if _path_config is None or _screenmode != "window" or _window is None:
        return

    values = {WINDOW_MAX_KEY: int(_maximized)}

    # У развёрнутого окна размер и место — как у рабочего стола, а у
    # свёрнутого их тоже нельзя читать. Нужна геометрия обычного окна:
    # именно к ней возвращает кнопка «Свернуть обратно».
    if not (_maximized or _minimized):
        size, spot = _window.get_size(), pygame.display.get_window_position()
    else:
        size, spot = _normal_size, _normal_spot

    if size is not None:
        values[WINDOW_SIZE_KEY] = f"{size[0]}x{size[1]}"
    if spot is not None:
        values[WINDOW_SPOT_KEY] = f"{spot[0]},{spot[1]}"

    set_values(_path_config, values)


def saved_window_size(path_config):
    """Размер окна с прошлого запуска; если его нет — обычный"""
    saved = get_setting(path_config, WINDOW_SIZE_KEY, None)

    try:
        return fit_window_size(*map(int, saved.split("x")))
    except (AttributeError, TypeError, ValueError):
        return DEFAULT_WINDOW_SIZE


def saved_window_max(path_config):
    """Было ли окно развёрнуто во весь экран в прошлый раз"""
    return bool(get_setting(path_config, WINDOW_MAX_KEY, 0))


def saved_window_spot(path_config):
    """Место окна с прошлого запуска; None — его не запоминали"""
    saved = get_setting(path_config, WINDOW_SPOT_KEY, None)

    try:
        left, top = (int(part) for part in saved.split(","))
    except (AttributeError, TypeError, ValueError):
        return None

    return left, top


def monitor_rects():
    """Прямоугольники экранов Windows в координатах рабочего стола."""
    if sys.platform != "win32":
        return []

    monitors = []
    callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
                                 ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    @callback
    def collect(_monitor, _dc, bounds, _data):
        rect = bounds.contents
        monitors.append(pygame.Rect(rect.left, rect.top,
                                    rect.right - rect.left, rect.bottom - rect.top))
        return True

    try:
        if ctypes.windll.user32.EnumDisplayMonitors(None, None, collect, 0):
            return monitors
    except (AttributeError, OSError):
        pass
    return []


def visible_spot(left, top, size):
    """Место, при котором окно не окажется за краем экрана."""
    monitors = monitor_rects()
    if monitors:
        # Достаточно участка заголовка, за который можно утащить окно.
        # Нужен сам верх окна: видимое содержимое под ним не помогает.
        title = pygame.Rect(left, top, size[0], 24)
        if any((area := title.clip(monitor)).width >= 48 and area.height >= 16
               for monitor in monitors):
            return left, top

        # В Windows начало координат лежит на основном мониторе, даже
        # когда остальные стоят слева или сверху.
        primary = next((monitor for monitor in monitors if monitor.topleft == (0, 0)),
                       monitors[0])
        return (primary.left + max(0, (primary.width - size[0]) // 2),
                primary.top + max(0, (primary.height - size[1]) // 2))

    # Без координат нескольких мониторов доверяем записи. На одном
    # держим окно в пределах экрана: сохранение могло приехать с большого.
    desktops = pygame.display.get_desktop_sizes()
    if len(desktops) != 1:
        return left, top

    width, height = desktops[0]

    return (min(max(left, 0), max(0, width - size[0])),
            min(max(top, 0), max(0, height - size[1])))


#: Высоты, под которые вёрстку подбирали руками и рисовали подложки. Между
#: ними и за ними всё считается: draw.tuned ведёт координаты по двум точкам,
#: assets.by_height берёт ближайшую нарисованную подложку и тянет её.
DESIGN_HEIGHTS = (768, 1080)

#: Ниже этой высоты холст не опускаем: экранные координаты заданы числами и
#: на совсем низком холсте занимали бы половину экрана. Меньшее окно получит
#: сжатую картинку — сжатие глазу не вредит, в отличие от растягивания.
#:
#: Ровно 720 из-за единственного разрешения — 1280x720. Оно было последним,
#: которое игра не рисовала один к одному: холст ему доставался 1365x768 и
#: сжимался на 6%. Держало эту границу не оно само, а экран настроек: его
#: строки стояли на месте, опасная зона привязана к низу холста, и на 720 они
#: наезжали друг на друга. Теперь шаг между строками там убавляется.
MIN_DESIGN_HEIGHT = 720


def available_sizes(sizes):
    """Из перечисленных разрешений — те, что монитор действительно умеет.

    Полноэкранный режим с чужим разрешением система не включает: она молча
    подставляет ближайшее. Игрок при этом видит в настройках одно, а на
    экране другое — так 2560x1080 на мониторе 16:9 выглядел как 2K.

    Список режимов спрашиваем у системы, а не угадываем: сверхширокому
    монитору 21:9 нужно, обычному — незачем.
    """
    modes = pygame.display.list_modes()
    if not modes or modes == -1:
        return list(sizes)  # драйвер не отвечает — показываем всё, как раньше

    supported = [size for size in sizes if tuple(map(int, size.split("x"))) in modes]

    # Показываем ровно то, что монитор умеет. Лишний пункт в списке хуже
    # короткого списка: выбрав его, игрок получит не тот режим и не поймёт,
    # почему настройка «не применилась».
    return supported or list(sizes)


def closest_size(sizes, desktop):
    """Разрешение из списка, ближе всего к нынешнему разрешению монитора.

    Берём самое большое из тех, что в него влезают: оно и есть ближайшее
    снизу, а просить у монитора больше, чем он умеет, незачем — систему это
    не остановит, она молча подставит своё. Если не влезает ни одно — самое
    маленькое, какое есть.
    """
    options = [tuple(map(int, size.split("x"))) for size in sizes]
    fitting = [size for size in options
               if size[0] <= desktop[0] and size[1] <= desktop[1]]

    chosen = max(fitting, key=lambda size: size[0] * size[1]) if fitting \
        else min(options, key=lambda size: size[0] * size[1])

    return f"{chosen[0]}x{chosen[1]}"


def desktop_size():
    """Размер монитора, на котором открыта игра, — или ничего.

    Драйвер без окна размера не знает, и звать это в обход проверки нельзя:
    ответ бывает пустым.
    """
    desktops = pygame.display.get_desktop_sizes()

    return desktops[0] if desktops else None


def switches_monitor():
    """Меняет ли полный экран разрешение самого монитора.

    На Mac — нет: родного размера его экранов в нашем списке не бывает, и игра
    переключала монитор на соседний. Картинка мягчела, а с нею перестраивались
    и чужие окна. Там берём экран, какой есть
    """
    return sys.platform != "darwin"


def offered_mode(mode):
    """Режим экрана, каким он бывает на этой системе.

    «Без рамки» придуман ради полного экрана без переключения монитора. На Mac
    полный экран его и так не переключает — вышли бы две одинаковые строки
    """
    return "fullscreen" if mode == "noframe" and not switches_monitor() else mode


def match_desktop(path_config, sizes):
    """Подобрать полноэкранный режим под монитор — при самом первом запуске.

    Прежде игра открывалась в окне 1366x768 независимо от монитора, и на
    большом экране первое, что видел игрок, — маленькое окно посередине.
    Полноэкранный, а не безрамочный: он переключает сам монитор, и игра
    получает экран целиком, не деля его с рабочим столом.
    """
    desktop = desktop_size()
    if desktop is None:
        return  # драйвер не сказал размера — оставляем как в эталоне

    set_values(path_config, {"screensize": closest_size(sizes, desktop),
                             "screenmode": "fullscreen"})


def design_height(height):
    """Высота холста под экран такой высоты — его собственная.

    Раньше холст снимался к двум-трём заданным высотам, и всё, что между
    ними, растягивалось: 1920x1200 рисовался в 1080 и раздувался на 11%,
    отчего выглядел мутным. Теперь рисуем ровно в высоту экрана, один к
    одному, а вёрстка под неё считается.
    """
    return max(MIN_DESIGN_HEIGHT, height)


#: Меньше этого окно не даёт сделать. Высота — ровно та, до которой опускается
#: холст: ниже него окну незачем, там вёрстка не считана, а выше — значит
#: запрещать растягивание, которое рисуется правильно.
#:
#: Какое-то время они расходились: холст опустили до 720 ради полноэкранного
#: 1280x720, а окно так и держалось за 768 — просто потому, что его никто не
#: трогал. Разошедшиеся числа держать врозь смысла нет, но связывать их одним
#: именем всё же не стоит: `MIN_DESIGN_HEIGHT` про то, подо что свёрстаны
#: экраны, а это — про то, до чего игрок волен ужать окно мышью. Сегодня они
#: совпадают, а завтра вёрстка может опуститься ниже, чем удобно окну.
MIN_WINDOW_SIZE = (1024, MIN_DESIGN_HEIGHT)

#: С какого размера открывается окно, если своего размера ещё нет. Настройка
#: размера в оконном режиме скрыта — там он задаётся мышью, — поэтому в
#: config.json под него отведён свой ключ, а screensize остаётся от
#: полноэкранного режима. 1366x768 влезает в любой современный монитор.
DEFAULT_WINDOW_SIZE = (1366, 768)

#: WASD и стрелки, в которые они переводятся. Узнаём клавишу по месту на
#: клавиатуре, а не по букве: в русской раскладке эти же клавиши пишут
#: «ц ф ы в», и по букве WASD молчали бы ровно у тех, кто в неё и играет
WASD = {pygame.KSCAN_W: pygame.K_UP, pygame.KSCAN_A: pygame.K_LEFT,
        pygame.KSCAN_S: pygame.K_DOWN, pygame.KSCAN_D: pygame.K_RIGHT}

#: Enter цифрового блока — тот же Enter. Экраны ждут K_RETURN, и прежде он
#: работал только на расстановке, где его перечислили отдельно
ENTERS = {pygame.K_KP_ENTER: pygame.K_RETURN}

#: Куда «уходит» мышь, покинувшая окно, — в координатах окна. Левее и выше
#: любого угла: после перевода на холст точка остаётся за его краем
OUTSIDE = (-1, -1)

#: Клавиша подсказки по клавишам экрана — привычная «справка»
HELP_KEY = pygame.K_F1

#: Кнопки геймпада и клавиши, которыми они становятся. Экраны о геймпаде не
#: знают: всё в игре уже делается с клавиатуры, и кнопка просто нажимает
#: ту же клавишу. A — подтвердить, B — назад, X — пробел (поворот, выстрел,
#: перемешать), Y — Backspace, плечи — разделы, Start — подсказка по
#: клавишам, Back — назад, как и B. Расположение — по стандарту SDL: у
#: геймпадов Xbox, PlayStation и Switch кнопки подписаны по-разному, а
#: места у них одни.
GAMEPAD = {
    pygame.CONTROLLER_BUTTON_DPAD_UP: (pygame.K_UP, 0),
    pygame.CONTROLLER_BUTTON_DPAD_DOWN: (pygame.K_DOWN, 0),
    pygame.CONTROLLER_BUTTON_DPAD_LEFT: (pygame.K_LEFT, 0),
    pygame.CONTROLLER_BUTTON_DPAD_RIGHT: (pygame.K_RIGHT, 0),
    pygame.CONTROLLER_BUTTON_A: (pygame.K_RETURN, 0),
    pygame.CONTROLLER_BUTTON_B: (pygame.K_ESCAPE, 0),
    pygame.CONTROLLER_BUTTON_X: (pygame.K_SPACE, 0),
    pygame.CONTROLLER_BUTTON_Y: (pygame.K_BACKSPACE, 0),
    pygame.CONTROLLER_BUTTON_LEFTSHOULDER: (pygame.K_TAB, pygame.KMOD_LSHIFT),
    pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: (pygame.K_TAB, 0),
    pygame.CONTROLLER_BUTTON_START: (HELP_KEY, 0),
    pygame.CONTROLLER_BUTTON_BACK: (pygame.K_ESCAPE, 0),
}

#: Левый стик — те же стрелки. Наклон считаем нажатием, когда он прошёл
#: половину хода, а отпусканием — когда вернулся ближе четверти: без этого
#: зазора стик на границе дрожал бы, и стрелка нажималась бы сама собой
STICK = {pygame.CONTROLLER_AXIS_LEFTX: (pygame.K_LEFT, pygame.K_RIGHT),
         pygame.CONTROLLER_AXIS_LEFTY: (pygame.K_UP, pygame.K_DOWN)}
STICK_PRESS = 0.5
STICK_RELEASE = 0.25
STICK_RANGE = 32767

#: Правый стик по вертикали листает длинные тексты — обучение, достижения,
#: титры, задание — плавно и тем быстрее, чем сильнее наклон. Клавишей он
#: не становится: скорость у клавиши одна. Ближе четверти хода — покой
SCROLL_AXIS = pygame.CONTROLLER_AXIS_RIGHTY
SCROLL_FASTEST = 30  # строк в секунду при наклоне до упора
_scroll_tilt = [0.0]

#: Подключённые геймпады — чтобы SDL присылал их кнопки, геймпад надо
#: открыть и держать открытым. И куда наклонён стик по каждой оси: -1, 0, 1
_gamepads = {}
_stick = {}

#: События геймпада — их разбирает from_gamepad
GAMEPAD_EVENTS = (pygame.CONTROLLERDEVICEADDED, pygame.CONTROLLERDEVICEREMOVED,
                  pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP,
                  pygame.CONTROLLERAXISMOTION)


def open_gamepads():
    """Завести геймпады. Подключённые при запуске SDL пришлёт событием сам"""
    try:
        if not controller.get_init():
            controller.init()
    except pygame.error:
        pass  # без подсистемы геймпадов играют с клавиатуры и мышью


#: Вибрирует ли геймпад — настройка «Вибрация геймпада». Держим здесь, как
#: draw держит анимации: бой зовёт толчок каждым попаданием, и лезть за
#: настройкой в файл на каждый выстрел незачем
_rumble = True


def set_rumble(on):
    """Включить или выключить вибрацию геймпада"""
    global _rumble
    _rumble = bool(on)


def rumble(low, high, length):
    """Толкнуть геймпад: сила низкого и высокого мотора от нуля до единицы и
    сколько, в мс. Без геймпада или с выключенной вибрацией — ничего"""
    if not _rumble:
        return

    for pad in list(_gamepads.values()):
        try:
            pad.rumble(low, high, length)
        except (pygame.error, AttributeError):
            pass  # не умеет вибрировать или его как раз выдернули


#: Кого позвать, когда геймпад подключили, — с его названием. Плашку о
#: подключении держит notify: окно о плашках не знает, как и о наградах
_on_gamepad = None


def on_gamepad(callback):
    """Кому сообщать о подключённом геймпаде"""
    global _on_gamepad
    _on_gamepad = callback


def gamepad_connected():
    """Подключён ли хоть один геймпад — от этого зависит подсказка по F1"""
    return bool(_gamepads)


def key_held(key):
    """Держат ли клавишу прямо сейчас — на клавиатуре или кнопкой геймпада.

    Спрашиваем сами устройства, а не ждём отпускания: геймпад, выдернутый с
    зажатой кнопкой, её уже не отпустит, а окно, ушедшее в фон, не узнает,
    что клавишу отпустили
    """
    if keyboard_held(key):
        return True

    # Левый стик держит стрелку наклоном: окно помнит, куда он наклонён
    for axis, sides in STICK.items():
        if key in sides and _stick.get(axis, 0) == (-1 if key == sides[0] else 1):
            return True

    return buttons_held([button for button, (one, _mod) in GAMEPAD.items() if one == key])


def keyboard_held(key):
    """Держат ли клавишу на самой клавиатуре — без кнопок геймпада"""
    if pygame.key.get_focused():
        pressed = pygame.key.get_pressed()
        if pressed[key]:
            return True

        # Стрелку держат и через WASD — по месту клавиши, как их и узнаём.
        # Индекс по коду клавиши обёртка переводит через раскладку, а место
        # клавиши — индекс самого кортежа
        if any(tuple.__getitem__(pressed, place)
               for place, arrow in WASD.items() if arrow == key):
            return True

    return False


def buttons_held(buttons):
    """Держат ли какую-нибудь из этих кнопок на каком-нибудь геймпаде.

    Отдельно от key_held — для мест, где кнопка геймпада значит не то же,
    что её клавиша: на заставке Y сбрасывает данные, а Backspace — нет
    """
    for pad in list(_gamepads.values()):
        try:
            if any(pad.get_button(button) for button in buttons):
                return True
        except (pygame.error, AttributeError):
            pass  # его как раз выдернули

    return False


def key_event(kind, key, mod=0):
    """Нажатие или отпускание клавиши — таким, каким его прислал бы SDL"""
    return pygame.event.Event(kind, key=key, mod=mod, scancode=0, unicode="")


#: Стрелки и курки, которые сейчас держит геймпад, — по порядку нажатия. Их
#: отпускание может не прийти вовсе: геймпад выдернули или окно ушло в фон,
#: а там SDL событий геймпада не шлёт. Удержание на экране тогда листало бы
#: само и без конца — отпускаем их сами
_pad_arrows = []

#: Что с геймпада повторяется, пока держат: стрелки и листание страницей
ARROWS = (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT,
          pygame.K_PAGEUP, pygame.K_PAGEDOWN)

#: Курки — листание страницей: левый вверх, правый вниз. У клавиатуры для
#: этого PgUp и PgDn, а у геймпада длинный список иначе мотали бы по строке.
#: Курок — та же ось, что и стик, только от нуля до конца хода, и тот же
#: зазор между нажатием и отпусканием
TRIGGERS = {pygame.CONTROLLER_AXIS_TRIGGERLEFT: pygame.K_PAGEUP,
            pygame.CONTROLLER_AXIS_TRIGGERRIGHT: pygame.K_PAGEDOWN}


def forget_arrow(key):
    """Стрелка геймпада больше не держится"""
    if key in _pad_arrows:
        _pad_arrows.remove(key)


def pad_key(kind, key, mod=0):
    """Клавиша от геймпада — с учётом того, какие стрелки он держит"""
    if key in ARROWS:
        forget_arrow(key)
        if kind == pygame.KEYDOWN:
            _pad_arrows.append(key)

    return key_event(kind, key, mod)


def release_pad():
    """Отпустить всё, что держал геймпад; None — он не держал ничего.

    Отпускаем последнюю нажатую стрелку: удерживается на экране всегда
    она, прежние повтор уже не ведут. Наклон стика забываем — вернувшись,
    геймпад начнёт с ровного
    """
    _stick.clear()
    _scroll_tilt[0] = 0.0
    if not _pad_arrows:
        return None

    key = _pad_arrows[-1]
    _pad_arrows.clear()

    return key_event(pygame.KEYUP, key)


def from_gamepad(event):
    """Событие геймпада как клавиша; None — клавишей оно не становится.

    Подключение и отключение геймпада разбираем здесь же: SDL присылает их
    тем же потоком событий, что и нажатия
    """
    if event.type == pygame.CONTROLLERDEVICEADDED:
        try:
            pad = controller.Controller(event.device_index)
            number = pad.as_joystick().get_instance_id()
        except pygame.error:
            return None  # отключили, пока подключался

        # SDL присылает подключение и для уже открытого — не повторяемся
        if number not in _gamepads and _on_gamepad is not None:
            _on_gamepad(getattr(pad, "name", None))
        _gamepads[number] = pad
        return None

    if event.type == pygame.CONTROLLERDEVICEREMOVED:
        _gamepads.pop(event.instance_id, None)
        return release_pad()

    if event.type in (pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP):
        if event.button not in GAMEPAD:
            return None

        key, mod = GAMEPAD[event.button]
        kind = pygame.KEYDOWN if event.type == pygame.CONTROLLERBUTTONDOWN else pygame.KEYUP
        return pad_key(kind, key, mod)

    if event.type == pygame.CONTROLLERAXISMOTION and event.axis in TRIGGERS:
        share = event.value / STICK_RANGE
        was = _stick.get(event.axis, 0)
        if share >= STICK_PRESS:
            now = 1
        elif share <= STICK_RELEASE:
            now = 0
        else:
            now = was  # между порогами — как было

        if now == was:
            return None

        _stick[event.axis] = now
        return pad_key(pygame.KEYDOWN if now else pygame.KEYUP, TRIGGERS[event.axis])

    if event.type == pygame.CONTROLLERAXISMOTION and event.axis in STICK:
        share = event.value / STICK_RANGE
        was = _stick.get(event.axis, 0)
        if abs(share) >= STICK_PRESS:
            now = 1 if share > 0 else -1
        elif abs(share) <= STICK_RELEASE:
            now = 0
        else:
            now = was  # между порогами — как было

        if now == was:
            return None

        _stick[event.axis] = now
        keys = STICK[event.axis]
        if now == 0:
            return pad_key(pygame.KEYUP, keys[0 if was < 0 else 1])

        # Стик перебросили разом на другую сторону: прежняя стрелка больше
        # не держится, хотя отпускания её и не было
        if was:
            forget_arrow(keys[0 if was < 0 else 1])

        return pad_key(pygame.KEYDOWN, keys[0 if now < 0 else 1])

    if event.type == pygame.CONTROLLERAXISMOTION and event.axis == SCROLL_AXIS:
        _scroll_tilt[0] = max(-1.0, min(1.0, event.value / STICK_RANGE))

    return None


def scroll_rate():
    """Сколько строк в секунду листает правый стик: вниз — больше нуля.

    Скорость растёт с квадратом наклона: чуть тронутый стик ведёт текст
    медленно, и строку можно дочитать, а до упора — летит
    """
    tilt = _scroll_tilt[0]
    reach = (abs(tilt) - STICK_RELEASE) / (1 - STICK_RELEASE)
    if reach <= 0:
        return 0.0

    return math.copysign(SCROLL_FASTEST * reach ** 2, tilt)

#: Под какими ключами храним размер, до которого игрок растянул окно мышью,
#: место, куда он его поставил, и было ли оно развёрнуто во весь экран.
#:
#: Развёрнутое окно — это не размер: система помнит, каким оно было до
#: разворота, и возвращает туда по щелчку. Открой мы его просто размером
#: рабочего стола — вышло бы обычное окно во весь экран, без кнопки «свернуть
#: обратно», а прежний размер потерялся бы.
WINDOW_SIZE_KEY = "windowsize"
WINDOW_SPOT_KEY = "windowpos"
WINDOW_MAX_KEY = "windowmax"

#: Пределы, в которых ширина холста следует за окном. За ними остаются чёрные
#: поля: холст делается той формы, какая ещё в пределах, и вписывается в окно
#: целиком.
#:
#: Нижний предел был 4:3 — и монитору 5:4 (1280x1024, экран не редкий)
#: доставались поля сверху и снизу по 32 пикселя: холст выходил 1365x1024,
#: шире самого окна, и ужимался в него до 1280x960. Заметно это стало на
#: безрамочном режиме, где полей не ждёшь вовсе.
#:
#: Держала эту границу не вёрстка: она проверена вплоть до 4:5 — экраны
#: строятся, ничего не выходит за холст и не торчит из подложки. Просто
#: мониторов уже нет: 5:4 — самый узкий, какой встречается. Ниже оставляем
#: поля, и это честнее, чем показывать вёрстку в форме, которую никто не
#: видел.
MIN_ASPECT = 5 / 4
MAX_ASPECT = 32 / 9

_window = None  # то, что видит система
_canvas = None  # то, на чём рисует игра, размером сразу под самое широкое окно
_view = None  # часть холста, которая сейчас используется
_screenmode = None  # режим прошлого окна, чтобы не сбрасывать растянутое
_path_config = None  # куда записать размер окна, когда игра закрывается
_maximized = False  # развёрнуто ли окно во весь экран кнопкой системы
_minimized = False
_normal_size = _normal_spot = None  # геометрия до разворота или сворачивания
_focused = True  # смотрит ли игрок в окно, или оно свёрнуто и забыто

#: Сглаживать ли при масштабировании. Стоит денег: замер на 2560x1440 —
#: smoothscale 8.2 мс на кадр против 5.6 мс у обычного scale, а весь
#: бюджет кадра при 120 кадрах в секунду 8.3 мс. Поэтому настройка.
_smooth = True
_fps = 60  # частота нынешнего окна; её же вернул последний create_window


def current_canvas():
    """Холст, на котором рисуют сейчас.

    Экраны обычно получают его при создании и живут меньше окна. Но тот, кого
    зовут из плашки с наградой, заведён один раз на весь запуск игры, а окно
    после «Применить» создаётся заново — и держать холст при себе ему нельзя.
    """
    return _canvas


def current_fps():
    """Частота кадров нынешнего окна — по той же причине"""
    return _fps


def design_size(path_config=None):
    """Размер, под который экраны верстают содержимое.

    Высота фиксирована — под неё нарисованы подложки и подобраны
    координаты. Ширина следует за пропорцией окна: тогда холст и окно
    одинаковой формы, и по краям не остаётся чёрных полей.
    """
    return _view


def screen_mode():
    """Режим, в котором открыто окно сейчас: окно, безрамочное, полный экран.

    Спрашивает экран настроек: F11 меняет режим мимо него, а строка «Режим
    экрана» показывала бы прежнее.
    """
    return _screenmode


def _fit_view():
    """Пересчитать используемую ширину холста под текущее окно"""
    global _view

    window_width, window_height = _window.get_size()

    # Высоту берём у окна, а не у поверхности холста: её тянут мышью, и
    # раньше картинка так и оставалась прежней высоты, растягиваясь под окно.
    # Поверхность заведена с запасом, поэтому пересоздавать её не нужно —
    # берём столько, сколько от неё требуется.
    height = min(design_height(window_height), _canvas.get_height())
    aspect = window_width / window_height

    if MIN_ASPECT <= aspect <= MAX_ASPECT and height == window_height:
        # Пропорция в допуске и высота совпала — берём ширину окна как есть.
        # Считая её через пропорцию, легко разойтись на пиксель, и кадр тогда
        # масштабируется впустую: картинка чуть мылится ни за что.
        width = window_width
    else:
        width = round(height * min(max(aspect, MIN_ASPECT), MAX_ASPECT))

    width = min(width, _canvas.get_width())
    if _view != (width, height):
        previous = _view[0] if _view else 0
        _view = (width, height)

        # Кадр рисуется по старой ширине, поэтому в полосе, которая только
        # что вошла в кадр, осталась бы картинка от прошлого растягивания.
        # Чистим ровно её: залить весь холст значило бы стереть то, что
        # экран уже нарисовал в этом кадре.
        if width > previous:
            _canvas.fill((0, 0, 0), (previous, 0, width - previous, height))

    return _view


def centre_window():
    """Совместить центр окна с центром экрана.

    Звать только после set_mode: до него позиция достаётся прежнему окну.
    """
    desktop = desktop_size()
    if desktop is None:
        return

    desktop_width, desktop_height = desktop
    width, height = _window.get_size()
    pygame.display.set_window_position((max(0, (desktop_width - width) // 2),
                                        max(0, (desktop_height - height) // 2)))


def create_window(path, mode_override=None, *, keep_canvas=False):
    """Функция создаёт окно pygame"""
    global _window, _canvas, _smooth, _screenmode, _path_config, _maximized, _fps, \
        _help_seen, _minimized, _normal_size, _normal_spot

    path_config = os.path.join(path, "config.json")
    open_gamepads()
    _help_seen = bool(get_setting(path_config, HELP_SEEN_KEY, False))

    # Размер, до которого растянули окно, запоминаем до смены режима: иначе
    # он потерялся бы, стоило уйти в полноэкранный и вернуться
    from .notify import save_change

    if mode_override is None:
        save_change(remember_window)
    _path_config = path_config
    saved_version, screensize, screenmode, fps = get_values(
        path_config, "version", "screensize", "screenmode", "fps")

    if saved_version != version():
        save_change(refresh_config, path_config)
    screenmode = offered_mode(mode_override or screenmode)

    size = tuple(map(int, screensize.split("x")))

    if screenmode == "noframe":
        flags = pygame.NOFRAME

        # Без рамки — всегда во весь монитор, разрешение тут не спрашивают.
        # Прежде окно открывалось выбранным разрешением, и всё, что меньше
        # монитора, оставляло по краям полосы рабочего стола: режим, который
        # затевался ради «полный экран, но без переключения монитора»,
        # показывал окно посреди чужих окон. Своего размера у него нет — есть
        # размер монитора.
        size = desktop_size() or size

    elif screenmode == "fullscreen":
        flags = pygame.FULLSCREEN
        if not switches_monitor():
            size = desktop_size() or size
    else:
        flags = pygame.RESIZABLE  # окно можно тянуть мышью

        # Размер окна игрок задаёт мышью, а не настройкой, поэтому «Применить»
        # его не трогает. При возврате из другого режима берём свой размер, а
        # не оставшееся от него разрешение: настройка размера в оконном режиме
        # скрыта, и там мог остаться хоть 2560x1440.
        size = saved_window_size(path_config)
        if _window is not None and _screenmode == "window":
            if _maximized or _minimized:
                size = _normal_size or size
            else:
                size = _window.get_size()

    previous_mode = _screenmode
    _screenmode = screenmode

    # Вертикальная синхронизация поддерживается не всяким драйвером —
    # если не вышло, открываем окно без неё, а не падаем.
    #
    # Когда она выключена, аргумента vsync вообще не передаём. Он требует
    # масштабируемого окна, и одно его присутствие уводит создание окна на
    # другой путь: в полноэкранном режиме поверхность расходится с физическим
    # экраном, координаты мыши перестают совпадать с картинкой, и кнопки
    # нажимаются только после перезапуска. До 1.4 аргумента здесь не было и
    # переключение разрешения работало.
    # Просим синхронизацию только там, где она поддерживается. У окна с
    # рамкой её нет, и запрос роняет SDL насмерть — не исключением, которое
    # можно поймать, а падением всего процесса: так игра умирала при
    # переключении с безрамочного режима на оконный.
    if get_setting(path_config, "vsync", False) and flags != pygame.RESIZABLE:
        try:
            _window = pygame.display.set_mode(size, flags, vsync=1)
        except pygame.error:
            _window = pygame.display.set_mode(size, flags)
    else:
        _window = pygame.display.set_mode(size, flags)

    # На Linux (X11) окно после полного экрана остаётся размером с монитор:
    # система отдаёт прежний размер раньше, чем примет новый. Второй такой же
    # запрос застаёт окно уже обычным. По size, а не по ответу: на маленьком
    # мониторе система вправе дать меньше, и просить дальше незачем
    if flags == pygame.RESIZABLE and previous_mode not in (None, "window") \
            and sys.platform.startswith("linux") and _window.get_size() != size:
        _window = pygame.display.set_mode(size, flags)

    # Ставим окно на место — и только после того, как оно создано. Раньше
    # позиция задавалась до set_mode, то есть доставалась ещё старому окну,
    # а новое система размещала по своему усмотрению: после перехода из
    # полноэкранного оно оказывалось сдвинутым вниз.
    #
    # Обычное окно возвращаем туда, откуда его унесли: место игрок выбрал
    # мышью, и центрировать его на каждое «Применить» значило бы отменять
    # то, что он сделал. Своего места ещё нет — центрируем, но только при
    # переходе из другого режима.
    spot = saved_window_spot(path_config) if flags == pygame.RESIZABLE else None

    if spot is not None:
        pygame.display.set_window_position(visible_spot(*spot, _window.get_size()))

    elif flags == pygame.NOFRAME or (flags == pygame.RESIZABLE
                                     and previous_mode not in (None, "window")):
        centre_window()

    # Разворачиваем сами, а не открываем размером рабочего стола: система
    # тогда помнит, куда окно вернуть, и кнопка «свернуть обратно» работает.
    #
    # from_display_module помечен устаревшим — он про смешивание нового
    # Window со старым set_mode, — но развернуть окно, созданное set_mode,
    # иначе нечем. Предупреждение гасим: игроку оно ничего не говорит и
    # починить его сейчас нельзя. Когда pygame-ce его уберёт, придётся
    # переводить всё создание окна на Window целиком.
    _minimized = False
    if flags == pygame.RESIZABLE:
        _normal_size = _window.get_size()
        _normal_spot = pygame.display.get_window_position()
    else:
        _normal_size = _normal_spot = None
    _maximized = flags == pygame.RESIZABLE and saved_window_max(path_config)
    if _maximized:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            pygame.Window.from_display_module().maximize()

    pygame.display.set_caption("Sea Battle")
    pygame.display.set_icon(load_image("icon.png"))

    # Холст заводим сразу с запасом — по самому большому экрану и по самой
    # широкой пропорции. Поверхность тогда не приходится пересоздавать при
    # растягивании окна, и ссылки экранов на неё не протухают: меняется
    # только та её часть, которую используют.
    desktops = pygame.display.get_desktop_sizes()
    height = max(design_height(_window.get_height()),
                 *(design_height(desktop[1]) for desktop in desktops or [(0, 0)]))

    # Холст только растёт, но не пересоздаётся под меньший размер: на него
    # ссылается каждый открытый экран, и новая поверхность оставила бы их
    # рисовать в никуда. Пока окно пересоздавали лишь между экранами, это
    # сходило с рук; по F11 режим меняют на ходу, посреди партии.
    #
    # Лишнее ничему не мешает: холст и заводят с запасом, а _fit_view берёт
    # от него ровно столько, сколько нужно окну.
    room = (round(height * MAX_ASPECT), height)
    if _canvas is None:
        _canvas = solid(room)
    elif not keep_canvas and (_canvas.get_width() < room[0] or _canvas.get_height() < room[1]):
        _canvas = solid((max(room[0], _canvas.get_width()),
                         max(room[1], _canvas.get_height())))
    _smooth = get_setting(path_config, "smoothing", True)
    _fps = int(fps)
    _fit_view()

    return _canvas, _fps


def toggle_fullscreen():
    """Полный экран по F11 — и обратно в окно.

    Из полного экрана уходим в оконный, из любого другого — в полный, тем
    разрешением, что выставлено в настройках: своего разрешения у F11 нет,
    иначе игра помнила бы про экран две разные вещи.

    Режим пишем в настройки, а не держим до перезапуска: иначе на экране
    настроек стояло бы одно, а на мониторе было другое.

    Возвращает, вышло ли переключить: до создания окна переключать нечего.
    """
    if _path_config is None or _window is None:
        return False

    ahead = "window" if _screenmode == "fullscreen" else "fullscreen"
    from .notify import save_change

    saved = save_change(set_values, _path_config, {"screenmode": ahead})

    # Тем же путём, что и «Применить»: окно пересоздаётся по настройкам, а
    # холст при этом остаётся прежней поверхностью — экраны рисуют в него же
    # и подхватят новый размер, как подхватывают растянутое мышью окно
    path = os.path.dirname(_path_config)
    if saved:
        create_window(path, keep_canvas=True)
    else:
        create_window(path, mode_override=ahead, keep_canvas=True)

    return True


def window_size():
    """Настоящий размер окна, в координатах которого приходит мышь.

    У поверхности и у окна размеры совпадают не всегда: с включённой
    вертикальной синхронизацией pygame создаёт масштабируемое окно, и тогда
    поверхность мельче. События мыши при этом приходят в координатах окна —
    считая по поверхности, все нажатия улетали бы мимо.
    """
    real = pygame.display.get_window_size()

    return real if real and real[0] and real[1] else _window.get_size()


def canvas_rect():
    """Куда используемая часть холста ложится в окне.

    Пропорции совпадают с окном, поэтому обычно она занимает его целиком.
    Поля остаются, только если окно вытянуто сильнее допустимого.
    """
    window_width, window_height = window_size()
    view_width, view_height = _view

    scale = min(window_width / view_width, window_height / view_height)
    width, height = round(view_width * scale), round(view_height * scale)

    return pygame.Rect((window_width - width) // 2, (window_height - height) // 2, width, height)


#: Что ложится поверх любого экрана и первым получает клики. Окно не знает,
#: что это плашка с наградой: иначе оно зависело бы от достижений, а те
#: зависят от окна. Слой кладёт себя сюда сам, когда его подключают.
_overlay_draw = None
_overlay_click = None


def set_overlay(draw, click):
    """Отдать окну слой поверх кадра: чем рисовать и чем ловить клик"""
    global _overlay_draw, _overlay_click

    _overlay_draw, _overlay_click = draw, click


def present():
    """Показать нарисованный кадр"""
    if _overlay_draw is not None:
        _overlay_draw(_canvas, _view)

    view = _canvas.subsurface((0, 0, *_view))

    if _window.get_size() == _view:
        _window.blit(view, (0, 0))  # размер совпал — масштабировать нечего
    else:
        rect = canvas_rect()
        scale = pygame.transform.smoothscale if _smooth else pygame.transform.scale
        _window.fill((0, 0, 0))
        _window.blit(scale(view, rect.size), rect)

    pygame.display.flip()


def to_canvas(position):
    """Точка окна в координатах холста"""
    if window_size() == _view:
        return position

    rect = canvas_rect()
    view_width, view_height = _view
    x = (position[0] - rect.x) * view_width / rect.width
    y = (position[1] - rect.y) * view_height / rect.height

    return int(x), int(y)


def focused():
    """Смотрит ли игрок в окно.

    Спрашивают из чужого потока: отметка сессии на GameJolt говорит площадке,
    играют сейчас или отвлеклись. Своё значение мы держим сами, а не спрашиваем
    SDL: события разбирает главный поток, и лезть туда со стороны незачем.
    """
    return _focused


def mouse_spot():
    """Где сейчас указатель — в координатах холста.

    Нужна там, где экран пересобрался сам по себе: события мыши при этом не
    приходят, и всё, что шло за указателем, осталось бы на прежнем месте.
    """
    return to_canvas(pygame.mouse.get_pos())


#: Открыта ли подсказка по клавишам. Она общая на всю игру, а не на экран:
#: F1 ловится здесь, как и F11, а рисует её цикл кадра того экрана, что открыт
_help = False

#: Открытая вкладка подсказки и где вкладки нарисованы — в координатах
#: холста. Вкладки есть, пока подключён геймпад: «Геймпад» и «Клавиатура и
#: мышь». Выбранную помним до конца запуска: открыл подсказку снова — она
#: на той же вкладке
_help_tab = 0
_help_tabs = []

#: Щелчок вкладки — тот же, что у вкладок настроек
HELP_CLICK = os.path.join("data", "sound", "click.ogg")


#: Открывали ли подсказку хоть раз — ключ в config.json. Пока нет, главное
#: меню подсказывает, что она есть: иначе о ней знал бы только тот, кто
#: прочёл обучение. Читаем при создании окна, пишем при первом открытии
HELP_SEEN_KEY = "help_seen"
_help_seen = False


def help_shown():
    """Открыта ли подсказка по клавишам"""
    return _help


def help_seen():
    """Открывали ли подсказку по клавишам хоть раз"""
    return _help_seen


def mark_help_seen():
    """Запомнить, что подсказку открыли, — и больше о ней не напоминать"""
    global _help_seen
    if _help_seen:
        return

    _help_seen = True
    if _path_config is not None:
        from .notify import save_change

        save_change(set_values, _path_config, {HELP_SEEN_KEY: True})


def close_help():
    """Убрать подсказку — там, где её нечем показать"""
    global _help
    _help = False


def help_tab():
    """Какая вкладка подсказки открыта"""
    return _help_tab


def set_help_tabs(spots):
    """Запомнить, где нарисованы вкладки: по ним ловится клик"""
    global _help_tabs
    _help_tabs = list(spots)


def open_help_tab(index):
    """Открыть вкладку подсказки. На ту же — молча: ничего не случилось"""
    global _help_tab
    if index != _help_tab:
        play_sound(HELP_CLICK)
        _help_tab = index


MODIFIER_KEYS = (pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_LCTRL, pygame.K_RCTRL,
                 pygame.K_LALT, pygame.K_RALT, pygame.K_LMETA, pygame.K_RMETA)


def translate(event):
    """Событие ввода, каким его видят экраны; None — экранам его не отдают.

    Отдельно от get_events, чтобы тот же перевод проходил и случайный ввод
    фаззера: он кладёт события прямо в экраны, мимо очереди SDL.
    """
    global _help

    # Окно ушло в фон — там SDL событий геймпада не шлёт, и отпускание
    # зажатой крестовины пропало бы. Отпускаем её сами; самим экранам
    # уход в фон ни о чём не говорит
    if event.type in (pygame.WINDOWFOCUSLOST, pygame.WINDOWMINIMIZED):
        released = release_pad()
        if released is not None:
            return released

    # Геймпад — первым: его кнопки становятся клавишами и дальше идут тем
    # же путём, что и настоящие, — Start открывает подсказку, как F1
    if event.type in GAMEPAD_EVENTS:
        event = from_gamepad(event)
        if event is None:
            return None

    # На Mac сочетания держат на Cmd: Cmd+Z там то же, что Ctrl+Z, а Cmd+F —
    # полный экран, потому что F11 забирает себе система. По месту клавиши:
    # в русской раскладке F — это «а»
    if on_mac() and event.type == pygame.KEYDOWN and getattr(event, "mod", 0) & pygame.KMOD_META:
        full = getattr(event, "scancode", None) == pygame.KSCAN_F
        event = pygame.event.Event(event.type, {
            **event.__dict__, "mod": event.mod | pygame.KMOD_LCTRL,
            "key": pygame.K_F11 if full else event.key})

    # Полный экран по F11 — на любом экране игры. Ловим здесь, а не в
    # самих экранах: их полтора десятка, и каждому пришлось бы объяснять
    # одно и то же, а забывший об этом экран стал бы единственным, где
    # клавиша молчит.
    if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
        toggle_fullscreen()
        return None

    # WASD — те же стрелки, а Enter цифрового блока — тот же Enter, на
    # всех экранах сразу: держать их повторяет шаг так же, отпускание так
    # же обрывает повтор
    if event.type in (pygame.KEYDOWN, pygame.KEYUP):
        same = WASD.get(getattr(event, "scancode", None), ENTERS.get(event.key))
        if same is not None:
            event = pygame.event.Event(event.type, {**event.__dict__, "key": same})

    # Отпускание боковых кнопок глотаем: «назад» закрывает экран нажатием,
    # «вперёд» не делает ничего, а удержание стрелки обрывается на любом
    # отпускании мыши — и срывалось бы, стоило задеть боковую кнопку
    if event.type == pygame.MOUSEBUTTONUP \
            and event.button in (pygame.BUTTON_X1, pygame.BUTTON_X2):
        return None

    # Мышь ушла из окна — для экранов это движение мимо всего. Подсветку
    # кнопки, клетки, стрелки ведёт движение мыши, а за краем окна его
    # нет: увёл мышь прямо с кнопки — и та оставалась гореть. С зажатой
    # кнопкой не трогаем: так тащат корабль и ползунок, и за край окна
    # мышь при этом выходит нечаянно
    if event.type == pygame.WINDOWLEAVE and not any(pygame.mouse.get_pressed()):
        event = pygame.event.Event(pygame.MOUSEMOTION, pos=OUTSIDE, rel=(0, 0),
                                   buttons=(0, 0, 0))

    # F1 открывает и закрывает подсказку по клавишам. Пока она открыта,
    # любое нажатие только закрывает её: игрок её читает, а не играет, и
    # Enter, нажатый, чтобы её убрать, не должен заодно выстрелить
    # Места вкладок забываем и при открытии, и при закрытии: они от прошлого
    # показа, а геймпад с тех пор могли отключить. Tab, нажатый раньше, чем
    # подсказку нарисуют, листал бы вкладки, которых уже нет
    if event.type == pygame.KEYDOWN and event.key == HELP_KEY:
        _help = not _help
        set_help_tabs([])
        return None

    # Shift приходит отдельным нажатием перед Tab и сам подсказку не закрывает.
    if _help and event.type == pygame.KEYDOWN and event.key in MODIFIER_KEYS:
        return None

    # Вкладки листают Tab и Shift+Tab — с геймпада это LB и RB — и клик
    # по вкладке. Всё прочее, как и без вкладок, подсказку закрывает
    if _help and _help_tabs:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
            step = -1 if getattr(event, "mod", 0) & pygame.KMOD_SHIFT else 1
            open_help_tab((_help_tab + step) % len(_help_tabs))
            return None

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            spot = to_canvas(event.pos)
            hit = next((index for index, tab in enumerate(_help_tabs)
                        if tab.collidepoint(spot)), None)
            if hit is not None:
                open_help_tab(hit)
                return None

    if _help and event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
        _help = False
        set_help_tabs([])
        return None

    return event


HELP_OPENED = pygame.event.custom_type()
OVERLAY_RETURNED = pygame.event.custom_type()


def _geometry_transitions(pending):
    """Найти события размера и места, которые Windows шлёт до смены состояния."""
    geometry = {}
    transitions = {}
    last_resize = None
    for index, event in enumerate(pending):
        if event.type in (pygame.WINDOWMOVED, pygame.VIDEORESIZE):
            geometry[event.type] = index
            if event.type == pygame.VIDEORESIZE:
                last_resize = index
        elif event.type in (pygame.WINDOWMAXIMIZED, pygame.WINDOWRESTORED, pygame.WINDOWMINIMIZED):
            if event.type != pygame.WINDOWMINIMIZED:
                # Только последняя пара относится к смене состояния.
                # Перед ней в этой же пачке могли тянуть обычное окно.
                transitions.update(dict.fromkeys(geometry.values(), event.type))
            geometry.clear()
    return transitions, last_resize


def get_events():
    """События с координатами мыши, переведёнными на холст.

    Без перевода все collidepoint промахивались бы ровно на величину
    масштабирования: кнопки реагировали бы не там, где нарисованы.
    """
    global _window, _maximized, _minimized, _normal_size, _normal_spot, _focused

    events = []
    pending = pygame.event.get()
    transitions, last_resize = _geometry_transitions(pending)
    for index, event in enumerate(pending):
        # Развернули или свернули обратно — запоминаем: размером это не
        # отличить, а открывать игру надо в том же виде
        if event.type == pygame.WINDOWMAXIMIZED:
            _maximized = True
            _minimized = False
        elif event.type == pygame.WINDOWMINIMIZED:
            _minimized = True
        elif event.type == pygame.WINDOWRESTORED:
            # При подъёме свёрнутого развёрнутого окна Windows следом
            # присылает WINDOWMAXIMIZED в той же пачке.
            _maximized = False
            _minimized = False

        # SDL уже мог изменить окно, пока события лежали в очереди.
        # Берём геометрию из самих событий, включая возврат к обычному виду.
        # На диск пишем её только при выходе или смене режима.
        transition = transitions.get(index)
        ordinary = (_screenmode == "window" and not _minimized
                    and transition != pygame.WINDOWMAXIMIZED
                    and (not _maximized or transition == pygame.WINDOWRESTORED))
        if ordinary and event.type == pygame.WINDOWMOVED:
            _normal_spot = event.x, event.y

        # Смотрит ли игрок в окно. Спрашивают это из чужого потока — отметка
        # сессии на GameJolt, — а события разбирает главный, поэтому здесь и
        # запоминаем. Свёрнутое окно считаем забытым наравне с потерявшим
        # фокус: играть в него всё равно нельзя.
        if event.type in (pygame.WINDOWFOCUSGAINED, pygame.WINDOWRESTORED):
            _focused = True
        elif event.type in (pygame.WINDOWFOCUSLOST, pygame.WINDOWMINIMIZED):
            _focused = False

        was_help = _help
        event = translate(event)
        if _help and not was_help:
            # F1 может прийти в одном кадре с нажатием и отпусканием мыши.
            # Каркасу нужен сам момент открытия: по состоянию в конце
            # очереди уже не понять, между какими событиями оно случилось.
            events.append(pygame.event.Event(HELP_OPENED))
        if event is None:
            continue

        if event.type == pygame.VIDEORESIZE:
            width, height = fit_window_size(event.w, event.h)

            if ordinary:
                _normal_size = width, height
                # Если обычное окно уже успели развернуть, применение
                # промежуточного размера вернуло бы его в оконный режим.
                if index == last_resize and _normal_size != (event.w, event.h):
                    _window = pygame.display.set_mode(_normal_size, pygame.RESIZABLE)

            _fit_view()  # ширина холста идёт за пропорцией окна
            continue

        if hasattr(event, "pos"):
            event = pygame.event.Event(event.type, {**event.__dict__,
                                                    "pos": to_canvas(event.pos)})

        # Клик по верхнему слою до экрана не доходит: под плашкой с наградой
        # могла оказаться кнопка или клетка поля
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 \
                and _overlay_click is not None and _overlay_click(event.pos):
            # Список на плашке может сменить надетый титул, пока экран под
            # ним стоит на паузе. Сообщаем о возврате в порядке событий.
            events.append(pygame.event.Event(OVERLAY_RETURNED))
            continue

        events.append(event)

    return events
