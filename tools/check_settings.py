"""Экран настроек: вёрстка обоих разделов и громкость, которая правда слышна.

Экран собран из двух половин: строки отмеряются от середины холста, кнопки и
опасная зона — от краёв полосы. Такие половины рано или поздно встречаются, и
встречались уже трижды: правая стрелка налезала на «Разработчиков», зона
выходила уже пары своих кнопок, а сама зона липла к краю подложки. Здесь
меряются оба раздела на всех проверяемых размерах холста.

Громкость проверяется до самого звука: она ставилась каналам микшера, а
играющий звук задаёт каналу свою собственную — на нуле щелчки звучали ровно
так же, как на сотне.
"""
import sys

from harness import WIDTHS, report, resize, start

import pygame

from data.python.screen import Screen
from data.python.settings import Settings
from data.python.assets import custom_font, get_font, fit_size

#: Сколько содержимое должно отступать от края подложки
MARGIN = 40

#: Наименьший зазор между блоком настроек и опасной зоной
GAP = 20

#: Насколько середина блока настроек может разойтись с серединой холста
CENTRE_TOLERANCE = 1


def ink(surface):
    """Высота букв без пустых полей снизу — по ней и меряем строку"""
    mask = pygame.mask.from_surface(surface)
    rects = mask.get_bounding_rects()

    return max((rect.bottom for rect in rects), default=0)


def rows_bottom(page):
    """Нижняя граница букв последней строки открытого раздела"""
    texts = page.texts()
    bottom = 0

    for index, name in enumerate(page.shown()):
        caption, value, _colour, _value_colour = texts[name]
        for font, line in ((1, caption), (2, value)):
            bottom = max(bottom, page.row(index) + ink(
                get_font(custom_font(font), 50).render(line, True, (255, 255, 255))))

        for side in ("left", "right"):
            bottom = max(bottom, page.arrows[f"{side}_{name}"].rect.bottom)

    return bottom


def warning_bottom(page):
    """Нижняя граница предупреждения в опасной зоне"""
    bottom = 0
    for line, offset in page.WARNING:
        size = fit_size(line, custom_font(2), 18, page.danger.width - 40, minimum=10)
        bottom = max(bottom, page.danger.y + offset + ink(
            get_font(custom_font(2), size).render(line, True, (255, 0, 0))))

    return bottom


path, canvas = start()
problems = []

for width in WIDTHS:
    for height in (768, 1080, 1440):
        resize(width, height)
        page = Settings(canvas, 200, path)

        for tab, (title, _names) in enumerate(Settings.TABS):
            page.tab = tab
            page.build()

            panel, danger = page.panel, page.danger
            buttons = (page.developers.rect, page.apply_button.rect)
            zone_buttons = (page.recovery_settings.rect, page.new_game.rect)
            rows = rows_bottom(page)

            bad = []
            if danger.top - rows < GAP:
                bad.append(f"строки до {rows}, зона с {danger.top}")
            for rect, name in zip(buttons, ("«Разработчики»", "«Применить»")):
                if rect.top - rows < GAP:
                    bad.append(f"строки до {rows}, {name} с {rect.top}")
                if rect.colliderect(danger):
                    bad.append(f"{name} налезает на зону")

            # Отступы от подложки: зона слева и снизу, кнопки справа
            for gap, name in ((danger.left - panel.left, "слева"),
                              (panel.bottom - danger.bottom, "снизу"),
                              (panel.right - max(rect.right for rect in buttons), "справа")):
                if gap < MARGIN:
                    bad.append(f"до подложки {name} {gap} px")

            # Кнопки зоны — в ряд и внутри рамки: в столбик они в ней не
            # помещаются, второй ряд ложится на предупреждение
            if zone_buttons[0].colliderect(zone_buttons[1]):
                bad.append("кнопки зоны налезают друг на друга")
            for rect in zone_buttons:
                if not danger.contains(rect):
                    bad.append(f"кнопка зоны {rect} вне рамки {danger}")
                if rect.top < warning_bottom(page):
                    bad.append(f"кнопка зоны с {rect.top}, предупреждение до "
                               f"{warning_bottom(page)}")

            # Блок настроек по середине холста, пока холст его шире
            centre = page.rows_x + Settings.ROWS_WIDTH // 2
            canvas_centre = page.size[0] // 2
            if page.size[0] >= Settings.ROWS_WIDTH and abs(
                    centre - canvas_centre) > CENTRE_TOLERANCE:
                bad.append(f"середина блока {centre} против середины холста {canvas_centre}")

            # Версия в подвале подложки — под зоной и не за её краем
            version = get_font(custom_font(2), 25).render(
                f"Версия конфигурационного файла: {page.version}", True, (128, 128, 128))
            spot = version.get_rect(midleft=page.version_spot)
            if not panel.contains(spot) or spot.top < danger.bottom:
                bad.append(f"версия {spot} при зоне до {danger.bottom} и подложке {panel}")

            print(f"  {page.size[0]:>4}x{page.size[1]}, {title}: строки до {rows}, зона "
                  f"{danger.top}..{danger.bottom} шириной {danger.width}, подложка до "
                  f"{panel.bottom}{' — ' + '; '.join(bad) if bad else ''}")
            problems.extend(bad)


# --- громкость -------------------------------------------------------------

print()
print("=== громкость ===")

resize(1366, 768)
page = Settings(canvas, 200, path)
click = Screen(canvas, 200).sound

for percent in (100, 40, 0):
    page.value_volume = page.values_volume.index(percent)
    page.apply()

    # Звук, заведённый до правки, и звук, заведённый после неё
    after = Screen(canvas, 200).sound
    got = (round(click.get_volume(), 2), round(after.get_volume(), 2))
    want = percent / 100

    print(f"  {percent:>3}%: щелчок {got[0]}, заведённый после {got[1]}")
    if got != (want, want):
        problems.append(f"на {percent}% громкость звука {got}, ждали {want}")

sys.exit(report("экран настроек", problems))
