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
_sound_cache = {}

#: Общая громкость звуков, от 0 до 1. Списком, а не числом: её ставят из
#: window, а звуки заводятся здесь и после этого.
_volume = [1.0]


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


def forget_images(*, fonts=False):
    """Забыть готовые к выводу картинки.

    Они хранятся после convert_alpha, а эта подготовка привязана к текущему
    экрану: пересоздали видеоподсистему — и картинки стали негодными. Шрифты
    от экрана не зависят, их держим.
    """
    _image_cache.clear()
    if fonts:
        _font_cache.clear()


def get_font(path, size):
    """Шрифт из кэша: pygame.font.Font заново читает ttf при каждом вызове"""
    key = (path, size)
    font = _font_cache.get(key)
    if font is None:
        font = pygame.font.Font(path, size)
        _font_cache[key] = font
    return font


class SilentSound:
    """Замена звуку, когда драйвер или сам файл недоступен."""

    def play(self):
        pass

    def set_volume(self, level):
        pass

    def fadeout(self, duration):
        pass


def get_sound(path):
    """Звук из кэша, с общей громкостью игры.

    Громкость держим у самих звуков, а не у каналов микшера: играющий звук
    ставит каналу свою собственную, и настройка громкости не делала ничего —
    на нуле щелчки звучали ровно так же, как на сотне.

    Кэш заодно избавляет от чтения ogg с диска на каждый щелчок.
    """
    sound = _sound_cache.get(path)
    if sound is None:
        try:
            if not pygame.mixer.get_init():
                return SilentSound()
            # При ошибке декодирования файл всё равно нужно закрыть.
            with open(path, "rb") as file:
                sound = pygame.mixer.Sound(file=file)
        except (pygame.error, OSError):
            sound = SilentSound()
        _sound_cache[path] = sound

    sound.set_volume(_volume[0])

    return sound


def play_sound(path):
    """Проиграть звук из кэша — то, ради чего его и заводят"""
    get_sound(path).play()


def set_sound_volume(level):
    """Общая громкость звуков, от 0 до 1; помним её для тех, что заведут потом"""
    _volume[0] = level
    for sound in _sound_cache.values():
        sound.set_volume(level)


def fit_size(text, path, size, width, minimum=14):
    """Размер шрифта, при котором надпись влезает в заданную ширину.

    Длинные названия иначе наезжают на соседнюю колонку: место под них
    зависит от ширины окна, а размер шрифта был задан числом.
    """
    while size > minimum and get_font(path, size).size(text)[0] > width:
        size -= 2

    return size


#: Высоты холста, под которые нарисованы подложки. Файлы лежат как
#: mat_5_768.png и mat_5_1080.png — по картинке на высоту.
DRAWN_HEIGHTS = (768, 1080)


def by_height(name, height):
    """Подложка под текущую высоту холста и во сколько раз её растянуть.

    Нарисованы они под 768 и 1080; для любой другой высоты берём ближайшую
    нарисованную и тянем. Иначе каждая новая высота требовала бы новых
    картинок — а нужна она ровно затем, чтобы их не рисовать.
    """
    drawn = min(DRAWN_HEIGHTS, key=lambda option: abs(option - height))

    return load_image(f"{name}_{drawn}.png"), height / drawn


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


def cover_geometry(source_size, size):
    """Во сколько раз увеличить картинку при обрезке и насколько сдвинуть.

    Нужна не только самой обрезке: если на картинке что-то нарисовано — как
    вырез окна на приборной панели, — его место на экране считается по этим
    же числам, иначе нарисованное и наложенное разъедутся.
    """
    scale = max(size[0] / source_size[0], size[1] / source_size[1])
    width = max(size[0], round(source_size[0] * scale))
    height = max(size[1], round(source_size[1] * scale))

    return scale, (width - size[0]) // 2, (height - size[1]) // 2


def cover_surface(source, size):
    """Обрезать уже загруженную картинку под размер"""
    scale, offset_x, offset_y = cover_geometry(source.get_size(), size)
    width = max(size[0], round(source.get_width() * scale))
    height = max(size[1], round(source.get_height() * scale))

    return pygame.transform.smoothscale(source, (width, height)).subsurface(
        (offset_x, offset_y, *size))


def cover(name, size):
    """Фон, вписанный в размер без искажения пропорции.

    Раньше картинку просто растягивали под окно, и в узком или низком окне
    она комично сплющивалась. Теперь она увеличивается по большей стороне,
    а лишнее обрезается поровну с двух сторон — так фон всегда выглядит
    самим собой, меняется только то, сколько его видно.
    """
    return opaque(cover_surface(load_image(name), size))


def solid(size):
    """Пустая поверхность без прозрачности.

    Просто `pygame.Surface(size)` повторяет устройство окна, а на Mac у окна
    есть альфа. Стоило положить на такой холст что-нибудь полупрозрачное, как
    это место становилось дырой: в окно оно не попадало, и там оставался
    прежний кадр. Заставка размазывалась, а меню не появлялось вовсе
    """
    return pygame.Surface(size, 0, 32)


def opaque(surface):
    """Та же картинка без прозрачности.

    Фоны лежат в PNG с альфой, а smoothscale при обрезке оставлял её
    251–253 из 255 по всему кадру: каждый кадр фон примешивал к себе
    полтора процента прошлого, а по правому краю — до трети. На глаз почти не
    видно, но картинка зависела от того, что было на холсте до неё. Цвет
    берём как есть, альфу отбрасываем — не смешиваем с чёрным, иначе края
    потемнеют. Панели с нарочным вырезом сюда не идут: им прозрачность нужна
    """
    if pygame.display.get_surface() is not None:
        return surface.convert(solid((1, 1)))  # не под окно — см. solid

    # Без окна convert недоступен — переносим цвет напрямую
    size = surface.get_size()
    return pygame.image.frombytes(pygame.image.tobytes(surface, "RGB"), size, "RGB")


def day_time(theme_value):
    """Дневной ли сейчас фон при выбранной теме"""
    if theme_value == "day":
        return True

    return theme_value == "by_time_of_day" and 8 <= datetime.datetime.now().hour <= 18


def add_fon(theme_value, size):
    """Функция ставит фон"""
    return cover("fon_1.png" if day_time(theme_value) else "fon_2.png", size)
