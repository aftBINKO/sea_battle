import pygame
import os

from datetime import datetime, date

from . import storage
from .main_functions import terminate, load_image, create_sprite, set_statistic, get_values, \
    custom_font, get_font, present, get_events, design_size, put_sprite, draw_panel, \
    ROW_COLORS, ROW_RADIUS, ROW_HEIGHT

#: Карточка титула — картинка square_*.png, отсюда и её размер
CARD_WIDTH = 500
CARD_GAP = 60

#: Колонки «Прогресс» и «Награда» в строке достижения отсчитываются от
#: правого края: при фиксированных координатах они жались к левой половине
#: широкой строки, а на узкой уезжали за край.
PROGRESS_OFFSET = 380
REWARD_OFFSET = 220


def sort_achievements(rows, columns):
    """Порядок достижений на экране: выполненные наверху.

    Колонки берём по именам, а не по номерам: вручную проставленные номера
    уже разъезжались при изменении схемы.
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


class Achievements:
    """Достижения"""

    click = os.path.join("data", os.path.join("sound", "click.ogg"))

    def __init__(self, screen, fps, path):
        self.path_config, self.path_achievements, self.path_statistic = os.path.join(
            path, "config.json"), os.path.join(path, "achievements.sqlite"), os.path.join(
            path, "statistic.json")
        self.screen, self.fps, self.path = screen, fps, path
        self.size = design_size(self.path_config)

        self.achievements = sort_achievements(*storage.fetch_achievements(self.path_achievements))

        # Названия титулов читаем один раз. Раньше запрос уходил в базу
        # для каждого достижения на каждом кадре.
        self.title_names = storage.title_names(self.path_achievements)

    def menu(self):
        """Меню достижений"""
        fon = pygame.transform.scale(load_image("fon_4.png"), self.size)

        clock = pygame.time.Clock()

        menu_sprites = pygame.sprite.Group()

        # Полосы сверху и снизу — рисованные картинки, их тянем по ширине:
        # родной размер у них ровно под 1366 или 1920, и при другой ширине
        # справа оставалась дыра.
        m1 = pygame.sprite.Sprite()
        m2 = pygame.sprite.Sprite()
        title_page = pygame.sprite.Sprite()
        progress_line = pygame.sprite.Sprite()

        def relayout():
            """Расставить всё, что зависит от ширины"""
            top = f"mat_2_{self.size[1]}.png"
            bottom = f"mat_3_{self.size[1]}.png"
            create_sprite(m1, top, 0, 0, menu_sprites,
                          (self.size[0], load_image(top).get_height()))
            create_sprite(m2, bottom, 0,
                          self.size[1] - (100 if self.size[1] == 768 else 250), menu_sprites,
                          (self.size[0], load_image(bottom).get_height()))
            create_sprite(title_page, "title_page.png", self.size[0] - 300, self.size[1] - 100,
                          menu_sprites)
            create_sprite(progress_line, "progress_line.png", 100, self.size[1] - 100, menu_sprites)

        relayout()
        a = 110

        completed = int(
            len(list(filter(lambda q: q[4] == 1, self.achievements))) / len(self.achievements) * 100)
        if completed - 4 > 0:  # Учитываем погрешность из-за закруглённых краёв
            for _ in range(completed - 4):
                progress = pygame.sprite.Sprite()
                create_sprite(progress, "progress.png", a, self.size[1] - 100, menu_sprites)
                a += 5

        x = pygame.sprite.Sprite()
        create_sprite(x, "x.png", self.size[0] - 100, 50, menu_sprites)

        a, f = 150, 0
        while True:
            # Ширина холста идёт за окном — пересобираем привязанное к краям
            if self.size != design_size():
                self.size = design_size()
                fon = pygame.transform.scale(load_image("fon_4.png"), self.size)
                relayout()
                put_sprite(x, self.size[0] - 100, 50)

            for event in get_events():
                if event.type == pygame.QUIT:
                    terminate()
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        if x.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            return
                        elif title_page.rect.collidepoint(event.pos):
                            pygame.mixer.Sound(self.click).play()
                            return "titles"
                    elif event.button == 4:
                        if f - 1 >= 0:
                            a, f = a + 175, f - 1
                    elif event.button == 5:
                        if f + 1 < len(self.achievements) - (2 if self.size[1] == 768 else 3):
                            a, f = a - 175, f + 1
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_UP:
                        if f - 1 >= 0:
                            a, f = a + 175, f - 1
                    elif event.key == pygame.K_DOWN:
                        if f + 1 < len(self.achievements) - (2 if self.size[1] == 768 else 3):
                            a, f = a - 175, f + 1
                    elif event.key == pygame.K_ESCAPE:
                        pygame.mixer.Sound(self.click).play()
                        return

            self.screen.blit(fon, (0, 0))

            achievement_sprites, y, text, text_achievements = pygame.sprite.Group(), a, [
                ["Достижения", (255, 255, 255), 50, 50, 50, 1],
                [f"{completed}%", (0, 0, 0), 625,
                 self.size[1] - 100, 25, 1]], []
            rows = []
            for i, achievement in enumerate(self.achievements, start=1):
                # Подложку строки рисуем: раньше это была картинка под
                # конкретную высоту экрана и одной фиксированной ширины
                rows.append((pygame.Rect(50, y, self.size[0] - 100, ROW_HEIGHT),
                             ROW_COLORS[str(achievement[4]).split(".")[0]]))

                frame = pygame.sprite.Sprite()
                create_sprite(frame, f"frame_{achievement[3]}.png", 145, y + 25, achievement_sprites)

                try:
                    image = pygame.sprite.Sprite()
                    create_sprite(image, achievement[7], 150, y + 30, achievement_sprites)
                except TypeError:
                    pass

                progress_x = self.size[0] - PROGRESS_OFFSET
                reward_x = self.size[0] - REWARD_OFFSET

                text_achievements.extend([[str(i), (255, 255, 255), 75, y + 25, 50, 1],
                                          [achievement[1], (255, 255, 255), 400, y + 25, 50, 1],
                                          [achievement[2], (192, 192, 192), 400, y + 100, 20, 2],
                                          ["Прогресс", (192, 192, 192), progress_x, y + 10, 25, 2],
                                          [f"{int(achievement[4] * 100)}%", (255, 255, 255),
                                           progress_x, y + 45, 40, 1],
                                          ["Награда", (192, 192, 192), reward_x, y + 10, 25, 2],
                                          [f"{achievement[6]} XP", (255, 255, 255),
                                           reward_x, y + 45, 40, 1],
                                          [achievement[5], (255, 255, 255),
                                           progress_x, y + 100, 25, 2]])
                if achievement[8] is not None:
                    text_achievements.append([self.title_names[achievement[8]], (255, 255, 0),
                                              reward_x, y + 100, 25, 1])
                y += 175

            for rect, color in rows:
                draw_panel(self.screen, rect, color, ROW_RADIUS)

            achievement_sprites.draw(self.screen)

            for j in text_achievements:
                self.screen.blit(
                    get_font(custom_font(j[5]), j[4]).render(
                        j[0], True, j[1]), (j[2], j[3]))

            menu_sprites.draw(self.screen)

            for j in text:
                self.screen.blit(
                    get_font(custom_font(j[5]), j[4]).render(
                        j[0], True, j[1]), (j[2], j[3]))

            present()
            clock.tick(self.fps)

    def set_progress(self, number, i, add=False):
        """Установить прогресс"""
        current = storage.progress(self.path_achievements, i)
        if current is None or current == 1:
            return  # достижения нет либо оно уже выполнено

        result = current + number if add else number
        result = min(result, 1)
        storage.set_progress(self.path_achievements, i, result)

        if result != 1:
            return

        xp, title, _ = storage.mark_completed(
            self.path_achievements, i, datetime.now().date().strftime("%d.%m.%Y"))
        set_statistic(self.path_statistic, xp)
        if title is not None:
            self.set_title(title)

        return True

    def set_title(self, i):
        """Открыть доступ к титулу"""
        storage.unlock_title(self.path_achievements, i)


class Titles:
    """Титульная"""

    click = os.path.join("data", os.path.join("sound", "click.ogg"))

    def __init__(self, screen, fps, path):
        self.path_config, self.path_achievements, self.path_statistic = os.path.join(
            path, "config.json"), os.path.join(path, "achievements.sqlite"), os.path.join(
            path, "statistic.json")
        self.screen, self.fps, self.path = screen, fps, path
        self.size = design_size(self.path_config)

        rows, columns = storage.fetch_titles(self.path_achievements)
        # Открытые титулы наверх, дальше по id
        self.titles = sorted(rows, key=lambda row: (int(row[columns["completed"]]),
                                                    -int(row[columns["id"]])), reverse=True)

    def menu(self):
        """Меню титулов"""
        fon, s = pygame.transform.scale(load_image("fon_5.png"), self.size), pygame.mixer.Sound(
            self.click)

        clock = pygame.time.Clock()

        menu_sprites = pygame.sprite.Group()

        # Подложка рисуется, а не берётся картинкой под конкретную высоту
        panel = pygame.Rect(50, 100, self.size[0] - 100, self.size[1] - 150)

        x = pygame.sprite.Sprite()
        create_sprite(x, "x.png", self.size[0] - 100, 50, menu_sprites)

        title_sprites, text, p, n = pygame.sprite.Group(), [], {}, {}  # p и n — словари кнопок

        def relayout():
            """Разложить карточки титулов под текущую ширину"""
            nonlocal fon, panel

            fon = pygame.transform.scale(load_image("fon_5.png"), self.size)
            panel = pygame.Rect(50, 100, self.size[0] - 100, self.size[1] - 150)
            put_sprite(x, self.size[0] - 100, 50)

            for sprite in list(title_sprites):
                sprite.kill()
            text.clear()
            text.append(["Титульная", (255, 255, 255), 50, 50, 50, 1])
            p.clear()
            n.clear()

            # Две карточки по 500 пикселей ставим по центру, а не от краёв:
            # у краёв они на узком экране налезали друг на друга, а на
            # широком разъезжались в разные концы.
            gap = max(0, min(CARD_GAP, self.size[0] - CARD_WIDTH * 2 - 24))
            columns = ((self.size[0] - CARD_WIDTH * 2 - gap) // 2,)
            columns += (columns[0] + CARD_WIDTH + gap,)

            a, b = columns[0], 150
            for title in self.titles:
                square = pygame.sprite.Sprite()
                create_sprite(square, f"square_{title[3]}.png", a, b, title_sprites)

                image = pygame.sprite.Sprite()
                create_sprite(image, title[4], a + 25, b + 25, title_sprites)

                if title[3] == 1:
                    if get_values(self.path_statistic, "title")[0] != str(title[0]):
                        apply = pygame.sprite.Sprite()
                        create_sprite(apply, "apply_white.png", a + 125, b + 150, title_sprites)
                        # добавляем в список кнопку и id титула, к которому она принадлежит
                        p[apply] = title[0]
                    else:
                        remove = pygame.sprite.Sprite()
                        create_sprite(remove, "remove.png", a + 125, b + 150, title_sprites)
                        n[remove] = title[0]

                text.extend([[title[1], (255, 255, 255), a + 150, b + 25, 50, 1],
                             [title[2], (192, 192, 192), a + 150, b + 100, 15, 2]])

                if a == columns[0]:
                    a = columns[1]
                else:
                    a, b = columns[0], self.size[1] - 325

        relayout()

        while True:
            if self.size != design_size():
                self.size = design_size()
                relayout()

            for event in get_events():
                if event.type == pygame.QUIT:
                    terminate()
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        if x.rect.collidepoint(event.pos):
                            s.play()
                            return
                        for button in p.keys():
                            if button.rect.collidepoint(event.pos):
                                s.play()
                                set_statistic(self.path_statistic, p[button], key="title",
                                              add=False)
                                return "replay"
                        for button in n.keys():
                            if button.rect.collidepoint(event.pos):
                                s.play()
                                set_statistic(self.path_statistic, "not", key="title", add=False)
                                return "replay"
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    s.play()
                    return

            self.screen.blit(fon, (0, 0))
            draw_panel(self.screen, panel)

            menu_sprites.draw(self.screen)
            title_sprites.draw(self.screen)

            for j in text:
                self.screen.blit(
                    get_font(custom_font(j[5]), j[4]).render(j[0], True, j[1]), (j[2], j[3]))

            present()
            clock.tick(self.fps)
