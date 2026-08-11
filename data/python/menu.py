import os

import pygame
from cv2 import VideoCapture  # для воспроизведения заставки по кадрам

from . import storage
from .window import terminate, present, get_events, design_size, draw_cover
from .draw import tuned, create_sprite, put_sprite, draw_panel
from .assets import cover, add_fon, load_image, custom_font, get_font, fit_size, \
    get_sound, play_sound
from .saves import format_xp, get_values, extract_files, package
from .screen import Screen

#: Высоты, под которые снята заставка
VIDEO_HEIGHTS = (768, 1080)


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
    close_image = None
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

        self.down_arrow = pygame.sprite.Sprite()
        create_sprite(self.down_arrow, "down_arrow.png", 0, 0, self.sprites)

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

        self.arrow_sprites = pygame.sprite.Group()
        self.left_arrow = pygame.sprite.Sprite()
        self.right_arrow = pygame.sprite.Sprite()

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
        put_sprite(self.down_arrow, self.size[0] / 2 - 25,
                   self.size[1] - (self.base - arrow_offset()))

        # Стрелки прокрутки: их нет по краям списка, поэтому собираем заново
        self.arrow_sprites.empty()
        if self.n - 1 >= 0:
            create_sprite(self.left_arrow, "left_arrow.png", self.size[0] / 2 - 175,
                          band_y, self.arrow_sprites)
        if self.n + 1 <= len(self.actions):
            create_sprite(self.right_arrow, "right_arrow.png", self.size[0] / 2 + 125,
                          band_y, self.arrow_sprites)

    def turn(self, step):
        """Пролистнуть карусель на кнопку влево или вправо"""
        if step < 0 and self.n - 1 >= 0:
            self.x, self.left, self.n = 300 * self.n + 1, True, self.n - 1
        elif step > 0 and self.n + 1 <= len(self.actions):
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
                    if self.left_arrow.alive() and self.left_arrow.rect.collidepoint(event.pos):
                        self.sound.play()
                        self.turn(-1)

                    elif self.right_arrow.alive() and \
                            self.right_arrow.rect.collidepoint(event.pos):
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

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_LEFT:
                    if self.n - 1 >= 0:
                        self.sound.play()
                    self.turn(-1)

                elif event.key == pygame.K_RIGHT:
                    if self.n + 1 <= len(self.actions):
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
        self.arrow_sprites.draw(self.screen)

        y = 0
        for line in format_xp(self.path_statistic)[0].split("\n"):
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
        self.panel = pygame.Rect(50, 100, self.size[0] - 100, self.size[1] - 150)

    def paint(self):
        """Меню статистики"""
        self.screen.blit(self.fon, (0, 0))
        draw_panel(self.screen, self.panel)
        self.sprites.draw(self.screen)

        xp, t, g, v, d, il, ca, m = get_values(self.path_statistic, a=True)
        t = storage.title_field(self.path_achievements, t, "name") or "отсутствует"
        text = [["Статистика", (255, 255, 255), 50, 50, 50, 1],
                [f"Всего опыта: {xp} XP", (255, 255, 255), 100, 150, 50, 2],
                [f"Уровень: {format_xp(self.path_statistic)[1]}/100", (255, 255, 255), 100, 200,
                 50, 2], [f"Титул: {t}", (255, 255, 255), 100, 250, 50, 2],
                [f"Количество игр: {g}", (255, 255, 255), 100, 300, 50, 2],
                [f"Побед: {v}", (255, 255, 255), 100, 350, 50, 2],
                [f"Поражений: {d}", (255, 255, 255), 100, 400, 50, 2],
                [f"Невозможных уровней выиграно: {il}", (255, 255, 255), 100, 450, 50, 2],
                [f"Достижений выполнено: \
{ca}/{storage.achievement_count(self.path_achievements)}", (255, 255, 255),
                 100, 500, 50, 2],
                [f"Сюжет: {int(((int(m) - 1) / 8) * 100) if m not in ['8a', '8b'] else 100}%",
                 (255, 255, 255), 100, 550, 50, 2]]
        for j in text:
            self.screen.blit(
                get_font(custom_font(j[5]), j[4]).render(
                    j[0], True, j[1]), (j[2], j[3]))


class Instruction(Screen):
    """Обучение"""

    #: Enter закрывает наравне с Esc: экран только читается

    instruction = os.path.join("data", os.path.join("txt", "instruction.txt"))
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path):
        self.path_config = os.path.join(path, "config.json")
        super().__init__(screen, fps)

    def lines(self):
        """Текст обучения, подогнанный под ширину подложки.

        Размер шрифта был задан числом, и на узком окне строки уезжали за
        правый край подложки, обрываясь на полуслове.
        """
        text = [["Обучение", (255, 255, 255), 50, 50, 50, 1]]

        with open(self.instruction, encoding="utf-8") as f:
            rows = f.read().split("\n")

        c = tuned(self.size[1], 25, 35)
        widest = max(rows, key=lambda row: get_font(self.font_2, c).size(row)[0])
        c = fit_size(widest, self.font_2, c, self.size[0] - 200, minimum=12)

        y = 150
        for line in rows:
            text.append([line, (255, 255, 255), 100, y, c, 2])
            y += c

        return text

    def build(self):
        """Фон, подложка и текст — всё считается от ширины холста"""
        self.fon = cover("fon_6.png", self.size)

        # Подложка рисуется, а не берётся картинкой под конкретную высоту
        self.panel = pygame.Rect(50, 100, self.size[0] - 100, self.size[1] - 150)

        self.text = self.lines()  # размер шрифта считается от ширины

    def paint(self):
        """Меню обучения"""
        self.screen.blit(self.fon, (0, 0))
        draw_panel(self.screen, self.panel)
        self.sprites.draw(self.screen)

        for j in self.text:
            self.screen.blit(
                get_font(custom_font(j[5]), j[4]).render(j[0], True, j[1]), (j[2], j[3]))
