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

from harness import Done, report, resize, set_events, start

import pygame

path, canvas = start({"XP": 4200, "games": 30, "victories": 18, "defeats": 12,
                      "mission": "5"})

from data.python.achievements import Achievements, Titles
from data.python.menu import Instruction, Statistic
from data.python.draw import BUTTON_BORDER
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

# --- расстановка: свой фон, свои цвета --------------------------------------

# Экран расстановки лежит не на фотографии, а на сплошном цвете темы, и
# подложек на нём нет: кнопки нарисованы прямо на фоне. Значит, судить о них
# надо не «пропадает или нет», а по разнице яркостей.
#
# Так и попалась «В бой»: чистый зелёный, снятый с картинки, которую кнопка
# заменила, на чёрном фоне отличен от него в пятнадцать раз, а на белом — в
# полтора. Рядом стоял чёрный «Сброс» с разницей в двадцать один.
print()
print("=== кнопки расстановки отличаются от фона ===")

from data.python import custom_map  # noqa: E402

#: Во сколько раз кнопка должна отличаться от фона по яркости. Число не наше:
#: это порог AA из WCAG для обычного текста. Своё выдумывать нельзя — оно
#: подгонялось бы под те цвета, которые в игре уже стоят.
READABLE = 4.5

#: Столько же для сплошных пятен — корпусов кораблей. Порог другой и тоже не
#: наш: WCAG просит от нетекстовых частей втрое, а не вчетверо с половиной.
SOLID = 3.0


def shade(colour):
    """Относительная яркость по WCAG"""
    parts = []
    for one in colour[:3]:
        one /= 255
        parts.append(one / 12.92 if one <= 0.04045 else ((one + 0.055) / 1.055) ** 2.4)

    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def against(ink, back):
    """Во сколько раз одно ярче другого"""
    light, dark = sorted((shade(ink), shade(back)), reverse=True)

    return (light + 0.05) / (dark + 0.05)


def placing(theme):
    """Расстановка, доведённая до кадра с полным флотом"""
    held, frames = {}, [0]

    def events():
        frames[0] += 1
        if frames[0] > 2:
            raise Done

        return []

    set_events(events, "custom_map")

    class Probe(custom_map.Customization):
        def paint(self):
            held["page"] = self
            super().paint()

    try:
        Probe(canvas, 200, path, theme)
    except (Done, SystemExit):
        pass

    game = held["page"]
    game.build()
    game.shuffle()  # с полным флотом «В бой» жива, а не погашена

    # Кнопка зажигается в отрисовке, а разгорается в move_lit: одного кадра
    # мало — сняли бы её на середине пути от погашенной к живой
    for _ in range(SETTLED):
        canvas.fill((0, 0, 0))
        game.paint()
        game.move_lit(FRAME)

    canvas.fill((0, 0, 0))
    game.paint()

    return game


#: Сколько кадров даём кнопке разгореться и сколько времени в кадре
SETTLED, FRAME = 200, 16

for theme, what in ((True, "светлая"), (False, "тёмная")):
    game = placing(theme)
    back = tuple(canvas.get_at((5, 5))[:3])

    for name, button in (("В бой", game.go), ("Сброс", game.reset)):
        # Рамку берём с самой рамки: середина верхней полосы залита ровным
        # цветом кнопки, без сглаживания, — в отличие от букв
        line = button.rect.top + BUTTON_BORDER // 2
        ink = tuple(canvas.get_at((button.rect.centerx, line))[:3])

        seen = against(ink, back)
        print(f"  {what} тема, «{name}»: {ink} на {back} — разница {seen:.2f}")

        if seen < READABLE:
            problems.append(f"{what} тема, «{name}»: цвет {ink} отличается от "
                            f"фона {back} лишь в {seen:.2f} раза")

    # Корпуса — та же краска, что у кнопки, и лежат они на поле того же
    # фона. Спрос с них мягче: это не буквы, а сплошные пятна в пол-клетки
    ship = max(game.placement.ship_group, key=lambda one: one.length)
    hull = tuple(canvas.get_at(ship.rect.center)[:3])
    seen = against(hull, back)

    print(f"  {what} тема, корпус: {hull} на {back} — разница {seen:.2f}")
    if seen < SOLID:
        problems.append(f"{what} тема, корпус: цвет {hull} отличается от фона "
                        f"{back} лишь в {seen:.2f} раза")

