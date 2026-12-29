"""Сцена заставки: что нарисовано, на каких размерах и в ногу ли со звуком.

Порядок и сброс данных стережёт check_splash.py — там сцена подменена. Здесь
настоящая сцена, а смотрим на неё снаружи, по точкам на холсте:

- заставка обходится без OpenCV и numpy. Ради одного ролика игра возила
  восемьдесят мегабайт, а numpy держался на OpenCV незаметно: фон без окна
  переводили через surfarray, и без него игра упала бы;
- рожки, прыжок, моргание, логотип целиком и по буквам — в обеих темах и на
  крайних размерах окна;
- кадр не зависит от того, что было на холсте до него: экран вздрагивает, и у
  края оставалась бы полоса прошлого кадра;
- в конце остаётся ровно море меню — сквозь него оно и проступает;
- удар в звуке стоит там же, где приземление, а морзянка читается.
"""
import array
import math
import sys

# До всего остального: проверяем, что игра поднимается без них
sys.modules["cv2"] = None
sys.modules["numpy"] = None

from harness import report, start  # noqa: E402

import pygame  # noqa: E402

import run as game  # noqa: E402, F401  — весь код игры грузится без cv2 и numpy
from data.python import assets, splash  # noqa: E402
from data.python.splash import Splash  # noqa: E402

path, canvas = start({"mission": "5"})
problems = []

SIZES = ((1024, 768), (1920, 1080), (2560, 1080), (3840, 2160))

CYAN = (125, 230, 245)  # морда Афанасия
PINK = (222, 150, 225)  # рожки
WHITE = (255, 255, 255)
VIOLET = (168, 105, 231)  # «zer0»


def frame(scene, moment, under=(0, 0, 0)):
    page = pygame.Surface(scene.size)
    page.fill(under)
    scene.draw(page, moment)
    return page


def spots(page, colour, spread, area=None):
    """Где на кадре точки этого цвета — маской, перебор шёл бы минуты"""
    if area is not None:
        page = page.subsurface(pygame.Rect(area))
    return pygame.mask.from_threshold(page, colour, (spread, spread, spread, 255))


def box(mask):
    """Рамка всего найденного, без одиночных точек; None — пусто"""
    rects = [part.get_bounding_rects()[0] for part in mask.connected_components(12)]
    return rects[0].unionall(rects[1:]) if rects else None


def same(first, second):
    return pygame.image.tobytes(first, "RGB") == pygame.image.tobytes(second, "RGB")


