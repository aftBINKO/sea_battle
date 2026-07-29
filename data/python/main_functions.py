from datetime import datetime
from zipfile import ZipFile

import tempfile
import sqlite3
import pygame
import json
import sys
import os

#: Версия файла сохранения. При несовпадении config.json пересобирается из
#: эталонного, а знакомые значения переносятся — так добавляются новые ключи.
VERSION = "1.4"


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


def scale_logo(name, width):
    """Логотип заданной ширины с сохранением пропорции.

    Логотип — вытянутая надпись; если задать ему обе стороны наугад,
    он расплющивается.
    """
    source = load_image(name)
    height = max(1, round(source.get_height() * width / source.get_width()))
    return pygame.transform.scale(source, (width, height))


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
            theme_value == "by_time_of_day" and 8 <= int(datetime.now().time().strftime("%H")
                                                         ) <= 18)) else pygame.transform.scale(
        load_image("fon_1.png"), size)


def custom_font(x):
    return os.path.join("data", os.path.join("fonts", f"font_{x}.ttf"))


def set_statistic(path, value, key="XP", add=True, t=None):
    """Функция устанавливает либо добавляет значение статистики"""
    if t is None:
        t = type(value)
    with open(path) as statistic_for_read:
        statistic = json.load(statistic_for_read)

    if add:
        statistic[key] = t(int(statistic[key]) + value)
    else:
        statistic[key] = t(value)

    with open(path, "w") as statistic_for_write:
        json.dump(statistic, statistic_for_write, ensure_ascii=False, indent="\t")


def format_xp(path):
    """Функция возвращает отформатированный уровень"""
    with open(path) as statistic_for_read:
        statistic = json.load(statistic_for_read)

        xp = statistic["XP"]

    level, requirement, x = None, None, xp

    for i in range(100):
        level, requirement = i, 100 * (i + 1)

        if requirement - x > 0:
            return f"{level} LVL\n{x}/{requirement} XP", level, x, requirement
        x -= requirement

    return f"100 LVL\n{x} XP", 100, x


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

    with open(path, "w") as file_write:
        json.dump(js, file_write, ensure_ascii=False, indent="\t")


def get_values_sqlite(path, table, condition=None, *values):
    """Функция получает значения переменной в базе данных"""
    with sqlite3.connect(path) as con:
        cur = con.cursor()

        c = f"SELECT {', '.join(values)} FROM {table}"
        if condition is not None:
            c += f"\nWHERE {condition}"

        return cur.execute(c).fetchall()


def extract_files(path_archive, path_extract, *values, a=False):
    """Функция распаковывает нужные файлы"""
    with ZipFile(path_archive, "r") as archive:
        if a:
            archive.extractall(path_extract)
        else:
            for file in values:
                archive.extract(file, path_extract)


#: Ключи, без которых файл сохранения считается испорченным
SAVE_KEYS = {
    "config.json": ("version", "screensize", "screenmode", "fps", "difficulty", "theme"),
    "statistic.json": ("XP", "title", "games", "victories", "defeats",
                       "impossible_levels", "completed_achievements", "mission"),
}


def repair_saves(path, archive, names):
    """Заменить испорченные файлы сохранений эталонными.

    Раньше при запуске проверялось только наличие файлов. Статистика
    переписывается после каждой партии, и файл, оборванный на середине
    записи (выключили питание, снял процесс), ронял игру на старте с
    JSONDecodeError. Починить это из игры было нельзя — она не запускалась.
    """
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
            else:
                con = sqlite3.connect(target)
                try:
                    con.execute("""SELECT id FROM achievements LIMIT 1""").fetchone()
                finally:
                    con.close()  # иначе файл останется открытым при перезаписи
        except Exception as error:
            print(f"{name} повреждён ({error}), восстанавливаем исходный")
            extract_files(archive, path, name)
            broken.append(name)

    return broken


#: Что подтягиваем в базу игрока при обновлении игры. Прогресс, даты и
#: отметки синхронизации не трогаем — они принадлежат игроку.
ACHIEVEMENT_TEXTS = ("name", "description")


def sync_achievement_texts(path_achievements, archive):
    """Обновить названия и описания достижений из эталонной базы.

    Миграция версии переносит только config.json, поэтому переименованное
    достижение у старых игроков так и осталось бы под прежним именем.
    """
    with ZipFile(archive) as package:
        reference = package.read("achievements.sqlite")

    with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as file:
        file.write(reference)
        reference_path = file.name

    updated = []
    try:
        # sqlite3.connect в роли контекстного менеджера только фиксирует
        # транзакцию, но не закрывает соединение, а Windows не даст удалить
        # или перезаписать файл, пока он открыт — закрываем сами.
        con = sqlite3.connect(reference_path)
        try:
            fresh = con.execute(
                f"""SELECT id, {', '.join(ACHIEVEMENT_TEXTS)} FROM achievements""").fetchall()
        finally:
            con.close()

        con = sqlite3.connect(path_achievements)
        try:
            for row in fresh:
                achievement_id, texts = row[0], row[1:]
                current = con.execute(
                    f"""SELECT {', '.join(ACHIEVEMENT_TEXTS)} FROM achievements
WHERE id = ?""", (achievement_id,)).fetchone()

                # Достижения, которых у игрока нет, не добавляем: набор
                # достижений меняется вместе с версией базы, а не текстами
                if current is None or tuple(current) == texts:
                    continue

                con.execute(
                    f"""UPDATE achievements
SET {', '.join(f'{column} = ?' for column in ACHIEVEMENT_TEXTS)}
WHERE id = ?""", (*texts, achievement_id))
                updated.append(achievement_id)
            con.commit()
        finally:
            con.close()
    finally:
        os.unlink(reference_path)

    return updated


