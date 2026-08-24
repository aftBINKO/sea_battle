"""Надпись, лежащая мимо подложки, читается и на светлом кадре.

Фон экранов — фотография, и она бывает какой угодно: закат, облака, дневное
небо. Белая надпись на подложке от этого защищена — под ней ровный тёмный
прямоугольник, — а вынесенная за подложку лежит прямо на снимке. Название
экрана стоит именно там, выше подложки.

Проверяем в два прохода. На чёрном фоне видно всё, что экран рисует: берём
яркие пятна выше подложки — это и есть надписи. На белом смотрим те же места:
не осталось ничего тёмного — значит на светлом кадре надпись пропадает
целиком. Так и было со всеми семью заголовками, пока под ними не появилась
тень.

Ищем пятна краски, а не перечисляем заголовки по именам: надпись, вынесенную
за подложку завтра, в такой список никто не впишет.
"""
import os
import sys

from harness import report, resize, start

import pygame

path, canvas = start({"XP": 4200, "games": 30, "victories": 18, "defeats": 12,
                      "mission": "5"})

from data.python.achievements import Achievements, Titles
from data.python.menu import Instruction, Statistic
from data.python.play import Play
from data.python.settings import Settings, About

SIZE = (1366, 768)

#: Ярче этого на чёрном фоне — краска; темнее этого на белом — надпись ещё
#: различима. Между ними нарочно зазор: полутона сглаживания не в счёт.
BRIGHT = 200
DARK = 128

#: Пятна мельче этого пропускаем: одинокие точки сглаживания складываются в
#: прямоугольники, за которыми нет надписи
SPECK = 8

problems = []

resize(*SIZE)

SCREENS = (("настройки", lambda: Settings(canvas, 200, path), "panel"),
           ("титры", lambda: About(canvas, 200, os.path.join(path, "config.json")), "panel"),
           ("достижения", lambda: Achievements(canvas, 200, path), "panel"),
           ("титулы", lambda: Titles(canvas, 200, path), "panel"),
           ("обучение", lambda: Instruction(canvas, 200, path), "panel"),
           ("статистика", lambda: Statistic(canvas, 200, path), "panel"),
           ("задание", lambda: Play(canvas, 200, path), "info_rect"))


def paint_on(page, colour):
    """Кадр экрана на сплошном фоне вместо фотографии"""
    plain = pygame.Surface(SIZE)
    plain.fill(colour)
    page.fon = plain

    canvas.fill(colour)
    page.paint()

    return pygame.image.tobytes(canvas.subsurface((0, 0, *SIZE)), "RGB")


def spots(raw, top):
    """Пятна краски в полосе над подложкой.

    Собираем отрезки подряд идущих ярких пикселей в строке и сливаем те, что
    стоят друг под другом. По строке целиком считать нельзя: заголовок слева
    и крестик справа лежат на одной высоте — крестик со своей тёмной
    подложкой прикрыл бы собой пропажу заголовка.
    """
    found, previous = [], []

    for y in range(top):
        runs, start = [], None
        for x in range(SIZE[0]):
            lit = raw[(y * SIZE[0] + x) * 3] > BRIGHT
            if lit and start is None:
                start = x
            elif not lit and start is not None:
                runs.append((start, x - 1))
                start = None
        if start is not None:
            runs.append((start, SIZE[0] - 1))

        current = []
        for left, right in runs:
            box = pygame.Rect(left, y, right - left + 1, 1)
            for older in previous:
                if older.right >= left and older.left <= right:
                    older.union_ip(box)
                    box = older
                    break
            else:
                found.append(box)
            current.append(box)
        previous = current

    return [box for box in found if box.width > SPECK and box.height > SPECK]


for title, make, plate in SCREENS:
    page = make()
    page.build()

    top = getattr(page, plate).top
    ink = paint_on(page, (0, 0, 0))
    pale = paint_on(page, (255, 255, 255))

    gone = []
    for box in spots(ink, top):
        dark = 0
        for y in range(box.top, box.bottom):
            base = (y * SIZE[0] + box.left) * 3
            dark += sum(1 for i in range(base, base + box.width * 3, 3)
                        if pale[i] < DARK)
        if not dark:
            gone.append(tuple(box))

    print(f"  {title}: над подложкой пятен краски {len(spots(ink, top))}, "
          f"пропадает на белом {len(gone)}")
    if gone:
        problems.append(f"{title}: на белом фоне пропадает {gone}")

sys.exit(report("надписи мимо подложки", problems))
