"""Картинки, шрифты и фоны.

Экраны перерисовываются целиком каждый кадр, поэтому всё, что читается с
диска, читается один раз и остаётся в кэше.
"""
import datetime
import os

import pygame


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


def custom_font(x):
    return os.path.join("data", os.path.join("fonts", f"font_{x}.ttf"))


def add_fon(theme_value, size):
    """Функция ставит фон"""
    return pygame.transform.scale(load_image("fon_2.png"), size) if not (theme_value == "day" or (
            theme_value == "by_time_of_day" and 8 <= int(
        datetime.datetime.now().time().strftime("%H")
    ) <= 18)) else pygame.transform.scale(
        load_image("fon_1.png"), size)
