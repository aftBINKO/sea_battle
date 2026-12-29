from .window import (restart, terminate, present, get_events, design_size, available_sizes,
                     match_desktop, offered_mode, screen_mode, set_rumble, set_volume,
                     switches_monitor)
from .draw import create_sprite, draw_panel, panel_band, panel_rect, put_text, blit_text, \
    DIFFICULTIES, TEXT_SIZE, BUTTON_HOVER_DARK, BUTTON_WIDTH, ARROW_SIZE, Button, \
    draw_arrow, download_glyph, heart_glyph, \
    put_sprite, scroll_width, scrolled_row, set_motion, Glide, Glow, Scrollbar, \
    HIGHLIGHT
from .assets import cover, load_image, add_fon, custom_font, get_font, scale_logo, \
    fit_size, play_sound
from .screen import AGAIN_WAIT, Screen, tab_step
from . import updates
from .notify import save_change, save_failed
from .place import key_names
from .support import BOOSTY_URL, DISCORD_URL
from .saves import version, get_values, reset_saves, set_values, get_setting, SETTING_VALUES, \
    SCREEN_SIZES, package

import webbrowser
import pygame
import os

from threading import Thread


class Settings(Screen):
    """Настройки"""

    KEYS_HELP = (("Вверх, вниз", "по строкам и кнопкам справа"),
                 ("Влево, вправо", "менять значение"),
                 ("Enter", "применить или нажать кнопку"),
                 ("Tab, Shift+Tab", "следующий или прошлый раздел"),
                 ("Правая кнопка мыши", "кнопки опасной зоны"))
    ESC_HELP = "назад; с неприменёнными правками — дважды"

    # Список допустимых значений один на всю игру: его же проверяет
    # восстановление сохранений при запуске
    values_screensize = SETTING_VALUES["screensize"][0]
    values_screenmode = SETTING_VALUES["screenmode"][0]
    values_fps = SETTING_VALUES["fps"][0]
    values_volume = SETTING_VALUES["volume"][0]
    values_difficulty = SETTING_VALUES["difficulty"][0]
    values_theme = SETTING_VALUES["theme"][0]
    values_vsync = [False, True]
    values_smoothing = [False, True]
    values_animation = [False, True]
    values_rumble = [False, True]

    #: Настройки, ради которых окно приходится пересоздавать. Тема и
    #: сложность читаются экранами заново, окно из-за них моргать не должно.
    WINDOW_SETTINGS = ("screensize", "screenmode", "fps", "vsync", "smoothing")

    #: Разделы: подпись и настройки, которые в нём показываются. Раньше все
    #: восемь строк стояли подряд и упирались в опасную зону — на холсте 768
    #: между ними не оставалось ни пикселя.
    #: Режим стоит выше размера: он и решает, можно ли размер выбирать.
    #: Громкость — последней строкой, ниже всего, что про картинку.
    TABS = (
        ("Геймплей", ("difficulty", "theme", "animation", "rumble")),
        ("Видео и звук", ("screenmode", "screensize", "fps",
                          "vsync", "smoothing", "volume")),
    )

    #: Ширина блока настроек: от подписи до правой стрелки. Блок стоит по
    #: середине холста — прежде он жался к левому краю полосы, и на широком
    #: экране весь экран выглядел сдвинутым влево.
    ROWS_WIDTH = 850

    #: Внутри блока: колонка значений и две стрелки, от его левого края
    VALUE_COLUMN = 400
    ARROW_LEFT = 350
    ARROW_RIGHT = 800

    #: На сколько значение сдвигается при листании и до какой прозрачности
    #: доходит уезжающее.
    #:
    #: Сдвиг короткий нарочно. Сперва значение уезжало во всю колонку, а лишнее
    #: обрезалось по её краям — и приезжающее какое-то время стояло с отрезанным
    #: хвостом: у «д» и «р» отсекало выносные элементы, и в конце пути они
    #: «вставали обратно». Теперь никто ничего не режет: старое расходится, новое
    #: проявляется, и оба целы на каждом кадре.
    #:
    #: Двадцать четыре пикселя: самая широкая подпись — «Смена дня и ночи», 364
    #: пикселя, — со сдвигом занимает 388 из 400 отведённых и до стрелки не
    #: достаёт.
    VALUE_NUDGE = 24

    #: Первая строка раздела и шаг между строками. Это предпочтительные
    #: значения: `build` кладёт настоящие в `top` и `step`, и на низком холсте
    #: шаг выходит меньше. Строки стоят на месте при любой высоте, а опасная
    #: зона привязана к низу холста — на 720 они встречались.
    ROW_TOP = 190
    ROW_STEP = 50

    #: Зазор между низом последней строки и опасной зоной. Ровно двадцать:
    #: столько же требует `check_settings`, и на холсте 768 их и было ровно
    #: двадцать девять — попроси мы тридцать, шаг убавился бы и там, сдвинув
    #: вёрстку на высоте, где всё и так помещается.
    ROWS_GAP = 20

    top = ROW_TOP
    step = ROW_STEP

    #: Полоса разделов: где стоит и какой высоты
    TABS_TOP = 120
    TABS_HEIGHT = 50
    TABS_GAP = 40

    #: Опасная зона: высота и отступ её низа от низа холста. Высоту убавили,
    #: когда прибавилась восьмая строка настроек: на холсте 768 строки и зона
    #: сходились вплотную. Отступ снизу — тот же, что был до 1.4: зона и
    #: кнопки стояли в десяти пикселях от края подложки и липли к нему.
    DANGER_HEIGHT = 150
    DANGER_BOTTOM = 100

    #: Отступ зоны от левого края подложки — такой же, как у кнопок справа
    DANGER_INSET = 50

    #: Внутри зоны: отступ заголовка от её верха, отступы двух строк
    #: предупреждения, высота кнопок, поля от рамки до кнопок с боков и
    #: снизу, наименьший зазор между самими кнопками.
    #:
    #: Кнопки стояли в десяти пикселях от рамки снизу, в пятнадцати с боков,
    #: а от предупреждения их отделяли два. Полтораста пикселей на всё это
    #: впритык, поэтому подвинулось и остальное: заголовок выше, строки
    #: предупреждения плотнее, кнопки ниже ростом.
    DANGER_TITLE = 6
    DANGER_WARNING = (40, 62)
    DANGER_BUTTON = 40
    DANGER_MARGIN = 15
    DANGER_SIDE = 25
    DANGER_GAP = 30

    #: Своя подложка опасной зоны — плотнее общей. Общая приглушает
    #: фотографию вдвое, и на светлых её местах красное почти пропадало;
    #: этой красное отличается от фона вчетверо с половиной, как и просит
    #: WCAG от мелкого текста.
    DANGER_PLATE = (0, 0, 0, 210)

    #: Предупреждения экрана — о перезапуске и о неприменённых правках —
    #: одним оранжевым
    NOTE_COLOUR = (255, 165, 0)

    #: Подсказка после первой попытки уйти с неприменёнными правками
    LEAVE_HINT = "Изменения не применены — нажми ещё раз, чтобы выйти без них"

    #: Цвета кнопок — сняты с картинок, которые они заменили
    GREEN = (0, 255, 0)
    CYAN = (0, 255, 255)
    RED = (255, 0, 0)

    #: Предупреждение в зоне: строки, отступы им даёт DANGER_WARNING
    WARNING = ("Если вы уверены, нажмите ПКМ на нужную кнопку.",
               "Игра перезапустится и откроется здесь же")

    #: Все настройки — стрелки заводятся на каждую, показываются по разделу
    OPTIONS = tuple(name for _title, names in TABS for name in names)

    #: Подписи для экрана. В config.json значения остаются английскими,
    #: чтобы сохранения от прошлых версий читались без миграции.
    #: К разрешению дописана пропорция — по ней и выбирают под свой монитор.
    labels = {
        **{size: f"{size}, {aspect}" for size, aspect in SCREEN_SIZES.items()},
        False: "Выкл",
        True: "Вкл",
        "window": "Окно",
        "noframe": "Без рамки",
        "fullscreen": "Полный экран",
        "day": "День",
        "night": "Ночь",
        "by_time_of_day": "Смена дня и ночи",
    }

    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))

    def __init__(self, screen, fps, path):
        self.path_config = os.path.join(path, "config.json")
        self.path_statistic = os.path.join(path, "statistic.json")
        self.path_achievements = os.path.join(path, "achievements.sqlite")
        self.path = path

        # Разрешения показываем только те, что монитор умеет: чужое система
        # всё равно подменит ближайшим, а игрок будет думать, что выбрал его
        self.values_screensize = available_sizes(SETTING_VALUES["screensize"][0])

        # Через get_setting, а не get_values: новая настройка приезжает в
        # config.json со сменой версии, а до неё ключа в файле нет — и при
        # самом первом запуске, когда файл только распакован, тоже
        for key in SETTING_VALUES:
            allowed, default = SETTING_VALUES[key]
            setattr(self, f"value_{key}",
                    self.choice(allowed, get_setting(self.path_config, key, default), default))

        # Режимов тоже показываем столько, сколько их бывает на этой системе
        self.values_screenmode = [mode for mode in SETTING_VALUES["screenmode"][0]
                                  if offered_mode(mode) == mode]
        self.value_screenmode = self.choice(
            self.values_screenmode, offered_mode(get_values(self.path_config, "screenmode")[0]),
            SETTING_VALUES["screenmode"][1])

        # Номер разрешения считаем по показанному списку, а не по полному:
        # он короче, и индекс из полного в него не попадает
        self.value_screensize = self.choice(
            self.values_screensize, get_values(self.path_config, "screensize")[0],
            SETTING_VALUES["screensize"][1])

        #: Открытый раздел настроек
        self.tab = 0

        #: Строка, на которой стоят: её крутят колесом и стрелками клавиатуры.
        #: Идёт за мышью, поэтому наводиться и нажимать можно вперемешку.
        self.cursor = 0

        #: Кнопка, на которую ушёл выбор со строк; None — выбор на строках.
        #: Стрелки идут по кругу: после последней строки — «Разработчики»,
        #: затем «Применить», если есть что применять. Без этого титры с
        #: клавиатуры было не открыть
        self.focus = None

        #: Где подсветка сейчас. Догоняет строку, на которой стоят, и по пути
        #: перетекает с одной подписи на другую: жёлтое гаснет там, откуда
        #: ушли, и разгорается там, куда пришли.
        self.cursor_at = Glide()

        #: Стрелка под мышью — «сторона_настройка» или None
        self.hover = None

        #: Насколько разгорелись стрелки и разделы. Подписи строк уже
        #: перетекают из белого в жёлтое, и мигающие рядом стрелки
        #: выдавали бы, что подсветка тут двух сортов
        self.glow = Glow()

        #: Раздел под мышью; открытый и без того белый с чертой
        self.pointed_tab = None

        #: Уходящий раздел: снимок строк, какими они были кадр назад, и доля
        #: пути от единицы к нулю. Снимок берётся прямо с холста — собрать
        #: прежние строки заново нельзя, их состояние уже сменилось.
        self.leaving_tab = None

        #: Значения, которые сейчас переезжают: имя настройки -> куда едем,
        #: в какую сторону и что уезжает. Листаются они по кругу, поэтому
        #: ехать по номеру нельзя: с последнего на первый номер прыгает через
        #: весь список, а на экране это шаг вправо, как и всякий другой.
        self.sliding = {}

        # С чем пришли на экран: пока ничего не поменяли, применять нечего
        self.saved = self.values()

        #: Каким режимом открыто окно. Помним, чтобы заметить, что его
        #: переключили мимо экрана — клавишей F11
        self.mode_seen = screen_mode()

        super().__init__(screen, fps)

    @staticmethod
    def choice(values, value, default):
        """Номер значения в списке; незнакомое — не повод падать.

        Проверка сохранений смотрит, что ключ на месте, но не что значение
        игре знакомо. Значение не из списка — правка config.json руками или
        настройка от другой сборки — роняло игру на создании настроек, то
        есть сразу после заставки.
        """
        try:
            return values.index(value)
        except ValueError:
            pass

        try:
            return values.index(default)
        except ValueError:
            # Исходного значения тоже нет — например, список разрешений урезан
            # до тех, что умеет монитор, и привычного среди них не оказалось
            return 0

    def row(self, index):
        """Вертикальная позиция строки настроек по её номеру"""
        return self.top + self.step * index

    def band(self):
        """Полоса по середине холста, в которой стоит весь экран.

        Та же, что у подложек остальных экранов: они все свёрстаны под одну
        ширину, иначе на широком экране один экран выглядел карточкой по
        середине, а соседний — подложкой от края до края.
        """
        return panel_band(self.size)

    def shown(self):
        """Настройки открытого раздела"""
        return self.TABS[self.tab][1]

    #: Чем подписана строка разрешения в режимах, где его не выбирают. Пустое
    #: место там читалось бы как поломка, а выбранное значение обещало бы то,
    #: чего игрок не получит.
    SIZE_INSTEAD = {"window": "тянется за край окна",
                    "noframe": "во весь экран",
                    "fullscreen": "во весь экран"}

    @property
    def chooses_size(self):
        """Спрашивают ли разрешение в выбранном режиме.

        Только в полноэкранном: там его и правда выбирают — игра переключает
        монитор. В двух остальных размер берётся не из настройки, и строка
        разрешения спорила бы с тем, что видит игрок: в окне его задают
        мышью, без рамки он равен монитору. На Mac монитор не переключают
        совсем, и выбирать там нечего ни в каком режиме.
        """
        return (switches_monitor()
                and self.values_screenmode[self.value_screenmode] == "fullscreen")

    @property
    def size_instead(self):
        """Чем подписано разрешение там, где его не выбирают, — или ничего.

        В полноэкранном режиме подписи нет: там показывают само разрешение.
        """
        if self.chooses_size:
            return None
        return self.SIZE_INSTEAD.get(self.values_screenmode[self.value_screenmode])

    def label(self, value):
        """Русская подпись значения; незнакомое показываем как есть"""
        return self.labels.get(value, value)

    @property
    def difficulty(self):
        """Подпись и цвет выбранной сложности — те же, что в миссиях.

        Настройки перечисляют пять уровней, а нулевой в общем списке —
        обучение, оно доступно только в сюжете, отсюда сдвиг на единицу.
        """
        return DIFFICULTIES[self.value_difficulty + 1]

    def values(self):
        """Выбранные на экране значения — в том виде, в каком лягут в файл"""
        return {
            "screensize": self.values_screensize[self.value_screensize],
            "screenmode": self.values_screenmode[self.value_screenmode],
            "fps": int(self.values_fps[self.value_fps]),
            "volume": int(self.values_volume[self.value_volume]),
            "difficulty": self.values_difficulty[self.value_difficulty],
            "theme": self.values_theme[self.value_theme],
            "vsync": self.values_vsync[self.value_vsync],
            "smoothing": self.values_smoothing[self.value_smoothing],
            "animation": self.values_animation[self.value_animation],
            "rumble": self.values_rumble[self.value_rumble]
        }

    @property
    def changed(self):
        """Есть ли что применять"""
        return self.values() != self.saved

    def apply(self):
        """Действие "Применить\""""
        if not self.changed:
            return  # нечего применять — и окно пересоздавать незачем

        values = self.values()
        if not save_change(set_values, self.path_config, values):
            return

        # Громкость слышна сразу: окно ради неё не пересоздают, а звук
        # должен отозваться на «Применить», а не после перезапуска
        set_volume(values["volume"])

        # Анимации — тем же порядком: экран, с которого их выключили, обязан
        # замереть сразу, а не после перезапуска
        set_motion(values["animation"])
        set_rumble(values["rumble"])

        # Окно пересоздаём, только если поменялось то, что его задаёт: иначе
        # «Применить» без единой правки гасило экран на пару секунд
        window_changed = any(values[key] != self.saved[key] for key in self.WINDOW_SETTINGS)
        restart = self.needs_restart(values)
        self.saved = values
        self.quitting = 0

        if restart:
            return "restart"

        return "apply" if window_changed else "applied"

    def needs_restart(self, values=None):
        """Нужен ли перезапуск, чтобы разрешение вступило в силу.

        Режим монитора SDL меняет только при запуске: на живом полноэкранном
        окне второй вызов set_mode он пропускает, и выбранное разрешение не
        применялось вовсе. В окне и без рамки размер меняется на лету — там
        перезапуск ни к чему.

        Смотрим и на то, откуда идём: входя в полноэкранный из окна или из
        безрамочного, окно создаётся полноэкранным впервые, и разрешение
        встаёт сразу. Прежде перезапуска требовали и там — а сменить
        разрешение иначе, чем сперва переключив режим, в окне и нельзя:
        строка разрешения там спрятана.
        """
        values = values or self.values()

        return (switches_monitor()
                and self.saved["screenmode"] == "fullscreen"
                and values["screenmode"] == "fullscreen"
                and values["screensize"] != self.saved["screensize"])

    def build(self):
        """Расставить всё, что привязано к краям, под текущую ширину"""
        #: Сколько ещё ждём второй попытки уйти, мс; ноль — уход не начат.
        #: Экран собирают и на каждом новом заходе, и после «Разработчиков»:
        #: начатый уход туда не переносится, иначе вернувшегося из титров
        #: хватило бы одного Esc, чтобы потерять правки
        self.quitting = 0

        # Снимок уходящего снят с прежнего холста, и годен он, только пока
        # холст тот же. Пересобирают экран по двум поводам: сменили вкладку —
        # снимок для того и взят, — и растянули окно, где он лёг бы призраком
        # прежней ширины.
        if self.leaving_tab is not None and self.leaving_tab[2] != self.size:
            self.leaving_tab = None

        self.fon = cover("fon_3.png", self.size)

        # Версия читается из файла, а файл — с диска: пока строка стояла в
        # отрисовке, config.json открывался на каждом кадре. Поменяться она
        # за время, что экран открыт, не может.
        self.version = get_values(self.path_config, "version")[0]

        # Всё на экране считается от этой полосы, а не от краёв холста
        band = self.band()
        self.left = band.x

        # Подложка рисуется, а не берётся картинкой под конкретную высоту
        self.panel = panel_rect(self.size)

        if not hasattr(self, "arrows"):
            self.add_sprites()

        # Кнопки стоят вровень с опасной зоной, а не выше неё: над зоной
        # последняя строка настроек упиралась в «Разработчиков»
        top = self.size[1] - self.DANGER_BOTTOM - self.DANGER_HEIGHT
        self.developers.place(band.right - 350, top)
        self.apply_button.place(band.right - 350, self.size[1] - self.DANGER_BOTTOM - 50)

        # Опасную зону рисуем, а не берём картинкой 800 пикселей шириной:
        # при узком окне та налезала на кнопки справа. Шире восьмисот не
        # растягиваем — иначе две кнопки разъезжаются по краям пустой рамки.
        # Кнопки внутри зоны ужимаются под её ширину, поэтому отступ от края
        # подложки держится всегда: прежде его приходилось убавлять, чтобы
        # пара кнопок по 250 пикселей влезла рядом
        right = self.developers.rect.left - 20
        left = band.x + 50 + self.DANGER_INSET
        self.danger = pygame.Rect(left, top, min(right - left, 800), self.DANGER_HEIGHT)

        # Версия — в подвале подложки, под зоной: сверху её место понадобилось
        # строкам настроек, а здесь как раз остаётся полоса
        self.version_spot = (self.danger.x, (self.danger.bottom + self.panel.bottom) // 2)

        # Блок настроек по середине холста, а не у левого края полосы
        self.rows_x = max(band.x, (self.size[0] - self.ROWS_WIDTH) // 2)

        # Полоса разделов над строками, по середине той же колонки
        self.tabs = []
        titles = [get_font(custom_font(1), 40).render(title, True, (255, 255, 255))
                  for title, _names in self.TABS]
        row_width = sum(title.get_width() for title in titles) + self.TABS_GAP * (len(titles) - 1)

        left = self.rows_x + (self.ROWS_WIDTH - row_width) // 2
        for title in titles:
            self.tabs.append(pygame.Rect(left, self.TABS_TOP, title.get_width(),
                                         self.TABS_HEIGHT))
            left += title.get_width() + self.TABS_GAP

        # Стрелки стоят у строк открытого раздела; прочие рисовать незачем.
        #
        # Вся строка держится середины заглавной буквы. Подпись и значение
        # набраны разными шрифтами, а клались от одного верха — при подъёме
        # 43 и 36 буквы вставали на линиях в семи пикселях друг от друга, и
        # значение висело над своей подписью. Одной нижней линии, однако,
        # мало: заглавные у этих шрифтов разной высоты, и значение всё равно
        # читалось ниже подписи.
        #
        # По заглавной, а не по чернилам показанного слова: «Нормальный»
        # несёт знак над «й» и хвост под «р», «Окно» не несёт ничего, и
        # строка дёргалась бы при перелистывании.
        caps = {face: get_font(custom_font(face), 50).render(
            "Н", True, (255, 255, 255)).get_bounding_rect() for face in (1, 2)}
        cap_middle = {face: (box.top + box.bottom - 1) / 2 for face, box in caps.items()}

        self.middle = round(cap_middle[1])
        self.text_top = {face: int(cap_middle[1] - middle)
                         for face, middle in cap_middle.items()}

        # Шаг между строками. Обычно предпочтительный, но на низком холсте
        # строки упирались бы в опасную зону: они начинаются на одном и том же
        # месте при любой высоте, а зона привязана к низу. Тогда шаг убавляется
        # ровно настолько, чтобы разойтись с ней.
        #
        # Низ блока — не последняя строка, а стрелка под ней: она стоит по
        # середине заглавной буквы и свисает ниже букв.
        #
        # Считаем по самому длинному разделу, а не по открытому: иначе
        # «Геймплей» с двумя строками шёл бы одним шагом, а «Видео и звук» с
        # шестью — другим, и строки прыгали бы при перелистывании.
        rows = max(len(names) for _title, names in self.TABS)
        room = self.danger.top - self.ROWS_GAP - (
            self.middle + ARROW_SIZE // 2) - self.ROW_TOP

        self.top = self.ROW_TOP
        self.step = min(self.ROW_STEP, room // (rows - 1)) if rows > 1 else self.ROW_STEP

        # Стрелки — по той же середине
        middle = self.middle

        for index, name in enumerate(self.shown()):
            for side, column in (("left", self.ARROW_LEFT), ("right", self.ARROW_RIGHT)):
                self.arrows[f"{side}_{name}"].center = (
                    self.rows_x + column + ARROW_SIZE // 2, self.row(index) + middle)

        # Кнопки зоны стоят по её углам и ужимаются под её ширину: на узком
        # холсте пара по 250 слипалась бы и с рамкой, и друг с другом, а в
        # столбик они в зоне не помещаются — высоты на два ряда нет
        room = (self.danger.width - 2 * self.DANGER_SIDE - self.DANGER_GAP) // 2
        bottom = self.danger.bottom - self.DANGER_MARGIN

        for button in (self.recovery_settings, self.new_game):
            button.resize(min(BUTTON_WIDTH, room), self.DANGER_BUTTON)

        self.recovery_settings.place(self.danger.x + self.DANGER_SIDE,
                                     bottom - self.DANGER_BUTTON)
        self.new_game.place(self.danger.right - self.DANGER_SIDE - self.new_game.rect.width,
                            bottom - self.DANGER_BUTTON)



    def add_sprites(self):
        """Кнопки и стрелки выбора; ставятся один раз, дальше только двигаются

        Кнопки рисуются, а не берутся картинками: подпись видна в исходнике,
        погашенная и подсвеченная не требуют второго файла, а цвета взяты с
        прежних картинок пиксель в пиксель.
        """
        # Имя не apply: так называется метод, применяющий настройки
        self.apply_button = Button("Применить", self.GREEN)

        #: «сторона_настройка» -> место стрелки. Раньше на каждую из
        #: четырнадцати стрелок была своя ветка в разборе клика — по восемь
        #: строк каждая. Сами стрелки рисуются: цвет под мышью меняется без
        #: второй картинки.
        self.arrows = {f"{side}_{name}": pygame.Rect(0, 0, ARROW_SIZE, ARROW_SIZE)
                       for name in self.OPTIONS for side in ("left", "right")}

        self.developers = Button("Разработчики", self.CYAN)
        # Заливка гуще общей: кнопки красные и стоят на тёмной плашке зоны
        self.recovery_settings = Button("Восстановить настройки", self.RED,
                                        hover=BUTTON_HOVER_DARK)
        self.new_game = Button("Начать новую игру", self.RED,
                               hover=BUTTON_HOVER_DARK)

        #: Кнопки экрана: их и рисуют, и опрашивают одним списком
        self.buttons = (self.apply_button, self.developers,
                        self.recovery_settings, self.new_game)

    def cycle(self, name, direction, wrap=True):
        """Переключить настройку; сказать, изменилось ли что-нибудь.

        Имя не step: так уже назван шаг между строками настроек.
        """
        values = getattr(self, f"values_{name}")
        was = getattr(self, f"value_{name}")

        # По кругу — только на отдельное нажатие. Зажатая стрелка доводит до
        # края и там останавливается: иначе, поднимая громкость с нуля,
        # проскакиваешь сотню и оказываешься снова на нуле.
        index = ((was + direction) % len(values) if wrap
                 else min(max(was + direction, 0), len(values) - 1))

        if index == was:
            return False

        leaving = self.texts()[name][1]
        setattr(self, f"value_{name}", index)
        if self.quitting and not self.changed:
            self.quitting = 0  # ушедшее предупреждение не подтверждает выход после новой правки

        # Новое значение выезжает с той стороны, куда листаем, старое уходит
        # в противоположную. Доля пути — от единицы к нулю.
        self.sliding[name] = (Glide(1), direction, leaving)

        return True

    def rows_area(self):
        """Место, где стоят строки раздела: от полосы разделов до опасной зоны"""
        top = self.TABS_TOP + self.TABS_HEIGHT

        return pygame.Rect(self.panel.left, top,
                           self.panel.width, max(1, self.danger.top - top))

    def closes(self, event):
        """Уйти с экрана — а с неприменёнными правками только со второго раза.

        Esc, «назад» и крестик молча выбрасывали всё, что игрок накрутил:
        покрутил громкость, нажал Esc — и правки пропали без единого слова.
        Теперь первая попытка ставит подсказку на место строки с версией,
        вторая в течение того же времени, что и выход из игры, — уходит.
        """
        leaving = super().closes(event)
        if not leaving or not self.changed or self.quitting:
            return leaving

        self.quitting = AGAIN_WAIT

        # Крестик щёлкнул ещё на нажатии, клавише и кнопке «назад» — здесь:
        # попытка не пустая, на экране появилась подсказка
        if event.type == pygame.KEYDOWN or self.backs(event):
            self.sound.play()

        return False

    def follow_mode(self):
        """Подхватить режим экрана, если его сменили мимо этого экрана.

        F11 переключает полный экран на любом экране игры, в том числе на
        этом: окно меняется, режим ложится в файл, а строка «Режим экрана»
        показывала бы прежнее. Хуже того, «Применить» записало бы прежнее
        обратно — игра осталась бы в полном экране с настройкой «окно», а на
        следующем запуске открылась бы окном.

        Спрашиваем сам режим, а не файл: читать сохранение каждый кадр
        накладно, а режим лежит в памяти того же окна.

        Сверяемся с тем режимом, который окно держало в прошлый раз, а не с
        тем, что показывает строка. Со строкой мы перебивали бы и выбор
        игрока: тот ставит «Полный экран», не нажимая «Применить», — окно
        пока оконное, — и строка тут же возвращалась бы обратно.
        """
        now = screen_mode()
        if now == self.mode_seen:
            return

        self.mode_seen = now

        self.value_screenmode = self.choice(self.values_screenmode, now,
                                            self.values_screenmode[0])

        # В файле режим уже стоит новый — его туда положил сам переключатель.
        # Не поправь мы снимок, «Применить» считало бы режим изменённым и
        # пересоздавало окно впустую
        self.saved["screenmode"] = now
        if self.quitting and not self.changed:
            self.quitting = 0

        # Разрешение спрашивают только в полноэкранном: от режима зависит,
        # какие строки на экране крутятся
        self.build()

    def move_lit(self, passed):
        """Подвинуть переезжающие значения и подсветку — раз в кадр"""
        super().move_lit(passed)
        self.follow_mode()

        # Второй попытки уйти не дождались — подсказка уходит
        self.quitting = max(0, self.quitting - passed)

        # «Применить» погасла, а кнопки после пересборки — уже другие:
        # выбор с них возвращается на строки
        if self.focus is not None and not any(
                button is self.focus for button in self.focus_buttons()):
            self.unfocus()

        self.cursor_at.step(self.cursor, passed)
        self.glow.step(self.lit(), passed)

        if self.leaving_tab is not None and not self.leaving_tab[1].step(0, passed):
            self.leaving_tab = None

        for name, (glide, direction, leaving) in list(self.sliding.items()):
            if not glide.step(0, passed):
                del self.sliding[name]

    def lit(self):
        """Что сейчас под мышью: стрелка значения и раздел полосы"""
        spots = set()

        if self.hover is not None:
            spots.add(self.hover)
        if self.pointed_tab is not None:
            spots.add(("tab", self.pointed_tab))

        return spots

    def repeat_spots(self):
        """Стрелки значений: зажатая листает, пока её держат"""
        return tuple(self.arrows.values())

    def adjustable(self, name):
        """Крутится ли строка. Разрешение спрашивают только в полноэкранном"""
        return name != "screensize" or self.chooses_size

    def row_rect(self, index):
        """Место строки: по нему её и подсвечивают, и наводятся колесом"""
        return pygame.Rect(self.rows_x - 15, self.row(index) - 5,
                           self.ROWS_WIDTH + 30, self.step)

    def arrow_colour(self, key):
        """Цвет стрелки: та, на которой стоит мышь, — жёлтая"""
        return self.glow.colour(key, (255, 255, 255))

    def caption_colour(self, index, name, base):
        """Цвет подписи строки: та, на которой стоят, — жёлтая.

        Значение красит себя само: у сложности цвет говорит, какая она, а у
        разрешения в оконном режиме — что его сейчас не выбирают. Строку,
        которая не крутится, и не подсвечиваем: подсветка обещала бы, что
        стрелки на ней сработают.
        """
        if not self.adjustable(name) or self.focus is not None:
            return base  # выбор на кнопке — подсвечено одно место

        # Доля подсветки: у строки, на которой стоят, единица, у соседней —
        # ноль, между ними — сколько подсветка успела переехать
        share = max(0.0, 1 - abs(index - self.cursor_at.at))

        return tuple(round(was + (lit - was) * share)
                     for was, lit in zip(base, HIGHLIGHT))

    def row_at(self, position):
        """Номер строки под курсором; None — мимо строк"""
        for index in range(len(self.shown())):
            if self.row_rect(index).collidepoint(position):
                return index

        return None

    def arrow_hit(self, position):
        """Какую настройку и в какую сторону крутит клик сюда"""
        for key, arrow in self.arrows.items():
            side, name = key.split("_", 1)

            # Стрелки закрытых разделов лежат там же, где стояли: кликать по
            # ним нельзя, их на экране нет
            if name not in self.shown() or not self.adjustable(name):
                continue

            if arrow.collidepoint(position):
                return name, -1 if side == "left" else 1

        return None, 0

    def next_row(self, direction):
        """Соседняя строка, которая крутится.

        Строку, которой сейчас не крутят — разрешение в оконном режиме, — с
        клавиатуры проходим насквозь: подсветки на ней нет, и курсор на ней
        просто пропадал бы.
        """
        rows = self.shown()
        cursor = self.cursor

        for _step in range(len(rows)):
            cursor = (cursor + direction) % len(rows)
            if self.adjustable(rows[cursor]):
                return cursor

        return self.cursor  # не крутится ни одна — остаёмся где были

    def focus_buttons(self):
        """Кнопки, до которых доходят стрелки. «Применить» — пока есть что
        применять: погашенная ничего бы не сделала. Опасную зону стрелки
        обходят: её кнопки нарочно жмут только правой кнопкой мыши"""
        return [self.developers] + ([self.apply_button] if self.changed else [])

    def move_focus(self, direction):
        """Стрелка вверх-вниз: по строкам, а за последней — по кнопкам"""
        self.sound.play()

        stops = [index for index, name in enumerate(self.shown())
                 if self.adjustable(name)] + self.focus_buttons()
        here = self.focus if self.focus is not None else self.cursor
        if not any(stop is here for stop in stops):
            self.unfocus()
            self.cursor = self.next_row(direction)
            return

        position = next(index for index, stop in enumerate(stops) if stop is here)
        goes = stops[(position + direction) % len(stops)]

        self.unfocus()
        if isinstance(goes, int):
            self.cursor = goes
        else:
            self.focus = goes

    def unfocus(self):
        """Вернуть выбор с кнопки на строки"""
        if self.focus is not None:
            self.focus.hover = False
            self.focus = None

    def turn(self, index, direction, sound=True, wrap=True):
        """Покрутить строку по её номеру — колесом или с клавиатуры.

        Колесо крутит молча: щелчок на каждый зубец накладывался сам на себя
        и превращался в треск. Так же молчат прокрутка задания, списка
        достижений и титров.
        """
        name = self.shown()[index]
        if not self.adjustable(name):
            return

        # Щёлкаем только если правда покрутилось: на упоре щелчок означал бы,
        # что что-то произошло, — а не произошло ничего
        if self.cycle(name, direction, wrap) and sound:
            self.sound.play()

    def open_tab(self, index, sound=True):
        """Открыть раздел; строки в нём другие, поэтому экран собирается заново.

        Молча — когда щелчок уже прозвучал: по вкладке им отвечают на
        нажатие, а открывается она по отпусканию мыши.
        """
        if index == self.tab or not 0 <= index < len(self.TABS):
            return

        if sound:
            self.sound.play()

        # Уходящий раздел снимаем с холста до того, как сменится: он там
        # нарисован прошлым кадром, а собрать его заново уже не из чего
        self.leaving_tab = (self.screen.subsurface(self.rows_area()).copy(),
                            Glide(1), self.size)

        self.tab = index
        self.held = None  # прежняя стрелка иначе начнёт крутить строку уже в новом разделе
        self.cursor = 0
        self.unfocus()

        # В другом разделе другие строки: подсветке ехать неоткуда
        self.cursor_at.snap(0)
        self.hover = None  # стрелка под мышью осталась в закрытом разделе
        self.build()

    def confirm(self, sound=True):
        """«Применить».

        Экран закрываем только тогда, когда без этого не обойтись: окно
        пересоздают снаружи, а громкость, тема и сложность встают на месте —
        ради них выкидывать игрока в главное меню незачем.

        Молча — когда подтверждение уже прозвучало на нажатии кнопки.
        """
        if not self.changed:
            return

        if sound:
            play_sound(self.enter)
        outcome = self.apply()

        if outcome in ("apply", "restart"):
            self.close(outcome)

    def on_key(self, key, repeat=False):
        """Клавиатура: строка вверх-вниз, значение влево-вправо.

        `repeat` — пришло ли это от зажатой стрелки. По кругу значения
        листаются только на отдельное нажатие.
        """
        if key in (pygame.K_UP, pygame.K_DOWN):
            self.move_focus(1 if key == pygame.K_DOWN else -1)

        elif key == pygame.K_RETURN and self.focus is self.developers:
            play_sound(self.enter)
            self.close("developers")

        elif self.focus is not None and key in (pygame.K_LEFT, pygame.K_RIGHT):
            return  # на кнопке крутить нечего

        elif key in (pygame.K_LEFT, pygame.K_RIGHT):
            self.turn(self.cursor, 1 if key == pygame.K_RIGHT else -1,
                      wrap=not repeat)

        elif key == pygame.K_RETURN:
            self.confirm()

    def handle(self, event):
        """Стрелки крутят настройки, кнопки применяют и сбрасывают"""
        if event.type == pygame.KEYDOWN:
            # Tab — раздел, с Shift — предыдущий. Разбираем здесь: сторону
            # знает событие, а on_key получает одну клавишу
            if event.key == pygame.K_TAB:
                self.open_tab((self.tab + tab_step(event)) % len(self.TABS))
            else:
                self.on_key(event.key, getattr(event, "repeat", False))
            return

        # Подсветка идёт за мышью: колесо крутит ту строку, на которой стоят
        if event.type == pygame.MOUSEMOTION:
            # Мышь двинулась — выбор снова её
            self.focus = None

            row = self.row_at(event.pos)
            if row is not None:
                self.cursor = row

            name, direction = self.arrow_hit(event.pos)
            self.hover = None if name is None \
                else f"{'left' if direction < 0 else 'right'}_{name}"

            self.pointed_tab = next(
                (index for index, tab in enumerate(self.tabs)
                 if tab.collidepoint(event.pos)), None)

            for button in self.buttons:
                button.track(event.pos)
            return

        # Кнопки и вкладки срабатывают по отпусканию, поэтому сюда пускаем и
        # его. Стрелки значений остаются на нажатии: с него начинается
        # повтор, и по отпусканию значение крутилось бы второй раз
        if event.type not in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            return

        pressing = event.type == pygame.MOUSEBUTTONDOWN

        if event.button in (4, 5):
            row = self.row_at(event.pos) if pressing else None
            if row is not None:
                self.turn(row, -1 if event.button == 4 else 1, sound=False)

        elif event.button == 1:
            for index, tab in enumerate(self.tabs):
                # Щёлкает вкладка, которая правда откроется: на своей же
                # щелчок означал бы, что что-то произошло
                if self.clicked(event, tab,
                                sound=None if index == self.tab else self.sound):
                    self.open_tab(index, sound=False)
                    return

            name, direction = self.arrow_hit(event.pos)
            if name is not None:
                if pressing:
                    repeat = getattr(event, "repeat", False)
                    if self.cycle(name, direction, wrap=not repeat):
                        self.sound.play()

            elif self.clicked(event, self.developers, sound=self.enter):
                self.close("developers")

            # Не сама кнопка, а её прямоугольник: погашенная кнопка мышь не
            # ловит, а «Применить» гаснет только на вид — нажатие вхолостую
            # отсекает сам confirm. Он же решает, звучать ли нажатию
            elif self.clicked(event, self.apply_button.rect,
                              sound=self.enter if self.changed else None):
                self.confirm(sound=False)

        elif event.button == 3:
            # Правой кнопкой — то, что стирает сохранения: случайно не нажать
            values = None
            if self.clicked(event, self.recovery_settings,
                            sound=self.enter, button=3):
                values = ["config.json"]
            elif self.clicked(event, self.new_game, sound=self.enter, button=3):
                values = ["statistic.json", "achievements.sqlite"]

            if values is not None:
                settings_restored = "config.json" in values

                def prepare(folder):
                    # Режим подбираем, пока исходные настройки ещё на месте.
                    if settings_restored:
                        match_desktop(os.path.join(folder, "config.json"),
                                      available_sizes(SCREEN_SIZES))

                try:
                    reset_saves(package(), self.path, *values, prepare=prepare)
                except OSError:
                    save_failed("Данные не сброшены")
                    return

                # Размер окна и его место лежат там же и тоже настройки:
                # записанные при выходе, они пережили бы восстановление.
                # Сохранение читается при запуске — игра поднимается заново
                # сама и открывается прямо здесь, в настройках
                restart(remember=not settings_restored)

    def texts(self):
        """Настройка -> подпись, значение, цвет подписи, цвет значения.

        Отдельно от отрисовки, чтобы проверка вёрстки мерила те же строки,
        какие видит игрок: длина подписи и значения решает, где кончается
        блок настроек.
        """
        white, grey = (255, 255, 255), (128, 128, 128)
        screen_color = white if self.chooses_size else grey
        difficulty_name, difficulty_color = self.difficulty

        return {
            "screensize": ("Размер экрана: ",
                           self.label(self.values_screensize[self.value_screensize])
                           if self.chooses_size else self.size_instead,
                           screen_color, screen_color),
            "screenmode": ("Режим экрана: ",
                           self.label(self.values_screenmode[self.value_screenmode]),
                           white, white),
            "fps": ("FPS: ", str(self.values_fps[self.value_fps]), white, white),
            "volume": ("Громкость: ", f"{self.values_volume[self.value_volume]}%",
                       white, white),
            # Сюжет несёт свою сложность в файле миссии, эта настройка его не
            # касается — по одному слову «Сложность» этого было не понять.
            # Длиннее подпись не делаем: на неё отведено 400 пикселей, а
            # «Сложность боя с ботом» занимает 425 и лезет на значение
            "difficulty": ("Сложность бота: ", difficulty_name, white, difficulty_color),
            "theme": ("Тема: ", self.label(self.values_theme[self.value_theme]),
                      white, white),
            "vsync": ("V-Sync: ", self.label(self.values_vsync[self.value_vsync]),
                      white, white),
            "smoothing": ("Сглаживание: ",
                          self.label(self.values_smoothing[self.value_smoothing]),
                          white, white),
            # Плавные переезды списков, подсветки и флота на расстановке.
            # Выключенные, они встают на место сразу
            "animation": ("Анимации: ",
                          self.label(self.values_animation[self.value_animation]),
                          white, white),
            # Толчки геймпада в бою: попали по тебе, потопили, потопил ты
            "rumble": ("Вибрация геймпада: ",
                       self.label(self.values_rumble[self.value_rumble]),
                       white, white),
        }

    def paint(self):
        """Меню настроек"""
        self.screen.blit(self.fon, (0, 0))
        draw_panel(self.screen, self.panel)

        red = (255, 0, 0)

        # Своя подложка под зоной. Красное на общей подложке лежало поверх
        # приглушённой фотографии, а светлое её место — бок мины — от
        # красного почти не отличается: разница в яркости выходила в 1.75
        # раза, и предупреждение о необратимом читалось хуже всего в игре.
        draw_panel(self.screen, self.danger, self.DANGER_PLATE, radius=30)
        pygame.draw.rect(self.screen, red, self.danger, 4, border_radius=30)
        title = get_font(custom_font(1), 30).render("ОПАСНАЯ ЗОНА", True, red)
        self.screen.blit(title, title.get_rect(
            midtop=(self.danger.centerx, self.danger.y + self.DANGER_TITLE)))

        # Предупреждение в две строки, каждая по ширине рамки: одной
        # строкой оно вылезало за красную рамку на узком окне
        for line, offset in zip(map(key_names, self.WARNING), self.DANGER_WARNING):
            font = get_font(custom_font(2),
                            fit_size(line, custom_font(2), 18, self.danger.width - 40, minimum=10))
            warning = font.render(line, True, red)
            self.screen.blit(warning,
                             warning.get_rect(midtop=(self.danger.centerx,
                                                      self.danger.y + offset)))

        # На экране только стрелки открытого раздела; у разрешения их нет и
        # в оконном режиме — там размер задают мышью. Та, на которой стоит
        # мышь, — жёлтая
        for name in self.shown():
            if not self.adjustable(name):
                continue

            for side in ("left", "right"):
                key = f"{side}_{name}"
                draw_arrow(self.screen, self.arrows[key], -1 if side == "left" else 1,
                           self.arrow_colour(key))

        self.sprites.draw(self.screen)

        # «Применить» гаснет, пока настройки не тронуты: нажатие вхолостую
        # пересоздавало окно. Считаем это в отрисовке, а не при сборке:
        # настройки крутят, не пересобирая экран
        self.apply_button.active = self.changed

        for button in self.buttons:
            if button is self.focus:
                button.hover = True
            button.paint(self.screen)

        white, grey = (255, 255, 255), (128, 128, 128)

        rows = self.texts()

        # Предупреждаем до нажатия, а не после: перезапуск — не сюрприз.
        # Место рядом со строкой разрешения не годится: надпись шире, чем
        # остаток строки, и на узком холсте обрезалась бы. Ставим под
        # заголовком, там ширины хватает всегда.
        if self.needs_restart():
            note = get_font(custom_font(2), 25).render(
                "для смены разрешения игра перезапустится", True, self.NOTE_COLOUR)
            self.screen.blit(note, note.get_rect(midtop=(self.rows_x + self.ROWS_WIDTH // 2, 60)))

        # Начатый уход с неприменёнными правками — на месте строки с версией:
        # тем же оранжевым, что предупреждение о перезапуске, и ужатым под
        # ширину подложки, как всё, что стоит рядом с опасной зоной
        if self.quitting:
            room = self.panel.right - self.version_spot[0] - self.DANGER_INSET
            size = fit_size(self.LEAVE_HINT, custom_font(2), 25, room, minimum=14)
            note = get_font(custom_font(2), size).render(self.LEAVE_HINT, True,
                                                         self.NOTE_COLOUR)
        else:
            note = get_font(custom_font(2), 25).render(
                f"Версия конфигурационного файла: {self.version}", True, grey)

        self.screen.blit(note, note.get_rect(midleft=self.version_spot))

        text, sliding = [["Настройки", white, 50, 50, 50, 1]], []

        for index, name in enumerate(self.shown()):
            caption, value, caption_color, value_color = rows[name]

            text.append([caption, self.caption_colour(index, name, caption_color),
                         self.rows_x, self.row(index) + self.text_top[1], 50, 1])
            # Значение на переезде рисуем дважды: приезжающее проявляется и
            # подходит на место, уезжающее расходится и отступает в другую
            # сторону. Обе надписи целы: ни одну ничем не обрезает.
            at = self.rows_x + self.VALUE_COLUMN
            top = self.row(index) + self.text_top[2]
            slide = self.sliding.get(name)

            if slide is None:
                text.append([value, value_color, at, top, 50, 2])
                continue

            glide, direction, leaving = slide
            shift = round(glide.at * self.VALUE_NUDGE) * direction

            # Прозрачность берём в квадрате, а не прямо: на середине пути обе
            # надписи иначе видны почти в полную силу и читаются кашей. Так
            # уезжающее гаснет быстро, а приезжающее набирает силу к концу, и
            # в середине оба едва заметны.
            sliding.append((value, value_color, at + shift, top,
                            round(255 * (1 - glide.at) ** 2)))
            sliding.append((leaving, value_color, at + shift - direction * self.VALUE_NUDGE,
                            top, round(255 * glide.at ** 2)))

        # Полоса разделов: открытый белый и подчёркнут, закрытый серый, а
        # закрытый под указателем — жёлтый. Без этого по нему не видно, что
        # он вообще нажимается: соседний раздел выглядел просто подписью
        #
        # С тенью: подложка приглушает фотографию вдвое, а светлые её места
        # остаются светлее закрытого раздела — там он и пропадал
        for index, (rect, (title, _names)) in enumerate(zip(self.tabs, self.TABS)):
            colour = white if index == self.tab else \
                self.glow.colour(("tab", index), grey)
            blit_text(self.screen, get_font(custom_font(1), 40), title,
                      (rect.x, rect.centery), colour, anchor="midleft")

            if index == self.tab:
                pygame.draw.line(self.screen, colour, (rect.x, rect.bottom - 8),
                                 (rect.right, rect.bottom - 8), 3)

        for i in text:
            put_text(self.screen, i, self.panel)

        for caption, colour, x, y, alpha in sliding:
            picture = get_font(custom_font(2), 50).render(caption, True, colour)
            picture.set_alpha(alpha)
            self.screen.blit(picture, (x, y))

        # Уходящий раздел гаснет поверх пришедшего. Прозрачность в квадрате,
        # как и у значений: при простом перекрестном проявлении оба набора
        # строк на середине пути видны почти в полную силу и читаются кашей.
        if self.leaving_tab is not None:
            picture, glide, _size = self.leaving_tab
            picture.set_alpha(round(255 * glide.at ** 2))
            self.screen.blit(picture, self.rows_area())


class About(Screen):
    """Титры"""

    STICK_SCROLLS = True

    KEYS_HELP = (("Вверх, вниз, PgUp, PgDn", "листать титры"),
                 ("Home, End", "в начало, в конец"),
                 ("Влево, вправо", "выбрать ссылку"),
                 ("Enter", "открыть ссылку, без неё — закрыть"))


    #: Enter закрывает наравне с Esc: экран только читается
    close_keys = (pygame.K_ESCAPE, pygame.K_RETURN)

    #: Поле от края подложки до значков и зазор между ними
    INSET = 50
    GAP = 25

    #: Цвет кнопки «Сказать спасибо» — снят с картинки thank.png
    THANK_COLOR = (255, 0, 0)

    #: Справа в верхнем ряду — номер версии, серым и всегда: игрок, который
    #: пишет об ошибке, видит, какая у него. Вышла новая — рядом зелёная
    #: кнопка «Скачать», тем же зелёным, что «Применить» в настройках
    VERSION_TEXT = "Версия {}"
    VERSION_COLOUR = (170, 170, 170)
    DOWNLOAD_TEXT = "Скачать {}"
    DOWNLOAD_COLOR = (0, 255, 0)

    #: Подложка под значком ссылки, когда на нём указатель: тот же жёлтый,
    #: что и везде, но едва различимый — значок под ней должен остаться
    #: читаемым, а не превратиться в жёлтое пятно. Поле и скругление такие,
    #: чтобы подложка обнимала значок, а не подпирала его вплотную.
    LINK_HOVER = (*HIGHLIGHT, 70)
    LINK_PAD = 18
    LINK_RADIUS = 12

    #: Кегль строки титров — тот же, каким набраны статистика и обучение, —
    #: и во сколько раз крупнее неё заголовок раздела. Постоянные, а не
    #: подобранные по высоте холста: прежде строка росла вместе с окном и на
    #: 2К выходила вдвое крупнее, чем на Full HD, а на низком мельчала вдвое.
    LINE = TEXT_SIZE
    HEAD = 1.4

    #: Какой долей строки идёт пустая строка между разделами
    BLANK = 0.5

    titles = os.path.join("data", os.path.join("txt", "titles.txt"))
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path_config, award=None):
        self.path_config = path_config

        # Достижения выдаёт сам экран, а не тот, кто его открыл: иначе они
        # доставались игроку только при выходе отсюда, вместе с плашкой
        self.award = award or (lambda *values: None)

        with open(self.titles, encoding="utf-8") as titles:
            self.titles_text = titles.read().splitlines()

        #: Первая видимая строка титров и полоса прокрутки к ним
        self.row = 0

        #: Показываемое место столбца: догоняет выбранную строку, пока та
        #: стоит целой. Едет только рисунок.
        self.glide = Glide()
        self.visible = 1
        self.scrollbar = Scrollbar()

        super().__init__(screen, fps)

    def menu(self):
        """Достижение даём при открытии экрана, а не при создании объекта.

        run.py заводит титры заранее, ещё до входа в настройки, — из
        конструктора «Мы старались» доставалось бы за настройки.
        """
        self.award(1, 35, True)  # «Мы старались» — за то, что заглянул

        return super().menu()

    def build(self):
        """Три полосы на подложке: значки студии, титры, кому спасибо.

        Прежде значки стояли каждый по своим координатам — логотип у левого
        края, ссылки правее и выше, кнопка под ними, а логотипы Яндекса и
        pygame у правого нижнего угла холста, — и экран выглядел россыпью.
        Теперь это верхняя полоса, столбец титров и нижняя полоса.
        """
        self.fon = add_fon(get_values(self.path_config, "theme")[0], self.size)

        # Подложка рисуется, а не берётся картинкой под конкретную высоту
        self.band = panel_band(self.size)
        self.panel = panel_rect(self.size)

        if not hasattr(self, "links"):
            self.add_sprites()

        left = self.panel.x + self.INSET
        right = self.panel.right - self.INSET

        # Верхняя полоса: логотип студии и ссылки на неё, в один ряд
        top = self.panel.y + self.INSET
        row = max(self.logo.rect.height, self.discord.rect.height)

        self.logo.rect = self.logo.image.get_rect(midleft=(left, top + row // 2))
        put_sprite(self.discord, self.logo.rect.right + self.GAP,
                   top + (row - self.discord.rect.height) // 2)
        put_sprite(self.vk, self.discord.rect.right + self.GAP,
                   top + (row - self.vk.rect.height) // 2)

        # Справа в том же ряду — номер версии и, если вышла новая, кнопка
        self.place_version(right, top + row // 2)

        # Нижняя: слева «сказать спасибо», справа те, на чём игра сделана
        bottom = self.panel.bottom - self.INSET
        self.thank.place(left, bottom - self.thank.rect.height)
        put_sprite(self.pygame_sprite, right - self.pygame_sprite.rect.width,
                   bottom - self.pygame_sprite.rect.height)
        put_sprite(self.yandex,
                   self.pygame_sprite.rect.x - self.GAP - self.yandex.rect.width,
                   bottom - self.yandex.rect.height)

        # Титры — столбцом по середине подложки, между полосами. Кегль один
        # и тот же на любом экране: на низком строки не мельчают, а
        # прокручиваются, как текст обучения и задания
        head = max(self.logo.rect.bottom, self.vk.rect.bottom,
                   self.download.rect.bottom if self.download else 0)
        foot = min(self.thank.rect.top, self.yandex.rect.top,
                   self.pygame_sprite.rect.top)

        width = scroll_width(self.size[1])
        self.credits = pygame.Rect(left, head + self.GAP,
                                   right - left - round(width * 1.5),
                                   max(self.LINE, foot - self.GAP - head - self.GAP))

        self.compose()

        # Полоса прокрутки — у правого поля подложки, вровень со столбцом
        self.scrollbar.place(right - width, self.credits.top, self.credits.bottom, width)
        self.show_row(self.row)
        self.glide.snap(self.row)

    def add_sprites(self):
        """Иконки со ссылками и логотип студии.

        Раньше на каждую ссылку была своя ветка в разборе клика — пять
        одинаковых кусков; теперь это список. Места им раздаёт build: они
        зависят от ширины холста.
        """
        self.pygame_sprite = pygame.sprite.Sprite()
        # Логотип pygame-ce: игра идёт на нём, а не на исходном pygame.
        # Растр снят с pygame_ce_logo.svg под нынешнюю высоту строки — SVG
        # читает не всякая сборка SDL_image, а рисковать экраном не за чем
        create_sprite(self.pygame_sprite, "pygame_ce.png", 0, 0, self.sprites)

        self.yandex = pygame.sprite.Sprite()
        create_sprite(self.yandex, "yandex.png", 0, 0, self.sprites)

        self.discord = pygame.sprite.Sprite()
        create_sprite(self.discord, "discord.png", 0, 0, self.sprites)

        self.vk = pygame.sprite.Sprite()
        create_sprite(self.vk, "vk.png", 0, 0, self.sprites)

        # Кнопка, а не картинка: рамка, подпись и сердце рисуются, а размеры
        # сняты с thank.png — та же кнопка 250×50 с рамкой в три пикселя
        # Заливка гуще общей: кнопка красная и стоит на тёмном месте
        # подложки, где общий налив под мышью почти не читается
        self.thank = Button("Сказать спасибо", self.THANK_COLOR,
                            icon=heart_glyph(self.THANK_COLOR), text=(255, 255, 255),
                            hover=BUTTON_HOVER_DARK)

        # Логотип студии статичный: анимация из пяти кадров была нарисована
        # под старое лого aft games, а нового набора кадров нет.
        self.logo = pygame.sprite.Sprite()
        # Ширина ограничена соседями: иконки соцсетей начинаются с x = 300
        self.logo.image = scale_logo("zf.png", 180)
        self.logo.rect = self.logo.image.get_rect()
        self.sprites.add(self.logo)

        #: Значок под указателем; кнопка «Спасибо» светится сама
        self.lit_link = None

        #: Ссылка, на которой стоят стрелками, — номер в key_order; None —
        #: ссылки водит мышь. Без этого с клавиатуры не открыть ни одной
        self.link_focus = None

        #: Кнопка «Скачать» новой версии и для какой версии она собрана;
        #: None — новой нет. Собирает её build: ответ GitHub приходит фоном
        self.download = None
        self.download_for = None

        #: Иконка, куда она ведёт и за какое достижение. Порядок разбора
        #: клика тот же, каким он был ветками. Кнопку «Скачать» к ним
        #: добавляет build — когда она есть
        self.links = (
            (self.discord, DISCORD_URL, 32),
            (self.vk, "https://vk.ru/aftcis", 32),
            (self.yandex, "https://ya.ru", 32),
            (self.pygame_sprite, "https://github.com/pygame-community/pygame-ce", 32),
            (self.thank, BOOSTY_URL, 31),
        )

        #: В каком порядке их обходят стрелки вбок: как читают — сперва
        #: верхний ряд слева направо, затем нижний. Вверх-вниз листают титры
        self.key_order = (self.discord, self.vk, self.thank, self.yandex,
                          self.pygame_sprite)
        self.base_links, self.base_order = self.links, self.key_order

    def place_version(self, right, middle):
        """Номер версии и кнопка «Скачать» — у правого края верхнего ряда.

        Вышла новая версия — кнопка встаёт к краю, номер левее неё, и обе
        входят в ссылки: мышью и стрелками до кнопки доходят так же, как до
        значков. Нет новой — номер стоит у самого края, ссылок как было
        """
        found = updates.available()
        if found is None:
            self.download = None
        elif found != self.download_for:
            self.download = Button(self.DOWNLOAD_TEXT.format(found[0]), self.DOWNLOAD_COLOR,
                                   icon=download_glyph(self.DOWNLOAD_COLOR),
                                   text=(255, 255, 255), hover=BUTTON_HOVER_DARK)
        self.download_for = found

        self.links, self.key_order = self.base_links, self.base_order
        edge = right
        if self.download is not None:
            self.download.place(right - self.download.rect.width,
                                middle - self.download.rect.height // 2)
            self.links = self.base_links + ((self.download, found[1], None),)
            # По ряду слева направо: Discord, VK, «Скачать» — затем нижний
            self.key_order = (self.discord, self.vk, self.download) + self.base_order[2:]
            edge = self.download.rect.left - self.GAP

        version_text = self.VERSION_TEXT.format(version().split("_")[0])
        self.version_spot = (edge, middle)
        self.version_text = version_text

    def point_links(self, position):
        """Значок под указателем — тот, на котором стоит мышь.

        Кнопки «Сказать спасибо» и «Скачать» сюда не берём: они и так
        светятся, как всякая кнопка, а подложка под подложкой ни к чему.
        """
        self.lit_link = next(
            (sprite for sprite, _link, _achievement in self.links
             if not isinstance(sprite, Button) and sprite.rect.collidepoint(position)), None)

    def closes(self, event):
        """Enter закрывает титры, но не когда стоят на ссылке — тогда он её
        открывает"""
        if self.link_focus is not None and event.type == pygame.KEYDOWN \
                and event.key == pygame.K_RETURN:
            return False

        return super().closes(event)

    def open_link(self, sprite):
        """Открыть ссылку значка и выдать достижение за неё"""
        link, achievement = next((link, achievement) for one, link, achievement
                                 in self.links if one is sprite)
        if achievement is not None:  # за «Скачать» достижения нет
            self.award(1, achievement, True)

        # Отдельным потоком: запуск браузера отдаёт управление не сразу,
        # и игра замирала на секунды ровно в момент клика по ссылке
        Thread(target=webbrowser.open, args=(link,),
               kwargs={"new": 0}, daemon=True).start()

    def focus_link(self, index):
        """Встать стрелками на ссылку под этим номером"""
        self.thank.hover = False
        if self.download is not None:
            self.download.hover = False
        self.link_focus = index
        sprite = self.key_order[index]
        self.lit_link = None if isinstance(sprite, Button) else sprite

    def on_close(self, event):
        """Крестик щёлкает, Esc выходит молча — так было и раньше.

        Щелчок крестика играется на нажатии, как у всякой кнопки, поэтому
        здесь не остаётся ничего: сюда приходит только выход с клавиши.
        """

    def compose(self):
        """Отрисовать строки титров и посчитать, сколько их видно разом.

        Строки разной высоты: заголовок крупнее прочих, поэтому прокрутка
        считается по их настоящим высотам, а не по числу строк на кегль.
        Заодно текст перестал отрисовываться заново на каждом кадре.

        Уровень заголовка в файле титров один — «## Раздел», — поэтому все
        строки с решётками набираются одним кеглем.
        """
        self.lines = []
        for line in self.titles_text:
            count = 1
            for symbol in line:
                if symbol == "#":
                    count += 1
                else:
                    break

            words = line.lstrip("#" * (count - 1) + " ")
            size = self.LINE if count == 1 else round(self.LINE * self.HEAD)

            # Строка длиннее столбца иначе просто обрезалась бы по его краю:
            # столбец рисуется в окне, и обрезка молчаливая
            size = fit_size(words, self.font_2, size, self.credits.width, minimum=10)
            surface = get_font(self.font_2, size).render(words, True, (255, 255, 255))

            # Пустая строка разделяет разделы, и целой строки ей много: на
            # неё уходило две пятых всей высоты титров
            height = surface.get_height() if words else round(
                surface.get_height() * self.BLANK)
            self.lines.append((surface, height))

        self.total = sum(height for _surface, height in self.lines)
        self.visible = max(1, len(self.lines) - self.last_row())

    def last_row(self):
        """Строка, дальше которой листать некуда: за ней виден конец титров"""
        room, filled = self.credits.height, 0
        for index in range(len(self.lines) - 1, -1, -1):
            filled += self.lines[index][1]
            if filled > room:
                return index + 1

        return 0

    def repeat_spots(self):
        """Галочки полосы прокрутки: зажатая листает, пока её держат"""
        return self.scrollbar.up, self.scrollbar.down

    def move_lit(self, passed):
        """Подвинуть столбец к выбранной строке — раз в кадр"""
        super().move_lit(passed)

        self.glide.step(self.row, passed)
        self.scrollbar.move(passed)
        self.scrollbar.follow(self.row, len(self.lines), self.visible,
                              shown=self.glide.at)

    def show_row(self, row):
        """Поставить эту строку первой видимой, не выходя за края столбца"""
        # Полосе говорим, где столбец сейчас, а не куда он поедет: скажи мы
        # цель, ползунок прыгнул бы туда на этом кадре и вернулся бы в
        # путь на следующем — это и читается как дёрганье
        self.row = min(max(row, 0), self.last_row())
        self.scrollbar.follow(self.row, len(self.lines), self.visible,
                              shown=self.glide.at)

    def step(self, row):
        """Перейти на эту строку и щёлкнуть, если сдвинулись"""
        was = self.row
        self.show_row(row)

        if self.row != was:
            self.sound.play()

    def handle(self, event):
        """Клик по иконке открывает ссылку, колесо крутит титры"""
        # Отпускание не только отпускает ползунок: по нему срабатывают
        # значки ссылок — как всякая кнопка, они ждут его, а не нажатия
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.scrollbar.release()

        if event.type == pygame.MOUSEMOTION:
            self.link_focus = None  # мышь двинулась — ссылки снова водит она
            self.thank.track(event.pos)  # подсвечивается, как всякая кнопка
            if self.download is not None:
                self.download.track(event.pos)
            self.scrollbar.point(event.pos)
            self.point_links(event.pos)

            row = self.scrollbar.drag(event.pos[1])
            if row is not None:
                self.show_row(row)
            return

        if event.type == pygame.KEYDOWN:
            # Стрелки вбок ходят по ссылкам, у крайней — молча. Первое
            # нажатие встаёт на крайнюю с той стороны, куда жали
            if event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                last = len(self.key_order) - 1
                step = 1 if event.key == pygame.K_RIGHT else -1
                goes = (0 if step > 0 else last) if self.link_focus is None \
                    else min(max(self.link_focus + step, 0), last)
                if goes != self.link_focus:
                    self.sound.play()
                    self.focus_link(goes)
                return

            if event.key == pygame.K_RETURN and self.link_focus is not None:
                play_sound(self.enter)
                self.open_link(self.key_order[self.link_focus])
                return

            row = scrolled_row(event.key, self.row, self.scrollbar)
            if row is not None:
                self.step(row)
            return

        if event.type not in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            return

        if event.button != 1:
            # Колесо крутит титры, только когда указатель на них или на
            # полосе: экран не список, и на нижней полосе крутить нечего.
            # Щелчка на зубец нет — вышел бы треск
            if event.type == pygame.MOUSEBUTTONDOWN and event.button in (4, 5) \
                    and self.credits.union(self.scrollbar.bar).collidepoint(event.pos):
                self.show_row(self.row + (-1 if event.button == 4 else 1))

            return

        if event.type == pygame.MOUSEBUTTONDOWN:
            row = self.scrollbar.press(event.pos)
            if row is not None:
                self.sound.play() if row == self.row else self.step(row)
                return

        for sprite, _link, _achievement in self.links:
            if self.clicked(event, sprite, sound=self.enter):
                self.open_link(sprite)
                return

    def paint(self):
        """Меню с информацией"""
        self.screen.blit(self.fon, (0, 0))
        draw_panel(self.screen, self.panel)

        # Значок под указателем — на подложке. Сами по себе они картинки, и
        # по ним никак не видно, что они нажимаются и ведут на сайты
        if self.lit_link is not None:
            draw_panel(self.screen, self.lit_link.rect.inflate(self.LINK_PAD, self.LINK_PAD),
                       self.LINK_HOVER, radius=self.LINK_RADIUS)

        self.sprites.draw(self.screen)
        focused = self.key_order[self.link_focus] if self.link_focus is not None else None
        for button in (self.thank, self.download):
            if button is None:
                continue
            if focused is button:
                button.hover = True
            button.paint(self.screen)

        blit_text(self.screen, get_font(custom_font(2), 25), self.version_text,
                  self.version_spot, self.VERSION_COLOUR, anchor="midright")

        # Столбец рисуем в его окне: прокрученные строки не должны выезжать
        # на полосы со значками, а заголовок вдвое выше строки и выехал бы
        self.screen.set_clip(self.credits)

        # Пока строки помещаются целиком, столбец стоит по середине окна
        # Столбец едет плавно. Строки тут разной высоты — заголовки вдвое
        # выше прочих, — поэтому недоеханную долю берём у той строки, которая
        # сейчас уезжает вверх, а не у какой-то средней.
        first = int(self.glide.at)
        y = self.credits.top + max(0, (self.credits.height - self.total) // 2)
        y -= sum(height for _surface, height in self.lines[:first])
        if first < len(self.lines):
            y -= round((self.glide.at - first) * self.lines[first][1])

        for surface, height in self.lines:
            self.screen.blit(surface, surface.get_rect(midtop=(self.credits.centerx, y)))
            y += height

        self.screen.set_clip(None)

        if self.scrollbar.needed():
            self.scrollbar.paint(self.screen)

        # Заголовок стоит выше подложки, прямо на фотографии — с тенью
        blit_text(self.screen, get_font(self.font_1, 50), "Разработчики", (50, 50))