# --- опасная зона и полоса вкладок -----------------------------------------

# Опасная зона набрана красным, и лежала она на общей подложке. Та приглушает
# фотографию вдвое, а светлое её место — бок мины — от красного отличалось по
# яркости лишь в 1.75 раза: предупреждение о необратимом читалось хуже всего
# в игре. Теперь под зоной своя подложка, плотнее общей.
print()
print("=== красное в опасной зоне читается ===")

RED = (255, 0, 0)


def reddish(pixel):
    """Краска надписи или сглаженная кромка буквы — фоном её считать нельзя"""
    return pixel[0] > pixel[1] + 20 and pixel[0] > pixel[2] + 20


page = Settings(canvas, 200, path)
page.build()
canvas.fill((0, 0, 0))
page.paint()

zone = page.danger

# Меряем там, где стоят надписи, а не по всей зоне: у неё скруглённые углы,
# и в них подложки нет по замыслу — как и текста
bands = [pygame.Rect(zone.centerx - 320, zone.y + offset, 640, 24)
         for offset in (page.DANGER_TITLE, *page.DANGER_WARNING)]
bands += [page.recovery_settings.rect, page.new_game.rect]

worst, spot = None, None
for band in bands:
    for x in range(band.left, band.right):
        for y in range(band.top, band.bottom):
            pixel = tuple(canvas.get_at((x, y))[:3])
            if reddish(pixel):
                continue
            if worst is None or against(RED, pixel) < against(RED, worst):
                worst, spot = pixel, (x, y)

print(f"  худший фон под красным {worst} в {spot} — разница {against(RED, worst):.2f}")
if against(RED, worst) < READABLE:
    problems.append(f"опасная зона: красное отличается от фона {worst} лишь в "
                    f"{against(RED, worst):.2f} раза")

# Полоса вкладок лежит на подложке, а под той бывает что угодно: на списке
# достижений это золото кубка, и приглушённое оно остаётся серым в те же
# полтона, что и закрытая вкладка, — она пропадала там начисто.
#
# Смотрим тем же способом, что и надписи выше подложки: кладём под экран
# белое полотно. Осталась под подписью чернота — значит у неё есть тень, и
# на любой фотографии её будет видно.
print()
print("=== вкладки видны и на светлом фоне ===")

#: Во сколько раз самая тёмная точка подписи должна отличаться от фона под
#: ней. Порог для нетекстового — тень не буква, она только окантовка
TABBED = 3.0

for title, make in (("настройки", lambda: Settings(canvas, 200, path)),
                    ("достижения", lambda: Achievements(canvas, 200, path))):
    page = make()
    page.build()
    paint_on(page, (255, 255, 255))

    # Белое полотно под подложкой даёт ровный серый — вот он и фон
    back = tuple(canvas.get_at((page.tabs[-1].right + 20, page.tabs[-1].centery))[:3])

    for index, tab in enumerate(page.tabs):
        room = pygame.Rect(tab.left, tab.top, tab.width, tab.height)
        darkest = None
        for x in range(room.left, room.right):
            for y in range(room.top, room.bottom):
                pixel = tuple(canvas.get_at((x, y))[:3])
                if darkest is None or sum(pixel) < sum(darkest):
                    darkest = pixel

        seen = against(darkest, back)
        print(f"  {title}, вкладка {index}: самое тёмное {darkest} на фоне {back} "
              f"— разница {seen:.2f}")

        if seen < TABBED:
            problems.append(f"{title}, вкладка {index}: на светлом фоне от неё "
                            f"остаётся {darkest} при фоне {back}")

