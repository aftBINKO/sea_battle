"""Заставка zeroFantasy: по морю из меню плывут рожки, выныривает Афанасий.

Рисует её код, а не ролик. Ролик был снят под две высоты и на остальных
мылился, а разбирала его библиотека на восемьдесят мегабайт, больше нигде в
игре не нужная. Кадр здесь — функция времени: пропустили несколько — следующий
встанет туда, где ему место, и со звуком заставка не разойдётся.

Всё считается от высоты холста, единица U — точка на высоте 1080.
"""
import math
import os
import random

import pygame

from .assets import add_fon, day_time, load_image, opaque, solid

# --- Отметки времени, с ----------------------------------------------------
# Под них же сведён звук (tools/splash_sound.py): сдвинул здесь — пересобери

#: Морзянка «ZF», которую пищит эхолот: сигнал — круг по воде от рожек
MORSE = "--.. ..-."
MORSE_START = 0.16
MORSE_DOT = 0.062

STOP = 1.62  # рожки доплыли до середины
DUCK = 1.70  # присели
LEAP = 1.98  # вылетает из воды
LAND = 2.50  # плюхается обратно, загорается «zer0»
WORD = 2.74  # сыплются буквы «Fantasy»
LETTER = 0.055  # одна за другой
BLINK = 3.32
DIVE = 4.02  # подскок перед нырком
GONE = 4.30  # нырнул, второй всплеск
OUT = 4.32  # уходит темнота
END = 4.85  # осталось море меню

# --- Место, в долях холста ---------------------------------------------------
WATER = 0.765  # вода под Афанасием
FAR = 0.655  # вода у корабля, откуда плывут рожки
LOGO_TOP = 0.105

TALL = 590  # рост Афанасия, U
LOGO_WIDTH = 980

#: С какой высоты холста поворачивать без сглаживания — см. turned()
SHARP_HEIGHT = 1800

LILAC = (168, 105, 231)
FOAM = (206, 214, 255)
DARK = (10, 3, 24)

#: Насколько море темнеет на время заставки. Дневное светлее, и гасим сильнее:
#: иначе белые буквы терялись бы на закатном небе
DARKNESS_DAY, DARKNESS_NIGHT = 204, 158

#: Всплески: когда, сила стены воды, капли — сколько, разлёт, высота, ширина
SPLASHES = ((LEAP, 0.95, (120, 620, 1250, 190)),
            (LAND, 1.15, (150, 980, 900, 260)),
            (GONE, 0.70, (90, 560, 900, 170)))

#: Насколько каждый всплеск встряхивает экран, U
SHAKES = ((LEAP, 7), (LAND, 17), (GONE, 9))


def beeps():
    """Начало и длина каждого сигнала морзянки"""
    at, out = MORSE_START, []
    for sign in MORSE:
        if sign == " ":
            at += 2 * MORSE_DOT
            continue
        length = (3 if sign == "-" else 1) * MORSE_DOT
        out.append((at, length))
        at += length + MORSE_DOT

    return out


BEEPS = beeps()


def ease(x):
    """Плавный ход от 0 до 1"""
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def part(t, start, stop):
    """Какая доля отрезка времени прошла, от 0 до 1"""
    return min(1.0, max(0.0, (t - start) / (stop - start)))


def swim(t):
    """Где рожки: сдвиг от середины в долях ширины и близость, от 0 до 1.

    Плывут от корабля к зрителю по дуге: по прямой было скучно
    """
    p = part(t, 0, STOP) ** 0.92
    return 0.35 * math.cos(1.5 * math.pi * p) * (1 - p) ** 0.45, p ** 1.25


def pose_at(t):
    """Насколько Афанасий над водой в долях роста, наклон и растяжение"""
    if t < LAND:  # вылетает целиком, видно даже лапы
        p = part(t, LEAP, LAND)
        return (1.30 * math.sin(math.pi * p * 0.82), 7 * math.sin(p * 5.2),
                0.17 * math.cos(math.pi * p * 0.82))

    if t < DIVE:  # плюхнулся, сплющился и качается на воде
        x, rest = t - LAND, 0.70
        fallen = 1.30 * math.sin(math.pi * 0.82) - rest
        lift = rest + math.exp(-7 * x) * math.cos(13 * x) * fallen \
            - 0.10 * math.exp(-6 * x) * math.sin(13 * x) + 0.012 * math.sin(x * 5)
        return (lift, 3.4 * math.sin(x * 4.6) * (1 - math.exp(-x * 3)),
                -0.2 * math.exp(-7 * x) * math.cos(14 * x))

    p = part(t, DIVE, GONE)
    return (0.70 + 0.24 * math.sin(math.pi * p) - 0.95 * p ** 3,
            -5 * math.sin(math.pi * p), 0.12 * math.cos(math.pi * p))


