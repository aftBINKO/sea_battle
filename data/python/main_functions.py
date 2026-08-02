from contextlib import contextmanager
from zipfile import ZipFile

import tempfile
import datetime
import pygame
import json
import sys
import os

from . import storage

VERSION = "1.4"

#: Эталонные сохранения. У сборки для GameJolt свой набор достижений, поэтому
#: и пакет свой: её модуль подменяет этот путь при подключении.
_package = os.path.join("data", os.path.join("packages", "files_github.zip"))


def use_package(name):
    """Взять эталонные сохранения из другого пакета"""
    global _package

    _package = os.path.join("data", os.path.join("packages", name))


def package():
    """Путь к эталонным сохранениям этой сборки"""
    return _package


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


def write_json(path, data):
    """Записать файл сохранения так, чтобы он не мог остаться недописанным.

    Пишем рядом во временный файл и подменяем им старый одним движением —
    os.replace атомарен. Прежняя запись открывала файл на «w», то есть
    сначала обнуляла его: обрыв на середине (выключили питание, сняли
    процесс) оставлял обрезанный файл, а он потом заменялся эталонным —
    вместе со всем прогрессом игрока.
    """
    directory = os.path.dirname(path) or "."
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=directory,
                                     delete=False, suffix=".tmp") as file:
        json.dump(data, file, ensure_ascii=False, indent="\t")
        file.flush()
        os.fsync(file.fileno())  # иначе подменим файл содержимым из кэша
        temporary = file.name

    try:
        os.replace(temporary, path)
    except OSError:
        os.unlink(temporary)
        raise


def set_statistic(path, value, key="XP", add=True, t=None):
    """Функция устанавливает либо добавляет значение статистики"""
    if t is None:
        t = type(value)
    with open(path, encoding="utf-8") as statistic_for_read:
        statistic = json.load(statistic_for_read)

    if add:
        statistic[key] = t(int(statistic[key]) + value)
    else:
        statistic[key] = t(value)

    write_json(path, statistic)


def format_xp(path):
    """Функция возвращает отформатированный уровень"""
    with open(path, encoding="utf-8") as statistic_for_read:
        statistic = json.load(statistic_for_read)

        xp = statistic["XP"]

    level, requirement, x = None, None, xp

    for i in range(100):
        level, requirement = i, 100 * (i + 1)

        if requirement - x > 0:
            return f"{level} LVL\n{x}/{requirement} XP", level, x, requirement
        x -= requirement

    # На сотом уровне возвращали кортеж на одно значение короче остальных
    return f"100 LVL\n{x} XP", 100, x, requirement


def get_values(path, *values, a=False, d=False):  # a = all, d = dict
    """Функция получает значения переменных в файле"""
    with open(path, encoding="utf-8") as file:
        js = json.load(file)

        if d:
            vals = {}
            if a:
                for key in js.keys():
                    vals[key] = js[key]
            else:
                for value in values:
                    vals[value] = js[value]
        else:
            vals = []
            if a:
                for value in js.values():
                    vals.append(value)
            else:
                for value in values:
                    vals.append(js[value])

        return vals


def set_values(path, values: dict):
    """Функция ставит переменные в файле"""
    with open(path, encoding="utf-8") as file_read:
        js = json.load(file_read)

    for value in values.keys():
        js[value] = values[value]

    write_json(path, js)


def extract_files(path_archive, path_extract, *values, a=False):
    """Функция распаковывает нужные файлы"""
    with ZipFile(path_archive, "r") as archive:
        if a:
            archive.extractall(path_extract)
        else:
            for file in values:
                archive.extract(file, path_extract)


def get_setting(path_config, key, default):
    """Значение настройки; отсутствующий ключ — не повод падать.

    Новые настройки приезжают в config.json вместе со сменой версии, но
    файл может прийти и от сборки, где их ещё не было.
    """
    try:
        return get_values(path_config, key)[0]
    except KeyError:
        return default


#: Ключи, без которых файл сохранения считается испорченным
SAVE_KEYS = {
    "config.json": ("version", "screensize", "screenmode", "fps", "difficulty", "theme"),
    "statistic.json": ("XP", "title", "games", "victories", "defeats",
                       "impossible_levels", "completed_achievements", "mission"),
}

def design_height(height):
    """Высота холста под экран такой высоты.

    Экраны свёрстаны координатами в пикселях под две высоты — 768 и 1080, и
    подложки лежат в файлах mat_*_768.png и mat_*_1080.png. Поэтому игра
    рисует на холсте одной из этих двух высот, а в окно он попадает
    масштабированным. Так любое разрешение получается без переверстки сорока
    экранных координат и без новых подложек.
    """
    return 1080 if height >= 900 else 768


