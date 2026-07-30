import json

import requests

from .main_functions import terminate, load_image, create_sprite, get_values, extract_files, \
    add_fon, set_values, custom_font, get_font, scale_logo, \
    present, get_events, design_size, draw_panel, get_setting, DIFFICULTIES, put_sprite

import webbrowser
import pygame
import os


class Settings:
    """Настройки"""
    values_screensize = ["1366x768", "1920x1080", "2560x1440"]
    values_screenmode = ["window", "noframe", "fullscreen"]
    values_fps = [30, 60, 90, 120]
    values_difficulty = ["easiest", "easy", "normal", "hard", "impossible"]
    values_theme = ["day", "night", "by_time_of_day"]
    values_vsync = [False, True]
    values_smoothing = [False, True]

    #: Первая строка настроек и шаг между ними
    top = 150
    step = 50

    #: Подписи для экрана. В config.json значения остаются английскими,
    #: чтобы сохранения от прошлых версий читались без миграции.
    labels = {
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
    package = os.path.join("data", os.path.join("packages", "files.zip"))

    def __init__(self, screen, fps, path):
        self.path_config = os.path.join(path, "config.json")
        self.path_statistic = os.path.join(path, "statistic.json")
        self.path_achievements = os.path.join(path, "achievements.sqlite")
        self.screen, self.fps, self.path, self.size = screen, fps, path, design_size(self.path_config)
        self.value_screensize = self.values_screensize.index(
            get_values(self.path_config, "screensize")[0])
        self.value_screenmode = self.values_screenmode.index(
            get_values(self.path_config, "screenmode")[0])
        self.value_fps = self.values_fps.index(
            get_values(self.path_config, "fps")[0])
        self.value_difficulty = self.values_difficulty.index(
            get_values(self.path_config, "difficulty")[0])
        self.value_theme = self.values_theme.index(
            get_values(self.path_config, "theme")[0])
        self.value_vsync = self.values_vsync.index(
            bool(get_setting(self.path_config, "vsync", False)))
        self.value_smoothing = self.values_smoothing.index(
            bool(get_setting(self.path_config, "smoothing", True)))
        self.update = pygame.USEREVENT + 1, 1

    def row(self, index):
        """Вертикальная позиция строки настроек по её номеру"""
        return self.top + self.step * index

    @property
    def resizable_window(self):
        """Можно ли выбирать разрешение.

        В оконном режиме размер задаётся перетаскиванием края окна, и
        отдельная настройка только спорила бы с ним.
        """
        return self.values_screenmode[self.value_screenmode] != "window"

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

    def apply(self):
        """Действие "Применить\""""
        values = {
            "screensize": self.values_screensize[self.value_screensize],
            "screenmode": self.values_screenmode[self.value_screenmode],
            "fps": int(self.values_fps[self.value_fps]),
            "difficulty": self.values_difficulty[self.value_difficulty],
            "theme": self.values_theme[self.value_theme],
            "vsync": self.values_vsync[self.value_vsync],
            "smoothing": self.values_smoothing[self.value_smoothing]
        }
        set_values(self.path_config, values)

        return "apply"

    def download(self):
        pass
        # login_request = \
        #     f"https://seabattle.aft-services.ru/{self.email}/{self.password}/api/get_data"
        # try:
        #     statistic = json.loads(requests.get(login_request).json()["user"]["statistic"])
        # except Exception:
        #     return -1
        # s, a = statistic["statistic"], statistic["achievements"]
        #
        # stat = {}
        # for i in s.keys():
        #     stat[i] = s[i]
        # set_values(self.path_statistic, stat)
        #
        # with sqlite3.connect(self.path_achievements) as con:
        #     cur = con.cursor()
        #     for i in a.keys():
        #         u = "UPDATE achievements"
        #         if a[i]['progress'] is not None:
        #             u += f"\nSET progress = {a[i]['progress']}"
        #         else:
        #             u += f"\nSET progress = 0"
        #
        #         if a[i]['date_of_completion'] is not None:
        #             u += f', date_of_completion = "{a[i]["date_of_completion"]}"'
        #         else:
        #             u += f', date_of_completion = NULL'
        #         u += f"\nWHERE id = {i}"
        #         cur.execute(u)
        #     con.commit()

    def load(self):
        pass
        # with open(self.path_statistic) as stat:
        #     s = json.load(stat)
        # achievements_list = get_values_sqlite(self.path_achievements, "achievements", None, "id",
        #                                       "progress", "date_of_completion")
        # achievements_dict = {}
        # for achievement in achievements_list:
        #     achievements_dict[achievement[0]] = {
        #         "progress": achievement[1],
        #         "date_of_completion": achievement[2]
        #     }
        #
        # statistic = json.dumps({
        #     "statistic": s,
        #     "achievements": achievements_dict
        # }, ensure_ascii=False)
        #
        # statistic_response = {
        #     "email": self.email,
        #     "password": self.password,
        #     "statistic": statistic
        # }
        #
        # statistic_request = "https://seabattle.aft-services.ru/api/edit_statistic"
        # try:
        #     requests.post(statistic_request, json=statistic_response)
        # except Exception:
        #     return -1

    def menu(self):
        """Меню настроек"""
        clock = pygame.time.Clock()
        fon = pygame.transform.scale(load_image("fon_3.png"), self.size)

        settings_sprites = pygame.sprite.Group()

        x = pygame.sprite.Sprite()
        create_sprite(x, "x.png", self.size[0] - 100, 50, settings_sprites)

        # Подложка рисуется, а не берётся картинкой под конкретную высоту
        panel = pygame.Rect(50, 100, self.size[0] - 100, self.size[1] - 150)

        apply = pygame.sprite.Sprite()
        create_sprite(apply, "apply.png", self.size[0] - 350, self.size[1] - 150, settings_sprites)

        arrows = {}
        for index, name in enumerate(("screensize", "screenmode", "fps", "difficulty", "theme",
                                      "vsync", "smoothing")):
            for side, column in (("left", 450), ("right", 900)):
                arrow = pygame.sprite.Sprite()
                create_sprite(arrow, f"{side}_arrow.png", column, self.row(index),
                              settings_sprites)
                arrows[f"{side}_{name}"] = arrow

        left_screensize, right_screensize = arrows["left_screensize"], arrows["right_screensize"]
        left_screenmode, right_screenmode = arrows["left_screenmode"], arrows["right_screenmode"]
        left_fps, right_fps = arrows["left_fps"], arrows["right_fps"]
        left_difficulty, right_difficulty = arrows["left_difficulty"], arrows["right_difficulty"]
        left_theme, right_theme = arrows["left_theme"], arrows["right_theme"]
        left_vsync, right_vsync = arrows["left_vsync"], arrows["right_vsync"]
        left_smoothing, right_smoothing = arrows["left_smoothing"], arrows["right_smoothing"]

        # download = pygame.sprite.Sprite()
        # create_sprite(download, "download.png", self.size[0] - 350, 150, settings_sprites)

        # load = pygame.sprite.Sprite()
        # create_sprite(load, "load.png", self.size[0] - 220, 150, settings_sprites)

        developers = pygame.sprite.Sprite()
        create_sprite(developers, "developers.png", self.size[0] - 350, self.size[1] - 250,
                      settings_sprites)

        # Опасную зону рисуем, а не берём картинкой 800 пикселей шириной:
        # при узком окне та налезала на кнопки справа. Шире восьмисот не
        # растягиваем — иначе две кнопки разъезжаются по краям пустой рамки.
        danger = pygame.Rect(100, self.size[1] - 260, min(developers.rect.left - 120, 800), 200)

        recovery_settings = pygame.sprite.Sprite()
        create_sprite(recovery_settings, "recovery_settings.png", 0, 0, settings_sprites)

        new_game = pygame.sprite.Sprite()
        create_sprite(new_game, "new_game.png", 0, 0, settings_sprites)

        def relayout():
            """Расставить всё, что привязано к краям, под текущую ширину"""
            nonlocal fon, panel, danger

            fon = pygame.transform.scale(load_image("fon_3.png"), self.size)
            panel = pygame.Rect(50, 100, self.size[0] - 100, self.size[1] - 150)

            put_sprite(x, self.size[0] - 100, 50)
            put_sprite(apply, self.size[0] - 350, self.size[1] - 150)
            put_sprite(developers, self.size[0] - 350, self.size[1] - 250)

            danger = pygame.Rect(100, self.size[1] - 260,
                                 min(developers.rect.left - 120, 800), 200)

            # Рядом, если помещаются, иначе одна под другой
            if danger.width >= recovery_settings.rect.width * 2 + 40:
                recovery_settings.rect.midleft = (danger.x + 15, danger.bottom - 45)
                new_game.rect.midright = (danger.right - 15, danger.bottom - 45)
            else:
                recovery_settings.rect.center = (danger.centerx, danger.bottom - 85)
                new_game.rect.center = (danger.centerx, danger.bottom - 30)

        relayout()

        while True:
            # Ширина холста идёт за окном, поэтому при растягивании
            # пересобираем всё, что отсчитывается от правого края
            if self.size != design_size():
                self.size = design_size()
                relayout()

            for event in get_events():
                if event.type == pygame.QUIT:
                    terminate()

                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        if x.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            return

                        elif self.resizable_window and left_screensize.rect.collidepoint(
                                event.pos):
                            pygame.mixer.Sound(self.click).play()
                            if self.value_screensize > 0:
                                self.value_screensize -= 1

                            else:
                                self.value_screensize = len(self.values_screensize) - 1

                        elif self.resizable_window and right_screensize.rect.collidepoint(
                                event.pos):
                            pygame.mixer.Sound(self.click).play()
                            if self.value_screensize < len(self.values_screensize) - 1:
                                self.value_screensize += 1

                            else:
                                self.value_screensize = 0

                        elif left_screenmode.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            if self.value_screenmode > 0:
                                self.value_screenmode -= 1

                            else:
                                self.value_screenmode = len(self.values_screenmode) - 1

                        elif right_screenmode.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            if self.value_screenmode < len(self.values_screenmode) - 1:
                                self.value_screenmode += 1

                            else:
                                self.value_screenmode = 0

                        elif left_fps.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            if self.value_fps > 0:
                                self.value_fps -= 1

                            else:
                                self.value_fps = len(self.values_fps) - 1

                        elif right_fps.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            if self.value_fps < len(self.values_fps) - 1:
                                self.value_fps += 1

                            else:
                                self.value_fps = 0

                        elif left_difficulty.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            if self.value_difficulty > 0:
                                self.value_difficulty -= 1

                            else:
                                self.value_difficulty = len(self.values_difficulty) - 1

                        elif right_difficulty.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            if self.value_difficulty < len(self.values_difficulty) - 1:
                                self.value_difficulty += 1

                            else:
                                self.value_difficulty = 0

                        elif left_theme.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            if self.value_theme > 0:
                                self.value_theme -= 1

                            else:
                                self.value_theme = len(self.values_theme) - 1

                        elif right_theme.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            if self.value_theme < len(self.values_theme) - 1:
                                self.value_theme += 1

                            else:
                                self.value_theme = 0

                        elif left_vsync.rect.collidepoint(
                                event.pos) or right_vsync.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            self.value_vsync = 1 - self.value_vsync  # значения всего два

                        elif left_smoothing.rect.collidepoint(
                                event.pos) or right_smoothing.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            self.value_smoothing = 1 - self.value_smoothing

                        # elif download.rect.collidepoint(event.pos):
                        #     pygame.mixer.Sound(self.enter).play()
                        #     self.download()
                        #
                        # elif load.rect.collidepoint(event.pos):
                        #     pygame.mixer.Sound(self.enter).play()
                        #     self.load()

                        elif developers.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.enter).play()
                            return "developers"

                        elif apply.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.enter).play()
                            return self.apply()

                    elif event.button == 3:
                        result, values = False, None
                        if recovery_settings.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.enter).play()
                            result, values = True, ["config.json"]

                        elif new_game.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.enter).play()
                            result, values = True, ["statistic.json", "achievements.sqlite"]

                        if result:
                            extract_files(self.package, self.path, *values)
                            terminate()  # сохранения переписаны, читать их заново

                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        pygame.mixer.Sound(self.click).play()
                        return

                    elif event.key == pygame.K_RETURN:
                        pygame.mixer.Sound(self.enter).play()
                        return self.apply()

            self.screen.blit(fon, (0, 0))
            draw_panel(self.screen, panel)

            red = (255, 0, 0)
            pygame.draw.rect(self.screen, red, danger, 4, border_radius=30)
            title = get_font(custom_font(1), 30).render("ОПАСНАЯ ЗОНА", True, red)
            self.screen.blit(title, title.get_rect(midtop=(danger.centerx, danger.y + 10)))

            warning = get_font(custom_font(2), 15).render(
                "Если вы уверены, нажмите ПКМ на нужную кнопку. "
                "Игра закроется — запустите её заново", True, red)
            self.screen.blit(warning, warning.get_rect(midtop=(danger.centerx, danger.y + 55)))

            # Стрелки выбора разрешения прячем вместе с самой настройкой
            for arrow in (left_screensize, right_screensize):
                settings_sprites.add(arrow) if self.resizable_window else arrow.remove(
                    settings_sprites)

            settings_sprites.draw(self.screen)

            white, grey = (255, 255, 255), (128, 128, 128)
            screen_color = white if self.resizable_window else grey

            difficulty_name, difficulty_color = self.difficulty

            # подпись, значение, цвет подписи, цвет значения
            rows = [
                ("Размер экрана: ",
                 self.values_screensize[self.value_screensize] if self.resizable_window
                 else "тянется за край окна", screen_color, screen_color),
                ("Режим экрана: ", self.label(self.values_screenmode[self.value_screenmode]),
                 white, white),
                ("FPS: ", str(self.values_fps[self.value_fps]), white, white),
                ("Сложность: ", difficulty_name, white, difficulty_color),
                ("Тема: ", self.label(self.values_theme[self.value_theme]), white, white),
                ("V-Sync: ", self.label(self.values_vsync[self.value_vsync]), white, white),
                ("Сглаживание: ", self.label(self.values_smoothing[self.value_smoothing]),
                 white, white),
            ]

            text = [["Настройки", white, 50, 50, 50, 1],
                    [f"Версия конфигурационного файла: \
{get_values(self.path_config, 'version')[0]}", grey, 100, panel.y + 10, 25, 2]]

            for index, (caption, value, caption_color, value_color) in enumerate(rows):
                text.append([caption, caption_color, 100, self.row(index), 50, 1])
                text.append([value, value_color, 500, self.row(index), 50, 2])

            for i in text:
                self.screen.blit(
                    get_font(custom_font(i[5]), i[4]).render(i[0], True, i[1]), (i[2], i[3]))

            present()
            clock.tick(self.fps)


