import os

import pygame
from cv2 import VideoCapture  # для воспроизведения заставки по кадрам

from . import storage
from .main_functions import terminate, create_sprite, put_sprite, format_xp, get_values, \
    add_fon, load_image, extract_files, custom_font, get_font, draw_panel, fit_size, \
    present, get_events, design_size, draw_cover

#: Покачивание стрелки под кнопками: размах в пикселях и скорость в
#: пикселях за секунду. Раньше стрелка сдвигалась на 2 пикселя за кадр,
#: поэтому при 120 кадрах качалась вчетверо быстрее, чем при 30.
ARROW_TRAVEL = 20
ARROW_SPEED = 60

#: Скорость выезда плашки с наградой, пикселей за секунду. Тоже считалась
#: покадрово — 5 пикселей за кадр.
PUSH_SPEED = 300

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


class Menu:
    """Главное меню"""

    sound_screensaver = os.path.join("data", os.path.join("sound", "screensaver.wav"))
    package = os.path.join("data", os.path.join("packages", "files.zip"))
    sound_achievement = os.path.join("data", os.path.join("sound", "achievement.ogg"))
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path, push):
        self.path_config, self.path_achievements, self.path_statistic, self.path = os.path.join(
            path, "config.json"), os.path.join(path, "achievements.sqlite"), os.path.join(
            path, "statistic.json"), path
        self.screen, self.fps, self.size, self.n, self.push = screen, fps, design_size(self.path_config), 0, push
        self.path_screensaver = os.path.join("data",
                                             os.path.join("video", f"screensaver{self.size[1]}.mp4"))

    def screensaver(self):
        """Заставка"""
        # воспроизводим видео, в соответствии разрешения
        cap = VideoCapture(self.path_screensaver)

        # т.к видео воспроизводится без звука, мы его добавим вручную
        s = pygame.mixer.Sound(self.sound_screensaver)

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
                    extract_files(self.package, self.path, a=True)

            if img is not None:
                # Кадр занимает экран целиком: видео снято под 16:9, и на
                # окне другой ширины его иначе окружали бы поля
                draw_cover(self.screen, pygame.image.frombuffer(img.tobytes(), shape, "BGR"),
                           design_size())

            # Рисуем на холст, а показывает его present. С display.update
            # заставка уходила в никуда: окно оставалось чёрным.
            present()
        s.stop()

    def menu(self):
        """Меню"""
        if int(get_values(self.path_statistic, "mission")[0]) > 1:
            bot, farm = "Play_With_Bot", "Farm"
        else:
            bot, farm = None, None
        buttons_tuple = ("Play", bot, farm, "Settings", "Achievements", "Statistic", "Instruction")
        fon = add_fon(get_values(self.path_config, "theme")[0], self.size)

        clock = pygame.time.Clock()

        menu_sprites = pygame.sprite.Group()

        x = 300 * self.n

        buttons = pygame.sprite.Sprite()
        create_sprite(buttons, "buttons.png", self.size[0] / 2 - 125 - x,
                      self.size[1] - (200 if self.size[1] == 768 else 300), menu_sprites)

        # Полосу рисуем, а не грузим: порядок важен — карусель уже добавлена,
        # полоса ложится поверх неё, а рамка выреза придёт следом.
        mat = pygame.sprite.Sprite()
        mat.image = band_surface(self.size[0])
        mat.rect = mat.image.get_rect(
            topleft=(0, self.size[1] - (200 if self.size[1] == 768 else 300)))
        menu_sprites.add(mat)

        frame = pygame.sprite.Sprite()
        create_sprite(frame, "frame_6.png", self.size[0] / 2 - 125,
                      self.size[1] - (200 if self.size[1] == 768 else 300), menu_sprites)

        base = c = (250 if self.size[1] == 768 else 350)
        down_arrow = pygame.sprite.Sprite()
        create_sprite(down_arrow, "down_arrow.png", self.size[0] / 2 - 25,
                      self.size[1] - (250 if self.size[1] == 768 else 350), menu_sprites)

        title, t = get_values(self.path_statistic, "title")[0], pygame.sprite.Sprite()
        if title != "not":
            create_sprite(t, storage.title_field(self.path_achievements, title, "image"),
                          self.size[0] - 100, self.size[1] - 100, menu_sprites)

        o, push, timer, timer_flag, back, up = -100, None, pygame.USEREVENT + 1, False, False, True
        if self.push:
            push = pygame.sprite.Sprite()
            create_sprite(push, "mat_4.png", self.size[0] // 2 - 200, o, menu_sprites)

        dt = 0  # секунд с прошлого кадра, чтобы анимации не зависели от FPS
        left, right, text_menu = False, False, [
            ["Sea Battle", (255, 255, 255), 50, 200 if self.size[1] == 768 else 300, 50, 1]]

        if not int(get_values(self.path_statistic, "mission")[0]) > 1:
            text_menu.append(
                ['Чтобы открыть все режимы, пройди "Пролог"', (255, 255, 255), 0, self.size[1] - 25,
                 25, 2])
        while True:
            # Ширина холста идёт за пропорцией окна, поэтому всё, что
            # привязано к краям, пересобираем, когда окно потянули
            if self.size != design_size():
                self.size = design_size()
                fon = add_fon(get_values(self.path_config, "theme")[0], self.size)
                mat.image = band_surface(self.size[0])
                mat.rect = mat.image.get_rect(topleft=(0, mat.rect.y))
                put_sprite(frame, self.size[0] / 2 - 125, frame.rect.y)
                if title != "not":
                    put_sprite(t, self.size[0] - 100, self.size[1] - 100)

            if right:
                if x < (300 * self.n) - 1:
                    x += 150

                else:
                    x += 1  # корректировка
                    right = False

            if left:
                if x > (300 * self.n) + 1:
                    x -= 150

                else:
                    x -= 1
                    left = False

            c = base - arrow_offset()

            if self.push:
                step = PUSH_SPEED * dt
                if o + step <= 0 and up:
                    o += step
                else:
                    if not timer_flag:
                        timer_flag = True
                        pygame.time.set_timer(timer, 3000)
                        pygame.mixer.Sound(self.sound_achievement).play()

                if back and o - step >= -100:
                    o -= step
                elif not up:
                    self.push = False

            put_sprite(buttons, self.size[0] / 2 - 125 - x,
                       self.size[1] - (200 if self.size[1] == 768 else 300))

            put_sprite(down_arrow, self.size[0] / 2 - 25, self.size[1] - c)

            if self.push:
                put_sprite(push, self.size[0] // 2 - 200, o)

            arrow_sprites = pygame.sprite.Group()

            left_arrow = pygame.sprite.Sprite()
            if self.n - 1 >= 0:
                create_sprite(left_arrow, "left_arrow.png", self.size[0] / 2 - 175,
                              self.size[1] - (200 if self.size[1] == 768 else 300), arrow_sprites)
            else:
                left_arrow.kill()

            right_arrow = pygame.sprite.Sprite()
            if self.n + 1 <= len(buttons_tuple):
                create_sprite(right_arrow, "right_arrow.png", self.size[0] / 2 + 125,
                              self.size[1] - (200 if self.size[1] == 768 else 300), arrow_sprites)
            else:
                right_arrow.kill()

            try:
                for event in get_events():
                    if event.type == pygame.QUIT:
                        terminate()

                    elif event.type == pygame.MOUSEBUTTONDOWN:
                        if event.button == 1:
                            s = pygame.mixer.Sound(self.click)

                            try:
                                if left_arrow.rect.collidepoint(event.pos):
                                    s.play()
                                    x = 300 * self.n + 1
                                    left = True
                                    self.n -= 1
                            except AttributeError:
                                pass

                            try:
                                if right_arrow.rect.collidepoint(event.pos):
                                    s.play()
                                    x = 300 * self.n - 1
                                    right = True
                                    self.n += 1
                            except AttributeError:
                                pass

                            try:
                                if t.rect.collidepoint(event.pos):
                                    s.play()
                                    return "Titles"
                            except AttributeError:
                                pass

                            if frame.rect.collidepoint(event.pos):
                                pygame.mixer.Sound(self.enter).play()
                                if self.n == len(buttons_tuple):
                                    terminate()
                                return buttons_tuple[self.n]

                        elif event.button == 4 and self.n - 1 >= 0:
                            x = 300 * self.n + 1
                            left = True
                            self.n -= 1

                        elif event.button == 5 and self.n + 1 <= len(buttons_tuple):
                            x = 300 * self.n - 1
                            right = True
                            self.n += 1

                    elif event.type == pygame.KEYDOWN:
                        s = pygame.mixer.Sound(self.click)
                        if event.key == pygame.K_LEFT and self.n - 1 >= 0:
                            s.play()
                            x = 300 * self.n + 1
                            left = True
                            self.n -= 1

                        elif event.key == pygame.K_RIGHT and self.n + 1 <= len(buttons_tuple):
                            s.play()
                            x = 300 * self.n - 1
                            right = True
                            self.n += 1

                        elif event.key == pygame.K_RETURN:
                            pygame.mixer.Sound(self.enter).play()
                            if self.n == len(buttons_tuple):
                                terminate()
                            return buttons_tuple[self.n]

                        elif event.key in (pygame.K_ESCAPE, pygame.K_q):
                            terminate()

                    elif event.type == timer:
                        back, up = True, False
                        pygame.time.set_timer(timer, 0)
            except pygame.error:
                terminate()

            self.screen.blit(fon, (0, 0))
            menu_sprites.draw(self.screen)
            arrow_sprites.draw(self.screen)
            text = format_xp(self.path_statistic)[0].split("\n")
            y = 0
            for line in text:
                self.screen.blit(
                    get_font(self.font_1, 50).render(line, True, (255, 255, 255)), (0, y))
                y += 50
            for j in text_menu:
                self.screen.blit(
                    get_font(custom_font(j[5]), j[4]).render(j[0], True, j[1]), (j[2], j[3]))

            # text = get_font(self.font_1, 50).render(self.nickname, True, (255, 255, 255))
            # text_rect = text.get_rect()
            # self.screen.blit(text, (self.size[0] - tuple(text_rect)[2], 0))

            if self.push:
                for line in [("Получены награды", 40, o + 25),
                             ('Загляните в "Достижения"', 20, o + 65)]:
                    text = get_font(self.font_2, line[1]).render(line[0], True,
                                                                         (255, 255, 255))
                    self.screen.blit(text, text.get_rect(center=(self.size[0] // 2, line[2])))

            present()
            dt = clock.tick(self.fps) / 1000

    def set_n(self, n):
        """Поставить элемент"""
        self.n = n

    def get_n(self):
        """Получить элемент"""
        return self.n


class Statistic:
    """Статистика"""

    click = os.path.join("data", os.path.join("sound", "click.ogg"))

    def __init__(self, screen, fps, path):
        self.path_config, self.path_achievements, self.path_statistic = os.path.join(
            path, "config.json"), os.path.join(path, "achievements.sqlite"), os.path.join(
            path, "statistic.json")
        self.screen, self.fps, self.size = screen, fps, design_size(self.path_config)

    def menu(self):
        """Меню статистики"""
        fon, s = add_fon(get_values(self.path_config, "theme")[0], self.size), pygame.mixer.Sound(
            self.click)

        clock = pygame.time.Clock()

        menu_sprites = pygame.sprite.Group()

        x = pygame.sprite.Sprite()
        create_sprite(x, "x.png", self.size[0] - 100, 50, menu_sprites)

        # Подложка рисуется, а не берётся картинкой под конкретную высоту
        panel = pygame.Rect(50, 100, self.size[0] - 100, self.size[1] - 150)

        while True:
            # Ширина холста идёт за окном — пересобираем привязанное к краям
            if self.size != design_size():
                self.size = design_size()
                fon = add_fon(get_values(self.path_config, "theme")[0], self.size)
                panel = pygame.Rect(50, 100, self.size[0] - 100, self.size[1] - 150)
                put_sprite(x, self.size[0] - 100, 50)

            for event in get_events():
                if event.type == pygame.QUIT:
                    terminate()

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and \
                        x.rect.collidepoint(event.pos):
                    s.play()
                    return

                elif event.type == pygame.KEYDOWN and (
                        event.key == pygame.K_RETURN or event.key == pygame.K_ESCAPE):
                    s.play()
                    return

            self.screen.blit(fon, (0, 0))
            draw_panel(self.screen, panel)
            menu_sprites.draw(self.screen)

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

            present()
            clock.tick(self.fps)


class Instruction:
    """Обучение"""

    instruction = os.path.join("data", os.path.join("txt", "instruction.txt"))
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path):
        self.path_config = os.path.join(path, "config.json")
        self.screen, self.fps, self.size = screen, fps, design_size(self.path_config)

    def lines(self):
        """Текст обучения, подогнанный под ширину подложки.

        Размер шрифта был задан числом, и на узком окне строки уезжали за
        правый край подложки, обрываясь на полуслове.
        """
        text = [["Обучение", (255, 255, 255), 50, 50, 50, 1]]

        with open(self.instruction, encoding="utf-8") as f:
            rows = f.read().split("\n")

        c = 25 if self.size[1] == 768 else 35
        widest = max(rows, key=lambda row: get_font(self.font_2, c).size(row)[0])
        c = fit_size(widest, self.font_2, c, self.size[0] - 200, minimum=12)

        y = 150
        for line in rows:
            text.append([line, (255, 255, 255), 100, y, c, 2])
            y += c

        return text

    def menu(self):
        """Меню обучения"""
        fon, s = pygame.transform.scale(load_image("fon_6.png"), self.size), pygame.mixer.Sound(
            self.click)
        text = self.lines()

        clock = pygame.time.Clock()

        menu_sprites = pygame.sprite.Group()

        x = pygame.sprite.Sprite()
        create_sprite(x, "x.png", self.size[0] - 100, 50, menu_sprites)

        # Подложка рисуется, а не берётся картинкой под конкретную высоту
        panel = pygame.Rect(50, 100, self.size[0] - 100, self.size[1] - 150)

        while True:
            # Ширина холста идёт за окном — пересобираем привязанное к краям
            if self.size != design_size():
                self.size = design_size()
                fon = pygame.transform.scale(load_image("fon_6.png"), self.size)
                panel = pygame.Rect(50, 100, self.size[0] - 100, self.size[1] - 150)
                put_sprite(x, self.size[0] - 100, 50)
                text = self.lines()  # размер шрифта считается от ширины

            for event in get_events():
                if event.type == pygame.QUIT:
                    terminate()

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and \
                        x.rect.collidepoint(event.pos):
                    s.play()
                    return

                elif event.type == pygame.KEYDOWN and (
                        event.key == pygame.K_RETURN or event.key == pygame.K_ESCAPE):
                    s.play()
                    return

            self.screen.blit(fon, (0, 0))
            draw_panel(self.screen, panel)
            menu_sprites.draw(self.screen)

            for j in text:
                self.screen.blit(
                    get_font(custom_font(j[5]), j[4]).render(j[0], True, j[1]), (j[2], j[3]))

            present()
            clock.tick(self.fps)