# --- крест на корпусе -------------------------------------------------------

# Плитка попадания бота лежит прямо на корпусе и залита его же цветом, а
# крест на ней должен быть виден. Красный крест и тёмно-зелёный корпус сошлись
# по яркости почти вплотную — отличие в 1.16 раза, то есть крест виден одним
# оттенком, — и на светлой теме он стал белым.
#
# Меряем по самой картинке отметки, а не по цветам из кода: заливка и крест
# ложатся в неё, и подмени кто-нибудь один из них — разница считалась бы по
# тому, что нарисовать забыли.
print()
print("=== крест виден на корпусе ===")

from data.python import play as play_module  # noqa: E402
from data.python.draw import cross_for, green_for, mark_glyph  # noqa: E402

#: Клетка, в которой рисуем отметку для замера: любая, лишь бы не крошечная
MARK_CELL = 50

for theme, what in ((True, "светлая"), (False, "тёмная")):
    battle = play_module.Battle(green_for(theme), cross_for(theme))
    mark = play_module.HitMark(battle, (0, 0), MARK_CELL, 0, 0)

    # Что в отметке чем: заливка занимает больше всего, крест — второе по
    # величине пятно. Полутона сглаживания отсеиваем по числу точек
    tally = {}
    for x in range(mark.image.get_width()):
        for y in range(mark.image.get_height()):
            pixel = mark.image.get_at((x, y))
            if pixel[3] > 200:
                tally[tuple(pixel[:3])] = tally.get(tuple(pixel[:3]), 0) + 1

    seen = sorted(tally.items(), key=lambda one: -one[1])
    fill, cross = seen[0][0], seen[1][0]
    apart = against(cross, fill)

    print(f"  {what} тема: плитка {fill}, крест {cross} — разница {apart:.2f}")
    if apart < SOLID:
        problems.append(f"{what} тема: крест {cross} отличается от плитки "
                        f"{fill} лишь в {apart:.2f} раза")

# --- тень корабля в руке ----------------------------------------------------

# Тень заливает клетки целиком, и жёлтая на белом поле от него почти
# неотличима — 1.45 по яркости. Красить её темнее нельзя: тень граничит с
# корпусом, и чем темнее, тем ближе к нему. Поэтому у тени есть край — тот же
# цвет вполсилы, — и вот его мы и меряем.
print()
print("=== у тени корабля есть видимый край ===")


def aiming(theme):
    """Расстановка с кораблём в руке над пустой водой"""
    held, frame = {}, [0]

    def events():
        frame[0] += 1
        game = held.get("page")
        if game is None:
            return []

        if frame[0] == 3:
            ship = max(game.placement.ship_group, key=lambda one: one.length)
            return [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                       pos=ship.rect.center)]
        if frame[0] == 4:
            cell = game.layout.cell_rect(3, 4)
            return [pygame.event.Event(pygame.MOUSEMOTION, pos=cell.center,
                                       rel=(0, 0), buttons=(1, 0, 0))]
        if frame[0] > 6:
            raise Done

        return []

    set_events(events, "custom_map")

    class Probe(custom_map.Customization):
        def paint(self):
            held["page"] = self
            super().paint()

    try:
        Probe(canvas, 200, path, theme)
    except (Done, SystemExit):
        pass

    return held["page"]


