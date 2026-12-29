"""Окно, в котором игру на Mac перетаскивают в «Программы»: где что лежит и фон.

    python tools/installer/mac_window.py    — перерисовать mac.png и mac@2x.png

Значки и подписи к ним рисует сам Mac, здесь только то, что под ними. Места
общие с tools/pack.py: он раскладывает по ним значки. Подвинул — перерисуй.

Подписи Mac пишет чёрным и на тёмной теме тоже, поэтому под значками светлые
плашки: на ночном море чёрного не прочесть.
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

#: Размер картинки в точках Mac. Окно выше на заголовок: Finder считает его
#: вместе с содержимым, и без этого низ картинки срезало бы
SIZE = (720, 460)
TITLE_BAR = 32

#: Запас картинки снизу. На macOS 15 заголовок ниже, чем на 27, содержимому
#: достаётся на 4 точки больше, и под фоном оставалась белая полоска
SPARE = 12

ICON = 104
LABEL = 13

#: Середины значков: игра, «Программы», записка
GAME, PROGRAMS, NOTE = (130, 200), (360, 200), (590, 200)

#: Плашка под значком и подписью: ширина, высота, на сколько её середина ниже
#: середины значка
PLATE = (168, 172, 16)

LINES = ("Mac не открывает игру в первый раз?",
         "«Системные настройки», раздел «Конфиденциальность",
         "и безопасность», внизу — «Всё равно открыть».")


def draw(scale):
    """Фон в `scale` раз крупнее точек. Рисуется вдвое больше и ужимается:
    pygame не сглаживает края, и углы плашек выходили зубчатыми"""
    import pygame

    large = paint(scale * 2)
    return pygame.transform.smoothscale(large, (SIZE[0] * scale, (SIZE[1] + SPARE) * scale))


def paint(scale):
    import pygame

    def at(*values):
        return [round(value * scale) for value in values]

    width, height = at(*SIZE)
    spare = round(SPARE * scale)
    page = pygame.Surface((width, height + spare), 0, 24)

    sea = pygame.image.load("data/img/fon_2.png").convert(24)
    grow = max(width / sea.get_width(), height / sea.get_height())
    sea = pygame.transform.smoothscale_by(sea, grow)
    page.blit(sea, ((width - sea.get_width()) // 2, height - sea.get_height()))
    # Запас — отражением последних строк воды. Растянуть под него всё море
    # нельзя: корабль съезжает и вылезает из-под плашек
    water = page.subsurface((0, height - spare, width, spare)).copy()
    page.blit(pygame.transform.flip(water, False, True), (0, height))

    # Между второй и третьей плашкой торчал обрубок корабля с фона. Закрываем
    # морем из просвета между первыми двумя: строки те же, бока под
    # плашками, а верх проступает постепенно — небо здесь темнее
    gap = pygame.Rect(at(GAME[0] + PLATE[0] / 2 - 9, GAME[1] + PLATE[2] - PLATE[1] / 2),
                      at(PROGRAMS[0] - GAME[0] - PLATE[0] + 18, PLATE[1]))
    patch = page.subsurface(gap).copy()
    for row in range(gap.height):
        patch.set_alpha(min(255, round(255 * row / (40 * scale))))
        page.blit(patch, (gap.x + round((NOTE[0] - PROGRAMS[0]) * scale), gap.y + row), (0, row, gap.width, 1))

    def text(line, font, size, colour, middle):
        image = pygame.font.Font(f"data/fonts/font_{font}.ttf", round(size * scale)).render(line, True, colour)
        page.blit(image, image.get_rect(center=at(*middle)))

    text("Sea Battle", 1, 46, (255, 255, 255), (SIZE[0] / 2, 54))

    for x, y in (GAME, PROGRAMS, NOTE):
        plate = pygame.Rect(0, 0, *at(PLATE[0], PLATE[1]))
        plate.center = at(x, y + PLATE[2])
        pygame.draw.rect(page, (226, 221, 250), plate, border_radius=round(18 * scale))

    # Стрелка — от игры к «Программам»; записка в этой паре лишняя, поэтому к
    # ней ничего не ведёт
    start, end, y = GAME[0] + PLATE[0] / 2 + 14, PROGRAMS[0] - PLATE[0] / 2 - 14, GAME[1] + PLATE[2]
    pygame.draw.line(page, (255, 255, 255), at(start, y), at(end - 8, y), round(5 * scale))
    pygame.draw.polygon(page, (255, 255, 255), [at(end, y), at(end - 15, y - 11), at(end - 15, y + 11)])

    hero = pygame.image.load("data/img/afanasy.webp").convert_alpha()
    hero = pygame.transform.smoothscale_by(hero, 148 * scale / hero.get_height())
    page.blit(hero, hero.get_rect(midbottom=at(626, SIZE[1] - 6)))

    for index, line in enumerate(LINES):
        text(line, 2, 19 if index else 21, (255, 255, 255), (286, 354 + 27 * index))

    return page


def main():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.chdir(HERE.parent.parent)
    import pygame

    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1, 1))
    for scale, name in ((1, "mac.png"), (2, "mac@2x.png")):
        pygame.image.save(draw(scale), HERE / name)


if __name__ == "__main__":
    sys.exit(main())
