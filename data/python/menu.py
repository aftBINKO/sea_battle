import os

import pygame
from cv2 import CAP_PROP_FPS, VideoCapture  # для воспроизведения заставки по кадрам

from . import storage
from .window import terminate, present, get_events, design_size, draw_cover, close_help, \
    gamepad_connected, help_seen, key_held, buttons_held, MODIFIER_KEYS, OVERLAY_RETURNED, \
    available_sizes, match_desktop
from .draw import tuned, create_sprite, put_sprite, draw_panel, panel_rect, download_glyph, \
    draw_arrow, scrolled_row, blit_text, laid_out, moving, Glide, Glow, ARROW_SIZE, \
    Button, BUTTON_HOVER, CONTENT_WIDTH, \
    DIFFICULTIES, FARM_XP, WIN_XP, HIGHLIGHT, TEXT_SIZE, \
    scroll_width, Scrollbar, TextScroll
from .assets import cover, add_fon, load_image, custom_font, get_font, \
    get_sound, play_sound, cover_geometry, day_time
from .saves import SCREEN_SIZES, SETTING_VALUES, format_xp, get_setting, get_values, reset_saves, package, set_values
from .notify import save_change
from .screen import AGAIN_WAIT, LONGEST_FRAME, Screen, back_key, tab_step
from . import updates
from .support import BUG_HINT

#: Высоты, под которые снята заставка
VIDEO_HEIGHTS = (768, 1080)

#: Частота ролика, если файл её не назвал. Заставка снята под 59,94
VIDEO_RATE = 60

#: Сколько меню проступает сквозь последний кадр заставки, мс. Раньше меню
#: вставало на место логотипа разом — единственный резкий переход в игре
VEIL_TIME = 600

#: Сколько держать Delete на заставке, чтобы сбросить все данные, мс. Дольше,
#: чем стирание флота Backspace: того не вернуть одним нажатием
RESET_HOLD = 1500

#: Сколько после сброса держать на экране надпись о нём, мс: ролик мог уже
#: кончиться, и без этого надпись мелькнула бы и ушла вместе с заставкой
RESET_SHOWN = 1200

#: Полоса удержания Delete — прямо под надписью ролика «Удерживайте DEL»:
#: середина по высоте и ширина в долях кадра видео. Надпись лежит в обоих
#: роликах на 94–96 % высоты и занимает четверть ширины
RESET_BAR_Y = 0.975
RESET_BAR_WIDTH = 0.26

#: Нижний край надписи ролика в долях кадра. На очень широком окне кадр
#: срезан снизу вместе с ней — тогда надпись рисует сама игра
RESET_HINT_BOTTOM = 0.96
RESET_HINT_TOP = 0.94
RESET_HINT = "Удерживайте DEL, чтобы сбросить все данные"

#: На геймпаде то же — удержанием Y. Y в игре и так «стереть»: это Backspace,
#: и на расстановке удержанный Y стирает флот. Клавиатурный Backspace здесь
#: не сбрасывает: в ролике сказано про DEL, и случайно задетый Backspace
#: стирать всё не должен
RESET_BUTTON = pygame.CONTROLLER_BUTTON_Y
RESET_HINT_PAD = "Удерживайте DEL или Y, чтобы сбросить все данные"

#: Кегль строки про Y в долях высоты кадра — как у надписи ролика
RESET_PAD_SIZE = 0.027
RESET_PAD_LINE = "На геймпаде — удерживайте Y"

RESET_DONE = "Все данные сброшены"
RESET_FAILED = "Сбросить данные не вышло: перезапусти игру и попробуй снова"


def now():
    """Часы заставки, мс. Отдельно — чтобы проверки могли их подменить"""
    return pygame.time.get_ticks()


def veil_share(left):
    """Насколько ещё виден кадр заставки: от 1 до 0, плавно с обоих концов"""
    t = max(0.0, min(1.0, left / VEIL_TIME))
    return t * t * (3 - 2 * t)

#: Первая строка обоих экранов
TEXT_TOP = 150


def text_band(width):
    """Ширина колонки текста: полоса экрана без полей по краям"""
    return min(width, CONTENT_WIDTH) - 200


