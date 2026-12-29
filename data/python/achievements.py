import pygame
import os

from datetime import datetime, date
from sqlite3 import OperationalError
from threading import Thread

from . import storage
from .screen import Screen, tab_step
from .window import terminate, present, get_events, design_size
from .draw import (tuned, blit_text, create_sprite, put_sprite, draw_panel, panel_rect,
                   put_text, Glide,
                   scroll_width, scrolled_row, Button, BUTTON_HEIGHT, BUTTON_WIDTH,
                   Scrollbar, Glow, ROW_COLORS, ROW_RADIUS, HIGHLIGHT,
                   ROW_HEIGHT)
from .assets import cover, load_image, custom_font, get_font, fit_size
from .notify import notify, save_change, save_failed
from .saves import (PENDING_LOCK, earned_before, get_values, mark_trophy_synced,
                    remember_pending, reward_achievement, set_statistic)

#: Ник игрока GameJolt — из учётных данных рядом с игрой, без сети. Ставит его
#: run.py при запуске: отсюда модуль площадки не импортируем — его импорт
#: переключает эталонные сохранения на сборку для GameJolt. None — ника нет
_player = [None]


def set_player(name):
    """Чьи пометки показывать и на кого записывать трофеи без сети."""
    _player[0] = name


def player_name():
    """Ник игрока GameJolt; None — сборка для GitHub или ника нет"""
    return _player[0]


#: Карточка титула: размер и скругление углов. Сняты с картинок
#: square_0.png и square_1.png, которые её заменили: две одноцветные
#: плашки 500×225 — под открытый титул и под закрытый. Цвета у них те же,
#: что у строк списка достижений, и берутся оттуда же — из ROW_COLORS.
CARD_WIDTH = 500
CARD_HEIGHT = 225
CARD_RADIUS = 49

#: Сколько карточек в ряду. По ним же ходят стрелки клавиатуры: влево и
#: вправо на соседнюю, вверх и вниз — на ряд.
CARD_COLUMNS = 2

#: Рамка вокруг карточки, на которой стоят: тем же жёлтым, что строка
#: настроек и стрелка карусели
CARD_BORDER = 3

#: Наименьший зазор между карточками титулов. Меньше него сетка не жмётся —
#: вместо этого ужимаются сами карточки.
TITLES_GAP = 20

#: Шаг между строками списка: высота строки плюс зазор
ROW_STEP = 175

#: Сколько карточек стараемся показать даже на самом низком холсте и до какой
#: доли ради этого готовы ужать строку.
#:
#: Порог считается от доли, которую и так задала ширина, — то есть это «на
#: сколько ещё ужать сверх неё». Ровно 0.8, а не 0.9: с девятью десятыми на
#: холсте высотой 720 не хватало двух сотых, и там оставались две карточки
#: вместо трёх. Появилось это вместе с нативным 1280x720 — до него такому
#: экрану доставался холст 768, где места хватало.
#:
#: Мельче от этого ничего не стало: на 720 строка выходит долей 0.81, а на
#: узком 1024 она давно идёт долей 0.69 — там её ужимает сама ширина.
MIN_ROWS = 3
MIN_ROW_SCALE = 0.8

#: Зазор от последней карточки до полосы выполнения. Без него ужатая строка
#: доходила ровно до полосы, и та ложилась на её нижний край.
LIST_GAP = 15

#: Сверху над списком оставлено место под заголовок.
#:
#: Раньше там лежала картинка mat_2 — и такая же mat_3 внизу. Обе оказались
#: попиксельными копиями соответствующих полос самого fon_4: ни затемнения,
#: ни рамки, отношение цветов ровно единица. Пока фон растягивали под окно,
#: они с ним совпадали; с тех пор как фон обрезается по краям, а полосы всё
#: так же тянулись во всю ширину, на их границах пошёл разрыв картинки.
#: Ничего, кроме этого разрыва, они не давали: список за их края не выходит,
#: закрывать им нечего.
LIST_TOP = 150

#: Поле от края холста до строки. Сама строка занимает всё, что между полями.
ROW_MARGIN = 50

#: Ширина начинки строки: номер, рамка, название и колонки справа. Ровно
#: столько её помещается на подложке шириной 1366 — на самом тесном экране,
#: которому её ещё хватает целиком: минус поля подложки, поля строки и место
#: под полосу прокрутки, взятое по самой широкой (она зависит от высоты
#: холста, и без этого запаса начинка гуляла бы вслед за ней).
#:
#: Величина постоянная, не считается ни по ширине, ни по высоте холста. Всё
#: остальное внутри строки — её высота, кегли, отступы — тоже постоянное, и
#: расстояние от названия до прогресса не должно зависеть от экрана: на 2К
#: оно было в полтора раза больше, чем на Full HD. Строка при этом тянется до
#: полей по-прежнему, а начинка стоит по её середине — на большом экране она
#: просто отходит подальше от краёв. Экрану, которому и столько много,
#: начинка достаётся во всю строку.
CONTENT_WIDTH = 1366 - 2 * 50 - 2 * 50 - 50

#: Место под полосу прокрутки справа от строки. Постоянное, хотя сама полоса
#: тем шире, чем выше холст: считай мы место по ней, начинка строки — а с ней
#: и расстояние от названия до прогресса — гуляла бы вслед за высотой окна.
SCROLL_RESERVE = 50

#: Полоса выполнения под списком: высота и место справа под подпись.
#:
#: Рисуется, а не собирается из картинок. Прежде это была подложка в 500
#: пикселей — узкая полоска у края на большом экране, — а заливка складывалась
#: из кусочков по пять пикселей числом «процент минус четыре». Поправку в
#: четыре взяли из-за скруглённых краёв, и из-за неё полоса не заполнялась:
#: на ста процентах доходила до девяноста восьми, а до пяти не показывала
#: ничего.
PROGRESS_HEIGHT = 25
PROGRESS_LABEL = 110
PROGRESS_RADIUS = 12

#: Зазор от подписи с процентом до кнопки «Титульная». Полоса кончается там,
#: где начинается это место: она идёт по ширине списка, а кнопка стоит от
#: правого края экрана, и на узком экране полоса налезала на неё.
PROGRESS_GAP = 25

#: Полоска прогресса в карточке: размер, отступ от верха строки, кегль числа.
#:
#: Ширину берём с запасом до колонки «Награда»: между ними ROW_PROGRESS минус
#: ROW_REWARD, то есть 160 пикселей. Цвета свои, а не ROW_COLORS: карточка
#: невыполненного достижения сама того же серого, и жёлоб на ней пропал бы.
CARD_BAR = (140, 32)
CARD_BAR_TOP = 50
CARD_BAR_RADIUS = 16
CARD_BAR_TEXT = 24
CARD_BAR_TRACK = (0, 0, 0, 160)
CARD_BAR_FILL = (0, 140, 0, 255)