class About:
    """Титры"""

    titles = os.path.join("data", os.path.join("txt", "titles.txt"))
    click = os.path.join("data", os.path.join("sound", "click.ogg"))
    enter = os.path.join("data", os.path.join("sound", "enter.ogg"))
    font_1 = os.path.join("data", os.path.join("fonts", "font_1.ttf"))
    font_2 = os.path.join("data", os.path.join("fonts", "font_2.ttf"))

    def __init__(self, screen, fps, path_config):
        self.screen, self.fps, self.path_config = screen, fps, path_config
        self.size = design_size(path_config)

    def menu(self):
        """Меню с информацией"""
        fon = add_fon(get_values(self.path_config, "theme")[0], self.size)

        clock = pygame.time.Clock()

        about_sprites = pygame.sprite.Group()

        x = pygame.sprite.Sprite()
        create_sprite(x, "x.png", self.size[0] - 100, 50, about_sprites)

        with open(self.titles, encoding="utf-8") as titles:
            titles = titles.read().split("\n")

        mat = pygame.sprite.Sprite()
        create_sprite(mat, f"mat_6_{self.size[1]}.png", 50, 100, about_sprites)

        discord = pygame.sprite.Sprite()
        create_sprite(discord, "discord.png", 300, 150, about_sprites)

        vk = pygame.sprite.Sprite()
        create_sprite(vk, "vk.png", 375, 150, about_sprites)

        pygame_sprite = pygame.sprite.Sprite()
        create_sprite(pygame_sprite, "pygame.png", self.size[0] - 200, self.size[1] - 100,
                      about_sprites)

        yandex = pygame.sprite.Sprite()
        create_sprite(yandex, "yandex.png", self.size[0] - 450, self.size[1] - 100, about_sprites)

        thank = pygame.sprite.Sprite()
        create_sprite(thank, "thank.png", 100, 250, about_sprites)

        # Логотип студии статичный: анимация из пяти кадров была нарисована
        # под старое лого aft games, а нового набора кадров нет.
        logo = pygame.sprite.Sprite()
        # Ширина ограничена соседями: иконки соцсетей начинаются с x = 300
        logo.image = scale_logo("zf.png", 180)
        logo.rect = logo.image.get_rect(midleft=(100, 170))
        about_sprites.add(logo)

        while True:
            for event in get_events():
                if event.type == pygame.QUIT:
                    terminate()

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if x.rect.collidepoint(event.pos):
                        pygame.mixer.Sound(self.click).play()
                        return

                    else:
                        link = None
                        if discord.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.enter).play()
                            link = "https://discord.gg/scu923dpdA"

                        elif vk.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.enter).play()
                            link = "https://vk.ru/aftcis"

                        elif yandex.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.enter).play()
                            link = "https://yandex.ru"

                        elif pygame_sprite.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.enter).play()
                            link = "https://www.pygame.org"

                        elif thank.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.enter).play()
                            link = "https://www.donationalerts.com/r/binko"

                        try:
                            webbrowser.open(link, new=0)
                        except TypeError:
                            pass

                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    return

            self.screen.blit(fon, (0, 0))

            about_sprites.draw(self.screen)

            c, y = 15 if self.size[1] == 768 else 25, 250
            for line in titles:
                count = 1
                for symbol in line:
                    if symbol == "#":
                        count += 1
                    else:
                        break
                text = get_font(self.font_2, c * count).render(
                    line.lstrip("#" * (count - 1) + " "), True, (255, 255, 255))
                self.screen.blit(text, text.get_rect(center=(self.size[0] // 2, y)))
                y += c

            self.screen.blit(
                get_font(self.font_1, 50).render(
                    "Разработчики", True, (255, 255, 255)), (50, 50))

            present()
            clock.tick(self.fps)
