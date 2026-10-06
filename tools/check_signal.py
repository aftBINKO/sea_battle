"""Пасхалка: сигнальный фонарь в меню передаёт фразу азбукой Морзе.

Смотрим то, что глазами не проверить, а сломать легко:

- вспышки и правда складываются в задуманную фразу — расшифровываем их
  обратно по своей таблице, независимой от игровой;
- фонарь стоит на фонаре фотографии при любой ширине окна: фон ложится на
  холст с обрезкой, и место считается вслед за ним;
- передаёт только ночью: днём фото не тронуто;
- вспышку видно, а погашенный фонарь не оставляет жёлтой каймы;
- вспышки разгораются и гаснут, а не щёлкают, и передача входит и уходит
  плавно — по общей для игры мерке скачка за кадр;
- с выключенными анимациями фонарь молчит.
"""
import os
import sys

from harness import make_menu, report, resize, start

import pygame

from data.python import draw, menu as menu_module, window
from data.python.menu import (SIGNAL_LENGTH, SIGNAL_PAUSE, SIGNAL_TEXT, SIGNAL_UNIT,
                              signal_state)
from data.python.saves import set_values

path, canvas = start({"mission": "5"})

#: Передача идёт: вспышка в полную силу и погашенный между знаками фонарь
FLASH, DARK = (1.0, 1.0), (1.0, 0.0)
config = os.path.join(path, "config.json")
problems = []

#: Русская азбука Морзе — своя, не игровая: ошибись игра в букве, проверка
#: это увидит, а не повторит
REFERENCE = {"А": ".-", "Б": "-...", "В": ".--", "Г": "--.", "Д": "-..", "Е": ".",
             "Ж": "...-", "З": "--..", "И": "..", "Й": ".---", "К": "-.-", "Л": ".-..",
             "М": "--", "Н": "-.", "О": "---", "П": ".--.", "Р": ".-.", "С": "...",
             "Т": "-", "У": "..-", "Ф": "..-.", "Х": "....", "Ц": "-.-.", "Ч": "---.",
             "Ш": "----", "Щ": "--.-", "Ъ": "--.--", "Ы": "-.--", "Ь": "-..-",
             "Э": "..-..", "Ю": "..--", "Я": ".-.-"}
DECODE = {code: letter for letter, code in REFERENCE.items()}

# --- вспышки складываются во фразу ------------------------------------------
print("=== расшифровка вспышек ===")
draw.set_motion(True)

STEP = 10  # мс между замерами — в двадцать пять раз мельче точки
cycle = SIGNAL_PAUSE + SIGNAL_LENGTH
states = [signal_state(t) for t in range(0, cycle, STEP)]