#: Отступы внутри начинки: от её левого края к номеру, рамке и названию,
#: от правого — к колонкам «Прогресс» и «Награда»
ROW_NUMBER = 25
ROW_FRAME = 95
ROW_IMAGE = 100
ROW_NAME = 350
ROW_PROGRESS = 330
ROW_REWARD = 170


#: Вкладки списка: название и кто в неё попадает. Прогресс хранится долей —
#: единица значит «выполнено».
TABS = (("Все", lambda progress: True),
        ("Выполненные", lambda progress: progress == 1),
        ("Невыполненные", lambda progress: progress != 1))

#: Полоса вкладок: где стоит, какой высоты, каким кеглем и с каким зазором
#: между вкладками.
#:
#: Встаёт она в пустую полосу между верхом подложки и первой карточкой —
#: пятьдесят пикселей, оставшихся от прежнего заголовка-картинки. Опускать
#: ради неё список нельзя: на 1366x768 у него нет ни пикселя запаса, три
#: карточки держатся впритык, и любая отнятая сверху высота стоила бы одной
#: из них.
TABS_TOP = 104
TABS_HEIGHT = 40
TABS_TEXT = 30
TABS_GAP = 35

#: Что написать, когда во вкладке пусто: пустая подложка выглядит поломкой
TABS_EMPTY = "Здесь пока пусто"

#: Пометка на достижении, которое площадка уже засчитала, а в игре его
#: заработали заново. Стоит там, где у выполненного стоит дата: у
#: невыполненного это место пустует. Зелёная — тем же цветом, что выполненная
#: строка, только светлее, чтобы читалась на её сером фоне.
EARNED_NOTE = "есть на GameJolt"
EARNED_COLOR = (0, 200, 0)

#: Пометка идёт двумя строками — сама она и когда получено, — потому что в
#: одну строку они в эту колонку не помещаются: на самом тесном холсте под неё
#: остаётся 111 пикселей. Кегль меньше строчного: место узкое, а читать это
#: не обязательно — главное видно по цвету.
EARNED_TOP = 92
EARNED_STEP = 26
EARNED_TEXT = 20


#: Кому пересчитывать достижения, считаемые по сохранению
_recount = None


def on_recount(callback):
    """Кто пересчитывает достижения, которые считаются по сохранению.

    Уровень, число партий, побед и поражений, дошедшая до конца миссия — всё
    это лежит в сохранении, и достижения за них выдаёт `run.py`, потому что
    только он знает, какой номер за что. Экранам знать этого незачем, они
    лишь говорят, что сохранение изменилось.
    """
    global _recount

    _recount = callback


def recount(trophy=None):
    """Сохранение изменилось — пересчитать достижения по нему.

    Зовётся при записи итога партии, до цикла экрана завершения:
    иначе плашка с наградой выезжала уже в главном меню, а не там, где
    награду и заработали. `trophy` — достижение за саму дошедшую до конца
    партию, у каждого режима своё.
    """
    if _recount is not None:
        _recount(trophy)


def size_of(image, scale):
    """Размер картинки, ужатой в такую долю"""
    picture = load_image(image)

    return (max(1, round(picture.get_width() * scale)),
            max(1, round(picture.get_height() * scale)))


def sort_achievements(rows, columns):
    """Порядок достижений на экране: выполненные наверху.

    Колонки берём по именам, а не по номерам. Раньше номера были вписаны
    вручную, и после появления колонки gamejolt_id всё съехало: главным
    ключом стала сложность вместо прогресса, из-за чего выполненные
    достижения тонули в общем списке.
    """

    def key(row):
        progress = float(row[columns["progress"]])

        # Дата хранится строкой "дд.мм.гггг", а у невыполненных её нет вовсе
        try:
            day, month, year = (int(part) for part in row[columns["date_of_completion"]].split("."))
            completed_at = date(year, month, day)
        except (AttributeError, ValueError):
            completed_at = date.min

        return (progress >= 1,            # выполненные наверх
                completed_at,             # среди них — свежие выше
                progress,                 # затем те, что ближе к завершению
                int(row[columns["difficulty"]]),
                int(row[columns["experience"]]),
                -int(row[columns["id"]]))  # при равенстве — по возрастанию id

    return sorted(rows, key=key, reverse=True)