#: Размер холста для каждого размера окна.
#:
#: Экраны свёрстаны координатами в пикселях под две высоты — 768 и 1080, и
#: подложки лежат в файлах mat_*_768.png и mat_*_1080.png. Поэтому игра
#: рисует на холсте одного из этих двух размеров, а в окно он попадает
#: масштабированным. Так любое разрешение и любой размер окна получаются
#: без переверстки сорока экранных координат и без новых подложек.
DESIGN_SIZES = {
    "1366x768": (1366, 768),
    "1920x1080": (1920, 1080),
    "2560x1440": (1920, 1080),
}
DEFAULT_DESIGN_SIZE = (1366, 768)

#: Меньше этого окно не даёт сделать: дальше подписи уже нечитаемы
MIN_WINDOW_SIZE = (960, 540)

_window = None  # то, что видит система
_canvas = None  # то, на чём рисует игра
_smooth = True  # сглаживать ли при масштабировании

#: Выше этого значения сглаживание не помещается в кадр. Замер на 2560x1440:
#: smoothscale 8.2 мс против 5.6 мс у обычного scale, а весь бюджет
#: кадра при 120 кадрах в секунду — 8.3 мс.
SMOOTH_FPS_LIMIT = 60


def design_size(path_config):
    """Размер холста для текущей настройки экрана"""
    return DESIGN_SIZES.get(get_values(path_config, "screensize")[0], DEFAULT_DESIGN_SIZE)


def create_window(path):
    """Функция создаёт окно pygame"""
    global _window, _canvas, _smooth

    path_config = os.path.join(path, "config.json")
    version, screensize, screenmode, fps = get_values(path_config, "version", "screensize",
                                                      "screenmode", "fps")

    if version != VERSION:
        old_values = get_values(path_config, a=True, d=True)
        old_values["version"] = VERSION

        extract_files(os.path.join("data", os.path.join("packages", "files.zip")), path,
                      "config.json")

        set_values(path_config, old_values)

    size = tuple(map(int, screensize.split("x")))

    if screenmode == "noframe":
        flags = pygame.NOFRAME
    elif screenmode == "fullscreen":
        flags = pygame.FULLSCREEN
    else:
        flags = pygame.RESIZABLE  # окно можно тянуть мышью

    _window = pygame.display.set_mode(size, flags)
    pygame.display.set_caption("Sea Battle")
    pygame.display.set_icon(load_image("icon.png"))

    _canvas = pygame.Surface(DESIGN_SIZES.get(screensize, DEFAULT_DESIGN_SIZE))
    _smooth = int(fps) <= SMOOTH_FPS_LIMIT

    return _canvas, int(fps)


def canvas_rect():
    """Куда холст ложится в окне.

    Вписываем целиком, сохраняя пропорцию: при другом соотношении сторон
    остаются поля, но картинка не растягивается овалом.
    """
    window_width, window_height = _window.get_size()
    canvas_width, canvas_height = _canvas.get_size()

    scale = min(window_width / canvas_width, window_height / canvas_height)
    width, height = round(canvas_width * scale), round(canvas_height * scale)

    return pygame.Rect((window_width - width) // 2, (window_height - height) // 2, width, height)


def present():
    """Показать нарисованный кадр"""
    if _window.get_size() == _canvas.get_size():
        _window.blit(_canvas, (0, 0))  # размер совпал — масштабировать нечего
    else:
        rect = canvas_rect()
        scale = pygame.transform.smoothscale if _smooth else pygame.transform.scale
        _window.fill((0, 0, 0))
        _window.blit(scale(_canvas, rect.size), rect)

    pygame.display.flip()


def to_canvas(position):
    """Точка окна в координатах холста"""
    if _window.get_size() == _canvas.get_size():
        return position

    rect = canvas_rect()
    canvas_width, canvas_height = _canvas.get_size()
    x = (position[0] - rect.x) * canvas_width / rect.width
    y = (position[1] - rect.y) * canvas_height / rect.height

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
            if (width, height) != (event.w, event.h):
                _window = pygame.display.set_mode((width, height), pygame.RESIZABLE)
            continue

        if hasattr(event, "pos"):
            event = pygame.event.Event(event.type, {**event.__dict__,
                                                    "pos": to_canvas(event.pos)})
        events.append(event)

    return events