def shake(t):
    """Дрожь экрана после всплесков, U"""
    power = sum(force * math.exp(-(t - at) * 8) for at, force in SHAKES if t > at)
    return power * math.sin(t * 71), power * math.sin(t * 87 + 1)


def lit(image, *add):
    """Та же картинка, засвеченная"""
    out = image.copy()
    out.fill((*add, 0), special_flags=pygame.BLEND_RGBA_ADD)
    return out


def turned(image, angle, size, sharp):
    """Повернуть и увеличить. Сглаженный поворот — самое дорогое в кадре, и на
    4K он один съедал бы его целиком. Точки там так мелки, что ступенек
    обычного поворота на ходу не видно: на высоких холстах берём его"""
    if not sharp:
        return pygame.transform.rotozoom(image, angle, size)

    if size != 1:
        image = pygame.transform.smoothscale(
            image, (max(1, round(image.get_width() * size)), max(1, round(image.get_height() * size))))
    return pygame.transform.rotate(image, angle)


def darken(target, area, share):
    """Затемнить кусок холста: доля темноты от 0 до 1. Прямо на месте, без
    полупрозрачной плашки во весь экран"""
    keep = int(255 * (1 - share))
    target.fill((keep, keep, keep), area, pygame.BLEND_RGB_MULT)
    target.fill([int(v * share) for v in DARK], area, pygame.BLEND_RGB_ADD)


def letters_of(logo):
    """Границы букв логотипа по пустым столбцам: «zer0» целиком, дальше
    «Fantasy» по одной"""
    width, height = logo.get_size()
    mask = pygame.mask.from_surface(logo, 60)
    spans, begin = [], None
    for x in range(width + 1):
        filled = x < width and any(mask.get_at((x, y)) for y in range(0, height, 2))
        if filled and begin is None:
            begin = x
        elif not filled and begin is not None:
            spans.append((begin, x))
            begin = None

    split = width * 0.355
    return [(0, max(right for left, right in spans if left < split))] \
        + [span for span in spans if span[0] >= split]