#: Полноэкранные разрешения и пропорции, которые они дают. Все укладываются
#: в диапазон, который холст умеет занимать целиком: 5:4 и уже оставило бы
#: поля сверху и снизу, поэтому таких в списке нет.
SCREEN_SIZES = {
    "1024x768": "4:3",
    "1280x720": "16:9",
    "1280x800": "16:10",
    "1366x768": "16:9",
    "1440x900": "16:10",
    "1600x900": "16:9",
    "1600x1200": "4:3",
    "1680x1050": "16:10",
    "1920x1080": "16:9",
    "1920x1200": "16:10",
    "2560x1080": "21:9",
    "2560x1440": "16:9",
}

#: Допустимые значения настроек. Экран настроек подставляет вместо чужого
#: значения исходное, но в самом файле оставалось прежнее, и остальная игра
#: продолжала его читать: тема «чтоугодно» давала ночной фон, пока игрок не
#: нажмёт «Применить».
SETTING_VALUES = {
    "screensize": (list(SCREEN_SIZES), "1366x768"),
    "screenmode": (["window", "noframe", "fullscreen"], "window"),
    "fps": ([30, 60, 90, 120], 60),
    "difficulty": (["easiest", "easy", "normal", "hard", "impossible"], "normal"),
    "theme": (["day", "night", "by_time_of_day"], "by_time_of_day"),
}


def repair_settings(path_config):
    """Заменить незнакомые значения настроек исходными, вернуть их имена"""
    values = get_values(path_config, a=True, d=True)
    fixed = {key: default for key, (allowed, default) in SETTING_VALUES.items()
             if values.get(key) not in allowed}

    if fixed:
        set_values(path_config, fixed)

    return sorted(fixed)


def repair_saves(path, archive, names):
    """Заменить испорченные файлы сохранений эталонными.

    Раньше при запуске проверялось только наличие файлов. Статистика
    переписывается после каждой партии, и файл, оборванный на середине
    записи (выключили питание, снял процесс), ронял игру на старте с
    JSONDecodeError. Починить это из игры было нельзя — она не запускалась.
    """
    # Хвосты от записи, оборванной вместе с игрой: сама запись их подменой
    # убирает, но упавший процесс оставляет их лежать у игрока в папке
    for leftover in os.listdir(path):
        if leftover.endswith(".tmp"):
            os.unlink(os.path.join(path, leftover))

    broken = []
    for name in names:
        target = os.path.join(path, name)

        if not os.path.isfile(target):
            extract_files(archive, path, name)
            continue

        try:
            if name in SAVE_KEYS:
                with open(target, encoding="utf-8") as file:
                    data = json.load(file)
                missing = [key for key in SAVE_KEYS[name] if key not in data]
                if missing:
                    raise ValueError(f"нет ключей: {', '.join(missing)}")
            elif not storage.is_readable(target):
                raise ValueError("база достижений не читается")
            elif foreign_achievements(target, archive):
                raise ValueError("база достижений от другой версии игры")
        except Exception as error:
            print(f"{name} повреждён ({error}), восстанавливаем исходный")
            extract_files(archive, path, name)
            broken.append(name)

    fixed = repair_settings(os.path.join(path, "config.json"))
    if fixed:
        print(f"настройки с неизвестными значениями сброшены: {', '.join(fixed)}")

    return broken


@contextmanager
def reference_database(archive):
    """Эталонная база достижений из пакета, распакованная во временный файл"""
    with ZipFile(archive) as package:
        reference = package.read("achievements.sqlite")

    with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as file:
        file.write(reference)
        path = file.name

    try:
        yield path
    finally:
        os.unlink(path)


def sync_achievement_texts(path_achievements, archive):
    """Обновить названия и описания достижений из эталонной базы.

    Миграция версии переносит только config.json, поэтому переименованное
    достижение у старых игроков так и осталось бы под прежним именем.
    """
    with reference_database(archive) as reference:
        return storage.update_texts(path_achievements, storage.texts(reference))


def foreign_achievements(path_achievements, archive):
    """Есть ли в базе достижения, которых эта сборка не знает.

    Версии для GitHub и для GameJolt пишут в одну папку сохранений, а
    достижений у них разное число. Проверки колонок мало: у базы от GameJolt
    их даже больше, чем нужно сборке для GitHub, и та бралась за неё охотно —
    а потом падала на первой же картинке достижения, которого у неё нет.
    """
    try:
        with reference_database(archive) as reference:
            return not storage.achievement_ids(path_achievements) <= \
                storage.achievement_ids(reference)
    except Exception:
        return False  # прочесть не вышло — этим займётся проверка читаемости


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



#: Плашка с наградой: выезжает сверху, ждёт и уезжает обратно. Рисует её
#: present, поэтому она видна на любом экране — раньше её показывало только
#: главное меню, и достижение, полученное в бою или в титрах, игрок замечал
#: лишь вернувшись в меню.
PUSH_SIZE = (440, 100)
PUSH_COLOR = (0, 85, 0)  # тот же зелёный, что у выполненного достижения
PUSH_RADIUS = 20  # скруглены только нижние углы: плашка висит на верхнем краю
PUSH_SPEED = 300  # пикселей в секунду
PUSH_HOLD = 3000  # сколько висит на экране, мс
PUSH_PAD = 16
PUSH_ICON = 60  # высота значка достижения на плашке
PUSH_SOUND = os.path.join("data", os.path.join("sound", "achievement.ogg"))
PUSH_CLICK = os.path.join("data", os.path.join("sound", "click.ogg"))

