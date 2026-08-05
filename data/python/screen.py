"""Общий каркас экрана: один кадр и всё, что в нём повторялось.

Каждый экран крутил свой `while True` с одинаковым началом и концом:
проверить, не растянули ли окно, разобрать события, отрисоваться, показать
кадр. Одинаковой была и обработка выхода — крестик в углу, Esc и закрытие
окна. Отличается у экранов только середина, её они и доопределяют.
"""
import os

import pygame

from .window import terminate, present, get_events, design_size
from .draw import create_sprite, put_sprite

CLICK = os.path.join("data", os.path.join("sound", "click.ogg"))

#: Клавиши, закрывающие экран
CLOSE_KEYS = (pygame.K_ESCAPE,)

#: Крестик отмеряется от правого верхнего угла холста
CLOSE_OFFSET = (100, 50)


class Screen:
    """Экран с крестиком в углу.

    Наследник задаёт `build` (собрать то, что зависит от размера), `paint`
    (нарисовать кадр) и по надобности `handle` (свои события). Возвращает
    из `menu` то, что положит в `self.result`.
    """

    #: Картинка крестика; тёмная тема подменяет её на x_black.png
    close_image = "x.png"

    #: Какие клавиши закрывают экран
    close_keys = CLOSE_KEYS

    def __init__(self, screen, fps):
        self.screen = screen
        self.fps = fps
        self.size = design_size()
        self.clock = pygame.time.Clock()

        # Звук держим объектом: раньше каждый экран заводил свой, а иные
        # читали ogg заново на каждый клик
        self.sound = pygame.mixer.Sound(CLICK)

        self.sprites = pygame.sprite.Group()
        self.close_button = pygame.sprite.Sprite()
        create_sprite(self.close_button, self.close_image, 0, 0, self.sprites)
        self.place_close()

        self.result = None

    def place_close(self):
        """Крестик прижат к правому верхнему углу"""
        put_sprite(self.close_button, self.size[0] - CLOSE_OFFSET[0], CLOSE_OFFSET[1])

    # --- то, что доопределяют экраны -------------------------------------

    def build(self):
        """Собрать заново всё, что зависит от размера холста"""

    def handle(self, event):
        """Разобрать событие, до которого каркасу дела нет"""

    def paint(self):
        """Нарисовать кадр"""
        raise NotImplementedError

    # --- каркас ----------------------------------------------------------

    def closes(self, event):
        """Закрывает ли экран это событие: крестик или клавиша выхода"""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return bool(self.close_button.rect.collidepoint(event.pos))

        return event.type == pygame.KEYDOWN and event.key in self.close_keys

    def menu(self):
        """Крутить экран, пока его не закроют; вернуть self.result.

        Имя досталось от экранов, которые каркас заменил: их точка входа
        всегда называлась menu(), и зовут её из десятка мест.
        """
        self.build()

        while True:
            # Ширина холста идёт за окном — пересобираем привязанное к краям
            if self.size != design_size():
                self.size = design_size()
                self.place_close()
                self.build()

            for event in get_events():
                if event.type == pygame.QUIT:
                    terminate()

                if self.closes(event):
                    self.sound.play()
                    return self.result

                self.handle(event)

            self.paint()
            self.sprites.draw(self.screen)

            present()
            self.clock.tick(self.fps)