def glow_of(image, pad):
    """Сиреневое свечение вокруг букв. Оно мягкое — считаем вчетверо мельче"""
    k = 4
    small = pygame.transform.smoothscale(image, (image.get_width() // k, image.get_height() // k))
    shape = pygame.Surface(((image.get_width() + 2 * pad) // k,
                            (image.get_height() + 2 * pad) // k), pygame.SRCALPHA)
    shape.fill((*LILAC, 0))
    letters = pygame.mask.from_surface(small, 90)
    shape.blit(letters.to_surface(setcolor=(*LILAC, 255), unsetcolor=(*LILAC, 0)),
               (pad // k, pad // k))
    shape = pygame.transform.gaussian_blur(shape, max(2, pad // 3 // k))

    return pygame.transform.smoothscale(shape, (shape.get_width() * k, shape.get_height() * k))


class Splash:
    """Сцена заставки под этот размер холста"""

    #: Сколько идёт, мс
    LENGTH = round(END * 1000)

    def __init__(self, size, theme, shaking=True):
        self.day = day_time(theme)
        self.shaking = shaking
        self.size = None
        self.fit(size)

    def fit(self, size):
        """Подогнать под холст. Окно тянут и посреди заставки; картинки
        зависят только от высоты, и при новой ширине их не трогаем"""
        if size == self.size:
            return

        redraw = self.size is None or self.size[1] != size[1]
        self.size = size
        self.w, self.h = size
        self.u = self.h / 1080
        self.middle = self.w // 2
        self.sharp = self.h >= SHARP_HEIGHT
        self.water, self.far = WATER * self.h, FAR * self.h
        if redraw:
            self.build_hero()
            self.build_logo()
        self.build_sea()

    def build_hero(self):
        """Позы Афанасия и рожки — все в одном масштабе, по росту стоящего"""
        source = load_image("afanasy.webp")
        k = TALL * self.u / source.get_height()

        def pose(name):
            image = load_image(name)
            return pygame.transform.smoothscale(
                image, (round(image.get_width() * k), round(image.get_height() * k)))

        self.standing = pose("afanasy.webp")
        self.blinking = pose("afanasy_blink.webp")
        self.leaping = pose("afanasy_leap.webp")
        self.tall, self.wide = self.standing.get_height(), self.standing.get_width()

        self.horns = pose("afanasy_horns.webp")
        self.horns_top = self.horns.get_bounding_rect().top
        self.horns_lit = lit(self.horns, 70, 60, 40)

    def build_logo(self):
        """Логотип по буквам: векторный, поэтому чёткий на любой высоте"""
        width = round(LOGO_WIDTH * self.u)
        logo = pygame.image.load_sized_svg(
            os.path.join("data", "img", "zerofantasy.svg"), (width, round(width * 36 / 189)))
        self.logo_size = logo.get_size()

        spans = letters_of(logo)
        height = self.logo_size[1]
        self.letters = []
        for left, right in spans:
            image = logo.subsurface((left, 0, right - left, height)).copy()
            self.letters.append((left, image, lit(image, 150, 150, 150)))

        self.glow_pad = round(64 * self.u)
        self.glow_zero = glow_of(self.letters[0][1], self.glow_pad)
        self.glow_word = glow_of(
            logo.subsurface((spans[1][0], 0, self.logo_size[0] - spans[1][0], height)), self.glow_pad)

        # Капли всегда одни и те же: заставка не должна раз от раза меняться
        dice = random.Random(8)
        self.drops = [(at, [(dice.uniform(-1, 1) * wide, dice.uniform(-1, 1) * side,
                             dice.uniform(0.3, 1) ** 1.2 * up, dice.uniform(2.5, 11),
                             dice.uniform(0, 0.1)) for _ in range(count)])
                      for at, _power, (count, side, up, wide) in SPLASHES]

    def build_sea(self):
        """Море меню, оно же в темноте, и сияние за Афанасием"""
        self.sea = add_fon("day" if self.day else "night", self.size)
        self.darkness = (DARKNESS_DAY if self.day else DARKNESS_NIGHT) / 255
        self.night = self.sea.copy()
        darken(self.night, None, self.darkness)

        small = solid((92, 80))
        for i in range(40, 0, -1):
            k = (1 - i / 40) ** 2 * 0.62
            pygame.draw.ellipse(small, [int(v * k) for v in LILAC],
                                (46 - 46 * i / 40, 40 - i, 92 * i / 40, 2 * i))
        self.halo = opaque(pygame.transform.smoothscale(
            small, (round(1150 * self.u), round(1000 * self.u))))
        self.halo_place = (self.middle - self.halo.get_width() // 2,
                           round(self.water - self.halo.get_height() * 0.74))

        # Сияние почти всё время горит ровно — держим и море вместе с ним,
        # чтобы не складывать их каждый кадр
        self.shining = self.night.copy()
        self.shining.blit(self.halo, self.halo_place, special_flags=pygame.BLEND_RGB_ADD)

        self.logo_place = (self.middle - self.logo_size[0] // 2, round(LOGO_TOP * self.h))

    # --- Кадр --------------------------------------------------------------

    def draw(self, target, moment):
        """Нарисовать кадр на этой миллисекунде. После конца остаётся море"""
        t = moment / 1000
        ox, oy = shake(t) if self.shaking else (0, 0)
        ox, oy = int(ox * self.u), int(oy * self.u)

        self.draw_sea(target, t, ox, oy)
        self.draw_trail(target, t)
        self.draw_horns(target, t)
        for at, power, _drops in SPLASHES:
            self.draw_wall(target, t - at, power, False, ox, oy)
        self.draw_rings(target, t, -1)
        self.draw_logo(target, t, ox, oy)
        self.draw_hero(target, t, ox, oy)
        for at, power, _drops in SPLASHES:
            self.draw_wall(target, t - at, power, True, ox, oy)
        self.draw_rings(target, t, 1)
        self.draw_drops(target, t, ox, oy)

        if t < 0.28:  # из черноты
            darken(target, (0, 0, self.w, self.h), 1 - ease(t / 0.28))

    def draw_sea(self, target, t, ox, oy):
        away = ease(part(t, OUT, END))
        shine = ease(part(t, LEAP, LEAP + 0.3)) - ease(part(t, DIVE + 0.06, GONE + 0.08))
        page = self.sea if away else self.shining if shine > 0.995 else self.night
        if ox or oy:
            # Экран дрогнул — у края осталась бы полоса прошлого кадра.
            # Закрываем её тем же морем с места: на ходу стыка не видно
            for gap in ((0, 0, self.w, abs(oy)), (0, self.h - abs(oy), self.w, abs(oy)),
                        (0, 0, abs(ox), self.h), (self.w - abs(ox), 0, abs(ox), self.h)):
                target.blit(page, gap[:2], gap)
        target.blit(page, (ox, oy))
        if 0 < away < 1:
            darken(target, (0, 0, self.w, self.h), self.darkness * (1 - away))

        if 0.02 < shine <= 0.995:
            halo = self.halo.copy()
            halo.fill([int(255 * shine)] * 3, special_flags=pygame.BLEND_RGB_MULT)
            target.blit(halo, (self.halo_place[0] + ox, self.halo_place[1] + oy),
                        special_flags=pygame.BLEND_RGB_ADD)

    def ring(self, target, x, y, r, colour, alpha, thick, half=0):
        """Круг по воде; half — только дальняя (-1) или ближняя (1) половина.

        Рисуем отрезками, подмешивая цвет к тому, что под ними: прозрачная
        плашка во весь круг стоила бы целого экрана
        """
        if r < 3 or alpha <= 0.02:
            return

        n = 14 + int(min(58, r / self.u / 9))
        dots = [(x + r * math.cos(math.tau * i / n), y + r * 0.2 * math.sin(math.tau * i / n))
                for i in range(n + 1)]
        if half:
            dots = dots[n // 2:] if half < 0 else dots[:n // 2 + 1]
        wide = max(1, round(thick))
        for a, b in zip(dots, dots[1:]):
            spot = int((a[0] + b[0]) / 2), int((a[1] + b[1]) / 2)
            if 0 <= spot[0] < self.w and 0 <= spot[1] < self.h:
                under = target.get_at(spot)
                pygame.draw.line(target, [int(under[i] + (colour[i] - under[i]) * alpha)
                                          for i in range(3)], a, b, wide)

    def horns_at(self, t):
        """Где рожки на холсте, на какой воде и какого размера"""
        x, near = swim(t)
        return (self.middle + x * self.w, self.far + (self.water - self.far) * near,
                0.34 + 0.66 * near)

    def draw_trail(self, target, t):
        """След от рожек и круги морзянки — там, где рожки были"""
        if t >= LAND:
            return

        u = self.u
        for i in range(int(STOP / 0.05)):
            p = (t - i * 0.05) / 0.7
            if 0 < p < 1:
                x, y, size = self.horns_at(i * 0.05)
                for side in (-0.41, 0.41):
                    self.ring(target, x + side * self.wide * size, y + 3 * u,
                              (16 + 105 * p) * size * u, (186, 176, 240), 0.34 * (1 - p), 2.4 * size * u)

        for at, length in BEEPS:
            p = (t - at) / 0.95
            if 0 < p < 1:
                x, y, size = self.horns_at(at)
                far, thick = (560, 8) if length > 2 * MORSE_DOT else (330, 5)
                self.ring(target, x, y + 3 * u, (70 + far * p) * size * u, LILAC, (1 - p) ** 1.2,
                          thick * (1 - 0.6 * p) * max(0.5, size) * u)

    def draw_horns(self, target, t):
        if t >= LEAP:
            return

        x, water, size = self.horns_at(t)
        ahead = self.horns_at(t + 0.02)[0]
        lean = max(-16, min(16, (x - ahead) / self.w / 0.02 * 11)) * (1 - ease(part(t, STOP - 0.2, STOP)))
        beep = any(at <= t < at + length + 0.03 for at, length in BEEPS)
        image = turned(self.horns_lit if beep else self.horns, lean, size, self.sharp)

        height = self.horns.get_height()
        show = (height - self.horns_top) * 0.84 * ease(part(t, 0.02, 0.26)) \
            * (1 - 1.1 * ease(part(t, DUCK, DUCK + 0.2)))
        top = water - (show + self.horns_top) * size - (image.get_height() - height * size) / 2 \
            + 5 * self.u * size * math.sin(t * 9)
        self.draw_sunk(target, image, x, top, water, t, 0.9, size)

    def draw_hero(self, target, t, ox, oy):
        if not LEAP <= t < GONE + 0.06:
            return

        lift, tilt, pull = pose_at(t)
        if t < LAND:
            image = self.leaping
        elif BLINK < t < BLINK + 0.12 or t > DIVE + 0.1:
            image = self.blinking
        else:
            image = self.standing

        # Тянем и крутим только то, что над водой, с запасом на наклон и волну:
        # на 4K вся картинка — это больше миллиона точек
        width, height = image.get_size()
        across, along = (1 - pull * 0.8, 1 + pull) if abs(pull) > 0.012 else (1, 1)
        tilt = tilt if abs(tilt) > 0.25 else 0
        margin = 12 * self.u + math.sin(math.radians(abs(tilt))) * width / 2
        rows = min(height, max(1, math.ceil((lift * self.tall + margin) / along)))
        if rows < height:
            image = image.subsurface((0, 0, width, rows))
        if along != 1:
            image = pygame.transform.smoothscale(
                image, (round(width * across), max(1, round(rows * along))))
        x, top = self.middle, self.water - lift * self.tall
        if tilt:
            # Наклон — вокруг середины целой картинки, а у куска середина выше
            short = image.get_height()
            off = (height * along - short) / 2
            image = turned(image, tilt, 1, self.sharp)
            x -= off * math.sin(math.radians(tilt))
            top += off * (1 - math.cos(math.radians(tilt))) - (image.get_height() - short) / 2

        self.draw_sunk(target, image, x + ox, top + oy, self.water + oy, t, 0.8)

    def draw_sunk(self, target, image, middle, top, water, t, depth, size=1.0):
        """Картинка, срезанная водой: край дышит, под ним отражение"""
        u = self.u
        w, h = image.get_size()
        x, seen = middle - w / 2, water - top
        if seen <= 0:
            return

        if seen >= h:
            target.blit(image, (x, top))
        else:
            flat = int(max(0, seen - 9 * u))  # выше волны режем одним куском
            target.blit(image, (x, top), (0, 0, w, flat))
            step = max(3, round(7 * u))
            for i in range(0, w, step):
                wave = 5 * u * math.sin(i * 0.02 / u + t * 5) + 3 * u * math.sin(i * 0.047 / u - t * 7)
                cut = min(h, int(seen + wave * size))
                if cut > flat:
                    target.blit(image, (x + i, top + flat), (i, flat, step, cut - flat))

        tall = int(min(seen, h))
        low = int(tall * 0.42)
        if low < 1:
            return

        mirror = pygame.transform.flip(
            pygame.transform.scale(image.subsurface((0, 0, w, tall)), (w, low)), False, True)
        above = max(0, seen - h) * 0.42  # выпрыгнул — и отражение отошло от кромки
        line = max(3, round(7 * u))
        for j in range(0, low, line):
            mirror.fill((255, 255, 255, int((1 - j / low) * 100 * depth)), (0, j, w, line),
                        pygame.BLEND_RGBA_MULT)
            drift = (2 + j * 0.035 / u) * u * math.sin(j * 0.11 / u + t * 9)
            target.blit(mirror, (x + drift, water + 4 * u + above + j), (0, j, w, line))

    def draw_wall(self, target, age, power, front, ox, oy):
        """Стена воды от всплеска: дальняя за Афанасием, ближняя перед ним"""
        if not 0 < age < 0.7:
            return

        p, k = age / 0.7, 6  # она размыта — рисуем вшестеро мельче
        u = self.u / k
        rise = math.sin(math.pi * p ** 0.55) * power
        colour = (196, 214, 255, int((150 if front else 110) * (1 - p) ** 0.8))
        base, high, lean, count = (150, 78, 60, 4) if front else (40, 270, 26, 7)
        wide = (30 - 14 * p) * u
        # Холст — ровно под нынешний размах: растягивать его потом вшестеро
        w = 2 * math.ceil((base + lean + 52 * count + 230 * p) * u + wide + 3)
        h = math.ceil(high * u * rise + 6)
        veil = pygame.Surface((w, h), pygame.SRCALPHA)
        veil.fill((196, 214, 255, 0))
        for side in (-1, 1):
            for i in range(count):
                foot = w / 2 + side * (base + i * 26) * u
                tall = (high - i * 15) * u * rise
                reach = side * (lean + i * 26 + 230 * p) * u
                left, right = [], []
                for step in range(6):
                    s = step / 5
                    x, y = foot + reach * s * s, h - tall * math.sin(math.pi * 0.62 * s)
                    thin = wide * (1 - s) ** 0.7
                    left.append((x - thin, y))
                    right.append((x + thin, y))
                pygame.draw.polygon(veil, colour, left + right[::-1])

        veil = pygame.transform.gaussian_blur(veil, 1)
        for row, alpha in enumerate((40, 100, 170), 1):  # к воде сходит на нет, а не обрублена
            veil.fill((255, 255, 255, alpha), (0, h - row, w, 1), pygame.BLEND_RGBA_MULT)
        veil = pygame.transform.smoothscale(veil, (w * k, h * k))
        target.blit(veil, (self.middle - w * k // 2 + ox, self.water - h * k + 10 * self.u + oy))

    def draw_rings(self, target, t, half):
        """Круги вокруг Афанасия: от всплесков и пока он качается на месте"""
        u = self.u
        for at, power, _drops in SPLASHES:
            for late in (0, 0.1, 0.22):
                p = part(t, at + late, at + late + 0.85)
                if 0 < p < 1:
                    self.ring(target, self.middle, self.water + 5 * u, self.wide * 0.4 + 760 * p * power * u,
                              FOAM, 0.75 * (1 - p), (7 - 5 * p) * u, half)

        if LAND < t < DIVE + 0.12:
            fade = 1 - part(t, DIVE, DIVE + 0.12)
            for i in range(3):
                self.ring(target, self.middle, self.water + 5 * u,
                          self.wide * 0.47 + (i * 24 + 7 * math.sin(t * 5 + i)) * u,
                          (215, 210, 255), 0.55 * (1 - i / 3) * fade, 3 * u, half)

    def draw_drops(self, target, t, ox, oy):
        u = self.u
        for at, flock in self.drops:
            if not 0 < t - at < 1.4:
                continue
            for start, side, up, size, late in flock:
                age = t - at - late
                y = self.water - (up * age - 1650 * age * age) * u
                size *= u * (1 - age * 0.5)
                if age <= 0 or y >= self.water or size <= 1:
                    continue
                x = self.middle + (start + side * age) * u + ox
                y += oy
                # Летящая капля вытянута по ходу — так видно скорость
                tail = x - side * 0.016 * u, y + (up - 3300 * age) * 0.016 * u
                pygame.draw.line(target, (176, 200, 250), (x, y), tail, max(1, int(size)))
                pygame.draw.circle(target, (226, 238, 255), (x, y), size)

    def draw_logo(self, target, t, ox, oy):
        """«zer0» влетает с размаху в момент удара, «Fantasy» падает по букве"""
        seen = 1 - ease(part(t, OUT, END - 0.12))
        if t <= LAND or seen <= 0.01:
            return

        u, pad = self.u, self.glow_pad
        left, top = self.logo_place
        left += ox
        top += oy - 34 * u * ease(part(t, OUT, END)) + 5 * u * math.sin((t - LAND) * 3)

        age = t - LAND
        flash = math.exp(-age * 6)
        self.glow_zero.set_alpha(int(min(255, 125 + 130 * flash) * seen * ease(age / 0.1)))
        target.blit(self.glow_zero, (left - pad, top - pad))
        zoom = 1 + 0.9 * (1 - ease(age / 0.11)) - 0.05 * math.exp(-age * 9) * math.sin(age * 26)
        _x, plain, bright = self.letters[0]
        w, h = plain.get_size()
        for image, share in ((plain, 1), (bright, flash)):
            if share < 0.03:
                continue
            if abs(zoom - 1) >= 0.004:
                image = pygame.transform.smoothscale(image, (round(w * zoom), round(h * zoom)))
            image.set_alpha(int(255 * share * seen * ease(age / 0.06)))
            target.blit(image, (left + (w - image.get_width()) / 2, top + (h - image.get_height()) / 2))

        full = ease(part(t, WORD + 0.2, WORD + 0.5))
        if full:
            self.glow_word.set_alpha(int(125 * full * seen))
            target.blit(self.glow_word, (left + self.letters[1][0] - pad, top - pad))
        for i, (x, plain, bright) in enumerate(self.letters[1:]):
            age = t - WORD - i * LETTER
            if age <= 0:
                continue
            drop = 170 * u * math.exp(-9 * age) * math.cos(17 * age)
            flash = math.exp(-max(0, age - 0.09) * 9)
            for image, share in ((plain, 1), (bright, flash)):
                if share >= 0.03:
                    image.set_alpha(int(255 * share * seen * ease(age / 0.05)))
                    target.blit(image, (left + x, top - drop))
