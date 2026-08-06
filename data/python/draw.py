"""Из чего собираются экраны: подложки, спрайты, вёрстка, игровое поле.

Всё рисуется на холсте в его координатах и про окно ничего не знает.
"""
import pygame

from .assets import load_image


#: Подложки: цвет с прозрачностью и скругление углов.
#:
#: Раньше это были картинки mat_*_768.png и mat_*_1080.png — по файлу на
#: каждую высоту экрана. Из-за них размер окна был привязан к двум
#: значениям. Панели одноцветные, так что рисуем их сами и берём любой
#: размер. Цвета и радиусы сняты с исходных картинок.
PANEL_COLOR = (0, 0, 0, 128)
PANEL_RADIUS = 41

ROW_RADIUS = 18
ROW_HEIGHT = 150
ROW_COLORS = {
    "0": (51, 51, 51, 255),   # обычная строка достижения
    "1": (0, 85, 0, 255),     # выполненное достижение
}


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

        # Рамку ведём снаружи сетки: клетки рисуются поверх неё и на пиксель
        # смещены, поэтому рамка внутри поля пропадала справа и снизу.
        pygame.draw.rect(surface, color,
                         self.rect.inflate(BOARD_BORDER * 2, BOARD_BORDER * 2), BOARD_BORDER)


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