class Achievements(Screen):
    """Достижения"""

    STICK_SCROLLS = True

    KEYS_HELP = (("Вверх, вниз", "по карточкам, с последней — на кнопку"),
                 ("PgUp, PgDn, Home, End", "страницами, в начало, в конец"),
                 ("Tab, Shift+Tab", "следующая или прошлая вкладка"),
                 ("Enter", "нажать «Титульную»"))

    click = os.path.join("data", os.path.join("sound", "click.ogg"))

    def __init__(self, screen, fps, path):
        self.path_config, self.path_achievements, self.path_statistic = os.path.join(
            path, "config.json"), os.path.join(path, "achievements.sqlite"), os.path.join(
            path, "statistic.json")
        self.path = path

        # Колонки держим при себе и обращаемся к ним по именам: номера уже
        # дважды разъезжались при изменении схемы базы
        self.achievements, self.columns = storage.fetch_achievements(self.path_achievements)
        self.achievements = sort_achievements(self.achievements, self.columns)

        # Что уже засчитано на площадке. Пусто у сборки для GitHub — там нет
        # ни площадки, ни колонки с номером трофея, — и пусто, пока игра ни
        # разу не выходила в сеть. И только своё: кто играет, узнаём по нику
        # рядом с игрой — так же, как вход, и без сети тоже
        self.earned = earned_before(path, player_name()) if "gamejolt_id" in self.columns else {}

        # Названия титулов читаем один раз. Раньше запрос уходил в базу
        # для каждого достижения на каждом кадре.
        self.title_names = storage.title_names(self.path_achievements)

        #: Открытая вкладка и список, который она показывает. Сам
        #: `self.achievements` остаётся полным: по нему считается доля
        #: выполненных, и она про все достижения, а не про видимые.
        self.tab = 0
        self.listed = list(self.achievements)

        #: Вкладка под мышью; открытая и без того белая с чертой
        self.pointed_tab = None

        #: Насколько разгорелись вкладки и галочки полосы: подсветка
        #: перетекает, а не включается разом
        self.glow = Glow()

        #: Доля выполненных, в процентах — считается один раз.
        #: Пустую таблицу проверяем: делить на неё нельзя, а экран этот
        #: заводится в главном цикле, и игра не запускалась бы вовсе.
        done = len(list(filter(lambda q: q[self.columns["progress"]] == 1,
                               self.achievements)))
        self.completed = int(done / len(self.achievements) * 100) if self.achievements else 0

        # С тенью: подложка достижений полупрозрачная, и кнопка попадает на
        # светлый бок золотого кубка с фотографии — единственная из кнопок
        # на подложке, которой это грозит
        self.title_page = Button("Титульная", shadow=True)

        self.scrollbar = Scrollbar()

        #: Карточка, на которой стоят: её водят клавиши, за ней едет список,
        #: и она же идёт за мышью. Обведена жёлтым, как строка настроек.
        self.cursor = 0

        #: Выбор ушёл с карточек на кнопку «Титульная»: туда ведёт стрелка
        #: вниз с последней карточки. Без этого титулы с клавиатуры было
        #: не открыть — кнопка нажималась только мышью
        self.on_button = False

        #: Места нарисованных карточек — по ним курсор находит мышь.
        #: Складывает отрисовка: до первого кадра их ещё нет. Последняя
        #: в списке — запасная: она нужна переезду и видна не целиком.
        self.card_rects = []

        #: Какому достижению отвечает первая из них. На переезде это не
        #: self.row: список едет, а строка уже стоит на новом месте
        self.first_card = 0

        #: Первая видимая строка списка и сколько их влезает; считает build
        self.row = 0

        #: Показываемое место списка: догоняет self.row, пока тот стоит на
        #: месте целым числом. Едет только рисунок — клики, клавиши и
        #: проверки имеют дело с самой строкой.
        self.glide = Glide()

        #: Где сейчас рамка выбранной карточки. Догоняет self.cursor: список
        #: под ней едет плавно, и прыгающая по нему рамка рядом с этим
        #: особенно заметна.
        self.cursor_at = Glide()

        #: Уходящая вкладка: снимок списка, каким он был кадр назад, и доля
        #: пути от единицы к нулю. Снимок берётся прямо с холста — собрать
        #: прежний список заново нельзя, отбор уже сменился.
        self.leaving_tab = None
        self.visible = 1

        super().__init__(screen, fps)

    def open_tab(self, index, sound=True):
        """Открыть вкладку: список другой, значит и место в нём другое.

        Молча — когда щелчок уже прозвучал: по вкладке им отвечают на
        нажатие, а открывается она по отпусканию мыши.
        """
        if index == self.tab:
            return

        if sound:
            self.sound.play()

        # Уходящий список снимаем с холста до того, как сменится отбор: он
        # там нарисован прошлым кадром, а собрать его заново уже не из чего
        self.leaving_tab = (self.screen.subsurface(self.list_area()).copy(),
                            Glide(1), self.size)

        self.tab = index
        # Удерживали стрелку или тащили ползунок прежнего списка.
        self.held = None
        self.scrollbar.release()
        self.refilter()

    def refilter(self):
        """Пересобрать список под открытую вкладку, встав на его начало.

        Показ ставим сразу, без переезда: список другой, и ехать по нему
        неоткуда. Пока он доезжал от места в прежнем списке, ползунок
        оказывался ниже своего жёлоба — прежняя строка в новом, коротком
        списке далеко за концом.
        """
        fits = TABS[self.tab][1]
        self.listed = [row for row in self.achievements
                       if fits(row[self.columns["progress"]])]

        self.cursor = 0
        self.leave_button()
        self.show_row(0)

        self.glide.snap(self.row)
        self.cursor_at.snap(self.cursor)
        self.scrollbar.follow(self.row, len(self.listed), self.visible,
                              shown=self.glide.at)

    def rows_below(self):
        """Докуда доходит прокрутка списка"""
        return max(0, len(self.listed) - self.visible)

    def row_of(self, number):
        """Номер строки достижения — чтобы открыть список сразу на нём"""
        for index, achievement in enumerate(self.listed):
            if achievement[self.columns["id"]] == number:
                return min(index, self.rows_below())

        return 0

    def top_achievement(self):
        """Достижение, стоящее сейчас первым в списке.

        По нему возвращаются на прежнее место после титульной: список там
        перечитывают заново, и номер строки к тому времени может означать
        уже другое достижение.
        """
        if not self.listed:
            return None

        return self.listed[min(self.row, len(self.listed) - 1)][
            self.columns["id"]]

    def menu(self, focus=None):
        """Меню достижений; focus — с какого достижения открыть список.

        Без focus прокрутку не трогаем: экран открывают повторно тем же
        объектом, когда игрок сходил на титульную и вернулся, — и список
        отматывался бы к началу.
        """
        if focus is not None:
            # На вкладке «Все» свежее достижение точно найдётся: в открытой
            # его могло и не быть
            self.tab = 0
            self.refilter()
            self.row = self.row_of(focus)

        return super().menu()

    def build(self):
        """Расставить всё, что зависит от ширины"""
        # Снимок уходящего снят с прежнего холста, и годен он, только пока
        # холст тот же. Пересобирают экран по двум поводам: сменили вкладку —
        # снимок для того и взят, — и растянули окно, где он лёг бы призраком
        # прежней ширины.
        if self.leaving_tab is not None and self.leaving_tab[2] != self.size:
            self.leaving_tab = None

        self.fon = cover("fon_4.png", self.size)

        # Подложка та же, что на остальных экранах, а список стоит на ней с
        # тем же полем, что и всё прочее: прежде строки шли от края холста и
        # на широком экране лежали прямо на фоне
        self.panel = panel_rect(self.size)

        # Полоса прокрутки стоит между строкой и полем подложки, в отведённом
        # ей постоянном месте: иначе прогресс и награда оказались бы под ней
        self.bar_width = min(scroll_width(self.size[1]), SCROLL_RESERVE - 12)

        self.row_x = self.panel.x + ROW_MARGIN
        self.row_width = max(1, self.panel.width - 2 * ROW_MARGIN - SCROLL_RESERVE)

        # Начинка стоит по середине строки и шире положенного не расходится
        self.content_width = min(self.row_width, CONTENT_WIDTH)
        self.content_x = self.row_x + (self.row_width - self.content_width) // 2

        # Узкой строке начинку не режем, а ужимаем целиком: колонки прогресса
        # и награды отмеряются от правого края, значок и номер — от левого, и
        # весь недостаток ширины доставался названию. На 1024 под него
        # оставалось семьдесят пикселей — шрифт упирался в наименьший, а
        # описание налезало на дату
        self.width_scale = self.content_width / CONTENT_WIDTH

        # Кнопка и полоса выполнения стоят в подвале подложки, отступив от её
        # низа то же поле
        self.footer_top = self.panel.bottom - ROW_MARGIN - self.title_page.rect.height
        self.title_page.place(self.panel.right - ROW_MARGIN - self.title_page.rect.width,
                              self.footer_top)

        # Полоса выполнения идёт под начинкой строк, оставляя справа место
        # под подпись с процентом, но не дальше кнопки «Титульная»
        room = min(self.content_width,
                   self.title_page.rect.x - PROGRESS_GAP - self.content_x)
        self.progress_line = pygame.Rect(self.content_x, self.footer_top,
                                         max(1, room - PROGRESS_LABEL),
                                         PROGRESS_HEIGHT)

        # Полоса вкладок стоит по середине начинки, в пустой полосе между
        # верхом подложки и первой карточкой
        self.tabs = []
        titles = [get_font(custom_font(1), TABS_TEXT).render(title, True, (255, 255, 255))
                  for title, _fits in TABS]
        strip = sum(title.get_width() for title in titles) + TABS_GAP * (len(titles) - 1)

        left = self.content_x + (self.content_width - strip) // 2
        for title in titles:
            self.tabs.append(pygame.Rect(left, TABS_TOP, title.get_width(), TABS_HEIGHT))
            left += title.get_width() + TABS_GAP

        self.place_rows()

    def place_rows(self):
        """Где начинается список, сколько строк в него влезает и какой доли.

        Низ отмеряем по полосе выполнения, а не по нижнему затемнению, каким
        он был раньше: то тянулось вместе с высотой холста и на 1341 занимало
        уже три сотни пикселей. Строки, попавшие под него, просто пропадали —
        на глаз место под ними оставалось свободным.

        На низком холсте карточек помещалось две, и список переставал быть
        списком. Ради третьей карточки строку ужимаем — вместе с ней в той же
        доле едут значок, полоска прогресса и кегли надписей, — но не сильнее
        MIN_ROW_SCALE: мельче она читается хуже, чем прокручивается. Где и
        полноразмерных строк помещается три, ничего не ужимаем.
        """
        self.list_top = LIST_TOP
        self.list_bottom = self.footer_top - LIST_GAP

        room = self.list_bottom - self.list_top
        gap = ROW_STEP - ROW_HEIGHT

        # Строка идёт в той доле, какую позволила ширина; зазор последней
        # строке не нужен — он идёт после неё
        self.scale = self.width_scale
        self.visible = max(1, int((room + gap * self.scale) // (ROW_STEP * self.scale)))

        if self.visible < MIN_ROWS:
            tighter = room / (MIN_ROWS * ROW_HEIGHT + (MIN_ROWS - 1) * gap)
            if tighter >= self.width_scale * MIN_ROW_SCALE:
                self.scale = min(self.width_scale, tighter)
                self.visible = MIN_ROWS

        # Округляем вниз: от округления к ближайшему три ужатых строки
        # выходили на пиксель длиннее отведённого им места
        self.row_height = int(ROW_HEIGHT * self.scale)
        self.row_step = int(ROW_STEP * self.scale)

        # Полоса кончается вместе с последней карточкой, а не там, где
        # кончается отведённое списку место: до полосы выполнения остаётся
        # немного пустоты, и в ней полоса наезжала на кнопку «Титульная»
        self.list_tail = (self.list_top + self.visible * self.row_step
                          - (self.row_step - self.row_height))

        # Полоса — по середине отведённого ей места, а не впритык к строке
        self.scrollbar.place(self.row_x + self.row_width
                             + (SCROLL_RESERVE - self.bar_width) // 2,
                             self.list_top, self.list_tail, self.bar_width)

        self.show_row(self.row)
        self.glide.snap(self.row)
        self.cursor_at.snap(self.cursor)

    def repeat_spots(self):
        """Галочки полосы прокрутки: зажатая листает, пока её держат"""
        return self.scrollbar.up, self.scrollbar.down

    def move_lit(self, passed):
        """Подвинуть список к выбранной строке — раз в кадр.

        Полосе прокрутки сообщаем то же самое: ползунок едет вместе со
        списком, а не прыгает на место, пока тот ещё в пути.
        """
        super().move_lit(passed)

        self.glide.step(self.row, passed)
        self.cursor_at.step(self.cursor, passed)
        self.scrollbar.move(passed)
        self.glow.step(set() if self.pointed_tab is None else {self.pointed_tab},
                       passed)

        if self.leaving_tab is not None and not self.leaving_tab[1].step(0, passed):
            self.leaving_tab = None

        self.scrollbar.follow(self.row, len(self.listed), self.visible,
                              shown=self.glide.at)

    def list_area(self):
        """Место списка: по нему же его и обрезают при переезде"""
        return pygame.Rect(0, self.list_top, self.size[0],
                           max(1, self.list_tail - self.list_top))

    def show_row(self, row):
        """Поставить это достижение первым в списке, не выходя за края"""
        self.row = min(max(row, 0), self.rows_below())
        self.scrollbar.follow(self.row, len(self.listed), self.visible,
                              shown=self.glide.at)

    def scroll(self, step):
        """Прокрутить список на строку вверх или вниз"""
        self.show_row(self.row + step)

    def point(self, index):
        """Поставить курсор на это достижение и довести список до него"""
        if not self.listed:
            return  # вкладка пуста — курсору не на чем стоять

        index = min(max(index, 0), len(self.listed) - 1)
        if index == self.cursor:
            return

        self.sound.play()
        self.cursor = index

        # Список едет за курсором, а не наоборот: ушёл за край окна — вернём
        if self.cursor < self.row:
            self.show_row(self.cursor)
        elif self.cursor >= self.row + self.visible:
            self.show_row(self.cursor - self.visible + 1)

    def leave_button(self):
        """Вернуть выбор с кнопки на карточки"""
        if self.on_button:
            self.on_button = False
            self.title_page.hover = False

    def step(self, row):
        """Перейти к этой строке и щёлкнуть, если сдвинулись"""
        was = self.row
        self.show_row(row)

        if self.row != was:
            self.sound.play()

    def handle(self, event):
        """Титульная по кнопке, список — колесом, стрелками и полосой"""
        # Кнопка и вкладки срабатывают по отпусканию, полоса прокрутки — по
        # нажатию: за ползунок берутся, чтобы вести, а не чтобы отпустить
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.scrollbar.release()

            if event.button != 1:
                # Колесо не щёлкает: щелчок на каждый зубец стал бы треском
                if event.type == pygame.MOUSEBUTTONDOWN and event.button in (4, 5):
                    self.scroll(-1 if event.button == 4 else 1)

                return

            if self.clicked(event, self.title_page, sound=self.sound):
                self.close("titles")
                return

            for index, tab in enumerate(self.tabs):
                # Щёлкает вкладка, которая правда откроется: на своей же
                # щелчок означал бы, что что-то произошло
                if self.clicked(event, tab,
                                sound=None if index == self.tab else self.sound):
                    self.open_tab(index, sound=False)
                    return

            if event.type == pygame.MOUSEBUTTONDOWN:
                row = self.scrollbar.press(event.pos)
                if row is not None:
                    # Взявшись за ползунок, никуда не едем — но щёлкаем:
                    # игрок должен слышать, что взялся
                    self.sound.play() if row == self.row else self.step(row)

        elif event.type == pygame.MOUSEMOTION:
            # Мышь двинулась — выбор снова её, как и прицел в бою
            self.on_button = False
            self.title_page.track(event.pos)

            # Курсор идёт за мышью — как в настройках и на титулах.
            #
            # Карточку, которая видна не целиком, курсору не отдаём.
            # Запасная стоит под полосой выполнения и обрезана вместе с
            # ней: уводя мышь вниз, игрок отправлял обводку на карточку,
            # которой на экране нет. То же и с верхней на переезде.
            area = self.list_area()
            for index, rect in enumerate(self.card_rects, start=self.first_card):
                if area.contains(rect) and rect.collidepoint(event.pos):
                    self.cursor = index
                    break

            self.scrollbar.point(event.pos)

            self.pointed_tab = next(
                (index for index, tab in enumerate(self.tabs)
                 if tab.collidepoint(event.pos)), None)

            row = self.scrollbar.drag(event.pos[1])
            if row is not None:
                self.show_row(row)

        elif event.type == pygame.KEYDOWN:
            # Tab листает вкладки — так же, как разделы настроек, и так же
            # с Shift назад
            if event.key == pygame.K_TAB:
                self.open_tab((self.tab + tab_step(event)) % len(TABS))
                return

            # На кнопке Enter её жмёт, стрелка вверх возвращает к карточкам,
            # а любая другая клавиша списка — и возвращает, и делает своё
            if self.on_button:
                if event.key == pygame.K_RETURN:
                    self.sound.play()
                    self.close("titles")
                    return

                if event.key == pygame.K_DOWN:
                    return  # ниже кнопки ничего нет

                self.leave_button()
                if event.key == pygame.K_UP:
                    self.sound.play()
                    return

            # Стрелка вниз с последней карточки — на кнопку под списком
            elif event.key == pygame.K_DOWN and self.cursor >= len(self.listed) - 1:
                self.sound.play()
                self.on_button = True
                return

            # Клавиши водят курсор, а список идёт следом: прежде они гоняли
            # список, а стоять в нём было не на чем
            index = scrolled_row(event.key, self.cursor, self.scrollbar,
                                 len(self.listed) - 1)
            if index is not None:
                self.point(index)

    def paint(self):
        """Список достижений и полоса выполнения под ним"""
        self.screen.blit(self.fon, (0, 0))
        draw_panel(self.screen, self.panel)

        achievement_sprites, y, text, text_achievements = pygame.sprite.Group(), self.list_top, [
            ["Достижения", (255, 255, 255), 50, 50, 50, 1],
            [f"{self.completed}%", (255, 255, 255), self.progress_line.right + 25,
             self.footer_top, 25, 1]], []
        rows, bars = [], []
        row_x, row_width = self.row_x, self.row_width
        inside, column = self.inside, self.column

        # Всё, что внутри строки, отсчитывается от начинки, а не от краёв
        # строки: строка тянется за экраном, начинка — нет
        content_x, content_right = self.content_x, self.content_x + self.content_width

        # Собираем только то, что видно. Раньше складывались все тридцать
        # строк на каждом кадре, а лишние потом закрывались полосами — и та,
        # что попадала на их край, оказывалась обрезана посередине.
        # Список едет плавно: показываемое место дробное, поэтому берём на
        # строку больше и сдвигаем начало на её недоеханную часть. Лишнее
        # обрежется по краям области списка — иначе карточки вылезли бы на
        # полосу вкладок сверху и на полосу выполнения снизу.
        first = int(self.glide.at)
        y -= round((self.glide.at - first) * self.row_step)

        shown = self.listed[first:first + self.visible + 1]
        for i, achievement in enumerate(shown, start=first + 1):
            progress = achievement[self.columns["progress"]]
            name = achievement[self.columns["name"]]
            note = achievement[self.columns["description"]]

            # Подложку строки рисуем: раньше это была картинка под
            # конкретную высоту экрана и одной фиксированной ширины
            rows.append((pygame.Rect(row_x, y, row_width, self.row_height),
                         ROW_COLORS[str(progress).split(".")[0]]))

            # Значок и рамка едут в той же доле, что и сама строка: на низком
            # холсте она ужата ради третьей карточки
            picture = f"frame_{achievement[self.columns['difficulty']]}.png"
            frame = pygame.sprite.Sprite()
            create_sprite(frame, picture, content_x + column(ROW_FRAME), y + inside(25),
                          achievement_sprites, transform=self.shrunk(picture))

            try:
                picture = achievement[self.columns["image"]]
                image = pygame.sprite.Sprite()
                create_sprite(image, picture, content_x + column(ROW_IMAGE), y + inside(30),
                              achievement_sprites, transform=self.shrunk(picture))
            except TypeError:
                pass

            progress_x = content_right - column(ROW_PROGRESS)
            reward_x = content_right - column(ROW_REWARD)
            name_x = content_x + column(ROW_NAME)

            # Место под название зависит от ширины окна, поэтому шрифт
            # подбираем: иначе длинные названия наезжали на «Прогресс»
            space = progress_x - name_x - column(20)
            name_size = fit_size(name, custom_font(1), inside(50), space)
            note_size = fit_size(note, custom_font(2), inside(20), space)

            # Прогресс — полоской, а не числом: по ней с одного взгляда видно,
            # насколько достижение близко. Само число подписано внутри —
            # точное значение никуда не делось
            bars.append((pygame.Rect(progress_x, y + inside(CARD_BAR_TOP),
                                     column(CARD_BAR[0]), inside(CARD_BAR[1])), progress))

            text_achievements.extend([[str(i), (255, 255, 255), content_x + column(ROW_NUMBER),
                                       y + inside(25), inside(50), 1],
                                      [name, (255, 255, 255), name_x, y + inside(25),
                                       name_size, 1],
                                      [note, (192, 192, 192), name_x, y + inside(100),
                                       note_size, 2],
                                      ["Прогресс", (192, 192, 192), progress_x, y + inside(10),
                                       inside(25), 2],
                                      ["Награда", (192, 192, 192), reward_x, y + inside(10),
                                       inside(25), 2],
                                      [f"{achievement[self.columns['experience']]} XP", (255, 255, 255),
                                       reward_x, y + inside(45), inside(40), 1],
                                      [achievement[self.columns['date_of_completion']], (255, 255, 255),
                                       progress_x, y + inside(100), inside(25), 2]])
            if achievement[self.columns["title"]] is not None:
                text_achievements.append([self.title_names[achievement[self.columns["title"]]], (255, 255, 0),
                                          reward_x, y + inside(100), inside(25), 1])

            # «Начать новую игру» стирает достижения начисто, и заработать их
            # придётся заново — но площадка своё помнит. Говорим об этом там,
            # где у выполненного стоит дата: у невыполненного место пустует.
            if progress != 1:
                # Площадка своё помнит, даже когда в игре достижение стёрли.
                # Точной даты она не отдаёт — только грубое «3 года назад», —
                # и если не отдала даже этого, остаётся одна пометка.
                when = self.earned.get(achievement[self.columns.get("gamejolt_id", -1)])
                room = reward_x - progress_x - column(10)

                if when is not None:
                    lines = [(EARNED_NOTE, EARNED_TOP)]
                    if when:
                        lines.append((when, EARNED_TOP + EARNED_STEP))

                    for line, top in lines:
                        text_achievements.append(
                            [line, EARNED_COLOR, progress_x, y + inside(top),
                             fit_size(line, custom_font(2), inside(EARNED_TEXT), room), 2])

            y += self.row_step

        # Полоса вкладок: открытая белая и подчёркнута, закрытая серая, а под
        # мышью — жёлтая. Ровно так же устроены разделы настроек.
        #
        # С тенью: подложка приглушает фотографию вдвое, а на светлом её
        # месте — золото кубка — приглушённое остаётся серым в те же
        # полтона, что и закрытая вкладка. Она пропадала там начисто, да и
        # белой открытой оставалось немногим больше.
        for index, (rect, (title, _fits)) in enumerate(zip(self.tabs, TABS)):
            colour = (255, 255, 255) if index == self.tab else \
                self.glow.colour(index, (128, 128, 128))
            blit_text(self.screen, get_font(custom_font(1), TABS_TEXT), title,
                      (rect.x, rect.centery), colour, anchor="midleft")

            if index == self.tab:
                pygame.draw.line(self.screen, colour, (rect.x, rect.bottom - 6),
                                 (rect.right, rect.bottom - 6), 3)

        # Пустая вкладка выглядела бы поломкой: список есть, а в нём ничего
        if not self.listed:
            blit_text(self.screen, get_font(custom_font(1), 40), TABS_EMPTY,
                      (self.content_x + self.content_width // 2,
                       (self.list_top + self.list_bottom) // 2),
                      (128, 128, 128), anchor="center")

        if self.on_button:
            self.title_page.hover = True
        self.title_page.paint(self.screen)

        # Жёлоб и заливка теми же цветами, что у невыполненной и выполненной
        # строки: полоса и есть их доля
        draw_panel(self.screen, self.progress_line, ROW_COLORS["0"], PROGRESS_RADIUS)
        filled = round(self.progress_line.width * self.completed / 100)
        if filled:
            draw_panel(self.screen,
                       pygame.Rect(self.progress_line.topleft,
                                   (max(filled, PROGRESS_RADIUS * 2), PROGRESS_HEIGHT)),
                       ROW_COLORS["1"], PROGRESS_RADIUS)

        # Всё, что относится к строкам, рисуем в границах списка: на переезде
        # верхняя и нижняя карточки видны наполовину, и без обрезки они
        # налезли бы на полосу вкладок и на полосу выполнения
        # Обрезаем ровно по видимым карточкам, а не по всему месту под
        # список: под последней остаётся немного пустоты, и запасная карточка
        # выглядывала бы в неё, стоя на месте
        self.screen.set_clip(self.list_area())

        self.card_rects = [rect for rect, _colour in rows]
        self.first_card = first
        for _index, (rect, color) in enumerate(rows, start=first):
            draw_panel(self.screen, rect, color, ROW_RADIUS)

        achievement_sprites.draw(self.screen)

        for rect, share in bars:
            self.paint_bar(rect, share)

        for j in text_achievements:
            put_text(self.screen, j, self.panel)

        # Карточка под курсором обведена жёлтым: иначе не видно, где стоишь, —
        # ни с клавиатуры, ни мышью. Рамка едет отдельно от карточек: она
        # догоняет выбранную, пока список догоняет свою строку, и на месте
        # между ними её видно на обеих сразу. Пока выбор на кнопке, рамки
        # нет: подсвечено одно место — то, что нажмёт Enter.
        if rows and not self.on_button:
            pygame.draw.rect(
                self.screen, HIGHLIGHT,
                pygame.Rect(row_x,
                            self.list_top
                            + round((self.cursor_at.at - self.glide.at) * self.row_step),
                            row_width, self.row_height),
                CARD_BORDER, border_radius=ROW_RADIUS)

        # Уходящая вкладка гаснет поверх пришедшей. Прозрачность в квадрате,
        # как у значений настроек: при простом перекрестном проявлении оба
        # списка на середине пути видны почти в полную силу и читаются кашей.
        if self.leaving_tab is not None:
            picture, glide, _size = self.leaving_tab
            picture.set_alpha(round(255 * glide.at ** 2))
            self.screen.blit(picture, self.list_area())

        self.screen.set_clip(None)

        if self.scrollbar.needed():
            self.scrollbar.paint(self.screen)

        self.sprites.draw(self.screen)

        for j in text:
            put_text(self.screen, j, self.panel)

    def inside(self, value):
        """Высота или кегль внутри строки в её нынешней доле"""
        return max(1, round(value * self.scale))

    def column(self, value):
        """Отступ по горизонтали в доле, какую позволила ширина.

        Долей две: строку ужимает и узкий экран, и низкий. Низкий не трогает
        колонки — от него строка становится короче, а не уже, — иначе от
        одной лишь высоты окна разъезжалось расстояние от названия до
        прогресса.
        """
        return max(1, round(value * self.width_scale))

    def shrunk(self, image):
        """Размер картинки в доле строки; None — строка полного размера"""
        return None if self.scale == 1 else size_of(image, self.scale)

    def paint_bar(self, rect, share):
        """Полоска прогресса в карточке с числом внутри"""
        draw_panel(self.screen, rect, CARD_BAR_TRACK, CARD_BAR_RADIUS)

        filled = round(rect.width * share)
        if filled:
            draw_panel(self.screen,
                       pygame.Rect(rect.topleft,
                                   (max(filled, CARD_BAR_RADIUS * 2), rect.height)),
                       CARD_BAR_FILL, CARD_BAR_RADIUS)

        text = get_font(custom_font(1), self.inside(CARD_BAR_TEXT)).render(
            f"{int(share * 100)}%", True, (255, 255, 255))
        self.screen.blit(text, text.get_rect(center=rect.center))

    def set_progress(self, number, i, add=False, user=None):
        """Установить прогресс"""
        try:
            with PENDING_LOCK:
                current = storage.progress(self.path_achievements, i)
                if current is None or current == 1:
                    return

                result = min(current + number if add else number, 1)
                if result != 1:
                    storage.set_progress(self.path_achievements, i, result)
                    return

                # Сначала владелец, затем выдача: при обрыве между записями
                # сверка не успеет увидеть выполненное достижение без ника.
                player = user.username if user else player_name()
                remember_pending(self.path, i, player)
                xp, _title, gjid, name, image = storage.complete(
                    self.path_achievements, i, datetime.now().date().strftime("%d.%m.%Y"))
        except (OSError, OperationalError):
            save_failed()
            return False
        saved = save_change(reward_achievement, self.path_statistic, i, xp)

        if user:
            # Трофей уезжает отдельным потоком: запрос идёт через urllib и
            # ждёт ответа до пяти секунд, а стоит он посреди кадра — игра на
            # это время замирала ровно в момент получения достижения.
            # Не доехавшее уедет при следующем запуске, отметка sync для того
            # и нужна.
            Thread(target=self.sync, args=(user, i, gjid), daemon=True).start()

        # Плашку показываем отсюда: тогда её видно на том экране, где
        # достижение и получено, а не только по возвращении в меню
        notify(name, image, number=i)

        return saved

    def sync(self, user, i, gjid):
        """Отправить трофей в GameJolt; вызывается из отдельного потока.

        Ловим и запись отметки, а не только сеть: пишет её посторонний поток,
        а главный в это время правит ту же базу — за одну партию достижений
        набегает до одиннадцати, и потоков столько же. Упади здесь что-нибудь,
        поток умер бы молча, а отметка потерялась. Не отмеченное уедет при
        следующем запуске, так что промолчать здесь безопаснее, чем упасть.
        """
        try:
            if user.add_achieved(gjid):
                mark_trophy_synced(self.path_achievements, i, 1, user.username)
        except Exception:
            pass  # сеть подвела или база занята — отправим при следующем запуске


class Titles(Screen):
    """Титульная"""

    KEYS_HELP = (("Стрелки", "по карточкам титулов"),
                 ("Enter", "надеть или снять титул"))


    click = os.path.join("data", os.path.join("sound", "click.ogg"))

    def __init__(self, screen, fps, path):
        self.path_config, self.path_achievements, self.path_statistic = os.path.join(
            path, "config.json"), os.path.join(path, "achievements.sqlite"), os.path.join(
            path, "statistic.json")
        self.path = path

        self.title_sprites = pygame.sprite.Group()

        #: Карточка, на которой стоят: по ней ходят стрелки, её нажимает
        #: Enter. Идёт за мышью, поэтому наводиться и жать можно вперемешку.
        self.cursor = 0

        #: Где сейчас рамка выбранной карточки — в пикселях, а не в номере
        #: карточки. Карточки стоят сеткой, и с конца ряда на начало
        #: следующего номер шагает на единицу, а рамка — влево и вниз: по
        #: номеру она проехала бы через середину ряда, чего на экране нет.
        self.ring_x, self.ring_y = Glide(), Glide()

        self.read_titles()

        super().__init__(screen, fps)

    def read_titles(self):
        """Перечитать титулы из базы.

        Читаем при каждой сборке экрана, а не один раз при создании: экран
        живёт весь заход в него, и титул, открывшийся за это время, иначе
        появился бы только после перезапуска игры.
        """
        rows, self.columns = storage.fetch_titles(self.path_achievements)

        # Открытые титулы наверх, дальше по id
        self.titles = sorted(rows, key=lambda row: (int(row[self.columns["completed"]]),
                                                    -int(row[self.columns["id"]])),
                             reverse=True)

        #: Когда какой титул открыт — под открытыми пишем дату вместо условия
        self.dates = storage.title_dates(self.path_achievements)

    def build(self):
        """Разложить карточки титулов под текущую ширину"""
        self.fon = cover("fon_5.png", self.size)
        self.read_titles()
        self.panel = panel_rect(self.size)

        for sprite in list(self.title_sprites):
            sprite.kill()

        self.text = [["Титульная", (255, 255, 255), 50, 50, 50, 1]]

        #: Кнопка -> id титула: надеть и снять
        self.apply_buttons = {}
        self.remove_buttons = {}

        #: Карточки: место, цвет и скругление. Рисуются, а не берутся
        #: картинкой; скругление ужимается вместе с карточкой
        self.cards = []

        # Сетка два на два по середине подложки, а не экрана: раньше
        # карточки отмерялись от краёв холста и на 1024 вылезали за подложку
        # на четыре десятка пикселей с каждой стороны — две по пятьсот в неё
        # просто не помещаются.
        #
        # Не помещаются — ужимаем: карточка нарисована картинкой, поэтому
        # вместе с ней в той же доле едут значок, кнопка и кегли надписей.
        scale = min(1.0,
                    (self.panel.width - TITLES_GAP * 3) / (CARD_WIDTH * 2),
                    (self.panel.height - TITLES_GAP * 3) / (CARD_HEIGHT * 2))
        card = (round(CARD_WIDTH * scale), round(CARD_HEIGHT * scale))

        # Зазор одинаков по обеим осям — берём меньший из того, что позволяют
        # ширина и высота, иначе по узкой стороне карточки не влезут.
        gap = max(0, min((self.panel.width - card[0] * 2) // 3,
                         (self.panel.height - card[1] * 2) // 3))

        column_x = (self.panel.x + (self.panel.width - card[0] * 2 - gap) // 2,)
        column_x += (column_x[0] + card[0] + gap,)
        top = self.panel.y + (self.panel.height - card[1] * 2 - gap) // 2

        def put(sprite, image, x, y):
            """Спрайт карточки в её доле"""
            create_sprite(sprite, image, x, y, self.title_sprites,
                          transform=None if scale == 1 else size_of(image, scale))

        # Колонки базы берём по именам, а не по номерам: с номерами уже
        # разъезжались достижения, когда в их таблице прибавилось поле
        number, name, access, completed, picture = (
            self.columns["id"], self.columns["name"], self.columns["access"],
            self.columns["completed"], self.columns["image"])

        worn = get_values(self.path_statistic, "title")[0]

        # Что делает Enter на каждой карточке: надеть, снять или ничего,
        # если титул ещё не открыт. Порядок тот же, что у карточек.
        self.actions = [None if title[completed] != 1
                        else ("снять" if worn == str(title[number]) else "надеть")
                        for title in self.titles]
        self.cursor = min(self.cursor, max(0, len(self.titles) - 1))

        def inside(value):
            """Отступ внутри карточки в её доле"""
            return round(value * scale)

        a, b = column_x[0], top
        for title in self.titles:
            self.cards.append((pygame.Rect(a, b, inside(CARD_WIDTH), inside(CARD_HEIGHT)),
                               ROW_COLORS[str(title[completed])], inside(CARD_RADIUS)))
            put(pygame.sprite.Sprite(), title[picture], a + inside(25), b + inside(25))

            if title[completed] == 1:
                worn_now = worn == str(title[number])
                button = Button("Снять" if worn_now else "Надеть",
                                width=inside(BUTTON_WIDTH), height=inside(BUTTON_HEIGHT))
                button.place(a + inside(125), b + inside(150))

                # кнопка и id титула, к которому она принадлежит
                target = self.remove_buttons if worn_now else self.apply_buttons
                target[button] = title[number]

            # Под открытым титулом — когда он открыт, под закрытым — что для
            # этого сделать. Условие висело и на открытых: указание к
            # действию, которое делать уже не надо.
            if title[completed] == 1:
                note = (f"Открыт {self.dates[title[number]]}"
                        if title[number] in self.dates else "Открыт")
            else:
                note = title[access]

            self.text.extend(
                [[title[name], (255, 255, 255), a + inside(150), b + inside(25),
                  inside(50), 1],
                 [note, (192, 192, 192), a + inside(150), b + inside(100),
                  inside(15), 2]])

            if a == column_x[0]:
                a = column_x[1]
            else:
                a, b = column_x[0], top + card[1] + gap

        # Другой размер холста — другая сетка: рамке ехать неоткуда
        if self.cards:
            self.ring_x.snap(self.cards[self.cursor][0].x)
            self.ring_y.snap(self.cards[self.cursor][0].y)

    def wear(self, index):
        """Надеть или снять титул этой карточки; закрытый не трогаем"""
        if not 0 <= index < len(self.actions) or self.actions[index] is None:
            return

        number = self.titles[index][self.columns["id"]]
        self.sound.play()
        if save_change(set_statistic, self.path_statistic,
                       "not" if self.actions[index] == "снять" else number,
                       key="title", add=False):
            self.close("replay")

    def move_lit(self, passed):
        """Подвинуть рамку к выбранной карточке — раз в кадр"""
        super().move_lit(passed)

        if not self.cards:
            return

        goes_to = self.cards[self.cursor][0]

        self.ring_x.step(goes_to.x, passed)
        self.ring_y.step(goes_to.y, passed)

    def on_key(self, key):
        """Стрелки ходят по карточкам, Enter надевает или снимает"""
        steps = {pygame.K_LEFT: -1, pygame.K_RIGHT: 1,
                 pygame.K_UP: -CARD_COLUMNS, pygame.K_DOWN: CARD_COLUMNS}

        if key in steps:
            moved = min(max(self.cursor + steps[key], 0), len(self.titles) - 1)
            if moved != self.cursor:
                self.sound.play()
                self.cursor = moved

        elif key == pygame.K_RETURN:
            self.wear(self.cursor)

    def handle(self, event):
        """Надеть или снять титул: экран после этого перезапускают"""
        if event.type == pygame.KEYDOWN:
            self.on_key(event.key)
            return

        if event.type == pygame.MOUSEMOTION:
            # Курсор идёт за мышью: наводиться и жать можно вперемешку
            for index, (card, _colour, _radius) in enumerate(self.cards):
                if card.collidepoint(event.pos):
                    self.cursor = index
                    break

            # Кнопки карточек подсвечиваются под мышью, как все остальные:
            # экран отбрасывал всё, кроме нажатия, и до них движение не
            # доходило
            for button in (*self.apply_buttons, *self.remove_buttons):
                button.track(event.pos)
            return

        if event.type not in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP) \
                or event.button != 1:
            return

        # Кнопки карточек срабатывают по отпусканию: титул надевают нарочно,
        # и промахнувшееся нажатие можно увести с кнопки
        for button, number in self.apply_buttons.items():
            if self.clicked(event, button, sound=self.sound):
                save_change(set_statistic, self.path_statistic, number, key="title", add=False)
                self.close("replay")
                return

        for button in self.remove_buttons:
            if self.clicked(event, button, sound=self.sound):
                save_change(set_statistic, self.path_statistic, "not", key="title", add=False)
                self.close("replay")
                return

    def paint(self):
        """Меню титулов"""
        self.screen.blit(self.fon, (0, 0))
        draw_panel(self.screen, self.panel)

        # Карточки — под всем, что на них стоит: значок, кнопка, подписи
        for card, colour, radius in self.cards:
            draw_panel(self.screen, card, colour, radius=radius)

        self.sprites.draw(self.screen)
        self.title_sprites.draw(self.screen)

        for button in (*self.apply_buttons, *self.remove_buttons):
            button.paint(self.screen)

        # Карточка, на которой стоят, обведена жёлтым — иначе с клавиатуры не
        # видно, куда нажмёт Enter. Рамку кладём поверх всего, что на карточке:
        # значка, кнопки и подписей, — иначе на переезде она ныряет под них и
        # выныривает обратно.
        if self.cards:
            card, _colour, radius = self.cards[self.cursor]
            pygame.draw.rect(self.screen, HIGHLIGHT,
                             pygame.Rect(round(self.ring_x.at), round(self.ring_y.at),
                                         card.width, card.height),
                             CARD_BORDER, border_radius=radius)

        for j in self.text:
            put_text(self.screen, j, self.panel)
