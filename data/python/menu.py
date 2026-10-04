import os

import pygame
from cv2 import VideoCapture  # для воспроизведения заставки по кадрам

from . import storage
from .window import terminate, present, get_events, design_size, draw_cover, close_help, \
    gamepad_connected, help_seen
from .draw import tuned, create_sprite, put_sprite, draw_panel, panel_rect, \
    draw_arrow, scrolled_row, blit_text, laid_out, moving, Glide, Glow, ARROW_SIZE, \
    Button, BUTTON_HOVER, CONTENT_WIDTH, \
    HIGHLIGHT, TEXT_SIZE, \
    scroll_width, Scrollbar, TextScroll
from .assets import cover, add_fon, load_image, custom_font, get_font, \
    get_sound, play_sound
from .saves import format_xp, get_setting, get_values, extract_files, package, set_values
from .screen import AGAIN_WAIT, Screen, back_key

#: Высоты, под которые снята заставка
VIDEO_HEIGHTS = (768, 1080)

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


class Menu(Screen):
    """Главное меню"""

    #: Подсказка по F1. Esc здесь не «назад», а выход из игры — поэтому он
    #: в списке экрана, а не в общем хвосте
    KEYS_HELP = (("Влево, вправо", "листать режимы"),
                 ("Enter", "открыть режим"),
                 ("1–8", "встать на режим по номеру"),
                 ("Клик по соседней кнопке", "подвести её в вырез"),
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
        if remembered != "Play" and int(get_values(self.path_statistic, "mission")[0]) <= 1:
            remembered = None
        actions = [action for action, _caption in self.CAROUSEL]
        self.n = actions.index(remembered) if remembered in REMEMBERED_MODES else 0

        #: Сторона, на стрелку которой наведена мышь: -1, 1 или None.
        #: Подсвечивается она тем же жёлтым, что строка настроек и крестик.
        self.pointed = None

        #: Насколько разгорелась подсветка каждой стрелки
        self.glow = Glow()

        #: Стоит ли мышь на значке надетого титула
        self.title_lit = False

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
        """Заставка"""
        # воспроизводим видео, в соответствии разрешения
        cap = VideoCapture(self.path_screensaver)

        # т.к видео воспроизводится без звука, мы его добавим вручную
        s = get_sound(self.sound_screensaver)

        running, img = cap.read()  # running — кадры остались? img — изображение
        if not running:
            return  # файла заставки нет — сразу в меню, а не падать на кадре

        shape = img.shape[1::-1]
        clock = pygame.time.Clock()
        s.play()  # воспроизводим звук

        while running:
            clock.tick(self.fps)
            running, img = cap.read()
            for event in get_events():
                if event.type == pygame.QUIT:
                    terminate()
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_DELETE:
                    extract_files(package(), self.path, a=True)

            # Подсказку по клавишам заставка не рисует: открытая F1 или Start,
            # она вылезла бы в меню, едва заставка кончится
            close_help()

            if img is not None:
                # Кадр занимает экран целиком: видео снято под 16:9, и на
                # окне другой ширины его иначе окружали бы поля
                draw_cover(self.screen, pygame.image.frombuffer(img.tobytes(), shape, "BGR"),
                           design_size())

            # Рисуем на холст, а показывает его present. С display.update
            # заставка уходила в никуда: окно оставалось чёрным.
            present()
        s.stop()

    #: Крестика нет: из меню выходят в игру или из игры
    close_colour = None
    close_keys = ()

    def build(self):
        """Всё, что привязано к краям холста, плюс сама карусель кнопок"""
        self.fon = add_fon(get_values(self.path_config, "theme")[0], self.size)

        if int(get_values(self.path_statistic, "mission")[0]) > 1:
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
        if self.title_sprite is not None:
            put_sprite(self.title_sprite, self.size[0] - 100, self.size[1] - 100)

        self.base = tuned(self.size[1], 250, 350)

        self.text_menu = [["Sea Battle", (255, 255, 255), 50,
                           tuned(self.size[1], 200, 300), 50, 1]]

        #: Подсказка внизу слева и её место. Своя, а не строкой среди прочих:
        #: на это же место встаёт подсказка про выход из игры
        self.hint_spot = (0, self.size[1] - tuned(self.size[1], 150, 250))
        self.hint = None if int(get_values(self.path_statistic, "mission")[0]) > 1 \
            else 'Чтобы открыть все режимы, пройди "Пролог"'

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

        # Картинку спрашиваем у базы и проверяем, что она нашлась: титула с
        # таким номером может там уже не быть — сохранение переживает
        # обновление игры, а набор титулов меняется вместе с ней. Раньше
        # None уезжал прямо в create_sprite, и меню падало на сборке.
        title = get_values(self.path_statistic, "title")[0]
        picture = (storage.title_field(self.path_achievements, title, "image")
                   if title != "not" else None)

        self.title_sprite = None
        if picture is not None:
            self.title_sprite = pygame.sprite.Sprite()
            create_sprite(self.title_sprite, picture, 0, 0, self.sprites)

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
            self.n = stop

    def reach(self, event):
        """Клик по соседней кнопке карусели — долистать до неё.

        Соседние режимы видны по сторонам выреза, и нажать хочется именно на
        них, а клик молчал: листали только стрелки. Режим клик не открывает —
        он лишь приводит кнопку в вырез, открывает её следующий клик. Так
        случайный клик мимо выреза не уводит в режим, которого не выбирали.
        """
        for index, button in enumerate(self.buttons):
            if index != self.n and self.clicked(event, button, sound=self.sound):
                self.n = index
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
        self.n = index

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
            set_values(self.path_config, {LAST_MODE_KEY: action})

        self.close(action)

    def handle(self, event):
        """Карусель, титул в углу и выбор режима"""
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

                    elif self.clicked(event, self.frame,
                                      sound=self.enter if self.picked() else None):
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

            elif event.type == pygame.KEYDOWN:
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

        # Карусель едет под полосой и видна только в её вырезе, поэтому
        # рисуется до неё; рамка выреза — поверх всего
        for button in self.buttons:
            button.paint(self.screen)

        # Значок надетого титула нажимается и ведёт на экран титулов, но по
        # самой картинке это никак не читается — под указателем даём подложку
        if self.title_lit and self.title_sprite is not None:
            draw_panel(self.screen, self.title_sprite.rect.inflate(TITLE_PAD, TITLE_PAD),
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

        hint = QUIT_HINT.format(back_key()) if self.quitting else self.hint

        # Сказать больше нечего — говорим, что есть подсказка по клавишам,
        # пока её ни разу не открывали. Спрашиваем в отрисовке, а не при
        # сборке: открыли её прямо тут — и строка уходит сразу
        if hint is None and not help_seen():
            hint = HELP_HINT_PAD if gamepad_connected() else HELP_HINT
        if hint is not None:
            blit_text(self.screen, get_font(custom_font(2), 25), hint, self.hint_spot)

        if self.nickname:
            blit_text(self.screen, get_font(self.font_1, 50), self.nickname,
                      (self.size[0], 0), anchor="topright")

    def set_n(self, n):
        """Поставить элемент"""
        self.n = n

    def get_n(self):
        """Получить элемент"""
        return self.n


class Statistic(Screen):
    """Статистика"""

    KEYS_HELP = (("Enter", "закрыть"),)

    #: Enter закрывает наравне с Esc: экран только показывает числа
    close_keys = (pygame.K_ESCAPE, pygame.K_RETURN)

    def __init__(self, screen, fps, path):
        self.path_config, self.path_achievements, self.path_statistic = os.path.join(
            path, "config.json"), os.path.join(path, "achievements.sqlite"), os.path.join(
            path, "statistic.json")
        super().__init__(screen, fps)

    def build(self):
        """Фон и подложка — оба во всю ширину холста"""
        self.fon = add_fon(get_values(self.path_config, "theme")[0], self.size)

        # Подложка рисуется, а не берётся картинкой под конкретную высоту
        self.panel = panel_rect(self.size)

        # Числа читаем при сборке экрана: пока строки собирались в отрисовке,
        # каждый кадр открывал сохранение дважды и ходил в базу за титулом.
        # Поменяться им, пока экран открыт, всё равно неоткуда.
        self.shown = self.rows()

    def rows(self):
        """Строки статистики — их же меряет проверка вёрстки"""
        # По именам, а не все значения по порядку: в том же файле лежит и
        # флот прошлой партии, и после первого же боя девятое значение
        # роняло экран — «too many values to unpack»
        xp, title, games, victories, defeats, impossible, completed, mission = get_values(
            self.path_statistic, "XP", "title", "games", "victories", "defeats",
            "impossible_levels", "completed_achievements", "mission")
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

    def paint(self):
        """Меню статистики"""
        self.screen.blit(self.fon, (0, 0))
        draw_panel(self.screen, self.panel)
        self.sprites.draw(self.screen)

        white = (255, 255, 255)
        font = get_font(custom_font(2), TEXT_SIZE)
        rows = self.shown

        # Строки стоят столбцом по середине холста: считанные от левого края,
        # они на широком экране жались в угол, а справа зияла пустая подложка
        left = text_left(self.size[0], max(font.size(row)[0] for row in rows))

        blit_text(self.screen, get_font(custom_font(1), 50), "Статистика",
                  (50, 50), white)

        for index, row in enumerate(rows):
            self.screen.blit(font.render(row, True, white),
                             (left, TEXT_TOP + TEXT_SIZE * index))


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