silent = all(state is None for state in states[:SIGNAL_PAUSE // STEP])
runs = []  # (горит ли, сколько мс) — подряд идущие одинаковые замеры
for state in states[SIGNAL_PAUSE // STEP:]:
    lit = state is not None and state[1] > 0.5
    if runs and runs[-1][0] == lit:
        runs[-1][1] += STEP
    else:
        runs.append([lit, STEP])

text, letter = "", ""
for lit, length in runs:
    units = round(length / SIGNAL_UNIT)
    if lit:
        letter += "." if units == 1 else "-"
    elif units >= 3 and letter:
        text += DECODE.get(letter, "?") + (" " if units >= 7 else "")
        letter = ""
if letter:
    text += DECODE.get(letter, "?")
text = text.strip()  # темнота до первого знака и после последнего — не пробел

print(f"  до передачи молчит {SIGNAL_PAUSE / 1000:.0f} с: {'да' if silent else 'НЕТ'}; "
      f"передача {SIGNAL_LENGTH / 1000:.1f} с; расшифровано «{text}»")
if not silent:
    problems.append("фонарь мигает и в паузе между передачами")
if text != SIGNAL_TEXT:
    problems.append(f"вспышки читаются как «{text}», а не «{SIGNAL_TEXT}»")

# Передача повторяется: через цикл — то же самое
again = [signal_state(t + cycle) for t in range(0, cycle, STEP * 7)]
if again != states[::7]:
    problems.append("вторая передача не совпадает с первой")

# --- без анимаций фонарь молчит -------------------------------------------
draw.set_motion(False)
quiet = {signal_state(t) for t in range(0, cycle, STEP * 5)}
draw.set_motion(True)
print(f"  анимации выключены: состояния фонаря {quiet}")
if quiet != {None}:
    problems.append(f"при выключенных анимациях фонарь всё равно мигает: {quiet}")

# --- фонарь на месте фонаря фотографии ---------------------------------------
print()
print("=== место и вид фонаря ===")


def yellow(colour):
    r, g, b = colour[:3]
    return r > 170 and g > 140 and b < 120


def area(page, side):
    """Пиксели квадрата вокруг фонаря"""
    x, y = page.signal_spot
    return [canvas.get_at((x + dx, y + dy))
            for dx in range(-side, side + 1) for dy in range(-side, side + 1)]


for width, height in ((1024, 768), (1366, 768), (1920, 1080), (2560, 1080), (2560, 1440)):
    resize(width, height)
    size = window.design_size()
    line = f"  {size[0]}x{size[1]}:"

    # Ночью на фото фонарь горит жёлтым — им и меряем, туда ли смотрим
    set_values(config, {"theme": "night"})
    page = make_menu(canvas, 60, path)
    page.build()
    canvas.blit(page.fon, (0, 0))
    on_photo = yellow(canvas.get_at(page.signal_spot))

    # Погашенный — ни одного жёлтого пикселя вокруг, кайма тоже ушла
    page.draw_signal(DARK)
    ring = round(12 * size[1] / 1080) + 2
    left_yellow = sum(1 for colour in area(page, ring) if yellow(colour))

    canvas.blit(page.fon, (0, 0))
    page.draw_signal(FLASH)
    night_flash = sum(canvas.get_at(page.signal_spot)[:3])

    # Днём фонарь молчит: ни вспышка, ни погашенный не трогают фото — во
    # всём квадрате ореола
    set_values(config, {"theme": "day"})
    page = make_menu(canvas, 60, path)
    page.build()
    radius = page.signal_glow.get_width() // 2 + 2
    box = pygame.Rect(0, 0, 2 * radius, 2 * radius)
    box.center = page.signal_spot
    canvas.blit(page.fon, (0, 0))
    photo = pygame.image.tobytes(canvas.subsurface(box), "RGB")
    day_touched = []
    for shown, name in ((FLASH, "вспышка"), (DARK, "погашен")):
        canvas.blit(page.fon, (0, 0))
        page.draw_signal(shown)
        if pygame.image.tobytes(canvas.subsurface(box), "RGB") != photo:
            day_touched.append(name)

    print(f"{line} на фото жёлтый {on_photo}; погашен — жёлтых вокруг {left_yellow}; "
          f"вспышка ночью {night_flash}; днём фото тронуто: {day_touched or 'нет'}")
    if not on_photo:
        problems.append(f"{line} фонарь не на фонаре фотографии")
    if left_yellow:
        problems.append(f"{line} от погашенного фонаря осталось {left_yellow} жёлтых пикселей")
    if night_flash < 690:
        problems.append(f"{line} вспышку не видно: {night_flash}")
    if day_touched:
        problems.append(f"{line} днём фонарь не молчит: {', '.join(day_touched)}")

# --- в кадре меню --------------------------------------------------------------
# Фонарь рисует сам paint меню, поверх фона и под надписями
resize(1366)
set_values(config, {"theme": "night"})
page = make_menu(canvas, 60, path)
page.build()
standing = menu_module.signal_state
frames = {}
for state, shown in ((None, None), (True, FLASH), (False, DARK)):
    menu_module.signal_state = lambda shown=shown: shown
    page.paint()
    frames[state] = sum(canvas.get_at(page.signal_spot)[:3])
menu_module.signal_state = standing
print(f"  в кадре меню: как на фото {frames[None]}, вспышка {frames[True]}, "
      f"погашен {frames[False]}")
if not frames[True] > frames[None] > frames[False]:
    problems.append(f"меню не рисует фонарь: {frames}")

# --- без рывков -----------------------------------------------------------------
# Та же мерка, что у подсветок по всей игре: ни один пиксель не меняется
# больше чем на 60 за кадр при шестидесяти кадрах в секунду. Вспышки сперва
# щёлкали — с тёмного на белый за кадр, — а ночной огонь с фото чернел разом
# с началом передачи и разом загорался после неё
print()
print("=== без рывков ===")

import numpy  # noqa: E402

FRAME = 1000 / 60
JUMP = 60

for theme in ("night",):  # днём фонарь молчит — это стережёт проверка выше
    set_values(config, {"theme": theme})
    page = make_menu(canvas, 60, path)
    page.build()
    radius = page.signal_glow.get_width() // 2 + 2
    x, y = page.signal_spot
    box = pygame.Rect(x - radius, y - radius, 2 * radius, 2 * radius)

    worst, at, before = 0, None, None
    t = SIGNAL_PAUSE - 500.0
    while t < cycle + 500:
        canvas.blit(page.fon, (0, 0))
        page.draw_signal(signal_state(int(t)))
        now = pygame.surfarray.array3d(canvas.subsurface(box)).astype(int)
        if before is not None:
            jump = int(numpy.abs(now - before).max())
            if jump > worst:
                worst, at = jump, int(t - SIGNAL_PAUSE)
        before = now
        t += FRAME

    print(f"  {theme}: сильнейший скачок за кадр — {worst} (на {at} мс передачи)")
    if worst > JUMP:
        problems.append(f"{theme}: фонарь меняется рывком — {worst} за кадр на {at} мс "
                        f"передачи, а не больше {JUMP}")

sys.exit(report("сигнальный фонарь в меню", problems))
