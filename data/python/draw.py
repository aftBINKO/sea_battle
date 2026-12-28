"""Из чего собираются экраны: подложки, спрайты, вёрстка, игровое поле.

Всё рисуется на холсте в его координатах и про окно ничего не знает.
"""
import math

import pygame

from .assets import load_image, custom_font, fit_size, get_font


#: Подложки: цвет с прозрачностью и скругление углов.
#:
#: Раньше это были картинки mat_*_768.png и mat_*_1080.png — по файлу на
#: каждую высоту экрана. Из-за них размер окна был привязан к двум
#: значениям. Панели одноцветные, так что рисуем их сами и берём любой
#: размер. Цвета и радиусы сняты с исходных картинок.
PANEL_COLOR = (0, 0, 0, 128)
PANEL_RADIUS = 41

#: Кегль сплошного текста: статистика, обучение и титры набраны одним и тем
#: же. Лежит здесь, а не на одном из экранов: разъехаться им нельзя.
TEXT_SIZE = 42

#: Ширина полосы, под которую свёрстаны экраны. Шире холста содержимое не
#: растягиваем, а ставим этой полосой по середине: иначе на сверхшироком
#: экране подложка тянется от края до края, а текст сидит в её углу.
CONTENT_WIDTH = 1366


def panel_band(size):
    """Полоса по середине холста, в которой стоит содержимое экрана.

    Не путать с content_rect: та держит игровое поле в пропорции экрана, а
    эта — подложки и текст в постоянной ширине.
    """
    width = min(size[0], CONTENT_WIDTH)

    return pygame.Rect((size[0] - width) // 2, 0, width, size[1])


def panel_rect(size, top=100):
    """Подложка экрана: одна и та же на всех экранах, где она есть.

    Отступ снизу такой же, как с боков, — полсотни пикселей; сверху обычно
    больше: там стоит название экрана. У экрана завершения названия нет, и
    он просит `top` поменьше.
    """
    band = panel_band(size)

    return pygame.Rect(band.x + 50, top, band.width - 100, size[1] - top - 50)

ROW_RADIUS = 18
ROW_HEIGHT = 150
ROW_COLORS = {
    "0": (51, 51, 51, 255),   # обычная строка достижения
    "1": (0, 85, 0, 255),     # выполненное достижение
}


#: Полоса прокрутки: ширина под холст 768 и 1080. Она же сторона квадратной
#: кнопки со стрелкой — на 768 это 18 пикселей, попасть мышью можно.
SCROLL_WIDTH = (18, 25)

#: Цвета полосы: жёлоб, ползунок, стрелка и стрелка, которой некуда вести
SCROLL_TRACK = (0, 0, 0, 200)
SCROLL_THUMB = (150, 150, 150, 255)

#: Ползунок под указателем: светлее, но не жёлтый. Жёлтым в игре отмечено
#: то, что нажимают, а ползунок тянут — и жёлтая колодка длиной в треть
#: списка на экране кричала бы громче всего остального.
SCROLL_THUMB_LIT = (215, 215, 215, 255)
SCROLL_ARROW = (220, 220, 220)
SCROLL_ARROW_DIM = (90, 90, 90)

#: Галочка полосы прокрутки: размах, длина и перо в долях её клетки —
#: значит, растёт вместе с полосой. Короче и заметно толще большой: на
#: восемнадцати пикселях пропорции большой читаются дужкой — глубины
#: остаётся три пикселя при пере в полтора. Мелкая линия вообще требует пера
#: потолще: это не поблажка, а то, как рисуют значки в малых кеглях. Перо в
#: два пикселя выходило волоском, поэтому здесь три с половиной — примерно
#: тот же вес, что был у сплошного треугольника до неё.
SCROLL_ARROW_SHAPE = (3.0 / 18, 6.6 / 18, 3.5 / 18)


def scroll_width(height):
    """Ширина полосы прокрутки на холсте такой высоты"""
    return tuned(height, *SCROLL_WIDTH)


#: Кнопка-надпись: рамка в три пикселя и подпись её же цветом. Такими же
#: нарисованы картинки, которые виджет заменил, — 250×50, рамка в три
#: пикселя, — только теперь подпись живёт в коде: её видно в исходнике, она
#: подгоняется под ширину кнопки, а гасить и подсвечивать кнопку можно без
#: второй картинки.
BUTTON_HEIGHT = 50
BUTTON_WIDTH = 250

#: Кегль подписи — один на все кнопки игры, от «Применить» до карусели меню.
#: На картинках он был разный: кнопки экранов набирали тридцатым, а ленту
#: карусели — полусотенным, и рядом это бросалось в глаза. Подпись длиннее
#: кнопки всё равно ужимается, так что общий кегль — это верхняя граница.
BUTTON_TEXT = 40
BUTTON_PAD = 20
BUTTON_BORDER = 3

#: Зазор между значком и подписью, когда кнопка носит значок
BUTTON_GAP = 9

#: Сколько остаётся между подписью и рамкой по высоте. Столько же оставляли
#: подписи на ленте карусели: самая высокая занимала 42 пикселя из 50.
BUTTON_INSET = 2

#: Насколько прозрачна погашенная кнопка и насколько густа заливка под мышью
BUTTON_DIM = 70
BUTTON_HOVER = 40

#: Заливка для красных кнопок, стоящих на тёмном. Общая подобрана под
#: подложку экрана, а здесь её не видно: заливка идёт цветом самой кнопки, а
#: красный добавляет яркости меньше всех цветов — под мышью кнопка менялась
#: на двенадцатую долю.
#:
#: Сто пятьдесят, а не девяносто: с девяноста «Сказать спасибо» читалась на
#: ночном фото титров (1.42) и пропадала на дневном — там под ней бирюзовая
#: вода, и красный налив совпал с ней по яркости почти точно (1.02). Со ста
#: пятьюдесятью выходит 1.40 на дневном и 2.27 на ночном.
BUTTON_HOVER_DARK = 150

#: Клетка поля под указателем — и на расстановке, и на поле противника в бою.
#: Серая: видна и на белом поле дневной темы, и на чёрном ночной. Жёлтой она
#: спорила бы с подсветкой кнопок, а поле — не кнопка.
CELL_POINTED = (128, 128, 128)

#: Цвет того, на чём стоит мышь: строка настроек, стрелка, кубик расстановки.
#: Один на всю игру — иначе «под мышью» на каждом экране значило бы своё.
HIGHLIGHT = (255, 210, 0)


#: Крестик в углу экрана: сторона квадрата, кегль буквы и толщина рамки —
#: сняты с картинок x.png и x_black.png, которые он заменил. Их было две
#: только ради тёмной темы, а нарисованному хватает цвета.
CLOSE_SIZE = 50
CLOSE_TEXT = 40
CLOSE_BORDER = 1

#: Подложка под крестиком: он стоит поверх чего угодно — заката, золотого
#: кубка, приборной панели, — и на светлом сливался с фоном, особенно жёлтый
#: под мышью. Кладём под него противоположную по светлоте подложку.
CLOSE_PLATE = 150
CLOSE_RADIUS = 8


def contrast(colour):
    """Чёрное под светлым, белое под тёмным"""
    light = sum(colour[:3]) / 3 > 128

    return (0, 0, 0, CLOSE_PLATE) if light else (255, 255, 255, CLOSE_PLATE)


def close_mark(colour, size=CLOSE_SIZE, plate=None):
    """Крестик: подложка, рамка и буква X её же цветом.

    Подложку можно задать своей. Считанная по цвету, она переключается с
    белой на чёрную разом — по яркости чернил, — и на разгорающемся крестике
    это выглядело вспышкой: сам он переливался, а подложка под ним
    менялась одним кадром.
    """
    mark = pygame.Surface((size, size), pygame.SRCALPHA)

    pygame.draw.rect(mark, plate or contrast(colour), mark.get_rect(),
                     border_radius=CLOSE_RADIUS)
    pygame.draw.rect(mark, colour, mark.get_rect(), CLOSE_BORDER,
                     border_radius=CLOSE_RADIUS)

    letter = get_font(custom_font(1), CLOSE_TEXT).render("X", True, colour)
    mark.blit(letter, letter.get_rect(center=mark.get_rect().center))

    return mark


#: Стрелка-указатель: сторона клетки, в которую она вписана, размах
#: «галочки» и толщина линии — сняты с картинок left_arrow.png,
#: right_arrow.png и down_arrow.png, которые она заменила: чернила там
#: 10×36 при клетке 50, и вниз смотрит та же галочка, положенная набок.
#:
#: Размах — это осевая линия, а не чернила: перо в четыре пикселя дорисует
#: по два с каждой стороны. Первым замером сюда попали размеры чернил, и
#: галочка вышла вдвое шире в развороте, то есть заметно тупее прежней.
ARROW_SIZE = 50
ARROW_REACH = (3, 17)
ARROW_WIDTH = 4

#: Те же пропорции в долях клетки — в них и рисуется галочка любого размера
ARROW_SHAPE = (ARROW_REACH[0] / ARROW_SIZE, ARROW_REACH[1] / ARROW_SIZE,
               ARROW_WIDTH / ARROW_SIZE)

#: Во сколько раз крупнее галочка рисуется перед сжатием. pygame.draw кладёт
#: линию по пикселям, без сглаживания, и наклонные края выходили ступеньками;
#: сжатие с усреднением возвращает им мягкость, которая была у картинок.
ARROW_SCALE = 4

#: Насколько обводка шире самой галочки. Белая стрелка тонет в светлом фоне —
#: над закатом в меню, над дневным морем — ровно так же, как тонул крестик,
#: пока ему не подложили подложку. Обводка берётся из contrast, поэтому под
#: жёлтой подсветкой она такая же тёмная, как под белым.
ARROW_EDGE = 3

#: Сердце на кнопке «Сказать спасибо»: рамка, в которую оно вписано. Снята с
#: картинки thank.png, которую сердце заменило.
HEART_SIZE = (28, 26)

#: Во сколько раз крупнее сердце рисуется перед сжатием и насколько лист
#: размывается перед ним. Размытие в четыре пикселя на укрупнённом листе —
#: это треть пикселя на готовом значке: ровно столько же полупрозрачных точек
#: по краю, сколько было у картинки. Без него край выходит резче, чем у неё:
#: её уменьшали из крупного оригинала, и она мягкая.
HEART_SCALE = 12
HEART_SOFT = 4

#: На сколько отрезков делить контур. Сердце ведётся одной кривой, а не
#: складывается из кругов и острия: у склейки контур не был выпуклым — доля
#: успевала сузиться прежде, чем его подхватывало плечо, и с обоих боков
#: оставалась ступенька, из-за которой значок читался рваным.
HEART_STEPS = 360


def heart_curve(step):
    """Точка контура сердца: та самая кривая из учебника"""
    turn = 2 * math.pi * step / HEART_STEPS

    return (16 * math.sin(turn) ** 3,
            -(13 * math.cos(turn) - 5 * math.cos(2 * turn)
              - 2 * math.cos(3 * turn) - math.cos(4 * turn)))


#: Границы кривой: по ним она и вписывается в рамку любого размера
HEART_BOUNDS = [(min(values), max(values)) for values in
                zip(*(heart_curve(step) for step in range(HEART_STEPS)))]

#: Кубик на расстановке: сторона клетки, поле от её края до рамки, скругление
#: рамки, её толщина, радиус точки и на сколько точки разнесены от середины.
#: Сняты с картинки shuffle.png, которую кубик заменил: там рамка 44×44 со
#: скруглением 7 и пером 4, а точек пять — по углам и в середине.
DIE_SIZE = 50
DIE_INSET = 3
DIE_RADIUS = 10
DIE_BORDER = 4
DIE_PIP = 4
DIE_SPREAD = 9

#: Укрупнение перед сжатием — то же, что у сердца: у кубика круглые точки и
#: скруглённые углы. А размытия нужно вдвое меньше: кромки у него куда
#: больше — рамка о двух сторонах да пять кружков, — и от четырёх пикселей
#: полупрозрачных точек выходило втрое против картинки.
DIE_SCALE = HEART_SCALE
DIE_SOFT = 2

#: Отметка попадания: плитка с косым крестом. Снята с картинок popal.png и
#: bot_popal.png, которые её заменили: клетка 100×100.
#:
#: Плитка у обеих отметок в клетку целиком, а крест на ней — с полем. Так
#: рисовалась своя отметка, и её крест выходил заметно меньше чужого: та шла
#: крестом от угла до угла. Рядом на одном экране два креста разного размера
#: читались как разные знаки.
#:
#: Поле и перо считаны со своей отметки на обычной клетке: у неё крест
#: занимал 30 пикселей из 45 пером в 5. Прежде поле задавалось в пикселях —
#: плитка была на 11 меньше клетки, — и на крупной клетке отметка выходила
#: непропорционально мелкой; теперь всё считается долями.
MARK_SIZE = 100
MARK_WIDTH = 11
MARK_INSET = 16

#: Красный отметок. Им крестят свой подбитый корпус на тёмной теме и им же
#: залита плитка попадания на чужом поле.
MARK_RED = (236, 28, 36)


#: Зелёный игры: корпуса кораблей, «В бой», «Все на месте» и плитка попадания
#: бота. Чистый зелёный снят с картинок, которые всё это заменили, и на
#: тёмной теме он хорош — от чёрного фона он отличается по яркости в
#: пятнадцать раз. На белом же он от фона почти неотличим: разница в полтора
#: раза, тогда как чёрная надпись рядом отличается в двадцать один.
#:
#: Для светлой темы берём тот же зелёный потемнее: он читается впятеро лучше
#: исходного и остаётся явно зелёным.
GREEN_ON_DARK = (0, 255, 0)
GREEN_ON_LIGHT = (0, 128, 0)


#: Чем крестят корпус на светлой теме. Красный крест лежит на корпусе, и с
#: тёмно-зелёным они сошлись по яркости почти вплотную — отличие в 1.16
#: раза, то есть виден он одним оттенком. Белый на том же корпусе отличается
#: в 5.14. На тёмной теме менять нечего: там корпус яркий, и красный крест
#: читается на нём втрое.
CROSS_ON_LIGHT = (255, 255, 255)


def green_for(light):
    """Зелёный под эту тему; light — светлая ли она"""
    return GREEN_ON_LIGHT if light else GREEN_ON_DARK


def cross_for(light):
    """Чем крестить корпус под эту тему: он же и лежит на корпусе"""
    return CROSS_ON_LIGHT if light else MARK_RED


def hit_mark(field):
    """Плитка попадания на чужом поле: красная, крест цвета поля.

    Плитка была чёрной, и на тёмной теме от неё оставался один крест: чёрное
    на чёрном не видно вовсе. Белой её не сделать — на том же поле белая
    плитка со штриховкой означает промах, и попадание сравнялось бы с ним по
    весу. Красная не спорит ни с чем: на белом поле она отличается от него в
    4.41 раза, на чёрном — в 4.76, и крест цвета поля виден на ней так же.
    """
    return MARK_RED, field

#: Укрупнение перед сжатием: крест идёт по диагонали, а pygame.draw кладёт
#: линию по пикселям
MARK_SCALE = 4


def mark_glyph(colours, size=MARK_SIZE, inset=0):
    """Плитка отметки: заливка и косой крест поверх неё.

    Рисуется сразу в размер клетки, а не растягивается из картинки в сотню
    пикселей: клетка на поле — это тридцать-сорок пикселей, и картинку под
    неё пересэмплировали вниз при каждой пересборке доски.
    """
    key = (tuple(colours[0]), tuple(colours[1]), size, inset)
    if key not in _mark_glyphs:
        stretch = size * MARK_SCALE / MARK_SIZE
        side = round(size * MARK_SCALE)

        sheet = pygame.Surface((side, side), pygame.SRCALPHA)
        sheet.fill(colours[0])

        # Торцы у креста прямые — такие же, как на картинке: круглые давали
        # шарики на концах, каких там нет
        edge = inset * stretch
        far = side - 1 - edge

        for line in (((edge, edge), (far, far)), ((edge, far), (far, edge))):
            pygame.draw.line(sheet, colours[1], *line, round(MARK_WIDTH * stretch))

        _mark_glyphs[key] = pygame.transform.smoothscale(sheet, (size, size))

    return _mark_glyphs[key]


#: Готовые значки по цвету, стороне и размеру: их всего несколько, а
#: пересобирать их каждый кадр — это сжатие вчетверо на каждый
_arrow_glyphs = {}

#: Сколько значков стрелок держим. Подсветка гоняет стрелку через полсотни
#: оттенков, и каждый оседал бы в кэше навсегда. Собрать её заново — сотые
#: доли миллисекунды, так что чистить не жалко.
ARROW_CACHE = 200
_mark_glyphs = {}
_heart_glyphs = {}
_die_glyphs = {}


def die_glyph(colour, size=DIE_SIZE):
    """Игральный кубик: скруглённая рамка и пять точек.

    Собираем его белым, а цвет даём умножением. Рисуется он в двенадцать раз
    крупнее и сжимается с усреднением — это два десятка миллисекунд, и
    подсветка, гоняющая кубик через полсотни оттенков, тратила бы их на
    каждый кадр: кадр стоил под тридцать миллисекунд вместо трёх. Тем же
    умножением кубик доставался тёмной теме и до всякой подсветки.
    """
    if size not in _die_glyphs:
        white = (255, 255, 255)
        stretch = size * DIE_SCALE / DIE_SIZE
        side = round(size * DIE_SCALE)
        sheet = pygame.Surface((side, side), pygame.SRCALPHA)

        inset = DIE_INSET * stretch
        pygame.draw.rect(sheet, white,
                         (inset, inset, side - 2 * inset, side - 2 * inset),
                         round(DIE_BORDER * stretch),
                         border_radius=round(DIE_RADIUS * stretch))

        # Пятёрка: четыре точки по углам и одна в середине
        middle, spread = side / 2, DIE_SPREAD * stretch
        for x, y in ((-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)):
            pygame.draw.circle(sheet, white,
                               (middle + x * spread, middle + y * spread),
                               DIE_PIP * stretch)

        if DIE_SOFT:
            sheet = pygame.transform.gaussian_blur(sheet, DIE_SOFT)

        _die_glyphs[size] = pygame.transform.smoothscale(sheet, (size, size))

    return tinted(_die_glyphs[size], colour)


def heart_glyph(colour, size=HEART_SIZE):
    """Сердце: две доли и остриё, с мягкими краями"""
    key = (tuple(colour), size)
    if key not in _heart_glyphs:
        width, height = (side * HEART_SCALE for side in size)
        sheet = pygame.Surface((width, height), pygame.SRCALPHA)

        (left, right), (top, bottom) = HEART_BOUNDS
        stretch = ((width - 1) / (right - left), (height - 1) / (bottom - top))

        pygame.draw.polygon(sheet, colour, [
            ((x - left) * stretch[0], (y - top) * stretch[1])
            for x, y in (heart_curve(step) for step in range(HEART_STEPS))])

        if HEART_SOFT:  # с нулевым радиусом gaussian_blur отдаёт пустой лист
            sheet = pygame.transform.gaussian_blur(sheet, HEART_SOFT)

        _heart_glyphs[key] = pygame.transform.smoothscale(sheet, size)

    return _heart_glyphs[key]


#: Стрелка «скачать» — над лотком, в долях своей клетки: стержень, остриё и
#: лоток с бортиками. Рисуется крупно и сжимается, как сердце: края мягкие
DOWNLOAD_PARTS = {
    "shaft": (0.41, 0.04, 0.18, 0.44),
    "head": ((0.16, 0.40), (0.84, 0.40), (0.50, 0.74)),
    "tray": ((0.06, 0.84, 0.88, 0.12), (0.06, 0.62, 0.13, 0.34), (0.81, 0.62, 0.13, 0.34)),
}
_download_glyphs = {}


def download_glyph(colour, size=HEART_SIZE[0]):
    """Стрелка вниз над лотком — «скачать». Для кнопки и значка новой версии"""
    key = (tuple(colour), size)
    if key not in _download_glyphs:
        side = size * HEART_SCALE
        sheet = pygame.Surface((side, side), pygame.SRCALPHA)

        x, y, width, height = DOWNLOAD_PARTS["shaft"]
        pygame.draw.rect(sheet, colour, (x * side, y * side, width * side, height * side))
        pygame.draw.polygon(sheet, colour, [(px * side, py * side)
                                            for px, py in DOWNLOAD_PARTS["head"]])
        for x, y, width, height in DOWNLOAD_PARTS["tray"]:
            pygame.draw.rect(sheet, colour, (x * side, y * side, width * side, height * side))

        _download_glyphs[key] = pygame.transform.smoothscale(sheet, (size, size))

    return _download_glyphs[key]


def arrow_glyph(direction, colour, vertical=False, size=ARROW_SIZE, edge=ARROW_EDGE,
                shape=None):
    """Галочка с обводкой и мягкими краями — остриём в сторону direction.

    ``size`` — сторона клетки, в которую она вписана. ``edge`` зануляют там,
    где фон и без обводки тёмный. ``shape`` — свои размах, длина и перо в
    долях клетки; без него берутся пропорции большой галочки.
    """
    key = (direction, tuple(colour), vertical, size, edge, shape)
    if key not in _arrow_glyphs:
        stretch = size * ARROW_SCALE
        reach, span, width = (part * stretch for part in shape or ARROW_SHAPE)

        side = round(stretch)
        middle = side // 2

        tip = middle + round(reach) * direction
        back = middle - round(reach) * direction
        span = round(span)

        points = [(back, middle - span), (tip, middle), (back, middle + span)]
        if vertical:
            points = [(y, x) for x, y in points]

        sheet = pygame.Surface((side, side), pygame.SRCALPHA)
        pens = [(width, colour)]
        if edge:
            pens.insert(0, (width + edge / ARROW_SIZE * stretch, contrast(colour)))

        for pen, ink in pens:
            pygame.draw.lines(sheet, ink, False, points, max(1, round(pen)))

        if len(_arrow_glyphs) >= ARROW_CACHE:
            _arrow_glyphs.clear()

        _arrow_glyphs[key] = pygame.transform.smoothscale(sheet, (size, size))

    return _arrow_glyphs[key]


def draw_arrow(surface, rect, direction, colour, vertical=False, edge=ARROW_EDGE,
               shape=None):
    """Стрелка-галочка по середине клетки, в размер этой клетки.

    Остриём влево при -1 и вправо при 1; с ``vertical`` — вверх и вниз.
    """
    glyph = arrow_glyph(direction, colour, vertical, min(rect.size), edge, shape)
    surface.blit(glyph, glyph.get_rect(center=rect.center))


def tinted(image, colour):
    """Та же картинка в другом цвете.

    Годится для белых значков: умножение красит их целиком и не трогает
    прозрачные края. Так подсвечиваются стрелки настроек и так же кубик
    расстановки достаётся тёмной теме — вместо второго файла.
    """
    image = image.copy()
    image.fill(colour, special_flags=pygame.BLEND_RGBA_MULT)

    return image


class Button:
    """Кнопка с подписью: сама себя меряет, рисует и ловит попадание мыши.

    Ширину можно задать — тогда подпись подбирается под неё, как было у
    картинок в 250 пикселей. Не задать — кнопка вырастет по подписи.
    """

    def __init__(self, caption, colour=(255, 255, 255), width=BUTTON_WIDTH,
                 height=BUTTON_HEIGHT, size=BUTTON_TEXT, face=1, icon=None,
                 text=None, shadow=False, hover=BUTTON_HOVER):
        self.caption = caption
        self.colour = colour

        #: Насколько густа заливка под мышью в полную силу. Обычно общая, но
        #: кнопка может попросить гуще: густота подобрана под подложку
        #: экрана, а кнопки опасной зоны стоят на своей, куда более тёмной, —
        #: на ней общий налив почти не читается
        self.hover_fill = hover

        #: Класть ли под подпись тень. По требованию, а не всегда: почти все
        #: кнопки игры стоят на подложке, и там тень ни к чему. Просит её
        #: карусель меню — её кнопки лежат прямо на фотографии.
        self.shadow = shadow

        #: Цвет подписи, если он не тот же, что у рамки. Такая кнопка в игре
        #: одна — «Сказать спасибо»: рамка и сердце красные, подпись белая.
        self.text = colour if text is None else text

        #: Значок слева от подписи; вместе они стоят по середине кнопки
        self.icon = icon
        taken = 0 if icon is None else icon.get_width() + BUTTON_GAP

        #: Каким шрифтом и каким кеглем набирать: их же берёт resize
        self.face, self.size = face, size

        if width is None:
            self.font = get_font(custom_font(face), size)
            width = max(BUTTON_WIDTH,
                        self.font.size(caption)[0] + taken + BUTTON_PAD * 2)
        else:
            # Подпись длиннее кнопки иначе вылезла бы за рамку
            self.font = self.fitted(caption, face, size, width - taken, height)

        self.rect = pygame.Rect(0, 0, width, height)

        #: Нажимается ли кнопка сейчас и стоит ли на ней мышь
        self._active = True
        self.hover = False

        #: Насколько кнопка зажжена: единица — живая, ноль — погашена.
        #: Гаснет и загорается тем же переездом, что и заливка под мышью
        self.awake = Glide(1)

        #: Рисовали ли её хоть раз. Первое «погасить» приходит до первой
        #: отрисовки — экран сам решает, живая кнопка или нет, — и загораться
        #: ей неоткуда: она такой и открылась
        self.shown = False

        #: Насколько густа заливка под мышью: от нуля до единицы. Кнопка
        #: наливается и пустеет тем же переездом, каким разгораются
        #: вкладки и стрелки, — иначе она одна на экране мигала бы
        self.lit = Glide(0)

    @property
    def active(self):
        """Нажимается ли кнопка. Гаснет она не разом, а переездом.

        Само нажатие при этом переключается сразу: погашенная не сработает
        уже в том кадре, в котором погасла, — едет только рисунок.
        """
        return self._active

    @active.setter
    def active(self, alive):
        alive = bool(alive)
        if alive == self._active:
            return

        self._active = alive

        # До первой отрисовки переезжать неоткуда: кнопка такой и открылась
        if not self.shown:
            self.awake.snap(1 if alive else 0)

    @staticmethod
    def fitted(caption, face, size, width, height):
        """Шрифт, которым подпись влезает в кнопку — и в ширину, и в высоту.

        По ширине подбирает fit_size, а высоту приходится мерить самим: в
        кнопку 250×50 подпись кеглем 56 входит по ширине, но «НАСТРОЙКИ»
        поднимают краткую над «Й» и вылезают за рамку сверху и снизу. Раньше
        этого не случалось: кнопки набирали кеглем 30 при высоте 50.
        """
        path = custom_font(face)
        size = fit_size(caption, path, size, width - BUTTON_PAD * 2, minimum=12)
        room = height - 2 * BUTTON_BORDER - BUTTON_INSET

        while size > 12 and get_font(path, size).render(
                caption, True, (255, 255, 255)).get_bounding_rect().height > room:
            size -= 1

        return get_font(path, size)

    def place(self, x, y):
        """Поставить кнопку левым верхним углом сюда"""
        self.rect.topleft = (x, y)

    def resize(self, width, height=None):
        """Перемерить кнопку под новую ширину: подпись идёт следом.

        Нужна там, где место под кнопку зависит от размера окна: в опасной
        зоне на узком холсте пара кнопок иначе не помещается рядом.
        """
        self.rect.size = (width, height or self.rect.height)
        taken = 0 if self.icon is None else self.icon.get_width() + BUTTON_GAP
        self.font = self.fitted(self.caption, self.face, self.size,
                                self.rect.width - taken, self.rect.height)

    def hit(self, position):
        """Попадает ли клик в кнопку; погашенная не нажимается"""
        return self.active and bool(self.rect.collidepoint(position))

    def track(self, position):
        """Запомнить, стоит ли на кнопке мышь"""
        self.hover = self.active and bool(self.rect.collidepoint(position))

    def move(self, passed):
        """Налить заливку и разжечь кнопку за это время — раз в кадр"""
        self.lit.step(1 if self.hover else 0, passed)
        self.awake.step(1 if self._active else 0, passed)

    def paint(self, surface):
        """Рамка, подпись и — под мышью — лёгкая заливка"""
        self.shown = True
        face = pygame.Surface(self.rect.size, pygame.SRCALPHA)

        # Заливка ложится прямо на экран, а не в лист с подписью. В листе
        # она оказывалась под тенью, а тень — чернила поверх неё: смешиваясь,
        # они брали цвет заливки в полную силу, сколько бы её ни было, и
        # ореол вокруг подписи держался, пока заливка уходила.
        filling = round(self.hover_fill * self.lit.at)
        if filling:
            plate = pygame.Surface(self.rect.size, pygame.SRCALPHA)
            plate.fill((*self.colour, filling))
            surface.blit(plate, self.rect)

        pygame.draw.rect(face, self.colour, face.get_rect(), BUTTON_BORDER)

        # Место считаем по самой подписи, а не по готовой картинке: с тенью
        # та шире и выше на смещение, и по её середине подпись съехала бы
        # вверх и влево
        spot = pygame.Rect((0, 0), self.font.size(self.caption))
        spot.center = face.get_rect().center

        # Значок и подпись стоят рядом, а по середине кнопки — вместе
        if self.icon is not None:
            spot.x += (self.icon.get_width() + BUTTON_GAP) // 2
            face.blit(self.icon, self.icon.get_rect(
                midright=(spot.x - BUTTON_GAP, face.get_rect().centery)))

        blit_text(face, self.font, self.caption, spot.topleft, self.text,
                  shadow=self.shadow)

        # Погашенная кнопка бледнее живой, а на переезде — между ними
        if self.awake.at < 1:
            face.set_alpha(round(BUTTON_DIM + (255 - BUTTON_DIM) * self.awake.at))

        surface.blit(face, self.rect)


#: Готовые строки, разогнанные по ширине. Слова в такой строке рисуются
#: порознь, а рисуется она каждый кадр: в задании их два десятка по восемь
#: слов. Кэш тот же по устройству, что у теней, и ключ такой же полный —
#: шрифт, строка, ширина и цвет.
#: До какой доли своей ширины позволено сжать пробел, чтобы забрать в строку
#: ещё одно слово. Перенос без этого набивает строку жадно: не влезло —
#: переносим, — и когда следующее слово длинное, в конце остаётся дыра, а
#: выключка растягивает её на все пробелы строки. На узкой колонке задания
#: пробел раздувался впятеро.
#:
#: Шесть десятых: сжатый до них пробел ещё читается пробелом, а строка
#: забирает слово вместо того, чтобы гнать его на следующую.
TIGHT_SPACE = 0.6

#: Во сколько раз пробел может стать шире натурального. Дальше строка не
#: разгоняется, а кончается раньше правого края.
#:
#: Два с половиной: на 500 пикселях колонки это пятнадцать пикселей вместо
#: шести. Такие строки редки — на самой узкой колонке их одна из десяти, на
#: широкой ни одной, — а без потолка попадались и в девять пробелов.
LOOSE_SPACE = 2.5


def line_fits(font, words, word, limit):
    """Влезет ли ещё одно слово в строку, если поджать пробелы.

    Меряем не по натуральной ширине строки, а по тому, останется ли на
    каждый пробел хотя бы TIGHT_SPACE его собственной ширины.
    """
    ink = sum(font.size(item)[0] for item in words) + font.size(word)[0]
    if not words:
        return ink <= limit

    return (limit - ink) / len(words) >= font.size(" ")[0] * TIGHT_SPACE


_justified = {}
JUSTIFY_CACHE = 400


def justified(font, line, limit, color):
    """Строка, разогнанная пробелами на всю ширину, — одной поверхностью.

    Слова ставятся так, чтобы последнее кончилось ровно на `limit`. Остаток
    от деления раздаём по пикселю первым зазорам: без этого строка
    недотягивала бы до края на пару пикселей, и правый край снова оказался бы
    рваным — только чуть менее заметно.

    Строку из одного слова и строку, которая и так шире отведённого, отдаём
    как есть: разгонять там нечего, а во втором случае зазор вышел бы
    отрицательным и слова наехали бы друг на друга.

    Слова ставим по нижнему краю, а не по верхнему. Картинку слова pygame
    наращивает кверху под букву, которая лезет выше прочих — «й» с дужкой,
    «ё» с точками, заглавную, — и линия письма в ней оказывается тем ниже,
    чем выше самая высокая буква. Поставленные по верху, слова с такими
    буквами съезжали вниз на пару пикселей: в «высокотехнологичный протез»
    это было видно простым глазом. Заодно строка перестала обрезаться снизу:
    высоты шрифта на такую картинку не хватает.
    """
    key = (font, line, limit, color)
    if key in _justified:
        return _justified[key]

    words = line.split()
    ink = sum(font.size(word)[0] for word in words)

    if len(words) < 2 or ink >= limit:
        sheet = font.render(line, True, color)
    else:
        pictures = [font.render(word, True, color) for word in words]
        height = max(font.get_height(), *(one.get_height() for one in pictures))

        sheet = pygame.Surface((limit, height), pygame.SRCALPHA)
        space, extra = divmod(limit - ink, len(words) - 1)

        # Шире этого пробелы не разгоняем. Строку, из которой длинное слово
        # уехало на следующую, иначе разносит на полколонки: слова плывут
        # порознь, и глаз читает это как сбитую строку — особенно рядом с
        # длинным словом, которое как раз и не влезло. Такая строка кончается
        # раньше края: рваный правый край на одной строке спокойнее, чем дыры
        # между словами на ней же.
        widest = round(font.size(" ")[0] * LOOSE_SPACE)
        if space > widest:
            space, extra = widest, 0

        x = 0
        for index, (word, picture) in enumerate(zip(words, pictures)):
            sheet.blit(picture, (x, height - picture.get_height()))
            x += font.size(word)[0] + space + (1 if index < extra else 0)

    if len(_justified) >= JUSTIFY_CACHE:
        _justified.clear()
    _justified[key] = sheet

    return sheet


class Glow:
    """Подсветка, которая разгорается и гаснет, а не переключается разом.

    Держит долю подсветки на каждое место: единица — под мышью, ноль — нет,
    между ними — сколько она успела разгореться. Доли ведёт тот же переезд,
    что и списки, поэтому скорость у всего в игре одна.

    Погасшие места забываем: мест этих на экране десятки — стрелки у каждой
    строки настроек, вкладки, галочки полосы, — и держать нули у всех незачем.
    """

    def __init__(self):
        self.shares = {}

    def step(self, lit, passed):
        """`lit` — что сейчас под мышью; подвинуть доли за это время"""
        for key in set(self.shares) | set(lit):
            glide = self.shares.setdefault(key, Glide(0))

            if not glide.step(1 if key in lit else 0, passed) and key not in lit:
                del self.shares[key]

    def share(self, key):
        """Насколько разгорелось это место: от нуля до единицы"""
        return self.shares[key].at if key in self.shares else 0.0

    def colour(self, key, base, lit=HIGHLIGHT):
        """Цвет места: от своего к цвету подсветки — насколько разгорелось"""
        share = self.share(key)

        return tuple(round(was + (up - was) * share) for was, up in zip(base, lit))


def wrap_paragraphs(paragraphs, font, limit, index=0):
    """Абзацы — в строки по ширине: сами строки, номера первых слов и
    отметки «на этой строке абзац кончился».

    Номер слова нужен прокрутке: другая ширина разложит текст иначе, и
    строка с тем же номером окажется совсем в другом месте рассказа, а
    слово — там же. Отметка нужна выключке: последнюю строку абзаца по
    ширине не разгоняют.

    Пустой абзац даёт пустую строку — ею абзацы и разделяются.
    """
    rows, starts, tails = [], [], []

    for paragraph in paragraphs:
        words = paragraph.split()
        if not words:
            rows.append("")
            starts.append(index)
            tails.append(True)
            continue

        taken, start = [], index
        for word in words:
            # Слово, которое почти помещается, забираем в строку и поджимаем
            # пробелы: иначе в конце остаётся дыра, а выключка растягивает
            # её на все пробелы строки
            if taken and not line_fits(font, taken, word, limit):
                rows.append(" ".join(taken) + " ")
                starts.append(start)
                tails.append(False)
                taken, start = [], index

            taken, index = taken + [word], index + 1

        rows.append(" ".join(taken) + " ")
        starts.append(start)
        tails.append(True)

    return rows, starts, tails


def laid_out(font, line, limit, color, tail):
    """Строка так, как она ложится в колонку.

    Последнюю строку абзаца по ширине не разгоняют — но и вылезать за
    колонку ей нельзя, а вылезти она может: перенос забирает слово, которое
    помещается лишь на поджатых пробелах, и последней строке это достаётся
    наравне с прочими. Такую всё же прогоняем через выключку: там, где
    пробелы поджимаются, она не растягивается, а именно сжимается до
    колонки.
    """
    if tail and font.size(line)[0] <= limit:
        return font.render(line, True, color)

    return justified(font, line, limit, color)


#: За сколько секунд прокрутка проходит примерно две трети пути до новой
#: строки. Не время переезда целиком: движение затухающее, и остаток всё
#: время убывает — так у него нет ни рывка в начале, ни удара в конце.
#:
#: Восемь сотых: за четыре кадра при шестидесяти в секунду список почти
#: доезжает. Дольше — и быстрая прокрутка колесом превращается в плавание,
#: короче — и глазу не за что зацепиться.
GLIDE_TIME = 0.08

#: Ближе этой доли строки считаем, что доехали, и встаём ровно. Затухающее
#: движение само по себе не кончается никогда, а незакрытый остаток означал
#: бы вечную перерисовку экрана.
GLIDE_SNAP = 0.01


#: Двигать ли то, что движется само: переезды списков и текста, подсветку,
#: заливку кнопок, флот на расстановке и опыт на завершении. Выключенные, они
#: встают на место сразу — тем же кадром, каким вставали и раньше, до всех
#: анимаций. Плавное движение части людей мешает физически, поэтому такой
#: выключатель есть и в системах, и в вебе (prefers-reduced-motion).
#:
#: Держим на модуле, а не спрашиваем настройку: её читают из файла, а
#: переезды считаются в каждом кадре у каждого списка.
MOTION = True


def set_motion(on):
    """Включить или выключить плавные движения — на всю игру разом"""
    global MOTION

    MOTION = bool(on)


def moving():
    """Двигать ли то, что движется само.

    Спрашивают вызовом, а не ввозят само число: ввезённое осталось бы с
    тем значением, какое было при загрузке модуля.
    """
    return MOTION


class Glide:
    """Место, которое показывают, — оно догоняет то, которое выбрано.

    Прокрутка остаётся целой: строка выбрана — значит выбрана, и клики,
    клавиши и проверки имеют дело с ней. Дробным едет только рисунок.
    """

    def __init__(self, at=0):
        #: Показываемое место, в строках, дробное
        self.at = float(at)

    def snap(self, row):
        """Встать на строку сразу — без переезда"""
        self.at = float(row)

    def step(self, row, passed):
        """Подвинуться к строке за прошедшие миллисекунды.

        Шаг считается от времени, а не от числа кадров: иначе при ста
        двадцати кадрах список долетал бы вчетверо быстрее, чем при
        тридцати, — на этом уже обжигались стрелка меню и плашка награды.
        """
        # Без анимаций доезжаем сразу: одно место решает это за всю игру,
        # и незачем спрашивать настройку у каждого списка отдельно
        if not MOTION or abs(row - self.at) < GLIDE_SNAP:
            self.at = float(row)
            return False

        # Затухание: за GLIDE_TIME остаётся 1/e пути, и от частоты кадров
        # результат не зависит — сколько бы их ни было за это время
        self.at += (row - self.at) * (1 - math.exp(-passed / 1000 / GLIDE_TIME))

        return True


class TextScroll:
    """Текст, разложенный по строкам, и место, на котором стоит читатель.

    Место запоминается словом, а не строкой: другая ширина разложит текст
    иначе, и та же третья строка окажется совсем в другом месте рассказа.
    """

    def __init__(self):
        #: Строки и номер слова, с которого каждая начинается
        self.lines, self.starts = [], []

        #: Для каждой строки: последняя ли она в своём абзаце. Такую не
        #: разгоняют по ширине — в ней остаётся сколько осталось, и
        #: растянутый хвост из трёх слов во всю колонку выглядел бы поломкой.
        self.tails = []

        #: Первая видимая строка, слово, по которому её ищут, и сколько
        #: строк помещается на экране
        self.row = self.anchor = 0
        self.visible = 1

        #: Показываемое место: догоняет self.row, пока тот стоит целым.
        #: Едет только рисунок — прокрутка, клавиши и проверки имеют дело
        #: с самой строкой.
        self.glide = Glide()

    def wrap(self, paragraphs, font, limit):
        """Разложить абзацы по строкам, влезающим в эту ширину.

        Пустой абзац даёт пустую строку: ею и разделяются остальные.
        """
        self.lines, self.starts, self.tails = wrap_paragraphs(paragraphs, font, limit)

        # Другая ширина разложит текст иначе, и та же строка окажется в
        # другом месте: доезжать туда плавно не от чего
        self.glide.snap(self.row)

    def fit(self, visible):
        """Сколько строк помещается на экране — от этого зависит прокрутка"""
        self.visible = max(1, visible)

    def last(self):
        """Строка, дальше которой начинать показ незачем"""
        return max(0, len(self.lines) - self.visible)

    def move(self, passed):
        """Подвинуть показываемое место к выбранной строке за это время"""
        self.glide.step(self.row, passed)

    def show_row(self, row):
        """Поставить эту строку первой видимой, не выходя за края текста"""
        self.row = min(max(row, 0), self.last())
        self.anchor = self.starts[self.row] if self.starts else 0

    def scroll_to(self, word):
        """Показать строку, в которую попало это слово.

        Слово запоминаем как есть, а не пересчитываем из начала найденной
        строки: строка почти всегда начинается раньше, и от пересчёта
        прокрутка отползала бы к началу с каждым изменением размера.
        """
        row = 0
        while row + 1 < len(self.starts) and self.starts[row + 1] <= word:
            row += 1

        self.show_row(row)
        self.anchor = word

    def first(self):
        """Строка, с которой начинается рисунок, — целая часть переезда"""
        return int(self.glide.at)

    def shift(self):
        """Насколько строку сдвинуть вверх: недоеханная доля, от 0 до 1"""
        return self.glide.at - self.first()

    def shown(self):
        """Видимые строки — их и рисуют.

        На переезде берём на строку больше: сверху и снизу видно по половине,
        и без запаса нижняя половина оказалась бы пустой.
        """
        return self.lines[self.first():self.first() + self.visible + 1]

    def shown_tails(self):
        """Для каждой видимой строки: последняя ли она в абзаце"""
        return self.tails[self.first():self.first() + self.visible + 1]


#: Клавиши прокрутки, общие для всех списков игры: обучения, титров, списка
#: достижений и текста задания. Строкой шага не обойтись — в списке
#: достижений тридцать семь карточек, и по одной это тридцать семь нажатий.
SCROLL_PAGE = (pygame.K_PAGEUP, pygame.K_PAGEDOWN)
SCROLL_EDGE = (pygame.K_HOME, pygame.K_END)
SCROLL_LINE = (pygame.K_UP, pygame.K_DOWN)


def scrolled_row(key, row, bar, last=None):
    """Куда встать по клавише прокрутки; None — клавиша не про неё.

    Само место не двигает и за края не следит: экран передаёт ответ своему
    step, а тот прижимает строку к краям списка и щёлкает, если сдвинулись.

    ``last`` — докуда можно дойти. По умолчанию это последняя строка, с
    которой ещё показывают список; там, где ходит курсор по карточкам, он
    доходит до самой последней.
    """
    if last is None:
        last = bar.last()

    if key in SCROLL_LINE:
        return row + (1 if key == pygame.K_DOWN else -1)

    if key in SCROLL_PAGE:
        # Страница — это то, что видно разом, кроме одной строки: она
        # остаётся на экране и служит глазу зацепкой
        page = max(1, bar.visible - 1)

        return row + (page if key == pygame.K_PAGEDOWN else -page)

    if key in SCROLL_EDGE:
        return 0 if key == pygame.K_HOME else last

    return None


class Scrollbar:
    """Полоса прокрутки списка: жёлоб, ползунок и две стрелки.

    Своего положения не хранит: экран говорит ей, где он стоит, а она
    отвечает, куда игрок просит перейти. Так один и тот же виджет обслуживает
    и текст задания, где строка — это строка текста, и список достижений,
    где строка — карточка.
    """

    def __init__(self):
        #: За какое место взяли ползунок; None — не тянут
        self.dragging = None

        #: Что под указателем: "up", "down", "thumb" или None
        self.pointed = None

        #: Насколько разгорелись стрелки и ползунок. Подсветка не
        #: включается разом: наводя мышь вдоль полосы, разом её и видно
        self.glow = Glow()

        self.total = self.visible = self.row = self.shown = 0
        self.bar = self.up = self.down = self.track = pygame.Rect(0, 0, 0, 0)

    def place(self, left, top, bottom, width):
        """Положить полосу в отведённый ей столбец"""
        self.bar = pygame.Rect(left, top, width, max(1, bottom - top))
        self.up = pygame.Rect(left, self.bar.y, width, width)
        self.down = pygame.Rect(left, self.bar.bottom - width, width, width)
        self.track = pygame.Rect(left, self.up.bottom, width,
                                 self.down.top - self.up.bottom)

    def follow(self, row, total, visible, shown=None):
        """Запомнить, что показывает экран.

        `shown` — место, которое видно прямо сейчас: на плавной прокрутке
        список едет, и ползунок едет вместе с ним. Всё остальное — куда
        ведёт нажатие, докуда можно листать — считается по самой строке:
        ползунок отстаёт от неё лишь на время переезда.
        """
        self.row, self.total, self.visible = row, total, visible
        self.shown = row if shown is None else shown

    def needed(self):
        """Есть ли что прокручивать и куда положить полосу"""
        return self.total > self.visible and self.track.height > 0

    def last(self):
        """Последняя строка, с которой ещё можно начинать показ"""
        return max(0, self.total - self.visible)

    def thumb(self):
        """Ползунок: длиной в видимую долю списка, на месте прокрутки.

        Показ прижимаем к краям списка. Он отстаёт от строки — на то и
        переезд, — и на смене вкладки остаётся от прежнего, длинного:
        ползунок уезжал ниже жёлоба и возвращался, когда переезд догонял.
        """
        height = max(self.track.width,
                     round(self.track.height * self.visible / self.total))
        share = min(1.0, max(0.0, self.shown / max(1, self.last())))

        return pygame.Rect(
            self.track.x,
            self.track.y + round((self.track.height - height) * share),
            self.track.width, height)

    def press(self, pos):
        """Куда ведёт нажатие: новая первая строка или None — мимо полосы.

        Взявшись за ползунок, возвращаем ту же строку: экран щёлкнет, но
        никуда не поедет, пока мышь не двинется.
        """
        if not self.needed():
            return None

        if self.up.collidepoint(pos):
            return self.row - 1
        if self.down.collidepoint(pos):
            return self.row + 1
        if not self.track.collidepoint(pos):
            return None

        thumb = self.thumb()
        if pos[1] < thumb.y:
            return self.row - self.visible
        if pos[1] >= thumb.bottom:
            return self.row + self.visible

        # Запоминаем, за какое место ползунка взялись, иначе он подпрыгнул бы
        # серединой под курсор
        self.dragging = pos[1] - thumb.y
        return self.row

    def drag(self, y):
        """Куда ведёт движение мыши с зажатым ползунком.

        Спрашиваем ползунок только тогда, когда есть что прокручивать:
        список под рукой может опустеть, пока его тянут. Так и выходило —
        взяли ползунок на «Всех» достижениях, нажали Tab, попали на пустых
        «Выполненных», повели мышь — и игра падала на делении длины жёлоба
        на ноль строк.
        """
        if self.dragging is None or not self.needed():
            return None

        span = self.track.height - self.thumb().height
        if span <= 0:
            return None

        moved = min(max(y - self.dragging - self.track.y, 0), span)
        return round(self.last() * moved / span)

    def release(self):
        """Мышь отпустили — ползунок больше не тянут"""
        self.dragging = None

    def point(self, position):
        """Запомнить, на чём стоит мышь: на галочке или на ползунке.

        Говорит только, где мышь; светить ли это место, решает отрисовка.
        Иначе «погашенное не подсвечиваем» стояло бы в двух местах сразу, и
        сломать его можно было бы так, что проверка не заметит.

        Пока ползунок тянут, он и остаётся подсвеченным: мышь при быстром
        движении уходит с него в сторону, а отпускать его никто не думал.
        """
        if not self.needed():
            self.pointed = None
        elif self.dragging is not None:
            self.pointed = "thumb"
        elif self.up.collidepoint(position):
            self.pointed = "up"
        elif self.down.collidepoint(position):
            self.pointed = "down"
        elif self.thumb().collidepoint(position):
            self.pointed = "thumb"
        else:
            self.pointed = None

    def move(self, passed):
        """Подвинуть подсветку за это время — раз в кадр"""
        self.glow.step(set() if self.pointed is None else {self.pointed}, passed)

    def paint(self, surface):
        """Жёлоб, ползунок и две стрелки"""
        radius = self.bar.width // 3

        draw_panel(surface, self.bar, SCROLL_TRACK, radius=radius)
        draw_panel(surface, self.thumb().inflate(-4, -4),
                   self.glow.colour("thumb", SCROLL_THUMB, SCROLL_THUMB_LIT),
                   radius=radius)

        self.paint_arrow(surface, self.up, -1, self.row > 0,
                         self.glow.colour("up", SCROLL_ARROW))
        self.paint_arrow(surface, self.down, 1, self.row < self.last(),
                         self.glow.colour("down", SCROLL_ARROW))

    @staticmethod
    def paint_arrow(surface, rect, step, able, colour=SCROLL_ARROW):
        """Галочка в квадрате; тусклая, если в эту сторону уже некуда.

        Та же, что переключает настройки и листает карусель, но со своими
        пропорциями: жёлоб шириной 18, а сжатая до него большая галочка
        выходит глубиной в три пикселя при пере в полтора — глаз читает её
        дужкой, а не стрелкой.

        Обводка ей здесь ни к чему: жёлоб под ней чёрный, тонуть не в чем, а
        под тусклой она вышла бы светлой — то есть свечением вокруг того,
        что нарочно погашено.

        Под указателем желтеет — как стрелки настроек и карусели. Погашенная
        не желтеет никогда: подсвечивать то, что не нажимается, значит врать,
        поэтому цвет подсветки сюда передают, а гашение остаётся здесь.
        """
        colour = SCROLL_ARROW_DIM if not able else colour

        draw_arrow(surface, rect, step, colour,
                   vertical=True, edge=0, shape=SCROLL_ARROW_SHAPE)


def draw_panel(surface, rect, color=PANEL_COLOR, radius=PANEL_RADIUS):
    """Скруглённая подложка, при необходимости полупрозрачная.

    Рисуем на отдельной поверхности: draw.rect не умеет накладывать
    полупрозрачный цвет на уже нарисованное.
    """
    rect = pygame.Rect(rect)
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, color, panel.get_rect(), border_radius=radius)
    surface.blit(panel, rect)

    return rect


