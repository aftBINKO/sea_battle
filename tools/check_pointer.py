"""Всё, что нажимается, отзывается на указатель.

Правило простое: если по месту можно щёлкнуть, оно обязано меняться, когда
на нём стоит мышь. Иначе игрок не знает, что там что-то есть — так и жили
полосы прокрутки, вкладки настроек, значки ссылок в титрах, значок титула в
углу меню и плашка с наградой: все пять нажимались молча.

Меряем кадром, а не полями объектов: подсветка бывает и цветом буквы, и
подложкой, и рамкой, и полем в чужом виджете, а условие у всех одно — на
экране что-то изменилось.

**Пара к месту важна.** Кнопки гаснут, когда мышь ушла, — им парой идёт
пустой угол. А карточки и строки держат курсор: он не гаснет, а переезжает,
и сравнение с пустым углом соврало бы «не откликается» на работающем
курсоре. Им парой идёт соседняя карточка.

Крестик подсвечивает не `handle`, а кадровый цикл каркаса, — зовём и его,
иначе выйдет тот же обман.
"""
import hashlib
import os
import sys

from harness import report, resize, start

import pygame

from data.python import notify, window

#: Холст, на котором меряем
SIZE = (1366, 768)

#: Пустой угол: там нет ничего нажимаемого
AWAY = (5, 5)

# Титул надет — иначе в углу меню нечего подсвечивать
path, canvas = start({"XP": 4200, "games": 30, "victories": 18, "defeats": 12,
                      "mission": "5", "title": "1"})

from data.python.achievements import Achievements, Titles
from data.python.menu import Instruction, Statistic
from data.python.play import Play
from data.python.settings import Settings, About
from harness import make_menu

resize(*SIZE)
problems = []


def digest():
    view = canvas.subsurface((0, 0, *SIZE))

    return hashlib.sha256(pygame.image.tobytes(view, "RGB")).hexdigest()[:16]


def frame(page, spot):
    """Кадр при мыши в этом месте — собранный так же, как каркасом"""
    page.light_close(spot)
    page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=spot,
                                   rel=(0, 0), buttons=(0, 0, 0)))
    canvas.fill((0, 0, 0))
    page.paint()

    return digest()


def look(title, page, spots):
    print(f"\n=== {title} ===")
    for name, spot, pair, want in spots:
        lit = frame(page, spot) != frame(page, pair)
        print(f"  {name}: {'откликается' if lit else 'молчит'}")

        if lit != want:
            problems.append(f"{title}, {name}: "
                            + ("молчит" if want else "откликается, а не должен"))


def ready(page):
    """Собрать экран и один раз нарисовать: места карточек он узнаёт в отрисовке"""
    page.build()
    canvas.fill((0, 0, 0))
    page.paint()

    return page


def scroll_spots(page):
    """Полоса прокрутки, если ей есть что прокручивать.

    Верхняя галочка на первой строке нарочно погашена: подсвечивать то, что
    не нажимается, значит врать. Её и проверяем на молчание.
    """
    if not page.scrollbar.needed():
        return []

    return [("галочка вниз", page.scrollbar.down.center, AWAY, True),
            ("ползунок", page.scrollbar.thumb().center, AWAY, True),
            ("галочка вверх, погашенная", page.scrollbar.up.center, AWAY, False)]


# --- настройки -------------------------------------------------------------
page = ready(Settings(canvas, 200, path))
page.tab = 1
page.build()
look("настройки", page, [
    ("строка настройки", page.row_rect(2).center, page.row_rect(4).center, True),
    ("стрелка значения", page.arrows["left_fps"].center, AWAY, True),
    ("вкладка раздела", page.tabs[0].center, page.tabs[1].center, True),
    ("кнопка «Разработчики»", page.developers.rect.center, AWAY, True),
    ("кнопка опасной зоны", page.recovery_settings.rect.center, AWAY, True),
    ("крестик", page.close_button.rect.center, AWAY, True),
])

