import os

import pygame
from cv2 import VideoCapture  # для воспроизведения заставки по кадрам

from . import storage
from .window import terminate, present, get_events, design_size, draw_cover
from .draw import tuned, create_sprite, put_sprite, draw_panel, panel_rect, \
    draw_arrow, ARROW_SIZE, CONTENT_WIDTH, HIGHLIGHT, TEXT_SIZE, scroll_width, \
    Scrollbar, TextScroll
from .assets import cover, add_fon, load_image, custom_font, get_font, \
    get_sound, play_sound
from .saves import format_xp, get_values, extract_files, package
from .screen import Screen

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


def band_surface(width):
    """Полоса с вырезом посередине"""
    band = pygame.Surface((width, BAND_HEIGHT), pygame.SRCALPHA)
    band.fill(BAND_COLOR)
    band.fill((0, 0, 0, 0), (width // 2 - BAND_HOLE // 2, 0, BAND_HOLE, BAND_HEIGHT))

    return band


def arrow_offset():
    """Смещение стрелки, посчитанное от времени, а не от числа кадров"""
    period = 2 * ARROW_TRAVEL / ARROW_SPEED
    travelled = pygame.time.get_ticks() / 1000 % period * ARROW_SPEED

    # Треугольная волна: вниз до размаха и обратно
    return travelled if travelled <= ARROW_TRAVEL else 2 * ARROW_TRAVEL - travelled


class Menu(Screen):
    """Главное меню"""

    sound_screensaver = os.path.join("data", os.path.join("sound", "screensaver.wav"))
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path, nickname=None, offline=False):
        self.path_config, self.path_achievements, self.path_statistic, self.path = os.path.join(
            path, "config.json"), os.path.join(path, "achievements.sqlite"), os.path.join(
            path, "statistic.json"), path
        self.n = 0

        #: Сторона, на стрелку которой наведена мышь: -1, 1 или None.
        #: Подсвечивается она тем же жёлтым, что строка настроек и крестик.
        self.pointed = None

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

        band_y = self.size[1] - tuned(self.size[1], 200, 300)

        # Полосу рисуем, а не грузим: порядок важен — карусель уже добавлена,
        # полоса ложится поверх неё, а рамка выреза придёт следом.
        self.band.image = band_surface(self.size[0])
        self.band.rect = self.band.image.get_rect(topleft=(0, band_y))

        put_sprite(self.frame, self.size[0] / 2 - 125, band_y)
        if self.title_sprite is not None:
            put_sprite(self.title_sprite, self.size[0] - 100, self.size[1] - 100)

        self.base = tuned(self.size[1], 250, 350)

        self.text_menu = [["Sea Battle", (255, 255, 255), 50,
                           tuned(self.size[1], 200, 300), 50, 1]]
        if not int(get_values(self.path_statistic, "mission")[0]) > 1:
            self.text_menu.append(
                ['Чтобы открыть все режимы, пройди "Пролог"', (255, 255, 255), 0,
                 self.size[1] - tuned(self.size[1], 150, 250), 25, 2])
        if self.offline:
            self.text_menu.append(['offline', (255, 255, 255), 0, self.size[1] - 25, 25, 2])

        # Опыт читаем при сборке: пока строки брались в отрисовке, меню
        # открывало сохранение на каждом кадре, а меняется опыт между
        # партиями — то есть между заходами в меню
        self.experience = format_xp(self.path_statistic)[0].split("\n")

        # Карусель и стрелки раскладываются раз в кадр; после пересборки их
        # надо разложить сразу, иначе кадр растягивания выйдет со старыми
        self.update()

    def add_sprites(self):
        """Спрайты меню в порядке отрисовки: карусель, полоса, рамка, стрелка"""
        self.buttons = pygame.sprite.Sprite()
        create_sprite(self.buttons, "buttons.png", 0, 0, self.sprites)

        self.band = pygame.sprite.Sprite()
        self.band.image = band_surface(self.size[0])
        self.band.rect = self.band.image.get_rect()
        self.sprites.add(self.band)

        self.frame = pygame.sprite.Sprite()
        create_sprite(self.frame, "frame_6.png", 0, 0, self.sprites)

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
        self.x = 300 * self.n
        self.left = self.right = False

        #: Стрелки прокрутки по бокам выреза
        self.left_arrow = pygame.Rect(0, 0, ARROW_SIZE, ARROW_SIZE)
        self.right_arrow = pygame.Rect(0, 0, ARROW_SIZE, ARROW_SIZE)

    def update(self):
        """Довезти карусель до выбранной кнопки и разложить стрелки"""
        if self.right:
            if self.x < (300 * self.n) - 1:
                self.x += 150
            else:
                self.x += 1  # корректировка
                self.right = False

        if self.left:
            if self.x > (300 * self.n) + 1:
                self.x -= 150
            else:
                self.x -= 1
                self.left = False

        band_y = self.size[1] - tuned(self.size[1], 200, 300)
        put_sprite(self.buttons, self.size[0] / 2 - 125 - self.x, band_y)
        self.down_arrow.topleft = (self.size[0] / 2 - 25,
                                   self.size[1] - (self.base - arrow_offset()))

        # Стрелки прокрутки стоят по бокам выреза; по краям списка их не
        # рисуют вовсе — за это отвечает able
        self.left_arrow.topleft = (self.size[0] / 2 - 175, band_y)
        self.right_arrow.topleft = (self.size[0] / 2 + 125, band_y)

    def able(self, step):
        """Есть ли куда листать карусель в эту сторону"""
        return self.n - 1 >= 0 if step < 0 else self.n + 1 <= len(self.actions)

    def turn(self, step):
        """Пролистнуть карусель на кнопку влево или вправо"""
        if step < 0 and self.able(-1):
            self.x, self.left, self.n = 300 * self.n + 1, True, self.n - 1
        elif step > 0 and self.able(1):
            self.x, self.right, self.n = 300 * self.n - 1, True, self.n + 1

    def choose(self):
        """Нажали на кнопку в вырезе: уходим в выбранный режим"""
        play_sound(self.enter)
        if self.n == len(self.actions):
            terminate()  # последняя кнопка карусели — выход из игры

        self.close(self.actions[self.n])

    def handle(self, event):
        """Карусель, титул в углу и выбор режима"""
        try:
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    if self.able(-1) and self.left_arrow.collidepoint(event.pos):
                        self.sound.play()
                        self.turn(-1)

                    elif self.able(1) and \
                            self.right_arrow.collidepoint(event.pos):
                        self.sound.play()
                        self.turn(1)

                    elif self.title_sprite is not None and \
                            self.title_sprite.rect.collidepoint(event.pos):
                        self.sound.play()
                        self.close("Titles")

                    elif self.frame.rect.collidepoint(event.pos):
                        self.choose()

                elif event.button == 4:
                    self.turn(-1)
                elif event.button == 5:
                    self.turn(1)

            elif event.type == pygame.MOUSEMOTION:
                # Стрелка под мышью желтеет; за краем списка её нет, и
                # подсвечивать пустое место не за что
                self.pointed = next(
                    (step for step, cell in ((-1, self.left_arrow), (1, self.right_arrow))
                     if self.able(step) and cell.collidepoint(event.pos)), None)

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

                elif event.key in (pygame.K_ESCAPE, pygame.K_q):
                    terminate()

        except pygame.error:
            terminate()  # окна уже нет — доигрывать нечего

    def paint(self):
        """Меню"""
        self.screen.blit(self.fon, (0, 0))
        self.sprites.draw(self.screen)

        draw_arrow(self.screen, self.down_arrow, 1, (255, 255, 255), vertical=True)
        for step, cell in ((-1, self.left_arrow), (1, self.right_arrow)):
            if self.able(step):
                draw_arrow(self.screen, cell, step,
                           HIGHLIGHT if step == self.pointed else (255, 255, 255))

        y = 0
        for line in self.experience:
            self.screen.blit(
                get_font(self.font_1, 50).render(line, True, (255, 255, 255)), (0, y))
            y += 50

        for j in self.text_menu:
            self.screen.blit(
                get_font(custom_font(j[5]), j[4]).render(j[0], True, j[1]), (j[2], j[3]))

        if self.nickname:
            text = get_font(self.font_1, 50).render(self.nickname, True, (255, 255, 255))
            self.screen.blit(text, text.get_rect(topright=(self.size[0], 0)))

    def set_n(self, n):
        """Поставить элемент"""
        self.n = n

    def get_n(self):
        """Получить элемент"""
        return self.n


class Statistic(Screen):
    """Статистика"""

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
        xp, title, games, victories, defeats, impossible, completed, mission = get_values(
            self.path_statistic, a=True)
        title = storage.title_field(self.path_achievements, title, "name") or "отсутствует"

        return [
            f"Всего опыта: {xp} XP",
            f"Уровень: {format_xp(self.path_statistic)[1]}/100",
            f"Титул: {title}",
            f"Количество игр: {games}",
            f"Побед: {victories}",
            f"Поражений: {defeats}",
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

        self.screen.blit(get_font(custom_font(1), 50).render("Статистика", True, white),
                         (50, 50))

        for index, row in enumerate(rows):
            self.screen.blit(font.render(row, True, white),
                             (left, TEXT_TOP + TEXT_SIZE * index))


class Instruction(Screen):
    """Обучение"""

    #: Enter закрывает наравне с Esc: экран только читается
    close_keys = (pygame.K_ESCAPE, pygame.K_RETURN)

    instruction = os.path.join("data", os.path.join("txt", "instruction.txt"))
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path):
        self.path_config = os.path.join(path, "config.json")
        super().__init__(screen, fps)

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
        self.text.wrap(self.paragraphs(), self.font, self.block - round(width * 1.5))
        self.text.fit((self.bottom - TEXT_TOP) // TEXT_SIZE)

        self.scrollbar.place(self.left + self.block - width, TEXT_TOP, self.bottom, width)

        # На каком слове стоял читатель: другая ширина разложит текст иначе,
        # и та же строка окажется в другом месте
        self.text.scroll_to(self.text.anchor)
        self.scrollbar.follow(self.text.row, len(self.text.lines), self.text.visible)

    def show_row(self, row):
        """Поставить эту строку первой видимой"""
        self.text.show_row(row)
        self.scrollbar.follow(self.text.row, len(self.text.lines), self.text.visible)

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
            row = self.scrollbar.drag(event.pos[1])
            if row is not None:
                self.show_row(row)

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP:
                self.step(self.text.row - 1)
            elif event.key == pygame.K_DOWN:
                self.step(self.text.row + 1)

    def paint(self):
        """Меню обучения"""
        self.screen.blit(self.fon, (0, 0))
        draw_panel(self.screen, self.panel)
        self.sprites.draw(self.screen)

        white = (255, 255, 255)
        self.screen.blit(get_font(custom_font(1), 50).render("Обучение", True, white),
                         (50, 50))

        for index, line in enumerate(self.text.shown()):
            self.screen.blit(self.font.render(line, True, white),
                             (self.left, TEXT_TOP + TEXT_SIZE * index))

        if self.scrollbar.needed():
            self.scrollbar.paint(self.screen)