def text_left(width, block):
    """Левый край блока такой ширины, поставленного по середине холста"""
    return max(100, (width - block) // 2)


def nearest_video(height):
    """Высота ролика, ближайшая к высоте холста"""
    return min(VIDEO_HEIGHTS, key=lambda option: abs(option - height))


#: Покачивание стрелки под кнопками: размах в пикселях и скорость в
#: пикселях за секунду. Раньше стрелка сдвигалась на 2 пикселя за кадр,
#: поэтому при 120 кадрах качалась вчетверо быстрее, чем при 30.
ARROW_TRAVEL = 20
ARROW_SPEED = 60

#: Полоса под каруселью кнопок: белая, полупрозрачная, во всю ширину, с
#: вырезом под выбранную кнопку. Карусель едет за полосой и видна только
#: в вырезе. Раньше лежала картинками mat_768.png и mat_1080.png — по
#: файлу на высоту экрана.
BAND_COLOR = (0, 0, 0, 128)
BAND_HEIGHT = 50
BAND_HOLE = 250

#: Подсветка соседних кнопок карусели. Они видны сквозь полосу, а та
#: съедает половину любой заливки — обычная подсветка там едва заметна.
#: Вдвое плотнее — и сосед под мышью светлеет так же, как кнопка в вырезе
BEHIND_BAND_HOVER = round(BUTTON_HOVER / (1 - BAND_COLOR[3] / 255))

#: Карусель: размер кнопки и шаг между кнопками. Сняты с ленты buttons.png,
#: которую она заменила: там восемь кнопок 250×50 с рамкой в три пикселя,
#: разложенных через полсотни пикселей. Подпись у каждой была набрана своим
#: кеглем; теперь кегль общий с остальными кнопками игры — draw.BUTTON_TEXT.
CAROUSEL_WIDTH = 250
CAROUSEL_HEIGHT = 50
CAROUSEL_STEP = 300

#: Рамка вокруг выбранной кнопки — вместо картинки frame_6.png: жёлтый
#: прямоугольник в пиксель толщиной, ровно по вырезу полосы
#: Подложка под значком титула, когда на нём указатель: тот же жёлтый, что
#: везде, но едва различимый — значок под ней должен остаться читаемым
TITLE_HOVER = (*HIGHLIGHT, 70)
TITLE_PAD = 18
TITLE_RADIUS = 12

CAROUSEL_FRAME = (255, 255, 0)
CAROUSEL_BORDER = 1

#: Выход из игры — вторым нажатием Esc, а не первым. Одним нажатием игра
#: закрывалась целиком: Esc жмут, чтобы уйти с экрана назад, и на главном
#: меню привычка уводила прямо на рабочий стол. Первое нажатие показывает
#: подсказку, второе в течение этого времени (мс) — выходит. Время то же,
#: что у переспроса в настройках
QUIT_WAIT = AGAIN_WAIT

#: Подсказка после первого Esc. Встаёт на место подсказки про «Пролог» —
#: строка внизу слева, где игрок и так ищет, что делать дальше. Клавишу
#: подставляет back_key: с геймпадом это и B
QUIT_HINT = "Чтобы выйти из игры, нажми {} ещё раз"

#: Цифры верхнего ряда — по месту на клавиатуре: 1 ставит в вырез первую
#: кнопку карусели, 8 — последнюю. По месту, а не по знаку: на французской
#: раскладке этот ряд без Shift пишет «& é " ' ( - è _», и цифр там нет
NUMBER_KEYS = tuple(getattr(pygame, f"KSCAN_{number}") for number in range(1, 9))

#: Строка о подсказке по клавишам — на месте подсказки про «Пролог», пока
#: подсказку ни разу не открывали. С геймпадом называем и Start
HELP_HINT = "F1 покажет, какие клавиши где работают"
HELP_HINT_PAD = "F1 или Start на геймпаде покажет, что где нажимать"

#: Какой режим был выбран в прошлый раз — ключ в config.json. Меню
#: открывается на нём: кто всегда играет против бота, не листает к нему
#: после каждого запуска. Помним только игровые режимы: вернувшись в игру,
#: начинают партию, а не открывают настройки
LAST_MODE_KEY = "last_mode"
REMEMBERED_MODES = ("Play", "Play_With_Bot", "Farm")

#: Q выходит из игры сразу, без переспроса. Узнаём её по месту на
#: клавиатуре, как и WASD: по букве в русской раскладке она — «й» и молчала
QUIT_KEY = pygame.KSCAN_Q

#: Значок Discord в правом верхнем углу: отступ от края и где он стоит, когда
#: над ним ник (в сборке для GameJolt) и когда ника нет
DISCORD_MARGIN = 10
DISCORD_BELOW_NICK = 60

#: Угловые значки, до которых доходит Tab: титул — если надет, — Discord и
#: значок новой версии — если она вышла. С клавиатуры и геймпада до углов
#: прежде было не дойти вовсе
CORNERS = ("title", "discord", "update")

#: Чем закрывается меню, когда нажали угловой значок
CORNER_OUTCOMES = {"title": "Titles", "discord": "Discord", "update": "Update"}

#: Значок новой версии — слева от значка Discord, в один с ним ряд: правый
#: верхний угол и так ведёт наружу, а ряд значков читается как набор ссылок.
#: Зелёный квадрат со стрелкой «скачать». Сначала здесь была строка «Вышла
#: версия 1.4.1» под Discord, но на большом экране она мельчала у края, и
#: по ней не читалось, что она нажимается, — всё нажимаемое в углу значки.
#: Номер версии — в подсказке внизу
UPDATE_GAP = 10
UPDATE_GREEN = (46, 160, 67)
UPDATE_BORDER = 1
UPDATE_ARROW = 30
UPDATE_HINT = "Вышла версия {} — открыть страницу на GitHub"


def band_surface(width):
    """Полоса с вырезом посередине"""
    band = pygame.Surface((width, BAND_HEIGHT), pygame.SRCALPHA)
    band.fill(BAND_COLOR)
    band.fill((0, 0, 0, 0), (width // 2 - BAND_HOLE // 2, 0, BAND_HOLE, BAND_HEIGHT))

    return band


def arrow_offset():
    """Смещение стрелки, посчитанное от времени, а не от числа кадров"""
    if not moving():
        return 0  # анимации выключены: стрелка просто стоит на месте

    period = 2 * ARROW_TRAVEL / ARROW_SPEED
    travelled = pygame.time.get_ticks() / 1000 % period * ARROW_SPEED

    # Треугольная волна: вниз до размаха и обратно
    return travelled if travelled <= ARROW_TRAVEL else 2 * ARROW_TRAVEL - travelled


#: Пасхалка: сигнальный фонарь корабля на фоне меню передаёт азбукой Морзе
#: намёк на 2.0 для телефонов. Не объявление, а загадка — кто заметит и
#: расшифрует, расскажет в Discord. Передают так и на флоте: ратьером
SIGNAL_TEXT = "ЖДИ НА ТЕЛЕФОНЕ"

#: Русская азбука — только буквы, что нужны фразе. Проверка сверяет её с
#: таблицей сама, так что чужая буква тут не пройдёт незамеченной
MORSE = {"Ж": "...-", "Д": "-..", "И": "..", "Н": "-.", "А": ".-", "Т": "-",
         "Е": ".", "Л": ".-..", "Ф": "..-.", "О": "---"}

#: Длина точки, мс. Тире — три точки, между знаками буквы — одна, между
#: буквами — три, между словами — семь. Медленнее, чем у сигнальщиков на
#: самом деле: разбирать будут на глаз или по записи экрана
SIGNAL_UNIT = 250

#: Тишина перед каждой передачей, мс. Первая начинается через столько же
#: после запуска: заставка кончилась, игрок осмотрелся — и огонёк ожил
SIGNAL_PAUSE = 30000

#: Где фонарь на ночной фотографии меню, в пикселях исходника 1920×1080: у
#: рубки корабля «97» он горит на самом снимке. Передача идёт только на
#: ночной теме — так решил Роман; на дневном фото тот же корабль стоит на том
#: же месте, но фонарь там молчит
SIGNAL_SOURCE = (1920, 1080)
SIGNAL_SPOT = (1337, 631)
SIGNAL_LAMP = (13, 9)

#: Ореол вспышки в пикселях исходника: сам фонарь на экране — пять пикселей
#: в высоту, и без ореола вспышку не заметить
SIGNAL_GLOW = 30

#: Чем закрывать горящий на ночном фото фонарь, пока он погашен: цвет рубки
#: вокруг (замерен по снимку) и размер в пикселях исходника — со свечением
#: вокруг фонаря, иначе от погашенного оставалась жёлтая кайма
SIGNAL_DARK = (24, 52, 68)
SIGNAL_COVER = (30, 24)

#: За сколько вспышка разгорается и гаснет, мс. Лампа, а не затвор: щелчок
#: за кадр бил по глазам — с тёмного на белый больше двухсот единиц яркости
#: за кадр при обычных для игры шестидесяти. Меньше ~145 мс не уложиться:
#: ночью вспышка разом снимает заплатку и зажигает огонь, и перепад круче.
#: Точка всё равно читается — до следующего знака она успевает погаснуть
SIGNAL_RISE = 160

#: Темнота перед первым знаком и после последнего, мс, и за сколько в ней
#: ночной огонь с фото гаснет и загорается снова. Без неё жёлтый фонарь
#: чернел разом, и первая точка сливалась с этим затуханием
SIGNAL_LEAD = 700
SIGNAL_FADE = 400


def morse_flashes(text):
    """Вспышки фразы: (начало, конец) в мс от начала передачи, и её длина —
    вместе с темнотой до первого знака и после последнего"""
    flashes, at = [], SIGNAL_LEAD
    for w, word in enumerate(text.split()):
        if w:
            at += 7 * SIGNAL_UNIT  # между словами; паузы между буквами тут нет
        for i, letter in enumerate(word):
            if i:
                at += 3 * SIGNAL_UNIT
            for j, mark in enumerate(MORSE[letter]):
                if j:
                    at += SIGNAL_UNIT
                length = SIGNAL_UNIT * (1 if mark == "." else 3)
                flashes.append((at, at + length))
                at += length

    return flashes, at + SIGNAL_LEAD


SIGNAL_FLASHES, SIGNAL_LENGTH = morse_flashes(SIGNAL_TEXT)


def ramp(share):
    """Плавный переход от 0 к 1 — без рывков на обоих концах"""
    share = max(0.0, min(1.0, share))
    return share * share * (3 - 2 * share)


def signal_state(ticks=None):
    """Что делает фонарь сейчас: None — передачи нет, фото как есть; иначе
    (присутствие, свет), оба от 0 до 1. Присутствие — насколько передача
    перекрыла фото: в начале и в конце она входит и уходит плавно. Свет —
    насколько разгорелась вспышка.

    Время — от запуска игры, а не от открытия меню: меню собирают заново
    после каждого режима, и передача начиналась бы сначала всякий раз"""
    if not moving():
        return None  # анимации выключены — фонарь молчит

    ticks = pygame.time.get_ticks() if ticks is None else ticks
    phase = ticks % (SIGNAL_PAUSE + SIGNAL_LENGTH) - SIGNAL_PAUSE
    if phase < 0:
        return None

    presence = ramp(min(phase, SIGNAL_LENGTH - phase) / SIGNAL_FADE)

    light = 0.0
    for start, end in SIGNAL_FLASHES:
        if start <= phase < end + SIGNAL_RISE:
            # Разгорается от начала знака, гаснет от его конца
            light = ramp((phase - start) / SIGNAL_RISE) if phase < end \
                else 1 - ramp((phase - end) / SIGNAL_RISE)
            break

    return presence, light


_update_icons = {}


def update_icon(side):
    """Значок новой версии: зелёный квадрат в тонкой белой рамке — в пару
    соседнему Discord, — на нём белая стрелка «скачать»"""
    if side not in _update_icons:
        icon = pygame.Surface((side, side), pygame.SRCALPHA)
        icon.fill(UPDATE_GREEN)
        pygame.draw.rect(icon, (255, 255, 255), icon.get_rect(), UPDATE_BORDER)

        arrow = download_glyph((255, 255, 255), round(side * UPDATE_ARROW / 50))
        icon.blit(arrow, arrow.get_rect(center=icon.get_rect().center))
        _update_icons[side] = icon

    return _update_icons[side]


class Menu(Screen):
    """Главное меню"""

    #: Подсказка по F1. Esc здесь не «назад», а выход из игры — поэтому он
    #: в списке экрана, а не в общем хвосте
    KEYS_HELP = (("Влево, вправо", "листать режимы"),
                 ("Enter", "открыть режим"),
                 ("1–8", "встать на режим по номеру"),
                 ("Клик по соседней кнопке", "подвести её в вырез"),
                 ("Tab, Shift+Tab", "значки и ссылки в углах"),
                 ("Esc дважды", "выйти из игры"),
                 ("Q", "выйти из игры сразу"))

    #: Кнопки карусели по порядку: чем экран отвечает и как кнопка подписана.
    #: Последняя закрывает игру, поэтому ответа у неё нет. Подписи набраны
    #: прописными: строчные этот шрифт рисует капителью, помельче.
    #:
    #: Раньше подписи лежали лентой buttons.png — 2350×50 ровно на восемь
    #: кнопок, и девятой в неё было не вписаться, не перерисовав картинку.
    CAROUSEL = (("Play", "ИГРАТЬ"),
                ("Play_With_Bot", "ИГРА ПРОТИВ БОТА"),
                ("Farm", "ДОБЫЧА"),
                ("Settings", "НАСТРОЙКИ"),
                ("Achievements", "ДОСТИЖЕНИЯ"),
                ("Statistic", "СТАТИСТИКА"),
                ("Instruction", "ОБУЧЕНИЕ"),
                (None, "ВЫХОД"))

    sound_screensaver = os.path.join("data", os.path.join("sound", "screensaver.wav"))
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path, nickname=None, offline=False):
        self.path_config, self.path_achievements, self.path_statistic, self.path = os.path.join(
            path, "config.json"), os.path.join(path, "achievements.sqlite"), os.path.join(
            path, "statistic.json"), path

        # Встаём на режим, выбранный в прошлый раз, — до первой сборки: с
        # него карусель и начинает, а не приезжает к нему у всех на глазах
        #
        # Запомненный режим мог закрыться: начали новую игру, и «Против бота»
        # снова ждёт «Пролога». Тогда — «Играть»: на погашенной кнопке стоять
        # незачем. Новая игра перезапускает игру, так что спросить об этом
        # здесь, при запуске, и достаточно
        remembered = get_setting(self.path_config, LAST_MODE_KEY, None)
        if remembered != "Play" and not self.story_started():
            remembered = None
        actions = [action for action, _caption in self.CAROUSEL]
        self.n = actions.index(remembered) if remembered in REMEMBERED_MODES else 0

        #: Сторона, на стрелку которой наведена мышь: -1, 1 или None.
        #: Подсвечивается она тем же жёлтым, что строка настроек и крестик.
        self.pointed = None

        #: Насколько разгорелась подсветка каждой стрелки
        self.glow = Glow()

        #: Стоит ли мышь на значке надетого титула — и на значке Discord
        self.title_lit = False
        self.discord_lit = False
        self.update_lit = False

        #: Место строки о новой версии и для какой версии оно посчитано. Один
        #: и тот же прямоугольник, а не новый на каждый вопрос: нажатие
        #: сверяет место по самому объекту, и новый не узнало бы
        self.update_place = None
        self.update_for = None

        #: Угловой значок, на котором стоит рамка Tab; None — рамка на карусели
        self.corner = None

        #: Последний кадр заставки, сквозь который проступает меню, и сколько
        #: ему ещё таять, мс. veil_fresh — первый кадр меню: его время мерено
        #: от создания меню, то есть вместе с заставкой, и в таяние не идёт
        self.veil = None
        self.veil_left = 0
        self.veil_fresh = False

        #: Сбросили ли на заставке данные: None — нет, False — не вышло
        self.wiped = None

        super().__init__(screen, fps)
        # Ролик снят под 768 и 1080; для высоты, под которую его не снимали,
        # берём ближайшую снятую — кадры всё равно растягиваются под экран.
        # Раньше имя складывалось из текущей высоты, и на 1440 заставки
        # просто не было: файла с таким именем нет.
        self.path_screensaver = os.path.join(
            "data", os.path.join("video", f"screensaver{nearest_video(self.size[1])}.mp4"))
        # Ник есть только там, где игра знает игрока по имени — то есть в
        # сборке для GameJolt и только после входа. Метка offline тоже: без
        # GameJolt сообщать не о чем.
        self.nickname = nickname
        self.offline = offline

    def screensaver(self):
        """Заставка. Вернуть её последний кадр — сквозь него проступит меню;
        None — заставки не было.

        Кадр ролика берём по прошедшему времени, а не по кадру игры. Раньше
        на каждый кадр игры шёл кадр видео, и ролик под 60 кадров в секунду
        при 30 в настройках тянулся вдвое дольше звука, а при 120 кончался
        вдвое раньше и обрывал звук на главном ударе.

        Delete, удержанный полторы секунды, сбрасывает все данные — так и
        написано в самом ролике; на геймпаде то же делает Y. Раньше
        сбрасывало первое же нажатие Delete, молча, а с геймпада — ничто.
        Пока Delete держат, заставка не кончается: иначе удержание, начатое
        под конец ролика, оборвалось бы на полпути
        """
        cap = VideoCapture(self.path_screensaver)

        # Ролик без звука: звук идёт отдельным файлом
        s = get_sound(self.sound_screensaver)

        running, img = cap.read()  # running — кадры остались? img — изображение
        if not running:
            return None  # файла заставки нет — сразу в меню, а не падать на кадре

        shape = img.shape[1::-1]
        rate = cap.get(CAP_PROP_FPS) or VIDEO_RATE
        clock = pygame.time.Clock()
        s.play()

        start, shown = now(), 0  # shown — номер кадра ролика в img
        held, since = 0, 0  # удержание кнопки и время после сброса, мс
        held_by = None

        while True:
            clock.tick(self.fps)
            passed = min(clock.get_time(), LONGEST_FRAME)

            # Кадры, которые за этот кадр игры уже прошли, пропускаем не
            # разбирая: на 30 кадрах в секунду их по два на каждый
            due = int((now() - start) * rate / 1000)
            while running and shown < due:
                if shown + 1 < due:
                    running = cap.grab()
                else:
                    running, fresh = cap.read()
                    if running:
                        img = fresh
                if running:
                    shown += 1

            for event in get_events():
                if event.type == pygame.QUIT:
                    terminate(remember=not self.wiped)

            # Подсказку по клавишам заставка не рисует: открытая F1 или Start,
            # она вылезла бы в меню, едва заставка кончится
            close_help()

            if self.wiped is None:
                pressed = {pygame.K_DELETE: key_held(pygame.K_DELETE),
                           RESET_BUTTON: buttons_held([RESET_BUTTON])}
                # Перехват с Delete на Y складывал два коротких удержания.
                # Пока первую кнопку держат, нажатие другой отсчёта не меняет.
                if not pressed.get(held_by):
                    held_by = next((button for button in pressed if pressed[button]), None)
                    held = 0
                if held_by is not None:
                    held += passed
                if held >= RESET_HOLD:
                    self.wiped = self.reset_data()
            else:
                since += passed

            # Кадр занимает экран целиком: видео снято под 16:9, и на окне
            # другой ширины его иначе окружали бы поля
            draw_cover(self.screen, pygame.image.frombuffer(img.tobytes(), shape, "BGR"),
                       design_size())
            self.draw_reset(shape, held)

            # Рисуем на холст, а показывает его present. С display.update
            # заставка уходила в никуда: окно оставалось чёрным.
            present()

            holding = self.wiped is None and held
            telling = self.wiped is not None and since < RESET_SHOWN
            if not running and not holding and not telling:
                break

        # Звук не обрываем: гаснет вместе с кадром заставки
        s.fadeout(VEIL_TIME)

        # Только видимую часть: холст заведён под самое широкое окно, и
        # копия целиком не совпала бы с меню по размеру
        return self.screen.subsurface(pygame.Rect((0, 0), design_size())).copy()

    def story_started(self):
        """Пролог пройден и остальные режимы открыты."""
        mission = get_values(self.path_statistic, "mission")[0]
        return mission in ("8a", "8b") or int(mission) > 1

    def reset_data(self):
        """Сбросить все данные — сохранение, настройки, достижения. Удалось ли.

        Файл может держать открытым вход в GameJolt, который идёт рядом
        отдельным потоком, — тогда Windows его не отдаст. Падать из-за этого
        незачем: говорим, что не вышло
        """
        try:
            reset_saves(package(), self.path, a=True)
        except OSError:
            return False

        # Игрок может закрыть окно прямо на сообщении о сбросе. Режим
        # подбираем сейчас, чтобы новый конфиг уже был готов к запуску.
        save_change(match_desktop, self.path_config, available_sizes(SCREEN_SIZES))
        play_sound(self.enter)
        return True

    def draw_reset(self, shape, held):
        """Полоса удержания Delete под надписью ролика; после сброса — итог.

        Место считаем так же, как draw_cover кладёт кадр: надпись в ролике
        едет вместе с ним. На очень широком окне кадр срезан сверху и снизу
        вместе с надписью — тогда пишем её сами, а полоса упирается в нижний
        край, а не уходит за него. Пока Delete не трогали, полосы нет.

        Размер — нынешнего окна, а не меню: окно меняют и посреди заставки,
        мышью или F11, а меню узнаёт об этом, только открывшись
        """
        width, height = design_size()
        scale = max(width / shape[0], height / shape[1])
        top = (height - shape[1] * scale) / 2

        # Толщина и отступы — от высоты холста, как вся вёрстка; от кадра
        # ролика зависят только место и ширина: полоса лежит под его надписью
        unit = height / 768
        bar = pygame.Rect(0, 0, round(shape[0] * scale * RESET_BAR_WIDTH),
                          max(3, round(4 * unit)))
        bar.center = (width // 2, min(round(top + shape[1] * scale * RESET_BAR_Y),
                                      height - 2 * bar.height))

        # Надпись ролика знает только про DEL. С геймпадом говорим и про Y:
        # над ней отдельной строкой, а если её срезало — в своей надписи.
        # После сброса строка уходит — на её месте итог
        pad = gamepad_connected()
        if top + shape[1] * scale * RESET_HINT_BOTTOM > height:
            blit_text(self.screen, get_font(custom_font(2), 25),
                      RESET_HINT_PAD if pad else RESET_HINT,
                      (width // 2, bar.top - 4), anchor="midbottom")
        elif pad and self.wiped is None:
            # Тем же кеглем, что надпись ролика: она вписана в кадр и растёт
            # вместе с ним, поэтому и кегль — в долях высоты кадра, а не холста
            blit_text(self.screen,
                      get_font(custom_font(2), round(RESET_PAD_SIZE * shape[1] * scale)),
                      RESET_PAD_LINE,
                      (width // 2, round(top + shape[1] * scale * RESET_HINT_TOP
                                         - 8 * unit)), anchor="midbottom")

        if not held and self.wiped is None:
            return

        share = 1 if self.wiped else min(1, held / RESET_HOLD)
        pygame.draw.rect(self.screen, (70, 70, 70), bar)
        pygame.draw.rect(self.screen, (255, 255, 255),
                         (bar.left, bar.top, round(bar.width * share), bar.height))

        if self.wiped is not None:
            blit_text(self.screen, get_font(custom_font(2), 25),
                      RESET_DONE if self.wiped else RESET_FAILED,
                      (width // 2, bar.top - round(50 * unit)), anchor="midbottom")

    def show_through(self, frame):
        """Проступить сквозь этот кадр заставки. Без анимаций — сразу"""
        if frame is None or not moving():
            return

        self.veil = frame
        self.veil_left = VEIL_TIME
        self.veil_fresh = True

    def close(self, outcome=None):
        """Уходя в режим, кадр заставки бросаем: вернувшись, его не дотаивать"""
        self.veil = None
        super().close(outcome)

    #: Крестика нет: из меню выходят в игру или из игры
    close_colour = None
    close_keys = ()

    def build(self):
        """Всё, что привязано к краям холста, плюс сама карусель кнопок"""
        theme = get_values(self.path_config, "theme")[0]
        self.fon = add_fon(theme, self.size)
        self.build_signal(day_time(theme))

        if self.story_started():
            bot, farm = "Play_With_Bot", "Farm"
        else:
            bot, farm = None, None
        self.actions = ("Play", bot, farm, "Settings", "Achievements", "Statistic",
                        "Instruction")

        if not hasattr(self, "buttons"):
            self.add_sprites()

        # Закрытый режим гаснет, как «Применить» без изменений: прежде он
        # выглядел обычной кнопкой, нажимался и молча ничего не делал.
        # «Выход» стоит за концом списка действий и закрыт быть не может.
        for index, button in enumerate(self.buttons):
            button.active = index >= len(self.actions) or self.actions[index] is not None

        band_y = self.size[1] - tuned(self.size[1], 200, 300)

        # Полосу рисуем, а не грузим: порядок важен — карусель уже добавлена,
        # полоса ложится поверх неё, а рамка выреза придёт следом.
        self.band.image = band_surface(self.size[0])
        self.band.rect = self.band.image.get_rect(topleft=(0, band_y))

        self.frame.topleft = (self.size[0] / 2 - CAROUSEL_WIDTH / 2, band_y)
        self.refresh_title()

        # Discord — в правом верхнем углу; есть ник — под ним
        put_sprite(self.discord_sprite,
                   self.size[0] - self.discord_sprite.rect.width - DISCORD_MARGIN,
                   DISCORD_BELOW_NICK if self.nickname else DISCORD_MARGIN)
        self.update_for = None  # значок сдвинулся — строку под ним считаем заново

        self.base = tuned(self.size[1], 250, 350)

        self.text_menu = [["Sea Battle", (255, 255, 255), 50,
                           tuned(self.size[1], 200, 300), 50, 1]]

        #: Подсказка внизу слева и её место. Своя, а не строкой среди прочих:
        #: на это же место встаёт подсказка про выход из игры
        self.hint_spot = (0, self.size[1] - tuned(self.size[1], 150, 250))
        self.hint = None if self.story_started() \
            else "Чтобы открыть все режимы, пройди «Пролог»"

        levels, default = SETTING_VALUES["difficulty"]
        difficulty = levels.index(get_setting(self.path_config, "difficulty", default)) + 1
        self.mode_rewards = {
            "Play_With_Bot": self.reward_line(difficulty, f"{WIN_XP[difficulty]} XP за победу"),
            "Farm": self.reward_line(difficulty, f"{FARM_XP[difficulty]} XP за попадание"),
        }

        #: Сколько ещё ждём второго Esc, мс; ноль — выход не начат. Экран
        #: открывают заново после каждого режима, и начатый выход туда не
        #: переносится: вернувшись из партии, игрок не ждёт, что одно
        #: нажатие закроет игру
        self.quitting = 0

        if self.offline:
            self.text_menu.append(['offline', (255, 255, 255), 0, self.size[1] - 25, 25, 2])

        # Опыт читаем при сборке: пока строки брались в отрисовке, меню
        # открывало сохранение на каждом кадре, а меняется опыт между
        # партиями — то есть между заходами в меню
        self.experience = format_xp(self.path_statistic)[0].split("\n")

        # Карусель и стрелки раскладываются раз в кадр; после пересборки их
        # надо разложить сразу, иначе кадр растягивания выйдет со старыми.
        # Нулевое время: раскладываем, никуда не двигая
        self.move_lit(0)

    def reward_line(self, difficulty, reward):
        name, color = DIFFICULTIES[difficulty]
        font = get_font(custom_font(2), 25)
        name_width = font.size(name)[0]
        reward = f" — {reward}"
        width = name_width + font.size(reward)[0]
        # Тень выходит за габариты букв. Собираем оба цвета вместе, чтобы
        # вся надпись проявлялась с одной прозрачностью при подъезде кнопки.
        pad = 8
        line = pygame.Surface((width + 2 * pad, font.get_height() + 2 * pad),
                              pygame.SRCALPHA)
        blit_text(line, font, name, (pad, pad), color)
        blit_text(line, font, reward, (pad + name_width, pad))

        return line

    def paint_reward(self):
        index = round(self.travel.at)
        if index >= len(self.actions):
            return
        line = self.mode_rewards.get(self.actions[index])
        if line is None:
            return

        share = 1 - 2 * abs(self.travel.at - index)
        line.set_alpha(round(255 * share))
        top = self.hint_spot[1] + get_font(custom_font(2), 25).get_height() + 4
        self.screen.blit(line, line.get_rect(midtop=(self.frame.centerx, top)))

    def add_sprites(self):
        """Что стоит в меню: карусель кнопок, полоса с вырезом и рамка выреза"""
        # С тенью: выбранная кнопка стоит в вырезе полосы, то есть прямо на
        # фотографии — приглушает фон только полоса, а её там и нет
        self.buttons = [Button(caption, width=CAROUSEL_WIDTH, height=CAROUSEL_HEIGHT,
                               shadow=True)
                        for _action, caption in self.CAROUSEL]

        self.band = pygame.sprite.Sprite()
        self.band.image = band_surface(self.size[0])
        self.band.rect = self.band.image.get_rect()
        self.sprites.add(self.band)

        self.frame = pygame.Rect(0, 0, CAROUSEL_WIDTH, CAROUSEL_HEIGHT)

        #: Подсказка «карусель ниже»: клетка, в которой её рисуют
        self.down_arrow = pygame.Rect(0, 0, ARROW_SIZE, ARROW_SIZE)

        self.worn_title = None
        self.title_sprite = None

        # Значок Discord — тот же, что у «Разработчиков»: туда пишут об ошибках
        self.discord_sprite = pygame.sprite.Sprite()
        create_sprite(self.discord_sprite, "discord.png", 0, 0, self.sprites)

        #: Карусель едет к позиции выбранной кнопки; x — где она сейчас
        #: Где карусель стоит сейчас — в кнопках, дробным. Догоняет self.n
        #: тем же переездом, каким едут списки и текст: своя скорость у неё
        #: была линейной и укладывалась в тридцать миллисекунд, то есть на
        #: тридцати кадрах в секунду весь путь проходил за один кадр —
        #: анимации не было видно вовсе.
        self.travel = Glide(self.n)
        self.x = CAROUSEL_STEP * self.n

        #: Стрелки прокрутки по бокам выреза
        self.left_arrow = pygame.Rect(0, 0, ARROW_SIZE, ARROW_SIZE)
        self.right_arrow = pygame.Rect(0, 0, ARROW_SIZE, ARROW_SIZE)

    def repeat_spots(self):
        """Стрелки карусели: зажатая листает режимы, пока её держат"""
        return self.left_arrow, self.right_arrow

    def refresh_title(self):
        """Перечитать титул при сборке и после возврата из списка на плашке."""
        title = get_values(self.path_statistic, "title")[0]
        if title != self.worn_title:
            self.worn_title = title
            if self.title_sprite is not None:
                if self.armed is self.title_sprite:
                    self.armed = None
                self.title_sprite.kill()
                self.title_sprite = None
            self.title_lit = False

            # Картинку спрашиваем у базы и проверяем, что она нашлась: титула с
            # таким номером может там уже не быть — сохранение переживает
            # обновление игры, а набор титулов меняется вместе с ней. Раньше
            # None уезжал прямо в create_sprite, и меню падало на сборке.
            picture = (storage.title_field(self.path_achievements, title, "image")
                       if title != "not" else None)
            if picture is not None:
                self.title_sprite = pygame.sprite.Sprite()
                create_sprite(self.title_sprite, picture, 0, 0, self.sprites)
            elif self.corner == "title":
                self.corner = None

        if self.title_sprite is not None:
            put_sprite(self.title_sprite, self.size[0] - 100, self.size[1] - 100)

    def ask_to_quit(self):
        """Esc на главном меню: первое нажатие спрашивает, второе выходит.

        Первое щёлкает — оно не пустое, на экране появляется подсказка.
        """
        if self.quitting:
            terminate()

        self.sound.play()
        self.quitting = QUIT_WAIT

    def move_lit(self, passed):
        """Довезти карусель до выбранной кнопки и разложить всё, что едет"""
        super().move_lit(passed)

        # Не дождались второго Esc — подсказка уходит, на её место
        # возвращается прежняя
        self.quitting = max(0, self.quitting - passed)

        # Кадр заставки тает. Окно сменило размер — бросаем его: растянутый
        # заново, он бы дёрнулся, а дотаивать ему считанные доли секунды
        if self.veil is not None:
            if self.veil_fresh:
                self.veil_fresh = False
            else:
                self.veil_left -= passed
            if self.veil_left <= 0 or self.veil.get_size() != tuple(self.size):
                self.veil = None

        # Путь считаем от времени, а не от числа кадров: по 150 пикселей за
        # кадр карусель на 120 кадрах приезжала вчетверо быстрее, чем на 30
        self.travel.step(self.n, passed)
        self.x = self.travel.at * CAROUSEL_STEP

        # Стрелка под мышью не желтеет разом: тем же переездом, что и
        # подписи строк настроек
        self.glow.step(set() if self.pointed is None else {self.pointed}, passed)

        band_y = self.size[1] - tuned(self.size[1], 200, 300)
        left = self.size[0] / 2 - CAROUSEL_WIDTH / 2 - self.x
        for index, button in enumerate(self.buttons):
            button.place(left + CAROUSEL_STEP * index, band_y)
            button.hover_fill = BUTTON_HOVER if index == self.n else BEHIND_BAND_HOVER

        self.down_arrow.topleft = (self.size[0] / 2 - 25,
                                   self.size[1] - (self.base - arrow_offset()))

        # Стрелки прокрутки стоят по бокам выреза; по краям списка их не
        # рисуют вовсе — за это отвечает able
        self.left_arrow.topleft = (self.size[0] / 2 - 175, band_y)
        self.right_arrow.topleft = (self.size[0] / 2 + 125, band_y)

    def next_stop(self, step):
        """Ближайшая кнопка в эту сторону, на которой можно встать.

        Закрытые режимы перешагиваем: вставать на них незачем — нажать
        нельзя, а разглядеть можно и на ходу, они проезжают мимо выреза.
        Так «Играть» листается сразу в «Настройки», пока «Пролог» не пройден.

        «Выход» стоит за концом списка действий и закрытым не бывает.
        """
        way = 1 if step > 0 else -1

        index = self.n + way
        while 0 <= index <= len(self.actions):
            if index >= len(self.actions) or self.actions[index] is not None:
                return index

            index += way

        return None

    def able(self, step):
        """Есть ли куда листать карусель в эту сторону"""
        return self.next_stop(step) is not None

    def turn(self, step):
        """Пролистнуть карусель на кнопку влево или вправо.

        Двигать саму карусель не надо: update довезёт её до выбранной
        кнопки, откуда бы она ни начала — хоть с середины прошлого хода.
        """
        stop = self.next_stop(step)
        if stop is not None:
            self.set_n(stop)

    def reach(self, event):
        """Клик по соседней кнопке карусели — долистать до неё.

        Соседние режимы видны по сторонам выреза, и нажать хочется именно на
        них, а клик молчал: листали только стрелки. Режим клик не открывает —
        он лишь приводит кнопку в вырез, открывает её следующий клик. Так
        случайный клик мимо выреза не уводит в режим, которого не выбирали.
        """
        for index, button in enumerate(self.buttons):
            if index != self.n and self.clicked(event, button, sound=self.sound):
                self.set_n(index)
                return

    def jump(self, index):
        """Цифра — встать на кнопку карусели под этим номером.

        Режим не открываем, как и клик по соседу: цифру жмут, чтобы попасть
        на кнопку, а открывает её Enter. На закрытую и на ту, где уже стоят,
        не встаём и не щёлкаем — ничего не случилось
        """
        if index == self.n or not self.buttons[index].active:
            return

        self.sound.play()
        self.set_n(index)

    def step_corner(self, step):
        """Tab — перевести рамку с карусели на угловые значки и обратно по
        кругу, Shift+Tab — в обратную сторону. Титул — только если надет"""
        stops = [None] + [corner for corner in CORNERS
                          if self.corner_shown(corner)]
        self.corner = stops[(stops.index(self.corner) + step) % len(stops)]
        self.sound.play()

        # Клавиатура забирает подсветку у мыши: иначе мышь, оставленная на
        # Discord, держала бы его подсвеченным рядом с рамкой на титуле, и
        # подсказка внизу говорила бы не о том значке, что выбран
        self.title_lit = self.discord_lit = self.update_lit = False

    def picked(self):
        """Открыт ли режим, стоящий в вырезе: закрытый не нажимается"""
        return not (self.n < len(self.actions) and self.actions[self.n] is None)

    def choose(self, sound=True):
        """Нажали на кнопку в вырезе: уходим в выбранный режим.

        Молча — когда подтверждение уже прозвучало: мышью его играют на
        нажатии, а уходит игрок по отпусканию.
        """
        if not self.picked():
            return  # режим закрыт: кнопка погашена, и звучать нечему

        if sound:
            play_sound(self.enter)
        if self.n == len(self.actions):
            terminate()  # последняя кнопка карусели — выход из игры

        action = self.actions[self.n]
        remembered = get_setting(self.path_config, LAST_MODE_KEY, None)
        if action in REMEMBERED_MODES and remembered != action:
            save_change(set_values, self.path_config, {LAST_MODE_KEY: action})

        self.close(action)

    def handle(self, event):
        """Карусель, титул в углу и выбор режима"""
        if event.type == OVERLAY_RETURNED:
            self.refresh_title()
            return

        try:
            if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                # Кнопка в вырезе и значок титула срабатывают по отпусканию,
                # стрелки карусели — нажатием: с него начинается повтор,
                # пока стрелку держат
                pressing = event.type == pygame.MOUSEBUTTONDOWN

                if event.button == 1:
                    if pressing and self.able(-1) \
                            and self.left_arrow.collidepoint(event.pos):
                        self.sound.play()
                        self.turn(-1)

                    elif pressing and self.able(1) and \
                            self.right_arrow.collidepoint(event.pos):
                        self.sound.play()
                        self.turn(1)

                    elif self.title_sprite is not None and self.clicked(
                            event, self.title_sprite, sound=self.sound):
                        self.close("Titles")

                    elif self.clicked(event, self.discord_sprite, sound=self.sound):
                        self.close("Discord")

                    elif self.update_spot() is not None and self.clicked(
                            event, self.update_spot(), sound=self.sound):
                        self.close("Update")

                    elif self.frame.collidepoint(event.pos):
                        # В движении под вырезом может быть соседняя кнопка.
                        # Нажатие внутри выреза принадлежит только ему.
                        if self.picked() and self.clicked(event, self.frame, sound=self.enter):
                            self.choose(sound=False)

                    else:
                        self.reach(event)

                elif pressing and event.button == 4:
                    self.turn(-1)
                elif pressing and event.button == 5:
                    self.turn(1)

            elif event.type == pygame.MOUSEMOTION:
                # Подсвечиваем всякую кнопку под мышью: та, что в вырезе,
                # открывает режим, а соседние листают карусель к себе. Закрытые
                # режимы не отзываются — погашенная кнопка мышь не ловит
                for button in self.buttons:
                    button.track(event.pos)

                # Стрелка под мышью желтеет; за краем списка её нет, и
                # подсвечивать пустое место не за что
                self.pointed = next(
                    (step for step, cell in ((-1, self.left_arrow), (1, self.right_arrow))
                     if self.able(step) and cell.collidepoint(event.pos)), None)

                self.title_lit = self.title_sprite is not None and bool(
                    self.title_sprite.rect.collidepoint(event.pos))
                self.discord_lit = bool(self.discord_sprite.rect.collidepoint(event.pos))
                spot = self.update_spot()
                self.update_lit = spot is not None and bool(spot.collidepoint(event.pos))

                # Мышь взялась за дело — рамка Tab уходит: подсветка за раз одна
                self.corner = None

            elif event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                self.step_corner(tab_step(event))

            elif event.type == pygame.KEYDOWN and self.corner is not None \
                    and event.key in (pygame.K_RETURN, pygame.K_ESCAPE):
                # Рамка на угловом значке: Enter его нажимает, Esc возвращает
                # рамку на карусель, а не начинает выход из игры
                self.sound.play()
                corner, self.corner = self.corner, None
                if event.key == pygame.K_RETURN:
                    self.close(CORNER_OUTCOMES[corner])

            elif event.type == pygame.KEYDOWN and event.key not in MODIFIER_KEYS:
                # Любая другая клавиша — снова карусель. Shift нужен для Tab,
                # поэтому его отдельное нажатие оставляет рамку на месте.
                self.corner = None

                if event.key == pygame.K_LEFT:
                    if self.able(-1):
                        self.sound.play()
                    self.turn(-1)

                elif event.key == pygame.K_RIGHT:
                    if self.able(1):
                        self.sound.play()
                    self.turn(1)

                elif event.key == pygame.K_RETURN:
                    self.choose()

                elif getattr(event, "scancode", None) in NUMBER_KEYS:
                    self.jump(NUMBER_KEYS.index(event.scancode))

                elif event.key == pygame.K_ESCAPE:
                    self.ask_to_quit()

                elif getattr(event, "scancode", None) == QUIT_KEY:
                    terminate()

        except pygame.error:
            terminate()  # окна уже нет — доигрывать нечего

    def paint(self):
        """Меню"""
        self.screen.blit(self.fon, (0, 0))
        self.draw_signal(signal_state())

        # Карусель едет под полосой и видна только в её вырезе, поэтому
        # рисуется до неё; рамка выреза — поверх всего
        for button in self.buttons:
            button.paint(self.screen)

        # Значок надетого титула нажимается и ведёт на экран титулов, но по
        # самой картинке это никак не читается — под указателем даём подложку.
        # Та же подложка — под значком Discord и под рамкой Tab: выбор с
        # клавиатуры в игре везде выглядит как наведение мышью
        if self.title_sprite is not None and (self.title_lit or self.corner == "title"):
            draw_panel(self.screen, self.title_sprite.rect.inflate(TITLE_PAD, TITLE_PAD),
                       TITLE_HOVER, radius=TITLE_RADIUS)
        if self.discord_active():
            draw_panel(self.screen, self.discord_sprite.rect.inflate(TITLE_PAD, TITLE_PAD),
                       TITLE_HOVER, radius=TITLE_RADIUS)

        self.sprites.draw(self.screen)
        pygame.draw.rect(self.screen, CAROUSEL_FRAME, self.frame, CAROUSEL_BORDER)

        draw_arrow(self.screen, self.down_arrow, 1, (255, 255, 255), vertical=True)
        for step, cell in ((-1, self.left_arrow), (1, self.right_arrow)):
            if self.able(step):
                draw_arrow(self.screen, cell, step,
                           self.glow.colour(step, (255, 255, 255)))

        # Всё, что ниже, лежит прямо на фотографии, поэтому идёт с тенью:
        # на светлом кадре — закат, облака — белые буквы иначе пропадают
        y = 0
        for line in self.experience:
            blit_text(self.screen, get_font(self.font_1, 50), line, (0, y))
            y += 50

        for j in self.text_menu:
            blit_text(self.screen, get_font(custom_font(j[5]), j[4]), j[0],
                      (j[2], j[3]), j[1])

        # На значке Discord — зачем он: писать нам об ошибках
        hint = QUIT_HINT.format(back_key()) if self.quitting \
            else BUG_HINT if self.discord_active()             else UPDATE_HINT.format(updates.available()[0]) if self.update_active() \
            else self.hint

        # Сказать больше нечего — говорим, что есть подсказка по клавишам,
        # пока её ни разу не открывали. Спрашиваем в отрисовке, а не при
        # сборке: открыли её прямо тут — и строка уходит сразу
        if hint is None and not help_seen():
            hint = HELP_HINT_PAD if gamepad_connected() else HELP_HINT
        if hint is not None:
            blit_text(self.screen, get_font(custom_font(2), 25), hint, self.hint_spot)

        self.paint_reward()

        if self.nickname:
            blit_text(self.screen, get_font(self.font_1, 50), self.nickname,
                      (self.size[0], 0), anchor="topright")

        # Вышла новая версия — значок слева от Discord. Под мышью и под Tab —
        # та же подложка, что у соседей
        spot = self.update_spot()
        if spot is not None:
            if self.update_active():
                draw_panel(self.screen, spot.inflate(TITLE_PAD, TITLE_PAD), TITLE_HOVER,
                           radius=TITLE_RADIUS)
            self.screen.blit(update_icon(spot.width), spot)

        # Поверх всего — тающий кадр заставки: меню проступает сквозь него
        if self.veil is not None:
            self.veil.set_alpha(round(255 * veil_share(self.veil_left)))
            self.screen.blit(self.veil, (0, 0))

    def build_signal(self, daylight):
        """Где на экране сигнальный фонарь и чем его рисовать.

        Место считаем так же, как фон ложится на холст, — cover_geometry:
        фотографию обрезают по-разному на разной ширине окна, и фонарь едет
        вместе с ней
        """
        scale, left, top = cover_geometry(SIGNAL_SOURCE, self.size)
        self.signal_spot = (round(SIGNAL_SPOT[0] * scale) - left,
                            round(SIGNAL_SPOT[1] * scale) - top)

        lamp = pygame.Rect(0, 0, max(3, round(SIGNAL_LAMP[0] * scale)),
                           max(2, round(SIGNAL_LAMP[1] * scale)))
        lamp.center = self.signal_spot
        self.signal_lamp = lamp

        # Сам огонь — отдельной картинкой, чтобы разгораться прозрачностью
        core = pygame.Surface(lamp.size, pygame.SRCALPHA)
        pygame.draw.ellipse(core, (255, 250, 225), core.get_rect())
        self.signal_core = core

        # Фонарь передаёт только на ночном фоне. Там он горит на самом
        # снимке, и между вспышками его гасим: иначе тире не отличить от паузы
        self.signal_night = not daylight

        # Заплатка с мягким краем: сплошная внутри, к краю тает. С резким
        # краем на большом экране было видно пятно, а не погасший фонарь
        width, height = (max(4, round(side * scale)) for side in SIGNAL_COVER)
        patch = pygame.Surface((width, height), pygame.SRCALPHA)
        steps = max(2, min(width, height) // 3)
        for step in range(steps):
            share = step / steps  # 0 — внешний обвод, ближе к 1 — середина
            inset = pygame.Rect(0, 0, width, height).inflate(
                -round(width * share * 0.6), -round(height * share * 0.6))
            pygame.draw.ellipse(patch, (*SIGNAL_DARK, round(255 * min(1, 0.35 + share * 1.6))),
                                inset)
        self.signal_cover = patch

        # Ореол — от прозрачного к тёплому белому; собираем раз на размер
        radius = max(6, round(SIGNAL_GLOW * scale))
        glow = pygame.Surface((2 * radius, 2 * radius), pygame.SRCALPHA)
        for r in range(radius, 0, -1):
            share = 1 - r / radius
            pygame.draw.circle(glow, (255, 236, 170, round(200 * share ** 2)),
                               (radius, radius), r)
        self.signal_glow = glow

    def draw_signal(self, state):
        """Фонарь в этот миг: None — как на фото; иначе (присутствие, свет)
        из signal_state. Днём — всегда как на фото"""
        if state is None or not self.signal_night:
            return

        presence, light = state

        # Огонь с фото гаснет, пока передача идёт и вспышки нет
        self.signal_cover.set_alpha(round(255 * presence * (1 - light)))
        self.screen.blit(self.signal_cover,
                         self.signal_cover.get_rect(center=self.signal_spot))

        if light > 0:
            alpha = round(255 * light)
            self.signal_glow.set_alpha(alpha)
            self.signal_core.set_alpha(alpha)
            self.screen.blit(self.signal_glow,
                             self.signal_glow.get_rect(center=self.signal_spot))
            self.screen.blit(self.signal_core, self.signal_lamp)

    def corner_shown(self, corner):
        """Есть ли этот угловой значок сейчас: титул — если надет, строка о
        новой версии — если та вышла"""
        if corner == "title":
            return self.title_sprite is not None
        if corner == "update":
            return self.update_spot() is not None
        return True

    def update_spot(self):
        """Где значок новой версии; None — новой нет. Спрашиваем каждый раз:
        ответ GitHub может прийти, пока меню уже открыто"""
        found = updates.available()
        if found is None:
            return None

        if found != self.update_for:
            spot = self.discord_sprite.rect.copy()
            spot.right = self.discord_sprite.rect.left - UPDATE_GAP
            self.update_place, self.update_for = spot, found
        return self.update_place

    def update_active(self):
        """Стоит ли на строке о новой версии мышь или рамка Tab"""
        return self.update_spot() is not None and (self.update_lit or self.corner == "update")

    def discord_active(self):
        """Стоит ли на значке Discord мышь или рамка Tab"""
        return self.discord_lit or self.corner == "discord"

    def set_n(self, n):
        """Поставить элемент"""
        # Вырез остаётся на месте, но отпускание не должно нажать уже другой
        # пункт, даже если стрелками успели вернуться к прежнему.
        if n != self.n and self.armed is not None and self.armed is self.frame:
            self.armed = None
        self.n = n

    def get_n(self):
        """Получить элемент"""
        return self.n


class Statistic(Screen):
    """Статистика"""

    KEYS_HELP = (("Tab, Shift+Tab", "сменить вкладку"), ("Enter", "закрыть"))

    TABS = ("Общее", "По сложности")
    TABS_TOP = 104
    TABS_HEIGHT = 40
    TABS_GAP = 35
    TABS_TEXT = 30

    #: Enter закрывает наравне с Esc: экран только показывает числа
    close_keys = (pygame.K_ESCAPE, pygame.K_RETURN)

    def __init__(self, screen, fps, path):
        self.path_config, self.path_achievements, self.path_statistic = os.path.join(
            path, "config.json"), os.path.join(path, "achievements.sqlite"), os.path.join(
            path, "statistic.json")
        super().__init__(screen, fps)
        self.tab = 0

    def build(self):
        """Фон и подложка — оба во всю ширину холста"""
        self.fon = add_fon(get_values(self.path_config, "theme")[0], self.size)

        # Подложка рисуется, а не берётся картинкой под конкретную высоту
        self.panel = panel_rect(self.size)

        tab_font = get_font(custom_font(1), self.TABS_TEXT)
        widths = [tab_font.size(title)[0] for title in self.TABS]
        strip = sum(widths) + self.TABS_GAP * (len(widths) - 1)
        left = (self.size[0] - strip) // 2
        self.tabs = []
        for width in widths:
            self.tabs.append(pygame.Rect(left, self.TABS_TOP, width, self.TABS_HEIGHT))
            left += width + self.TABS_GAP

        white = (255, 255, 255)
        font = get_font(custom_font(2), TEXT_SIZE)
        by_level = [(font.render(name, True, colour), font.render(result, True, white))
                    for name, result, colour in self.difficulty_rows()]
        note = get_font(custom_font(2), 28).render("Считается с версии 1.4", True, white)
        by_level.append((note,))
        self.lines = (self.general_lines(), self.place_rows(by_level))

    def general_lines(self):
        # Пока строки собирались в отрисовке, каждый кадр открывал сохранение
        # дважды и ходил в базу за титулом. Перечитываем их при сборке или
        # после списка на плашке: там можно сменить титул поверх статистики.
        font = get_font(custom_font(2), TEXT_SIZE)
        rows = [(font.render(row, True, (255, 255, 255)),) for row in self.rows()]
        return self.place_rows(rows)

    def place_rows(self, rows):
        """Обе вкладки занимают столбец по середине холста."""
        block = max(sum(text.get_width() for text in row) for row in rows)
        left = text_left(self.size[0], block)
        placed = []
        for index, row in enumerate(rows):
            x = left
            for text in row:
                rect = text.get_rect(topleft=(x, TEXT_TOP + TEXT_SIZE * index))
                placed.append((text, rect))
                x = rect.right
        return placed

    def difficulty_rows(self):
        """Итоги боёв по уровням, с нуля для сохранений до версии 1.4."""
        statistic = get_values(self.path_statistic, a=True, d=True)
        games = statistic.get("level_games", {})
        victories = statistic.get("level_victories", {})
        rows = []
        for level, (name, colour) in enumerate(DIFFICULTIES[1:], start=1):
            played = games.get(str(level), 0)
            won = victories.get(str(level), 0)
            result = f"побед {won} из {played} ({round(100 * won / played)}%)" if played else "—"
            rows.append((f"{name}: ", result, colour))
        return rows

    def rows(self):
        """Строки статистики — их же меряет проверка вёрстки"""
        # По именам, а не все значения по порядку: в том же файле лежит и
        # флот прошлой партии, и после первого же боя девятое значение
        # роняло экран — «too many values to unpack»
        xp, title, games, victories, defeats, impossible, mission = get_values(
            self.path_statistic, "XP", "title", "games", "victories", "defeats",
            "impossible_levels", "mission")
        completed = storage.completed_count(self.path_achievements)
        title = storage.title_field(self.path_achievements, title, "name") or "отсутствует"

        # Меткость за все партии; в сохранении от прежней версии счётчиков нет
        counters = get_values(self.path_statistic, a=True, d=True)
        shots, hits = int(counters.get("shots", 0)), int(counters.get("hits", 0))
        accuracy = f"{round(100 * hits / shots)}%" if shots else "—"
        streak = int(counters.get("best_streak", 0)) or "—"

        return [
            f"Всего опыта: {xp} XP",
            f"Уровень: {format_xp(self.path_statistic)[1]}/100",
            f"Титул: {title}",
            f"Количество игр: {games}",
            f"Побед: {victories}",
            f"Поражений: {defeats}",
            f"Меткость: {accuracy}",
            f"Рекорд серии: {streak}",
            f"Невозможных уровней выиграно: {impossible}",
            f"Достижений выполнено: "
            f"{completed}/{storage.achievement_count(self.path_achievements)}",
            f"Сюжет: {int(((int(mission) - 1) / 8) * 100) if mission not in ['8a', '8b'] else 100}%",
        ]

    def open_tab(self, index, sound=True):
        if index != self.tab:
            if sound:
                self.sound.play()
            self.tab = index

    def handle(self, event):
        if event.type == OVERLAY_RETURNED:
            self.lines = (self.general_lines(), self.lines[1])
            return

        if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
            self.open_tab((self.tab + tab_step(event)) % len(self.TABS))
            return

        for index, tab in enumerate(self.tabs):
            if self.clicked(event, tab, sound=None if index == self.tab else self.sound):
                self.open_tab(index, sound=False)
                return

    def paint(self):
        """Меню статистики"""
        self.screen.blit(self.fon, (0, 0))
        draw_panel(self.screen, self.panel)
        self.sprites.draw(self.screen)

        white = (255, 255, 255)
        blit_text(self.screen, get_font(custom_font(1), 50), "Статистика", (50, 50), white)

        font = get_font(custom_font(1), self.TABS_TEXT)
        for index, (rect, title) in enumerate(zip(self.tabs, self.TABS)):
            colour = white if index == self.tab else (170, 170, 170)
            blit_text(self.screen, font, title, rect.midleft, colour, anchor="midleft")
            if index == self.tab:
                y = rect.bottom - 4
                pygame.draw.line(self.screen, colour, (rect.left, y), (rect.right - 1, y), 3)

        self.screen.blits(self.lines[self.tab])


class Instruction(Screen):
    """Обучение"""

    STICK_SCROLLS = True

    KEYS_HELP = (("Вверх, вниз, PgUp, PgDn", "листать"),
                 ("Home, End", "в начало, в конец"),
                 ("Enter", "закрыть"))

    #: Enter закрывает наравне с Esc: экран только читается
    close_keys = (pygame.K_ESCAPE, pygame.K_RETURN)

    instruction = os.path.join("data", os.path.join("txt", "instruction.txt"))
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path):
        self.path_config = os.path.join(path, "config.json")

        #: Текст и место, на котором стоит читатель
        self.text = TextScroll()
        self.scrollbar = Scrollbar()

        super().__init__(screen, fps)

    def paragraphs(self):
        """Текст обучения абзацами; пустая строка разделяет их.

        Переносы в самом файле не в счёт: строки в нём разбиты под давнюю
        ширину экрана, а раскладываем мы по нынешней.
        """
        with open(self.instruction, encoding="utf-8") as source:
            rows = source.read().split("\n")

        text, paragraph = [], []
        for row in rows:
            if row.strip():
                paragraph.append(row.strip())
            elif paragraph:
                text.append(" ".join(paragraph))
                text.append("")
                paragraph = []

        if paragraph:
            text.append(" ".join(paragraph))

        return text

    def build(self):
        """Фон, подложка и текст — всё считается от ширины холста"""
        self.fon = cover("fon_6.png", self.size)

        # Подложка рисуется, а не берётся картинкой под конкретную высоту
        self.panel = panel_rect(self.size)

        self.font = get_font(self.font_2, TEXT_SIZE)
        self.block = text_band(self.size[0])
        self.left = text_left(self.size[0], self.block)
        self.bottom = self.panel.bottom - 30

        # Место под полосу прокрутки отводим всегда, даже когда её нет: иначе
        # перенос зависел бы от того, нужна ли полоса, а нужна она — от
        # переноса. Полторы ширины: сама полоса и зазор до текста.
        width = scroll_width(self.size[1])
        #: Ширина колонки: по ней же строки и разгоняются по ширине
        # Место под полосу отводим с обеих сторон: отведённое с одной, оно
        # делало поля от подложки до текста разными — слева 50, справа 77
        reserve = round(width * 1.5)
        self.column = self.block - 2 * reserve

        #: Левый край текста внутри колонки
        self.text_left = self.left + reserve
        self.text.wrap(self.paragraphs(), self.font, self.column)
        self.text.fit((self.bottom - TEXT_TOP) // TEXT_SIZE)

        self.scrollbar.place(self.left + self.block - width, TEXT_TOP, self.bottom, width)

        # На каком слове стоял читатель: другая ширина разложит текст иначе,
        # и та же строка окажется в другом месте
        self.text.scroll_to(self.text.anchor)
        self.scrollbar.follow(self.text.row, len(self.text.lines), self.text.visible)

    def repeat_spots(self):
        """Галочки полосы прокрутки: зажатая листает, пока её держат"""
        return self.scrollbar.up, self.scrollbar.down

    def move_lit(self, passed):
        """Подвинуть текст к выбранной строке — раз в кадр.

        Полосе прокрутки сообщаем то же место: ползунок едет вместе с
        текстом, а не прыгает, пока тот ещё в пути.
        """
        super().move_lit(passed)

        self.text.move(passed)
        self.scrollbar.move(passed)
        self.scrollbar.follow(self.text.row, len(self.text.lines),
                              self.text.visible, shown=self.text.glide.at)

    def show_row(self, row):
        """Поставить эту строку первой видимой"""
        self.text.show_row(row)
        # Полосе говорим, где текст сейчас, а не куда он поедет: скажи мы
        # цель, ползунок прыгнул бы туда на этом кадре и вернулся бы в
        # путь на следующем — это и читается как дёрганье
        self.scrollbar.follow(self.text.row, len(self.text.lines),
                              self.text.visible, shown=self.text.glide.at)

    def step(self, row):
        """Перейти на эту строку и щёлкнуть, если сдвинулись.

        Молча щёлкать на упоре нельзя: звук означает, что что-то произошло.
        """
        was = self.text.row
        self.show_row(row)

        if self.text.row != was:
            self.sound.play()

    def handle(self, event):
        """Прокрутка: колесом, полосой, стрелками клавиатуры"""
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                row = self.scrollbar.press(event.pos)
                if row is not None:
                    # Взявшись за ползунок, никуда не едем — но щёлкаем:
                    # игрок должен слышать, что взялся
                    self.sound.play() if row == self.text.row else self.step(row)

            # Колесо не щёлкает: щелчок на каждый зубец превратился бы в треск
            elif event.button == 4:
                self.show_row(self.text.row - 1)
            elif event.button == 5:
                self.show_row(self.text.row + 1)

        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.scrollbar.release()

        elif event.type == pygame.MOUSEMOTION:
            self.scrollbar.point(event.pos)

            row = self.scrollbar.drag(event.pos[1])
            if row is not None:
                self.show_row(row)

        elif event.type == pygame.KEYDOWN:
            row = scrolled_row(event.key, self.text.row, self.scrollbar)
            if row is not None:
                self.step(row)

    def paint(self):
        """Меню обучения"""
        self.screen.blit(self.fon, (0, 0))
        draw_panel(self.screen, self.panel)
        self.sprites.draw(self.screen)

        white = (255, 255, 255)
        blit_text(self.screen, get_font(custom_font(1), 50), "Обучение",
                  (50, 50), white)

        # Строки выключены по ширине: правый край ровный, как левый.
        # Последнюю строку абзаца не разгоняют — в ней остаётся сколько
        # осталось, иначе хвост из трёх слов растянулся бы во всю колонку.
        # Текст едет плавно, поэтому рисуем со сдвигом на недоеханную долю
        # строки и обрезаем по окну: иначе верхняя и нижняя половинки строк
        # вылезли бы за подложку — на заголовок сверху и за низ снизу.
        # Обрезаем ровно по видимым строкам, а не по всему окну: внизу
        # остаётся немного пустоты, и запасная строка выглядывала бы в неё,
        # стоя на месте
        self.screen.set_clip(pygame.Rect(0, TEXT_TOP, self.size[0],
                                         self.text.visible * TEXT_SIZE))
        shift = round(self.text.shift() * TEXT_SIZE)

        for index, (line, tail) in enumerate(zip(self.text.shown(),
                                                 self.text.shown_tails())):
            picture = laid_out(self.font, line, self.column, white, tail)
            self.screen.blit(picture,
                             (self.text_left, TEXT_TOP + TEXT_SIZE * index - shift))

        self.screen.set_clip(None)

        if self.scrollbar.needed():
            self.scrollbar.paint(self.screen)
