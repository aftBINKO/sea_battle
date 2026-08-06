import pygame
import os

from datetime import datetime, date
from threading import Thread

from . import storage
from .screen import Screen
from .window import terminate, present, get_events, design_size
from .draw import tuned, create_sprite, put_sprite, draw_panel, ROW_COLORS, ROW_RADIUS, ROW_HEIGHT
from .assets import by_height, load_image, custom_font, get_font, fit_size
from .notify import notify
from .saves import set_statistic, get_values


#: Карточка титула — картинка square_*.png, отсюда и её размер
CARD_WIDTH = 500
CARD_HEIGHT = 225

#: Полосы сверху и снизу экрана титулов, между ними стоит сетка карточек
TITLES_HEADER = 100
TITLES_FOOTER = 50

#: Ширина строки достижения. Строка не тянется за экраном: внутри неё
#: расстояния должны оставаться прежними, а расти должны поля по краям.
#: Шаг между строками списка: высота строки плюс зазор
ROW_STEP = 175

#: Предельная ширина строки: она не тянется во всю ширину холста, а стоит
#: по центру. Подобрана под 768 и 1080, для прочих высот считается по ним.
ROW_MAX_WIDTH = (1266, 1820)

#: Отступы внутри строки: от её левого края к номеру, рамке и названию,
#: от правого — к колонкам «Прогресс» и «Награда»
ROW_NUMBER = 25
ROW_FRAME = 95
ROW_IMAGE = 100
ROW_NAME = 350
ROW_PROGRESS = 330
ROW_REWARD = 170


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

        # Названия титулов читаем один раз. Раньше запрос уходил в базу
        # для каждого достижения на каждом кадре.
        self.title_names = storage.title_names(self.path_achievements)

        #: Доля выполненных, в процентах — считается один раз
        self.completed = int(
            len(list(filter(lambda q: q[self.columns["progress"]] == 1,
                            self.achievements))) / len(self.achievements) * 100)

        self.panel_sprites = pygame.sprite.Group()
        self.progress_sprites = pygame.sprite.Group()
        self.top_band = pygame.sprite.Sprite()
        self.bottom_band = pygame.sprite.Sprite()
        self.title_page = pygame.sprite.Sprite()
        self.progress_line = pygame.sprite.Sprite()

        #: Первая видимая строка списка; отступ до неё считает build
        self.row = 0
        self.offset = 0

        super().__init__(screen, fps)

    def rows_below(self):
        """Докуда доходит прокрутка списка"""
        return max(0, len(self.achievements) - tuned(self.size[1], 2, 3))

    def row_of(self, number):
        """Номер строки достижения — чтобы открыть список сразу на нём"""
        for index, achievement in enumerate(self.achievements):
            if achievement[self.columns["id"]] == number:
                return min(index, self.rows_below())

        return 0

    def menu(self, focus=None):
        """Меню достижений; focus — с какого достижения открыть список"""
        self.row = self.row_of(focus) if focus is not None else 0

        return super().menu()

    def build(self):
        """Расставить всё, что зависит от ширины"""
        self.fon = pygame.transform.scale(load_image("fon_4.png"), self.size)

        # Строка не тянется во всю ширину: внутри неё расстояния должны
        # оставаться прежними, поэтому она фиксированной ширины и стоит
        # по центру, а от экрана её отделяют растущие поля.
        self.row_width = min(self.size[0] - 100, tuned(self.size[1], *ROW_MAX_WIDTH))
        self.row_x = (self.size[0] - self.row_width) // 2

        # Полосы сверху и снизу — рисованные картинки, их тянем по ширине:
        # родной размер у них ровно под 1366 или 1920, и при другой ширине
        # справа оставалась дыра.
        top, top_scale = by_height("mat_2", self.size[1])
        bottom, bottom_scale = by_height("mat_3", self.size[1])
        self.top_band.image = pygame.transform.scale(
            top, (self.size[0], round(top.get_height() * top_scale)))
        self.top_band.rect = self.top_band.image.get_rect()
        self.panel_sprites.add(self.top_band)

        self.bottom_band.image = pygame.transform.scale(
            bottom, (self.size[0], round(bottom.get_height() * bottom_scale)))
        self.bottom_band.rect = self.bottom_band.image.get_rect(
            topleft=(0, self.size[1] - self.bottom_band.image.get_height()))
        self.panel_sprites.add(self.bottom_band)
        create_sprite(self.title_page, "title_page.png", self.size[0] - 300, self.size[1] - 100,
                      self.panel_sprites)

        # Полоса выполнения стоит под строками и по их левому краю
        create_sprite(self.progress_line, "progress_line.png", self.row_x, self.size[1] - 100,
                      self.panel_sprites)

        self.place_rows()

        for sprite in list(self.progress_sprites):
            sprite.kill()
        if self.completed - 4 > 0:  # Учитываем погрешность из-за закруглённых краёв
            a = self.row_x + 10
            for _ in range(self.completed - 4):
                progress = pygame.sprite.Sprite()
                create_sprite(progress, "progress.png", a, self.size[1] - 100,
                              self.progress_sprites)
                a += 5

    def place_rows(self):
        """Где начинается список: сразу под верхней полосой.

        Раньше отступ был числом 150 — высотой полосы, одинаковой на 768 и
        1080. На высоте, под которую полосу не рисовали, она растягивается,
        и первая строка уезжала под неё.
        """
        self.offset = self.top_band.image.get_height() - ROW_STEP * self.row

    def scroll(self, step):
        """Прокрутить список на строку вверх или вниз"""
        if step < 0 and self.row > 0:
            self.row -= 1
        elif step > 0 and self.row + 1 <= self.rows_below():
            self.row += 1
        else:
            return

        self.place_rows()

    def handle(self, event):
        """Титульная по кнопке, список — колесом и стрелками"""
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1 and self.title_page.rect.collidepoint(event.pos):
                self.sound.play()
                self.close("titles")
            elif event.button == 4:
                self.scroll(-1)
            elif event.button == 5:
                self.scroll(1)

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP:
                self.scroll(-1)
            elif event.key == pygame.K_DOWN:
                self.scroll(1)

    def paint(self):
        """Список достижений и полоса выполнения под ним"""
        self.screen.blit(self.fon, (0, 0))

        achievement_sprites, y, text, text_achievements = pygame.sprite.Group(), self.offset, [
            ["Достижения", (255, 255, 255), 50, 50, 50, 1],
            [f"{self.completed}%", (0, 0, 0), self.progress_line.rect.right + 25,
             self.size[1] - 100, 25, 1]], []
        rows = []
        row_x, row_width = self.row_x, self.row_width
        for i, achievement in enumerate(self.achievements, start=1):
            progress = achievement[self.columns["progress"]]
            name = achievement[self.columns["name"]]
            note = achievement[self.columns["description"]]

            # Подложку строки рисуем: раньше это была картинка под
            # конкретную высоту экрана и одной фиксированной ширины
            rows.append((pygame.Rect(row_x, y, row_width, ROW_HEIGHT),
                         ROW_COLORS[str(progress).split(".")[0]]))

            frame = pygame.sprite.Sprite()
            create_sprite(frame, f"frame_{achievement[self.columns['difficulty']]}.png", row_x + ROW_FRAME, y + 25,
                          achievement_sprites)

            try:
                image = pygame.sprite.Sprite()
                create_sprite(image, achievement[self.columns["image"]], row_x + ROW_IMAGE, y + 30,
                              achievement_sprites)
            except TypeError:
                pass

            progress_x = row_x + row_width - ROW_PROGRESS
            reward_x = row_x + row_width - ROW_REWARD
            name_x = row_x + ROW_NAME

            # Место под название зависит от ширины окна, поэтому шрифт
            # подбираем: иначе длинные названия наезжали на «Прогресс»
            space = progress_x - name_x - 20
            name_size = fit_size(name, custom_font(1), 50, space)
            note_size = fit_size(note, custom_font(2), 20, space)

            text_achievements.extend([[str(i), (255, 255, 255), row_x + ROW_NUMBER,
                                       y + 25, 50, 1],
                                      [name, (255, 255, 255), name_x, y + 25,
                                       name_size, 1],
                                      [note, (192, 192, 192), name_x, y + 100,
                                       note_size, 2],
                                      ["Прогресс", (192, 192, 192), progress_x, y + 10, 25, 2],
                                      [f"{int(progress * 100)}%", (255, 255, 255),
                                       progress_x, y + 45, 40, 1],
                                      ["Награда", (192, 192, 192), reward_x, y + 10, 25, 2],
                                      [f"{achievement[self.columns['experience']]} XP", (255, 255, 255),
                                       reward_x, y + 45, 40, 1],
                                      [achievement[self.columns['date_of_completion']], (255, 255, 255),
                                       progress_x, y + 100, 25, 2]])
            if achievement[self.columns["title"]] is not None:
                text_achievements.append([self.title_names[achievement[self.columns["title"]]], (255, 255, 0),
                                          reward_x, y + 100, 25, 1])
            y += ROW_STEP

        for rect, color in rows:
            draw_panel(self.screen, rect, color, ROW_RADIUS)

        achievement_sprites.draw(self.screen)

        for j in text_achievements:
            self.screen.blit(
                get_font(custom_font(j[5]), j[4]).render(
                    j[0], True, j[1]), (j[2], j[3]))

        # Крестик рисуется последним из полос: он лежит поверх верхней
        self.panel_sprites.draw(self.screen)
        self.sprites.draw(self.screen)
        self.progress_sprites.draw(self.screen)

        for j in text:
            self.screen.blit(
                get_font(custom_font(j[5]), j[4]).render(
                    j[0], True, j[1]), (j[2], j[3]))

    def set_progress(self, number, i, add=False, user=None):
        """Установить прогресс"""
        current = storage.progress(self.path_achievements, i)
        if current is None or current == 1:
            return  # достижения нет либо оно уже выполнено

        result = current + number if add else number
        result = min(result, 1)
        storage.set_progress(self.path_achievements, i, result)

        if result != 1:
            return

        xp, _title, gjid, name, image = storage.complete(
            self.path_achievements, i, datetime.now().date().strftime("%d.%m.%Y"))
        set_statistic(self.path_statistic, xp)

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

        return True

    def sync(self, user, i, gjid):
        """Отправить трофей в GameJolt; вызывается из отдельного потока"""
        try:
            synced = user.add_achieved(gjid)
        except Exception:
            synced = False  # сеть подвела — отправим при следующем запуске

        if synced:
            storage.set_sync(self.path_achievements, i, True)

