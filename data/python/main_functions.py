import datetime
import pygame
import sys
import os

from .saves import VERSION, extract_files, get_setting, get_values, package, set_values


def terminate():
    """Стандартная функция для безопасного выхода"""
    pygame.quit()
    sys.exit()


#: Кэши. Экраны перерисовываются целиком каждый кадр, и без них экран
#: достижений успевал за кадр прочитать с диска 90 картинок и разобрать
#: заново больше двухсот ttf — отсюда просадка до 36 кадров в секунду.
_image_cache = {}
_font_cache = {}


def load_image(name):
    """Стандартная функция для импорта изображения"""
    image = _image_cache.get(name)
    if image is not None:
        return image

    image = pygame.image.load(os.path.join("data", os.path.join("img", name)))

    # Без convert_alpha() каждый блит заново пересчитывает формат пикселей,
    # и один полноэкранный фон съедал больше половины кадра.
    if pygame.display.get_surface() is not None:
        image = image.convert_alpha()
        _image_cache[name] = image  # кэшируем только готовое к выводу

    return image


def get_font(path, size):
    """Шрифт из кэша: pygame.font.Font заново читает ttf при каждом вызове"""
    key = (path, size)
    font = _font_cache.get(key)
    if font is None:
        font = pygame.font.Font(path, size)
        _font_cache[key] = font
    return font


def fit_size(text, path, size, width, minimum=14):
    """Размер шрифта, при котором надпись влезает в заданную ширину.

    Длинные названия иначе наезжают на соседнюю колонку: место под них
    зависит от ширины окна, а размер шрифта был задан числом.
    """
    while size > minimum and get_font(path, size).size(text)[0] > width:
        size -= 2

    return size


def scale_logo(name, width):
    """Логотип заданной ширины с сохранением пропорции.

    Логотип — вытянутая надпись; если задать ему обе стороны наугад,
    он расплющивается.
    """
    source = load_image(name)
    height = max(1, round(source.get_height() * width / source.get_width()))
    return pygame.transform.scale(source, (width, height))


#: Подложки: цвет с прозрачностью и скругление углов.
#:
#: Раньше это были картинки mat_*_768.png и mat_*_1080.png — по файлу на
#: каждую высоту экрана. Из-за них размер окна был привязан к двум
#: значениям. Панели одноцветные, так что рисуем их сами и берём любой
#: размер. Цвета и радиусы сняты с исходных картинок.
PANEL_COLOR = (0, 0, 0, 128)
PANEL_RADIUS = 41

ROW_RADIUS = 18
ROW_HEIGHT = 150
ROW_COLORS = {
    "0": (51, 51, 51, 255),   # обычная строка достижения
    "1": (0, 85, 0, 255),     # выполненное достижение
}


def draw_panel(surface, rect, color=PANEL_COLOR, radius=PANEL_RADIUS):
    """Скруглённая подложка, при необходимости полупрозрачная.

    Рисуем на отдельной поверхности: draw.rect не умеет накладывать
    полупрозрачный цвет на уже нарисованное.
    """
    rect = pygame.Rect(rect)
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, color, panel.get_rect(), border_radius=radius)
    surface.blit(panel, rect)

    return rect


#: Уровни сложности: подпись и цвет.
#:
#: Индекс совпадает с числом difficulty в файлах миссий и со значением,
#: которое получает бот. Держим в одном месте: раньше миссии и настройки
#: называли одни и те же уровни по-разному.
DIFFICULTIES = (
    ("Обучение", (255, 255, 255)),
    ("Самый лёгкий", (66, 170, 255)),
    ("Лёгкий", (0, 255, 0)),
    ("Нормальный", (255, 255, 0)),
    ("Сложный", (255, 165, 0)),
    ("Невозможный", (255, 0, 0)),
)


#: Буквы строк игрового поля
BOARD_LETTERS = "АБВГДЕЖЗИК"

#: Сколько клетки занимают подписи строк и столбцов
LABEL_RATIO = 0.7

#: Толщина рамки поля
BOARD_BORDER = 4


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


#: Шире 16:9 содержимое не растягиваем. Поле в высоту не растёт, поэтому
#: на сверхшироком экране колонки просто разъезжались бы по краям, а между
#: ними оставалась пустота. Фон занимает всю ширину, вёрстка держит середину.
MAX_CONTENT_ASPECT = 16 / 9