#: Подсказка по клавишам (F1): чем приглушается экран под ней, подложка,
#: кегли и промежутки. Подложка плотнее общей: под ней пёстрый экран, а
#: читать её надо целиком, а не мельком
HELP_DIM = (0, 0, 0, 150)
HELP_PLATE = (0, 0, 0, 215)
HELP_TITLE = 40
HELP_TEXT = 26
HELP_PAD = 36
HELP_GAP = 30
HELP_LINE = 1.35
HELP_FOOT = "Любая клавиша или клик — закрыть"

#: Вкладки подсказки — когда их две, с геймпадом: зазор между ними и
#: толщина черты под открытой. Черта та же, что под вкладкой настроек
HELP_TAB_GAP = 50
HELP_TAB_LINE = 3

#: Насколько подложка подсказки всплывает, появляясь, — в пикселях. Мало:
#: подсказка проявляется, а не въезжает, — но с этим сдвигом видно, откуда
#: она взялась и куда ушла
HELP_RISE = 24

#: Последняя собранная подложка подсказки. Собирать её каждый кадр — это
#: полтора десятка надписей с тенью; меняется же она, только когда сменились
#: экран, вкладка или вкладка под указателем
_help_plate = [None, None]

#: Последняя разметка подсказки. Её спрашивают каждый кадр, пока подсказка
#: открыта, а подбор кегля меряет все строки на каждом шаге: на маленьком
#: окне это больше миллисекунды на кадр, и всё время одно и то же
_help_layout = [None, None]