for theme, what in ((True, "светлая"), (False, "тёмная")):
    game = aiming(theme)
    aimed = game.placement.aimed

    if not aimed:
        problems.append(f"{what} тема: корабль не встал над полем — тень мерить негде")
        continue

    room = None
    for column, row in aimed:
        cell = game.layout.cell_rect(column, row)
        room = cell if room is None else room.union(cell)

    back = game.t[0]
    # По краю тени проходит линия сетки поля, и сама по себе она сошла бы за
    # обводку: с одной точкой проверка молчала бы и там, где обводки нет.
    # Поэтому берём пару — ту же точку на клетке без тени. Совпали цвета,
    # значит никакой обводки нет, а есть только сетка.
    #
    # По ширине целимся в середину крайней клетки, а не всей тени: у тени из
    # четырёх клеток середина приходится ровно на линию сетки между
    # клетками, и мерили бы мы её
    # Глубину берём свою, а не из толщины обводки: считай мы её от той же
    # константы, обводка в один пиксель прошла бы проверку — мы бы просто
    # мерили её же саму. Два пикселя — столько край обязан занимать, чтобы
    # его было видно рядом с линией сетки
    deep = 2
    first = game.layout.cell_rect(*min(aimed))
    edge = tuple(canvas.get_at((first.centerx, room.top + deep))[:3])

    plain = game.layout.cell_rect(3, 8)  # клетка вдали от тени и от кораблей
    grid = tuple(canvas.get_at((plain.centerx, plain.top + deep))[:3])

    # Заливку тени ищем по кадру, а не тычем в заранее известную точку:
    # корабль в руке накрывает середину тени, и там оказался бы корпус.
    # Берём самый частый цвет тени, кроме поля и корпуса.
    #
    # Сам край из подсчёта не выбрасываем: выброси мы его — в кадре без
    # обводки вместе с ним пропала бы и заливка, а на её место встал бы
    # какой-нибудь полутон сглаживания, и проверка смолчала бы
    tally = {}
    for x in range(room.left, room.right):
        for y in range(room.top, room.bottom):
            pixel = tuple(canvas.get_at((x, y))[:3])
            if pixel in (back, game.green):
                continue
            tally[pixel] = tally.get(pixel, 0) + 1

    fill = max(tally, key=tally.get) if tally else back

    print(f"  {what} тема: край {edge} на поле {back} — разница "
          f"{against(edge, back):.2f}; сама тень {fill}, край от неё "
          f"отличается в {against(edge, fill):.2f}; на клетке без тени {grid}")

    if against(edge, back) < SOLID:
        problems.append(f"{what} тема: край тени {edge} отличается от поля "
                        f"{back} лишь в {against(edge, back):.2f} раза")
    if against(edge, fill) < 1.5:
        problems.append(f"{what} тема: край тени {edge} не отличается от самой "
                        f"тени {fill} — обводки нет")
    if edge == grid:
        problems.append(f"{what} тема: по краю тени тот же {edge}, что и на "
                        f"клетке без тени, — это сетка поля, а не обводка")

# --- плитка попадания на чужом поле -----------------------------------------

# Плитка была чёрной, и на тёмной теме от неё оставался один крест. Теперь
# она красная, а крест на ней — цвета поля.
print()
print("=== плитка попадания видна на обоих полях ===")

from data.python.draw import hit_mark  # noqa: E402

for field, what in (((255, 255, 255), "светлое"), ((0, 0, 0), "тёмное")):
    glyph = mark_glyph(hit_mark(field), MARK_CELL)

    tally = {}
    for x in range(glyph.get_width()):
        for y in range(glyph.get_height()):
            pixel = glyph.get_at((x, y))
            if pixel[3] > 200:
                tally[tuple(pixel[:3])] = tally.get(tuple(pixel[:3]), 0) + 1

    seen = sorted(tally.items(), key=lambda one: -one[1])
    tile, cross = seen[0][0], seen[1][0]

    print(f"  {what} поле: плитка {tile} — разница с полем {against(tile, field):.2f}, "
          f"крест {cross} на плитке {against(cross, tile):.2f}")

    if against(tile, field) < SOLID:
        problems.append(f"{what} поле: плитка попадания {tile} отличается от "
                        f"него лишь в {against(tile, field):.2f} раза")
    if against(cross, tile) < SOLID:
        problems.append(f"{what} поле: крест {cross} отличается от плитки "
                        f"{tile} лишь в {against(cross, tile):.2f} раза")

sys.exit(report("надписи мимо подложки", problems))