print("=== сцена на разных окнах и в обеих темах ===")
for theme in ("night", "day"):
    for size in SIZES if theme == "night" else SIZES[:3]:
        name = f"{theme} {size[0]}x{size[1]}"
        width, height = size
        scene = Splash(size, theme)
        water = round(height * 0.765)
        sky = (0, 0, width, round(height * 0.32))

        # Плывут одни рожки: розовое на воде есть, морды и логотипа ещё нет
        page = frame(scene, 1300)
        horns, face = box(spots(page, PINK, 45)), spots(page, CYAN, 28).count()
        if horns is None or not height * 0.5 < horns.top < horns.bottom < water + height * 0.05:
            problems.append(f"{name}: на 1,3 с рожек на воде нет: {horns}")
        if face or spots(page, WHITE, 12, sky).count():
            problems.append(f"{name}: на 1,3 с видно не только рожки")

        # Вылетел из воды целиком, морда высоко, логотипа ещё нет
        page = frame(scene, 2250)
        leap = box(spots(page, CYAN, 28))
        # Чёлка и лапы той же сирени, что «zer0»: смотрим сбоку от Афанасия
        aside = (0, 0, max(1, leap.left - height // 5) if leap else width, sky[3])
        early = spots(page, WHITE, 12, aside).count() + spots(page, VIOLET, 12, aside).count()
        # Сидит на воде: морда ниже, чем в прыжке, и не под водой
        page = frame(scene, 3250)
        rest = box(spots(page, CYAN, 28))
        if leap is None or rest is None or not leap.centery < rest.centery - height * 0.1:
            problems.append(f"{name}: прыжка нет: морда в прыжке {leap}, на воде {rest}")
        elif abs(rest.centerx - width / 2) > height * 0.05 or rest.bottom > water + height * 0.02:
            problems.append(f"{name}: Афанасий сидит не посреди воды: {rest}")

        # Моргнул: белков не видно, морда на месте
        open_eyes = spots(page, (245, 240, 240), 14, rest).count() if rest else 0
        page = frame(scene, 3380)
        shut_eyes = spots(page, (245, 240, 240), 14, rest).count() if rest else 0
        if not open_eyes or shut_eyes > open_eyes * 0.3:
            problems.append(f"{name}: не моргает: белков {open_eyes} → {shut_eyes}")

        # Логотип: «Fantasy» — семь белых букв порознь, всё внутри экрана
        page = frame(scene, 3950)
        letters = spots(page, WHITE, 40, sky)
        columns = [any(letters.get_at((x, y)) for y in range(0, sky[3], 3)) for x in range(width)]
        count = sum(1 for before, now in zip(columns, columns[1:]) if now and not before)
        word, zero = box(letters), box(spots(page, VIOLET, 14, sky))
        print(f"  {name}: рожки {horns}, морда {leap} → {rest}, белки {open_eyes} → {shut_eyes}, "
              f"букв {count}, логотип {zero} + {word}")
        if count != 7:
            problems.append(f"{name}: в «Fantasy» видно {count} букв, а не 7")
        if early:
            problems.append(f"{name}: логотип зажёгся раньше приземления")
        if zero is None or word is None or zero.right > word.left + height * 0.01:
            problems.append(f"{name}: «zer0» не перед «Fantasy»: {zero}, {word}")
        elif zero.left < width * 0.02 or word.right > width * 0.98 or word.top < height * 0.04:
            problems.append(f"{name}: логотип вылез за край: {zero}, {word}")
        elif abs((zero.left + word.right) / 2 - width / 2) > height * 0.02:
            problems.append(f"{name}: логотип не посередине: {zero}, {word}")

        # Всё улеглось — осталось ровно море меню, того же масштаба и места
        if not same(frame(scene, 7000), assets.add_fon(theme, size)):
            problems.append(f"{name}: после заставки на экране не море меню")
        if spots(frame(scene, 4850), CYAN, 20, (width // 3, height // 3, width // 3, height // 3)).count() \
                > spots(assets.add_fon(theme, size), CYAN, 20,
                        (width // 3, height // 3, width // 3, height // 3)).count() + height:
            problems.append(f"{name}: Афанасий не нырнул")

print("=== кадр не зависит от прошлого ===")
scene = Splash((1366, 768), "night")
left_over = [moment for moment in range(0, 5000, 90)
             if not same(frame(scene, moment, (255, 0, 0)), frame(scene, moment, (0, 255, 0)))]
print(f"  моментов, где видно прошлый кадр: {len(left_over)}")
if left_over:
    problems.append(f"сквозь заставку видно прошлый кадр холста: {left_over} мс")

print("=== окно сменило размер посреди заставки ===")
for size in ((1700, 768), (2560, 1080), (1024, 768)):
    scene.fit(size)
    fresh = Splash(size, "night")
    wrong = [moment for moment in (1300, 2250, 3250, 4500)
             if not same(frame(scene, moment), frame(fresh, moment))]
    print(f"  {size[0]}x{size[1]}: {'совпало' if not wrong else f'разошлось на {wrong} мс'}")
    if wrong:
        problems.append(f"после смены окна на {size} сцена не та, что с нуля: {wrong} мс")

print("=== тряска и выключатель «Анимации» ===")


def corner(shaking, moment):
    page = frame(Splash((1366, 768), "day", shaking=shaking), moment)
    return pygame.image.tobytes(page.subsurface((100, 200, 100, 100)), "RGB")


shaken = corner(True, 2530) != corner(True, 3900)
still = corner(False, 2530) == corner(False, 3900)
print(f"  с анимациями экран {'вздрагивает' if shaken else 'СТОИТ'}, "
      f"без них {'стоит' if still else 'ВЗДРАГИВАЕТ'}")
if not shaken or not still:
    problems.append(f"тряска: с анимациями {shaken}, без них экран стоит {still}")

print("=== звук в ногу с картинкой ===")
rate, _bits, channels = pygame.mixer.get_init()
samples = array.array("h", pygame.mixer.Sound("data/sound/splash.ogg").get_raw())[::channels]
STEP = 0.02
size = int(rate * STEP)
loud = [math.sqrt(sum(v * v for v in samples[i:i + size:4]) * 4 / size)
        for i in range(0, len(samples) - size, size)]
peak = loud.index(max(loud)) * STEP
length = len(samples) / rate
print(f"  длина {length:.2f} с, самый громкий удар на {peak:.2f} с, приземление на {splash.LAND:.2f} с")
if not splash.LAND <= peak <= splash.LAND + 0.2:
    problems.append(f"главный удар на {peak:.2f} с, а приземление на {splash.LAND:.2f} с")
if length * 1000 < Splash.LENGTH + 500:
    problems.append(f"звук кончается раньше заставки: {length:.2f} с")

# Прыжок мягче приземления: на резкий всплеск Роман и пожаловался
at = int(splash.LEAP / STEP)
rise = max(later - earlier for earlier, later in zip(loud[at - 5:at + 15], loud[at - 4:at + 16]))
if rise > max(loud) * 0.35:
    problems.append(f"прыжок щёлкает: громкость скачет на {rise / max(loud):.0%} за {STEP} с")


def tone(start, stop, pitch=784):
    """Сколько тона эхолота в этом куске записи"""
    chunk = samples[int(start * rate):int(stop * rate)]
    turn = math.tau * pitch / rate
    return math.hypot(sum(v * math.cos(turn * i) for i, v in enumerate(chunk)),
                      sum(v * math.sin(turn * i) for i, v in enumerate(chunk))) / len(chunk)


beeps = splash.BEEPS
signals = [tone(at, at + length) for at, length in beeps]
pauses = [tone(at + length + 0.02, after - 0.005)
          for (at, length), (after, _length) in zip(beeps, beeps[1:])]
print(f"  морзянка: сигналы от {min(signals):.0f}, паузы до {max(pauses):.0f}")
if min(signals) < 2 * max(pauses):
    problems.append("морзянка звучит не там, где расходятся круги")

sys.exit(report("сцена заставки", problems))