def help_layout(size, pages):
    """Разметка подсказки: шрифты, шаг строк, подложка и вкладки.

    Меряем по всем страницам сразу: переключишь вкладку — подложка не
    прыгает. Не влезает по высоте или по ширине — кегль мельчает, а не
    обрезается: подсказка про весь экран, и половина её вводила бы в
    заблуждение. Прежде мельчал он только по высоте, а ширину подложки
    просто обрезали по холсту — и длинная строка вылезала за её край.
    """
    key = (size, tuple(pages))
    if _help_layout[0] == key:
        plate, tabs, *rest = _help_layout[1]
        return (plate.copy(), [tab.copy() for tab in tabs], *rest)

    width, height = size
    every = [row for _name, page, _foot in pages for row in page]
    longest = max(len(page) for _name, page, _foot in pages)

    title_font = get_font(custom_font(1), HELP_TITLE)
    room = height - 2 * HELP_PAD - title_font.get_height() - HELP_GAP * 2
    limit = width - 4 * HELP_PAD

    names = [name for name, _page, _foot in pages]
    if len(pages) == 1:
        heading = title_font.size(names[0])[0]
    else:
        heading = (sum(title_font.size(name)[0] for name in names)
                   + HELP_TAB_GAP * (len(names) - 1))

    def measure(font):
        """Ширина ключей и всего, что стоит на подложке, — этим кеглем"""
        keys = max(font.size(keys)[0] for keys, _what in every)
        what = max(font.size(what)[0] for _keys, what in every)
        return keys, max(keys + HELP_GAP + what, heading,
                         *(font.size(foot)[0] for _name, _page, foot in pages))

    text = HELP_TEXT
    font = get_font(custom_font(2), text)
    keys_width, inner = measure(font)
    while text > 12 and ((longest + 2) * round(text * HELP_LINE) > room or inner > limit):
        text -= 1
        font = get_font(custom_font(2), text)
        keys_width, inner = measure(font)
    step = round(font.get_height() * HELP_LINE)
    inner = min(inner, limit)

    plate = pygame.Rect(0, 0, inner + 2 * HELP_PAD,
                        2 * HELP_PAD + title_font.get_height() + HELP_GAP
                        + step * (longest + 1) + HELP_GAP)
    plate.center = (width // 2, height // 2)

    tabs = []
    if len(pages) > 1:
        left = plate.centerx - heading // 2
        for name in names:
            tabs.append(pygame.Rect((left, plate.y + HELP_PAD), title_font.size(name)))
            left = tabs[-1].right + HELP_TAB_GAP

    # Прямоугольники отдаём копиями: подложку двигают при появлении, и
    # сдвинутая осталась бы сдвинутой в кэше
    _help_layout[:] = [key, (plate, tabs, title_font, font, step, keys_width, longest)]

    return plate.copy(), [tab.copy() for tab in tabs], title_font, font, step, keys_width, longest


def help_picture(size, pages, tab, hovered):
    """Подложка подсказки со всем, что на ней, — отдельной картинкой"""
    key = (size, tuple(pages), tab, hovered)
    if _help_plate[0] == key:
        return _help_plate[1]

    plate, tabs, title_font, font, step, keys_width, longest = help_layout(size, pages)
    names = [name for name, _page, _foot in pages]
    picture = pygame.Surface(plate.size, pygame.SRCALPHA)
    draw_panel(picture, picture.get_rect(), HELP_PLATE, radius=24)

    top = HELP_PAD
    if not tabs:
        blit_text(picture, title_font, names[0], (plate.width // 2, top), anchor="midtop")
    for index, (name, spot) in enumerate(zip(names, tabs)):
        spot = spot.move(-plate.x, -plate.y)
        if index == tab:
            colour = (255, 255, 255)
        elif index == hovered:
            colour = HIGHLIGHT
        else:
            colour = (128, 128, 128)

        blit_text(picture, title_font, name, spot.topleft, colour)
        if index == tab:
            pygame.draw.line(picture, colour, (spot.x, spot.bottom),
                             (spot.right, spot.bottom), HELP_TAB_LINE)
    top += title_font.get_height() + HELP_GAP

    for keys, what in pages[tab][1]:
        blit_text(picture, font, keys, (HELP_PAD, top), HIGHLIGHT)
        blit_text(picture, font, what, (HELP_PAD + keys_width + HELP_GAP, top))
        top += step

    # Нижняя строка — под самой длинной страницей: на короткой она иначе
    # поднималась бы, и подложка под ней зияла пустотой
    foot_top = HELP_PAD + title_font.get_height() + HELP_GAP + step * longest
    blit_text(picture, font, pages[tab][2], (plate.width // 2, foot_top + HELP_GAP),
              (160, 160, 160), anchor="midtop")

    _help_plate[:] = [key, picture]

    return picture


def draw_key_help(surface, size, pages, tab=0, pointed=None, shown=1.0):
    """Подсказка по клавишам поверх экрана; вернуть подложку и места вкладок.

    `pages` — страницы: название, пары «клавиши — что делают» и нижняя
    строка. Одна страница — её название стоит заголовком. Несколько — вместо
    заголовка вкладки, как у настроек: открытая `tab` белая и подчёркнута,
    закрытые серые, та, что под указателем `pointed`, жёлтая. Клавиши
    жёлтые, как всё, на что показывают, дело — белым.

    `shown` — насколько подсказка проявилась, от нуля до единицы: экран под
    ней темнеет, а подложка проступает и всплывает на HELP_RISE. Места
    подложки и вкладок отдаём те, где они встанут, — по ним ловят клик.
    """
    plate, tabs = help_layout(size, pages)[:2]
    hovered = next((index for index, spot in enumerate(tabs)
                    if pointed is not None and spot.collidepoint(pointed)), None)
    picture = help_picture(size, pages, tab, hovered)

    # Приглушаем умножением прямо на холсте, а не полупрозрачным листом во
    # весь экран: лист заводился бы каждый кадр, пока подсказка проявляется.
    # Чёрный с долей a и умножение на 1 − a дают одно и то же
    keep = round(255 * (1 - HELP_DIM[3] / 255 * shown))
    surface.fill((keep, keep, keep), pygame.Rect((0, 0), size),
                 special_flags=pygame.BLEND_RGB_MULT)

    picture.set_alpha(round(255 * shown))
    surface.blit(picture, (plate.x, plate.y + round(HELP_RISE * (1 - shown))))

    return plate, tabs


#: Уровни сложности: подпись и цвет.
#:
#: Индекс совпадает с числом difficulty в файлах миссий и со значением,
#: которое получает бот. Держим в одном месте: раньше миссии и настройки
#: называли одни и те же уровни по-разному.
DIFFICULTIES = (
    ("Обучение", (255, 255, 255)),
    ("Самый лёгкий", (66, 170, 255)),
    ("Лёгкий", (0, 255, 0)),
    ("Нормальный", (255, 255, 0)),
    ("Сложный", (255, 165, 0)),
    ("Невозможный", (255, 0, 0)),
)


#: Опыт за победу над ботом и за попадание в «Добыче», по тем же уровням.
#: Лежит здесь, а не там, где начисляют: меню обещает награду до боя, и
#: обещанное с начисленным разойтись не должны.
WIN_XP = (0, 150, 300, 600, 1200, 10000)
FARM_XP = (0, 5, 10, 20, 40, 500)


#: Тень под надписью, которая лежит прямо на фотографии, а не на подложке.
#:
#: Белым по светлому не читается: в меню опыт, ник и название игры стоят на
#: закатном небе, и на светлых кадрах буквы в нём растворяются. Подложку туда
#: не поставишь — она закрыла бы саму картинку, ради которой экран и сделан.
#:
#: Смещение считается от кегля, а не задано числом: надписи в меню разного
#: размера, и тень в три пикселя под полусотней смотрится тенью, а под
#: двадцатью пятью — вторым, размазанным текстом.
#:
#: Прозрачность даётся поверхности, а не цвету: `render` альфу в цвете
#: игнорирует — считает только покрытие буквы. Сплошная чёрная тень выходит
#: тяжёлой, эта на белом доходит до 85 из 255.
#: Тень размыта, а не просто сдвинута: жёсткая копия под буквами читалась
#: вторым, смазанным текстом. Смещение при этом почти не нужно — от
#: подложки надпись отделяет само размытие, — поэтому оно втрое меньше
#: прежнего, а радиус размытия вдвое больше него же.
#:
#: Обе величины считаются от кегля: под надписью в двадцать пять пикселей
#: тень в пять была бы кляксой.
SHADOW_COLOR = (0, 0, 0)
SHADOW_ALPHA = 255
SHADOW_SHIFT = 0.03
SHADOW_BLUR = 0.10

#: Сколько раз размытая тень кладётся сама на себя. Одного слоя мало: размытие
#: разносит черноту тонким ореолом, и на пёстром небе он теряется. Слои
#: складываются по прозрачности, и каждый следующий добавляет всё меньше —
#: на белом самая тёмная точка идёт 62, 15, 3, 0.
#:
#: Двух хватает: третий уже почти сплошная чернота, и надпись обрастает
#: воротником. Смотрели все три вживую, на закатном небе.
SHADOW_LAYERS = 2

#: Готовые надписи с тенью: ключ — шрифт, текст и цвет.
#:
#: Размыть тень стоит около миллисекунды на надпись, а рисуются они каждый
#: кадр — в одном меню тринадцать. Без кэша это съело бы полтора кадра из
#: восьми миллисекунд, отведённых на кадр при 120 в секунду. Меняются надписи
#: редко: опыт — между партиями, остальные не меняются вовсе.
#:
#: Переполнившийся кэш сбрасываем целиком: вытеснять по одной незачем, надписей
#: в игре меньше сотни, а разрастись словарь может только от чего-то
#: неожиданного — например, от счётчика, который меняется каждый кадр.
_shadowed = {}
SHADOW_CACHE = 200


def shadowed(font, text, color=(255, 255, 255)):
    """Надпись с мягкой тенью: картинка и отступ текста внутри неё.

    Размытая тень расходится во все стороны, поэтому текст стоит не в углу
    картинки, а в `(отступ, отступ)`. Класть её надо на столько же левее и
    выше того места, где стояла бы надпись без тени, — этим занимается
    `blit_text`, а звать `shadowed` напрямую незачем.
    """
    key = (font, text, color)
    if key in _shadowed:
        return _shadowed[key]

    size = font.get_height()
    shift = max(1, round(size * SHADOW_SHIFT))
    radius = max(1, round(size * SHADOW_BLUR))

    # Размытию нужно место по краям, иначе оно обрежется о край поверхности
    pad = radius * 2
    body = font.render(text, True, color)

    room = pygame.Surface((body.get_width() + pad * 2, body.get_height() + pad * 2),
                          pygame.SRCALPHA)
    room.blit(font.render(text, True, SHADOW_COLOR), (pad, pad))

    shadow = pygame.transform.gaussian_blur(room, radius)
    shadow.set_alpha(SHADOW_ALPHA)

    # Плотность набираем слоями, а не цветом: чернее чёрного тень не станет,
    # а прозрачность от каждого слоя складывается
    thick = shadow.copy()
    for _ in range(SHADOW_LAYERS - 1):
        thick.blit(shadow, (0, 0))
    shadow = thick

    sheet = pygame.Surface((room.get_width() + shift, room.get_height() + shift),
                           pygame.SRCALPHA)
    sheet.blit(shadow, (shift, shift))
    sheet.blit(body, (pad, pad))

    if len(_shadowed) >= SHADOW_CACHE:
        _shadowed.clear()
    _shadowed[key] = (sheet, pad)

    return sheet, pad


def blit_text(surface, font, text, spot, color=(255, 255, 255),
              anchor="topleft", shadow=True):
    """Положить надпись, встав указанным углом в `spot`; вернуть её место.

    Место считается по самой надписи, без тени: та расходится вокруг и в
    вёрстку не входит. Иначе надпись, поставленная правым краем к краю
    холста, отъехала бы внутрь на ширину тени.
    """
    place = pygame.Rect((0, 0), font.size(text))
    setattr(place, anchor, spot)

    if shadow:
        picture, pad = shadowed(font, text, color)
        surface.blit(picture, (place.x - pad, place.y - pad))
    else:
        surface.blit(font.render(text, True, color), place)

    return place


def put_text(surface, entry, panel=None):
    """Надпись экрана: `[текст, цвет, x, y, кегль, шрифт]`.

    Тень даётся не всякой, а той, что лежит мимо подложки: на подложке фон
    под буквами ровный и тёмный, и тень там только замылила бы их. За
    подложкой буквы лежат прямо на фотографии — там без тени белое по
    светлому пропадает.

    Решает геометрия, а не список имён: надпись, вынесенную за подложку
    завтра, никто не вспомнит внести в такой список. Название экрана стоит
    выше подложки на всех экранах, где она есть.
    """
    caption, colour, x, y, size, face = entry
    font = get_font(custom_font(face), size)

    # У достижения без титула подпись приходит пустой: `render` зовут
    # и с None, он рисует пустоту, а `size` от None падает
    caption = caption or ""

    spot = pygame.Rect((x, y), font.size(caption))
    blit_text(surface, font, caption, (x, y), colour,
              shadow=panel is None or not panel.contains(spot))


#: Высоты холста, под которые вёрстку подбирали руками
TUNED_HEIGHTS = (768, 1080)


def tuned(height, at_768, at_1080):
    """Значение вёрстки под текущую высоту холста.

    Под 768 и 1080 всё подобрано вручную, и там отдаём ровно подобранное —
    иначе поехали бы обе существующие раскладки. Для любой другой высоты
    ведём по прямой через эти две точки: так третья высота получается сама,
    без новой переверстки.
    """
    if height == 768:
        return at_768
    if height == 1080:
        return at_1080

    return round(at_768 + (at_1080 - at_768) * (height - 768) / (1080 - 768))


#: Буквы строк игрового поля
BOARD_LETTERS = "АБВГДЕЖЗИК"

#: Сколько клетки занимают подписи строк и столбцов
LABEL_RATIO = 0.7

#: Толщина рамки поля
BOARD_BORDER = 4


class BoardLayout:
    """Геометрия поля 10x10, вписанного в отведённую область.

    Раньше клетка и отступы задавались долями ширины экрана (0.035 и 0.02),
    а подписи ставились подобранными на глаз числами. От этого поле не
    держалось в своей половине, а имя игрока налезало на номера столбцов.
    """

    def __init__(self, area, cells=10):
        self.cells = cells

        # Подписи занимают полосу слева и сверху, поле — остальное
        self.cell = int(min(area.width / (cells + LABEL_RATIO),
                            area.height / (cells + LABEL_RATIO)))
        self.label = int(self.cell * LABEL_RATIO)

        grid = self.cell * cells
        self.x = area.x + self.label + (area.width - self.label - grid) // 2
        self.y = area.y + self.label + (area.height - self.label - grid) // 2

    @property
    def size(self):
        """Сторона сетки в пикселях"""
        return self.cell * self.cells

    @property
    def rect(self):
        return pygame.Rect(self.x, self.y, self.size, self.size)

    def cell_rect(self, column, row):
        return pygame.Rect(self.x + column * self.cell, self.y + row * self.cell,
                           self.cell, self.cell)

    def draw(self, surface, color, font):
        """Сетка с рамкой и подписями строк и столбцов"""
        for i in range(self.cells):
            column = font.render(str(i), True, color)
            surface.blit(column, column.get_rect(
                center=(self.x + (i + 0.5) * self.cell, self.y - self.label // 2)))

            row = font.render(BOARD_LETTERS[i], True, color)
            surface.blit(row, row.get_rect(
                center=(self.x - self.label // 2, self.y + (i + 0.5) * self.cell)))

        for i in range(1, self.cells):
            pygame.draw.line(surface, color, (self.x + self.cell * i, self.y),
                             (self.x + self.cell * i, self.y + self.size))
            pygame.draw.line(surface, color, (self.x, self.y + self.cell * i),
                             (self.x + self.size, self.y + self.cell * i))

        self.draw_frame(surface, color)

    def draw_frame(self, surface, color, share=1.0):
        """Рамка поля вместе с двумя линиями сетки, что лежат вплотную к ней.

        Рамку ведём снаружи сетки: клетки рисуются поверх неё и на пиксель
        смещены, поэтому рамка внутри поля пропадала справа и снизу.

        А смещение это оставляет слева и сверху место под линию сетки —
        нулевую. Она принадлежит сетке, но лежит впритык к рамке, и красить
        их порознь нельзя: без неё между рамкой и первой клеткой сквозил
        фон, а рамка хода перекрашивала поле, оставляя её белой.

        `share` — насколько рамка горит. Гаснущую собираем на прозрачном
        листе и кладём целиком: pygame.draw о прозрачности цвета на обычной
        поверхности не знает, и вполовину погасшая рамка вышла бы сплошной.
        """
        if share >= 1:
            self.frame_lines(surface, color, (0, 0))
            return

        if share <= 0:
            return

        box = self.rect.inflate(BOARD_BORDER * 2, BOARD_BORDER * 2)
        sheet = pygame.Surface(box.size, pygame.SRCALPHA)

        self.frame_lines(sheet, color, (-box.x, -box.y))
        sheet.set_alpha(round(255 * share))
        surface.blit(sheet, box)

    def frame_lines(self, surface, color, shift):
        """Сама рамка и две линии сетки при ней, сдвинутые на `shift`"""
        box = self.rect.inflate(BOARD_BORDER * 2, BOARD_BORDER * 2).move(shift)
        pygame.draw.rect(surface, color, box, BOARD_BORDER)

        x, y = self.x + shift[0], self.y + shift[1]
        pygame.draw.line(surface, color, (x, y), (x, y + self.size))
        pygame.draw.line(surface, color, (x, y), (x + self.size, y))


#: Шире 16:9 содержимое не растягиваем. Поле в высоту не растёт, поэтому
#: на сверхшироком экране колонки просто разъезжались бы по краям, а между
#: ними оставалась пустота. Фон занимает всю ширину, вёрстка держит середину.
MAX_CONTENT_ASPECT = 16 / 9


def content_rect(size):
    """Полоса по центру экрана, в которой верстается содержимое"""
    width = min(size[0], round(size[1] * MAX_CONTENT_ASPECT))

    return pygame.Rect((size[0] - width) // 2, 0, width, size[1])


def put_sprite(sprite, x, y):
    """Функция редактирует расположение sprite"""
    sprite.rect.x = x
    sprite.rect.y = y


def create_sprite(sprite, name, x, y, group, transform=None):
    """Функция помогает быстрее поставить sprite"""

    image = load_image(name)

    if transform:
        image = pygame.transform.scale(image, transform)

    sprite.image = image
    sprite.rect = sprite.image.get_rect()
    put_sprite(sprite, x, y)
    group.add(sprite)