#: Больше 1/20 секунды за кадр не считаем. Между вызовами present бывает
#: пауза — экран собирается, читает файлы, — и без ограничения плашка за
#: один такой кадр перескакивала сразу на место, вместо того чтобы выехать.
PUSH_MAX_STEP = 0.05

_push = None
_push_tick = None
_open_achievements = None
_inside_achievements = False


def notify(name, image=None, number=None, subtitle="Достижение получено"):
    """Показать плашку с наградой поверх текущего экрана"""
    global _push, _push_tick

    _push_tick = None  # время меряем с этого кадра, а не с прошлого экрана
    if _push is not None and _push["stage"] == "hold":
        # плашка уже висит — меняем надпись, а не начинаем выезд заново
        _push.update(name=name, image=image, number=number, subtitle=subtitle,
                     until=pygame.time.get_ticks() + PUSH_HOLD)
        return

    _push = {"name": name, "image": image, "number": number, "subtitle": subtitle,
             "offset": float(-PUSH_SIZE[1]), "stage": "in", "until": 0}


def push_rect():
    """Где сейчас лежит плашка; None, если её на экране нет"""
    if _push is None:
        return None

    plate = pygame.Rect(0, 0, *PUSH_SIZE)
    plate.midtop = (_view[0] // 2, round(_push["offset"]))

    return plate


def on_achievements(callback):
    """Кому открывать экран достижений по клику на плашку.

    main_functions не может импортировать экраны — они сами импортируют его,
    поэтому открывающего передают снаружи.
    """
    global _open_achievements

    _open_achievements = callback


def _click_push(position):
    """Клик пришёлся на плашку? Тогда открываем достижения на нужном"""
    global _push, _inside_achievements

    plate = push_rect()
    if plate is None or not plate.collidepoint(position) or _inside_achievements:
        return False

    number = _push["number"]
    _push = None  # плашка своё отслужила
    pygame.mixer.Sound(PUSH_CLICK).play()

    if _open_achievements is not None:
        _inside_achievements = True
        try:
            _open_achievements(number)
        finally:
            _inside_achievements = False

    return True


def _draw_push(surface):
    """Подвинуть и нарисовать плашку, если она есть"""
    global _push, _push_tick

    now = pygame.time.get_ticks()
    dt = 0 if _push_tick is None else min((now - _push_tick) / 1000, PUSH_MAX_STEP)
    _push_tick = now

    if _push is None:
        return

    if _push["stage"] == "in":
        _push["offset"] = min(0, _push["offset"] + PUSH_SPEED * dt)
        if _push["offset"] == 0:
            _push["stage"], _push["until"] = "hold", now + PUSH_HOLD
            pygame.mixer.Sound(PUSH_SOUND).play()

    elif _push["stage"] == "hold":
        if now >= _push["until"]:
            _push["stage"] = "out"

    else:
        _push["offset"] -= PUSH_SPEED * dt
        if _push["offset"] <= -PUSH_SIZE[1]:
            _push = None
            return

    plate = pygame.Rect(0, 0, *PUSH_SIZE)
    plate.midtop = (_view[0] // 2, round(_push["offset"]))
    pygame.draw.rect(surface, PUSH_COLOR, plate,
                     border_bottom_left_radius=PUSH_RADIUS,
                     border_bottom_right_radius=PUSH_RADIUS)

    text_left = plate.x + PUSH_PAD
    try:
        icon = load_image(_push["image"]) if _push["image"] else None
    except (pygame.error, TypeError, FileNotFoundError):
        icon = None  # значка нет — покажем одну надпись, а не уроним игру

    if icon is not None:
        width = round(icon.get_width() * PUSH_ICON / icon.get_height())
        icon = pygame.transform.smoothscale(icon, (width, PUSH_ICON))
        surface.blit(icon, icon.get_rect(midleft=(text_left, plate.centery)))
        text_left += width + PUSH_PAD

    room = plate.right - PUSH_PAD - text_left
    for line, size, offset in ((_push["subtitle"], 20, 32), (_push["name"], 30, 66)):
        font = get_font(custom_font(2), fit_size(line, custom_font(2), size, room, minimum=12))
        text = font.render(line, True, (255, 255, 255))
        surface.blit(text, text.get_rect(midleft=(text_left, plate.y + offset)))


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


def present():
    """Показать нарисованный кадр"""
    _draw_push(_canvas)  # плашка с наградой ложится поверх любого экрана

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

        # Клик по плашке ведёт на экран достижений. Событие до экрана не
        # доходит: под плашкой могла оказаться кнопка или клетка поля.
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 \
                and _click_push(event.pos):
            continue

        events.append(event)

    return events