def content_rect(size):
    """Полоса по центру экрана, в которой верстается содержимое"""
    width = min(size[0], round(size[1] * MAX_CONTENT_ASPECT))

    return pygame.Rect((size[0] - width) // 2, 0, width, size[1])


class BoardLayout:
    """Геометрия поля 10x10, вписанного в отведённую область.

    Раньше клетка и отступы задавались долями ширины экрана (0.035 и 0.02),
    а подписи ставились подобранными на глаз числами. От этого поле не
    держалось в своей половине, а имя игрока налезало на номера столбцов.
    """

    def __init__(self, area, cells=10):
        self.cells = cells

        # Подписи занимают полосу слева и сверху, поле — остальное
        self.cell = int(min(area.width / (cells + LABEL_RATIO),
                            area.height / (cells + LABEL_RATIO)))
        self.label = int(self.cell * LABEL_RATIO)

        grid = self.cell * cells
        self.x = area.x + self.label + (area.width - self.label - grid) // 2
        self.y = area.y + self.label + (area.height - self.label - grid) // 2

    @property
    def size(self):
        """Сторона сетки в пикселях"""
        return self.cell * self.cells

    @property
    def rect(self):
        return pygame.Rect(self.x, self.y, self.size, self.size)

    def cell_rect(self, column, row):
        return pygame.Rect(self.x + column * self.cell, self.y + row * self.cell,
                           self.cell, self.cell)

    def draw(self, surface, color, font):
        """Сетка с рамкой и подписями строк и столбцов"""
        for i in range(self.cells):
            column = font.render(str(i), True, color)
            surface.blit(column, column.get_rect(
                center=(self.x + (i + 0.5) * self.cell, self.y - self.label // 2)))

            row = font.render(BOARD_LETTERS[i], True, color)
            surface.blit(row, row.get_rect(
                center=(self.x - self.label // 2, self.y + (i + 0.5) * self.cell)))

        for i in range(1, self.cells):
            pygame.draw.line(surface, color, (self.x + self.cell * i, self.y),
                             (self.x + self.cell * i, self.y + self.size))
            pygame.draw.line(surface, color, (self.x, self.y + self.cell * i),
                             (self.x + self.size, self.y + self.cell * i))

        # Рамку ведём снаружи сетки: клетки рисуются поверх неё и на пиксель
        # смещены, поэтому рамка внутри поля пропадала справа и снизу.
        pygame.draw.rect(surface, color,
                         self.rect.inflate(BOARD_BORDER * 2, BOARD_BORDER * 2), BOARD_BORDER)


def put_sprite(sprite, x, y):
    """Функция редактирует расположение sprite"""
    sprite.rect.x = x
    sprite.rect.y = y


def create_sprite(sprite, name, x, y, group, transform=None):
    """Функция помогает быстрее поставить sprite"""

    image = load_image(name)

    if transform:
        image = pygame.transform.scale(image, transform)

    sprite.image = image
    sprite.rect = sprite.image.get_rect()
    put_sprite(sprite, x, y)
    group.add(sprite)


def add_fon(theme_value, size):
    """Функция ставит фон"""
    return pygame.transform.scale(load_image("fon_2.png"), size) if not (theme_value == "day" or (
            theme_value == "by_time_of_day" and 8 <= int(
        datetime.datetime.now().time().strftime("%H")
    ) <= 18)) else pygame.transform.scale(
        load_image("fon_1.png"), size)


def custom_font(x):
    return os.path.join("data", os.path.join("fonts", f"font_{x}.ttf"))


def design_height(height):
    """Высота холста под экран такой высоты.

    Экраны свёрстаны координатами в пикселях под две высоты — 768 и 1080, и
    подложки лежат в файлах mat_*_768.png и mat_*_1080.png. Поэтому игра
    рисует на холсте одной из этих двух высот, а в окно он попадает
    масштабированным. Так любое разрешение получается без переверстки сорока
    экранных координат и без новых подложек.
    """
    return 1080 if height >= 900 else 768


#: Меньше этого окно не даёт сделать: дальше подписи уже нечитаемы
MIN_WINDOW_SIZE = (960, 540)

#: С какого размера открывается окно. Настройка размера в оконном режиме
#: скрыта — там он задаётся мышью, — поэтому в config.json остаётся
#: значение от полноэкранного режима, и брать его нельзя. 1366x768 влезает
#: в любой современный монитор.
DEFAULT_WINDOW_SIZE = (1366, 768)

#: Пределы, в которых ширина холста следует за окном. За ними остаются
#: чёрные поля: вёрстка рассчитана на диапазон от 4:3 до 32:9, а дальше
#: подписи начали бы наезжать друг на друга.
MIN_ASPECT = 4 / 3
MAX_ASPECT = 32 / 9

_window = None  # то, что видит система
_canvas = None  # то, на чём рисует игра, размером сразу под самое широкое окно
_view = None  # часть холста, которая сейчас используется
_screenmode = None  # режим прошлого окна, чтобы не сбрасывать растянутое

#: Сглаживать ли при масштабировании. Стоит денег: замер на 2560x1440 —
#: smoothscale 8.2 мс на кадр против 5.6 мс у обычного scale, а весь
#: бюджет кадра при 120 кадрах в секунду 8.3 мс. Поэтому настройка.
_smooth = True


def design_size(path_config=None):
    """Размер, под который экраны верстают содержимое.

    Высота фиксирована — под неё нарисованы подложки и подобраны
    координаты. Ширина следует за пропорцией окна: тогда холст и окно
    одинаковой формы, и по краям не остаётся чёрных полей.
    """
    return _view


#: Пока идёт партия, ширина холста не меняется. Поле и корабли — это
#: две сотни спрайтов с координатами в пикселях и с состоянием, которое
#: по одной раскладке не восстановить; пересобрать их посреди боя нельзя.
#: Окно тянуть при этом можно — картинка просто масштабируется, а по краям
#: остаются поля, как раньше было везде.
_locked = False


def lock_view(locked=True):
    """Запретить (или снова разрешить) холсту менять ширину за окном"""
    global _locked

    _locked = locked
    if not locked:
        _fit_view()


def _fit_view():
    """Пересчитать используемую ширину холста под текущее окно"""
    global _view

    if _locked:
        return _view

    height = _canvas.get_height()
    window_width, window_height = _window.get_size()
    aspect = min(max(window_width / window_height, MIN_ASPECT), MAX_ASPECT)

    width = min(round(height * aspect), _canvas.get_width())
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


def create_window(path):
    """Функция создаёт окно pygame"""
    global _window, _canvas, _smooth, _screenmode

    path_config = os.path.join(path, "config.json")
    version, screensize, screenmode, fps = get_values(path_config, "version", "screensize",
                                                      "screenmode", "fps")

    if version != VERSION:
        old_values = get_values(path_config, a=True, d=True)
        old_values["version"] = VERSION

        extract_files(package(), path,
                      "config.json")

        set_values(path_config, old_values)

    size = tuple(map(int, screensize.split("x")))

    if screenmode == "noframe":
        flags = pygame.NOFRAME
    elif screenmode == "fullscreen":
        flags = pygame.FULLSCREEN
    else:
        flags = pygame.RESIZABLE  # окно можно тянуть мышью

        # Размер окна игрок задаёт мышью, а не настройкой, поэтому «Применить»
        # его не трогает. При возврате из другого режима берём свой размер, а
        # не оставшееся от него разрешение: настройка размера в оконном режиме
        # скрыта, и там мог остаться хоть 2560x1440.
        size = _window.get_size() if _window is not None and _screenmode == "window" \
            else DEFAULT_WINDOW_SIZE

    _screenmode = screenmode

    # Вертикальная синхронизация поддерживается не всяким драйвером —
    # если не вышло, открываем окно без неё, а не падаем.
    vsync = 1 if get_setting(path_config, "vsync", False) else 0
    try:
        _window = pygame.display.set_mode(size, flags, vsync=vsync)
    except pygame.error:
        _window = pygame.display.set_mode(size, flags)

    pygame.display.set_caption("Sea Battle")
    pygame.display.set_icon(load_image("icon.png"))

    # Холст сразу самой большой ширины: поверхность не пересоздаётся при
    # растягивании окна, поэтому ссылки экранов на неё не протухают —
    # меняется только используемая часть.
    # Высоту берём у самого окна: в полноэкранном режиме драйвер мог дать
    # не то разрешение, которое просили, а в оконном его задают мышью
    height = design_height(_window.get_height())
    _canvas = pygame.Surface((round(height * MAX_ASPECT), height))
    _smooth = get_setting(path_config, "smoothing", True)
    _fit_view()

    return _canvas, int(fps)


def canvas_rect():
    """Куда используемая часть холста ложится в окне.

    Пропорции совпадают с окном, поэтому обычно она занимает его целиком.
    Поля остаются, только если окно вытянуто сильнее допустимого.
    """
    window_width, window_height = _window.get_size()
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
    if _window.get_size() == _view:
        return position

    rect = canvas_rect()
    view_width, view_height = _view
    x = (position[0] - rect.x) * view_width / rect.width
    y = (position[1] - rect.y) * view_height / rect.height

    return int(x), int(y)


def get_events():
    """События с координатами мыши, переведёнными на холст.

    Без перевода все collidepoint промахивались бы ровно на величину
    масштабирования: кнопки реагировали бы не там, где нарисованы.
    """
    global _window

    events = []
    for event in pygame.event.get():
        if event.type == pygame.VIDEORESIZE:
            width = max(event.w, MIN_WINDOW_SIZE[0])
            height = max(event.h, MIN_WINDOW_SIZE[1])

            # Не даём вытянуть окно за пределы, которые держит вёрстка:
            # тогда холст всегда той же формы, что окно, и полей не бывает
            if width / height > MAX_ASPECT:
                width = round(height * MAX_ASPECT)
            elif width / height < MIN_ASPECT:
                height = round(width / MIN_ASPECT)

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