class Titles(Screen):
    """Титульная"""

    click = os.path.join("data", os.path.join("sound", "click.ogg"))

    def __init__(self, screen, fps, path):
        self.path_config, self.path_achievements, self.path_statistic = os.path.join(
            path, "config.json"), os.path.join(path, "achievements.sqlite"), os.path.join(
            path, "statistic.json")
        self.path = path

        rows, columns = storage.fetch_titles(self.path_achievements)
        # Открытые титулы наверх, дальше по id
        self.titles = sorted(rows, key=lambda row: (int(row[columns["completed"]]),
                                                    -int(row[columns["id"]])), reverse=True)

        self.title_sprites = pygame.sprite.Group()
        super().__init__(screen, fps)

    def build(self):
        """Разложить карточки титулов под текущую ширину"""
        self.fon = pygame.transform.scale(load_image("fon_5.png"), self.size)
        self.panel = pygame.Rect(50, 100, self.size[0] - 100, self.size[1] - 150)

        for sprite in list(self.title_sprites):
            sprite.kill()

        self.text = [["Титульная", (255, 255, 255), 50, 50, 50, 1]]

        #: Кнопка -> id титула: надеть и снять
        self.apply_buttons = {}
        self.remove_buttons = {}

        # Сетка два на два по центру экрана. Зазор между карточками
        # одинаков по обеим осям — берём меньший из того, что позволяют
        # ширина и высота, иначе по узкой стороне карточки не влезут.
        field = pygame.Rect(0, TITLES_HEADER, self.size[0],
                            self.size[1] - TITLES_HEADER - TITLES_FOOTER)
        gap = max(0, min((field.width - CARD_WIDTH * 2) // 3,
                         (field.height - CARD_HEIGHT * 2) // 3))

        columns = ((self.size[0] - CARD_WIDTH * 2 - gap) // 2,)
        columns += (columns[0] + CARD_WIDTH + gap,)
        top = field.y + (field.height - CARD_HEIGHT * 2 - gap) // 2

        a, b = columns[0], top
        for title in self.titles:
            square = pygame.sprite.Sprite()
            create_sprite(square, f"square_{title[3]}.png", a, b, self.title_sprites)

            image = pygame.sprite.Sprite()
            create_sprite(image, title[4], a + 25, b + 25, self.title_sprites)

            if title[3] == 1:
                if get_values(self.path_statistic, "title")[0] != str(title[0]):
                    apply = pygame.sprite.Sprite()
                    create_sprite(apply, "apply_white.png", a + 125, b + 150, self.title_sprites)
                    # добавляем в список кнопку и id титула, к которому она принадлежит
                    self.apply_buttons[apply] = title[0]
                else:
                    remove = pygame.sprite.Sprite()
                    create_sprite(remove, "remove.png", a + 125, b + 150, self.title_sprites)
                    self.remove_buttons[remove] = title[0]

            self.text.extend([[title[1], (255, 255, 255), a + 150, b + 25, 50, 1],
                              [title[2], (192, 192, 192), a + 150, b + 100, 15, 2]])

            if a == columns[0]:
                a = columns[1]
            else:
                a, b = columns[0], top + CARD_HEIGHT + gap

    def handle(self, event):
        """Надеть или снять титул: экран после этого перезапускают"""
        if not (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1):
            return

        for button, number in self.apply_buttons.items():
            if button.rect.collidepoint(event.pos):
                self.sound.play()
                set_statistic(self.path_statistic, number, key="title", add=False)
                self.close("replay")
                return

        for button in self.remove_buttons:
            if button.rect.collidepoint(event.pos):
                self.sound.play()
                set_statistic(self.path_statistic, "not", key="title", add=False)
                self.close("replay")
                return

    def paint(self):
        """Меню титулов"""
        self.screen.blit(self.fon, (0, 0))
        draw_panel(self.screen, self.panel)

        self.sprites.draw(self.screen)
        self.title_sprites.draw(self.screen)

        for j in self.text:
            self.screen.blit(
                get_font(custom_font(j[5]), j[4]).render(j[0], True, j[1]), (j[2], j[3]))