# --- титры -----------------------------------------------------------------
page = ready(About(canvas, 200, os.path.join(path, "config.json")))
look("титры", page, [
    ("кнопка «Сказать спасибо»", page.thank.rect.center, AWAY, True),
    ("значок Discord", page.discord.rect.center, AWAY, True),
    ("значок ВК", page.vk.rect.center, AWAY, True),
    ("значок Яндекса", page.yandex.rect.center, AWAY, True),
    ("значок pygame", page.pygame_sprite.rect.center, AWAY, True),
    ("крестик", page.close_button.rect.center, AWAY, True),
] + scroll_spots(page))

# --- достижения ------------------------------------------------------------
page = ready(Achievements(canvas, 200, path))
look("достижения", page, [
    ("карточка", page.card_rects[0].center, page.card_rects[1].center, True),
    ("кнопка «Титульная»", page.title_page.rect.center, AWAY, True),
    ("крестик", page.close_button.rect.center, AWAY, True),
] + scroll_spots(page))

# --- титулы ----------------------------------------------------------------
page = ready(Titles(canvas, 200, path))
look("титулы", page, [
    ("карточка", page.cards[0][0].center, page.cards[1][0].center, True),
    ("крестик", page.close_button.rect.center, AWAY, True),
])

# --- задание ---------------------------------------------------------------
page = ready(Play(canvas, 200, path))
spots = [("кнопка «Играть»", page.play.rect.center, AWAY, True),
         ("крестик", page.close_button.rect.center, AWAY, True)]
if page.surrender is not None:
    spots.append(("кнопка «Сдаться»", page.surrender.rect.center, AWAY, True))
look("задание", page, spots + scroll_spots(page))

# --- обучение и статистика -------------------------------------------------
page = ready(Instruction(canvas, 200, path))
look("обучение", page, [("крестик", page.close_button.rect.center, AWAY, True)]
     + scroll_spots(page))

page = ready(Statistic(canvas, 200, path))
look("статистика", page, [("крестик", page.close_button.rect.center, AWAY, True)])

# --- меню ------------------------------------------------------------------
page = ready(make_menu(canvas, 200, path))
spots = [("кнопка карусели", page.frame.center, AWAY, True),
         ("стрелка карусели", page.right_arrow.center, AWAY, True)]

if page.title_sprite is None:
    problems.append("меню: титул не надет — значок проверить нечем")
else:
    spots.append(("значок титула", page.title_sprite.rect.center, AWAY, True))

look("меню", page, spots)

# --- плашка с наградой -----------------------------------------------------
# Она не экран: рисуется поверх любого из них и событий не разбирает вовсе,
# поэтому указатель спрашивает сама. Кадр собираем её же отрисовкой.
print("\n=== плашка с наградой ===")
notify.notify("Первое достижение", None, number=1)
notify._push["offset"] = 0  # выехала целиком
notify._push["stage"] = "hold"
notify._push["until"] = pygame.time.get_ticks() + 100000

plate = notify.push_rect()


def plate_frame(spot):
    pygame.mouse.set_pos(spot)
    canvas.fill((0, 0, 0))
    notify._tick = pygame.time.get_ticks()
    notify.draw(canvas, SIZE)

    return canvas.get_at((plate.centerx, plate.y + 4))[:3]


quiet, lit = plate_frame(AWAY), plate_frame(plate.center)
print(f"  плашка {plate.width}x{plate.height}: без мыши {quiet}, под мышью {lit}")
if quiet == lit:
    problems.append("плашка с наградой не отзывается на указатель")

# Пока список достижений открыт, клик по плашке ничего не делает — и светить
# её незачем
notify._inside_achievements = True
covered = plate_frame(plate.center)
notify._inside_achievements = False
print(f"  она же при открытом списке: {covered}")
if covered != quiet:
    problems.append("плашка светится, когда нажатие по ней ничего не делает")

sys.exit(report("указатель на нажимаемом", problems))
