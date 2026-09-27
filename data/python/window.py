import warnings

import pygame
import sys
import math
import os

from .assets import load_image, set_sound_volume
from .saves import extract_files, get_setting, get_values, package, set_values, version


def terminate(remember=True):
    """Стандартная функция для безопасного выхода.

    `remember=False` — уходим, не записывая размер и место окна: восстановление
    настроек только что вернуло config.json эталонным, и запись поверх него
    оставила бы окно ровно таким, каким его и просили не оставлять.
    """
    if remember:
        remember_window()

    pygame.quit()
    sys.exit()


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

    set_values(_path_config, {WINDOW_MAX_KEY: int(_maximized)})

    # У развёрнутого окна размер и место — это размер и место рабочего стола.
    # Записав их, мы бы потеряли то, куда окно возвращается по щелчку: пусть
    # там остаётся последнее, что игрок выбрал сам.
    if _maximized:
        return

    width, height = _window.get_size()
    left, top = pygame.display.get_window_position()

    set_values(_path_config, {WINDOW_SIZE_KEY: f"{width}x{height}",
                              WINDOW_SPOT_KEY: f"{left},{top}"})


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


def visible_spot(left, top, size):
    """Место, при котором окно не окажется за краем экрана.

    Мониторов может быть несколько, и как они расставлены, система не
    говорит — там доверяем записи как есть. А на единственном держим окно
    целиком в его пределах: сохранение переезжает между машинами, и место с
    большого экрана увело бы окно за край маленького вместе с заголовком,
    за который его двигают.
    """
    desktops = pygame.display.get_desktop_sizes()
    if len(desktops) != 1:
        return left, top

    width, height = desktops[0]

    return (min(max(left, 0), max(0, width - size[0])),
            min(max(top, 0), max(0, height - size[1])))


def draw_cover(surface, source, size):
    """Картинка во весь экран: масштаб по большей стороне, лишнее за краем.

    Так занимают экран любой ширины кадры видео и фотографии: растянуть их
    по обеим сторонам значило бы расплющить, а вписать целиком — оставить
    поля по краям.
    """
    scale = max(size[0] / source.get_width(), size[1] / source.get_height())
    target = (round(source.get_width() * scale), round(source.get_height() * scale))

    if target != source.get_size():
        resize = pygame.transform.smoothscale if _smooth else pygame.transform.scale
        source = resize(source, target)

    surface.blit(source, ((size[0] - target[0]) // 2, (size[1] - target[1]) // 2))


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


def create_window(path):
    """Функция создаёт окно pygame"""
    global _window, _canvas, _smooth, _screenmode, _path_config, _maximized, _fps

    path_config = os.path.join(path, "config.json")

    # Размер, до которого растянули окно, запоминаем до смены режима: иначе
    # он потерялся бы, стоило уйти в полноэкранный и вернуться
    remember_window()
    _path_config = path_config
    saved_version, screensize, screenmode, fps = get_values(
        path_config, "version", "screensize", "screenmode", "fps")

    if saved_version != version():
        old_values = get_values(path_config, a=True, d=True)
        old_values["version"] = version()

        extract_files(package(), path,
                      "config.json")

        set_values(path_config, old_values)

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
    else:
        flags = pygame.RESIZABLE  # окно можно тянуть мышью

        # Размер окна игрок задаёт мышью, а не настройкой, поэтому «Применить»
        # его не трогает. При возврате из другого режима берём свой размер, а
        # не оставшееся от него разрешение: настройка размера в оконном режиме
        # скрыта, и там мог остаться хоть 2560x1440.
        size = _window.get_size() if _window is not None and _screenmode == "window" \
            else saved_window_size(path_config)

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
        _canvas = pygame.Surface(room)
    elif _canvas.get_width() < room[0] or _canvas.get_height() < room[1]:
        _canvas = pygame.Surface((max(room[0], _canvas.get_width()),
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
    set_values(_path_config, {"screenmode": ahead})

    # Тем же путём, что и «Применить»: окно пересоздаётся по настройкам, а
    # холст при этом остаётся прежней поверхностью — экраны рисуют в него же
    # и подхватят новый размер, как подхватывают растянутое мышью окно
    create_window(os.path.dirname(_path_config))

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


def get_events():
    """События с координатами мыши, переведёнными на холст.

    Без перевода все collidepoint промахивались бы ровно на величину
    масштабирования: кнопки реагировали бы не там, где нарисованы.
    """
    global _window, _maximized, _focused

    events = []
    for event in pygame.event.get():
        # Развернули или свернули обратно — запоминаем: размером это не
        # отличить, а открывать игру надо в том же виде
        if event.type == pygame.WINDOWMAXIMIZED:
            _maximized = True
        elif event.type in (pygame.WINDOWRESTORED, pygame.WINDOWMINIMIZED):
            _maximized = False

        # Смотрит ли игрок в окно. Спрашивают это из чужого потока — отметка
        # сессии на GameJolt, — а события разбирает главный, поэтому здесь и
        # запоминаем. Свёрнутое окно считаем забытым наравне с потерявшим
        # фокус: играть в него всё равно нельзя.
        if event.type in (pygame.WINDOWFOCUSGAINED, pygame.WINDOWRESTORED):
            _focused = True
        elif event.type in (pygame.WINDOWFOCUSLOST, pygame.WINDOWMINIMIZED):
            _focused = False

        # Полный экран по F11 — на любом экране игры. Ловим здесь, а не в
        # самих экранах: их полтора десятка, и каждому пришлось бы объяснять
        # одно и то же, а забывший об этом экран стал бы единственным, где
        # клавиша молчит.
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            toggle_fullscreen()
            continue

        if event.type == pygame.VIDEORESIZE:
            width, height = fit_window_size(event.w, event.h)

            if (width, height) != (event.w, event.h):
                _window = pygame.display.set_mode((width, height), pygame.RESIZABLE)

            _fit_view()  # ширина холста идёт за пропорцией окна
            continue

        if hasattr(event, "pos"):
            event = pygame.event.Event(event.type, {**event.__dict__,
                                                    "pos": to_canvas(event.pos)})

        # Клик по верхнему слою до экрана не доходит: под плашкой с наградой
        # могла оказаться кнопка или клетка поля
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 \
                and _overlay_click is not None and _overlay_click(event.pos):
            continue

        events.append(event)

    return events
