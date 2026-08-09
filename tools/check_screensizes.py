"""Полноэкранные разрешения: пропорция, холст и место под подпись.

Разрешение вне диапазона пропорций дало бы поля по краям, слишком длинная
подпись налезла бы на стрелку выбора, а высота холста должна попадать в одну
из двух, под которые свёрстаны экраны.
"""
import sys

from harness import report, start

from data.python.window import MAX_ASPECT, MIN_ASPECT, MIN_DESIGN_HEIGHT, design_height
from data.python.assets import custom_font, get_font
from data.python.saves import SCREEN_SIZES, SETTING_VALUES

#: Между стрелками выбора: левая стоит на 450, правая на 900, значение с 500
LABEL_ROOM = 400

#: Насколько подпись пропорции может расходиться с настоящей. «21:9» —
#: расхожее название для 64:27, то есть для 2560x1080, и точным оно не было
#: никогда: 21/9 это 2.333, а на деле 2.370.
ASPECT_TOLERANCE = 0.05

start()
problems = []
font = get_font(custom_font(2), 50)

for size, aspect in SCREEN_SIZES.items():
    width, height = map(int, size.split("x"))
    ratio = width / height
    label = f"{size}, {aspect}"
    room = font.size(label)[0]

    bad = []
    if not MIN_ASPECT - 1e-9 <= ratio <= MAX_ASPECT:
        bad.append(f"пропорция {ratio:.3f} вне диапазона")
    left, right = (int(part) for part in aspect.split(":"))
    if abs(ratio - left / right) > ASPECT_TOLERANCE:
        bad.append(f"подпись {aspect} не совпадает с {ratio:.3f}")
    # Холст равен высоте экрана — растягивать картинку не приходится
    if design_height(height) != max(height, MIN_DESIGN_HEIGHT):
        bad.append(f"холст {design_height(height)} против экрана {height}")
    if room > LABEL_ROOM:
        bad.append(f"подпись {room} px не влезает в {LABEL_ROOM}")

    print(f"  {size:>9} {aspect:>5}: холст {design_height(height)}, подпись {room:3} px"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)

allowed, default = SETTING_VALUES["screensize"]
if default not in allowed:
    problems.append(f"исходное разрешение {default} не из списка")
print(f"\n  разрешений {len(allowed)}, исходное {default}")

sys.exit(report("полноэкранные разрешения", problems))
