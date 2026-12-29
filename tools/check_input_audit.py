"""Ввод в бою, вкладки, главное меню и плашки поверх экрана."""
import os
import unittest
from unittest.mock import patch

from harness import Done, Quit, Ticking, make_menu, resize, start
from check_battle_audit import Ready, mouse, post

import pygame as pg

from data.python import achievements, draw, menu, notify, play, screen, settings, storage, window
from data.python.saves import get_values, set_values


def key(code, mod=0, kind=pg.KEYDOWN):
    post(kind, key=code, mod=mod, scancode=0, unicode="")


def stick(axis, value):
    post(pg.CONTROLLERAXISMOTION, axis=axis, value=value, instance_id=0)


def quit_game():
    raise Quit


class Pad:
    def get_button(self, _button):
        return False


class InputAudit(unittest.TestCase):
    def setUp(self):
        self.path, self.canvas = start({"mission": "5", "XP": 5000})
        resize(1366)
        pg.event.clear()
        window.close_help()
        self.now = 1000
        self.game = None

        class Clock(Ticking):
            def tick(clock, fps=0):
                self.now += clock.passed
                return clock.passed

        self.enterContext(patch.object(pg.time, "Clock", Clock))
        self.enterContext(patch.object(pg.time, "get_ticks", lambda: self.now))
        self.enterContext(patch.object(screen, "mouse_spot", lambda: (5, 5)))
        self.enterContext(patch.object(menu, "terminate", quit_game))
        self.enterContext(patch.object(window, "_gamepads", {}))
        self.enterContext(patch.object(window, "_stick", {}))
        self.enterContext(patch.object(window, "_pad_arrows", []))
        self.enterContext(patch.object(notify, "_push", None))
        self.enterContext(patch.object(notify, "_waiting", []))
        self.enterContext(patch.object(notify, "_tick", None))
        self.addCleanup(window.close_help)

    def feed(self, frames):
        def events():
            try:
                next(frames)
            except StopIteration:
                raise Done from None
            return window.get_events()

        self.enterContext(patch.object(screen, "get_events", events))

    def visit(self, page, frames):
        self.feed(frames)
        with self.assertRaises(Done, msg=f"{type(page).__name__} закрылся раньше конца сценария"):
            page.menu()

    def test_v2_stick_chord(self):
        class Battle(play.PlayWithBot):
            def menu(page):
                self.game = page
                return super().menu()

        x, y = pg.CONTROLLER_AXIS_LEFTX, pg.CONTROLLER_AXIS_LEFTY
        tilt = 29000
        self.enterContext(patch.object(play, "Customization", Ready))

        def frames():
            yield
            game = self.game
            cases = (
                ("оси в одном кадре", (4, 4), 0, False, (5, 5)),
                ("оси через кадр", (4, 4), 2, False, (5, 5)),
                ("диагональ до упора с Shift", (4, 6), 0, True, (7, 9)),
                ("вторая ось с Shift через кадр", (4, 6), 2, True, (7, 9)),
                ("диагональ упирается в край", (4, 9), 0, False, (4, 9)),
            )
            for name, origin, gap, shift, expected in cases:
                with self.subTest(name=name):
                    game.aim = origin
                    if shift:
                        key(pg.K_LSHIFT, pg.KMOD_LSHIFT)
                    stick(x, tilt)
                    before_second = []
                    for _ in range(gap):
                        yield
                        before_second.append(game.aim)
                    if shift:
                        key(pg.K_DOWN, pg.KMOD_LSHIFT)
                    else:
                        stick(y, tilt)
                    yield
                    aim = game.aim
                    check_repeat = origin == (4, 4) and not gap
                    if check_repeat:
                        for _ in range(29):
                            yield
                    after_repeat = game.aim
                    stick(x, 0)
                    stick(y, 0)
                    if shift:
                        key(pg.K_DOWN, kind=pg.KEYUP)
                        key(pg.K_LSHIFT, kind=pg.KEYUP)
                    yield
                    self.assertEqual(before_second, [(origin[0] + 1, origin[1])] * gap)
                    self.assertEqual(aim, expected, name)
                    if check_repeat:
                        self.assertEqual(after_repeat, (6, 6), "после пары потерялся повтор")

            game.aim = (3, 3)
            stick(x, tilt)
            for _ in range(12):
                yield
            self.assertEqual(game.aim, (4, 3))
            for expected in ((5, 4), (6, 5)):
                stick(y, tilt)
                yield
                self.assertEqual(game.aim, expected, "держат одну ось и постукивают другой")
                stick(y, 0)
                yield
            stick(y, tilt)
            yield
            self.assertEqual(game.aim, (7, 6))
            for _ in range(29):
                yield
            self.assertEqual(game.aim, (8, 7), "автоповтор идёт по диагонали")

        self.feed(frames())
        with self.assertRaises(Done):
            Battle(self.canvas, 60, self.path, 300, 4, True)

    def test_v3_settings_tabs(self):
        for by_mouse in (False, True):
            with self.subTest(by_mouse=by_mouse):
                page = settings.Settings(self.canvas, 60, self.path)

                def frames():
                    yield
                    before = page.values()
                    if by_mouse:
                        name = page.shown()[0]
                        mouse(pg.MOUSEBUTTONDOWN, page.arrows["right_" + name].center)
                    else:
                        key(pg.K_RIGHT)
                    yield
                    self.assertNotEqual(page.values(), before, "нажатие не повернуло настройку")
                    key(pg.K_TAB)
                    yield
                    self.assertEqual(page.tab, 1)
                    values = page.values()
                    for _ in range(40):
                        yield
                    self.assertEqual(page.values(), values, "повтор изменил настройку другой вкладки")
                    self.assertIsNone(page.held)

                self.visit(page, frames())

    def test_v3_achievement_tabs(self):
        page = achievements.Achievements(self.canvas, 60, self.path)

        def frames():
            yield
            key(pg.K_DOWN)
            yield
            self.assertEqual(page.cursor, 1)
            key(pg.K_TAB, pg.KMOD_LSHIFT)
            yield
            self.assertNotEqual(page.tab, 0)
            self.assertGreater(len(page.listed), 1)
            for _ in range(40):
                yield
            self.assertEqual(page.cursor, 0, "повтор сдвинул курсор в новом списке")
            self.assertIsNone(page.held)

        self.visit(page, frames())

    def test_v3_achievement_mouse(self):
        for drag in (False, True):
            with self.subTest(drag=drag):
                page = achievements.Achievements(self.canvas, 60, self.path)

                def frames():
                    yield
                    bar = page.scrollbar
                    spot = bar.thumb().center if drag else bar.down.center
                    mouse(pg.MOUSEBUTTONDOWN, spot)
                    yield
                    if drag:
                        self.assertIsNotNone(bar.dragging)
                    else:
                        self.assertEqual(page.row, 1)
                    key(pg.K_TAB, pg.KMOD_LSHIFT)
                    yield
                    self.assertGreater(page.rows_below(), 1)
                    if drag:
                        mouse(pg.MOUSEMOTION, bar.track.midbottom)
                    for _ in range(40):
                        yield
                    self.assertEqual(page.row, 0, "мышь продолжила прокручивать новый список")
                    self.assertIsNone(bar.dragging)
                    self.assertIsNone(page.held)

                self.visit(page, frames())

    def test_v5_help_modifiers(self):
        window._gamepads[0] = Pad()
        page = settings.Settings(self.canvas, 60, self.path)

        def frames():
            yield
            key(pg.K_F1)
            for _ in range(20):
                yield
            self.assertTrue(window.help_shown())
            self.assertEqual(window.help_tab(), 0)
            key(pg.K_LSHIFT, pg.KMOD_LSHIFT)
            yield
            self.assertTrue(window.help_shown(), "Shift закрыл подсказку")
            key(pg.K_TAB, pg.KMOD_LSHIFT)
            yield
            self.assertTrue(window.help_shown())
            self.assertEqual(window.help_tab(), 1)
            self.assertEqual(page.tab, 0)
            key(pg.K_LSHIFT, kind=pg.KEYUP)
            for code, mod in ((pg.K_RCTRL, pg.KMOD_RCTRL), (pg.K_LALT, pg.KMOD_LALT)):
                key(code, mod)
                yield
                self.assertTrue(window.help_shown(), pg.key.name(code))
                key(code, kind=pg.KEYUP)
            key(pg.K_SPACE)
            yield
            self.assertFalse(window.help_shown())

        self.visit(page, frames())

    def test_v6_menu_modifiers(self):
        page = make_menu(self.canvas, 60, self.path)
        # С двумя значками Shift+Tab отличим от Tab даже по итоговой рамке.
        self.wear_first_title()

        def frames():
            yield
            key(pg.K_TAB)
            yield
            key(pg.K_TAB)
            yield
            self.assertEqual(page.corner, "discord")
            key(pg.K_LSHIFT, pg.KMOD_LSHIFT)
            yield
            self.assertEqual(page.corner, "discord", "Shift снял рамку")
            key(pg.K_TAB, pg.KMOD_LSHIFT)
            yield
            self.assertEqual(page.corner, "title")
            key(pg.K_LSHIFT, kind=pg.KEYUP)
            for code, mod in ((pg.K_RALT, pg.KMOD_RALT), (pg.K_LCTRL, pg.KMOD_LCTRL)):
                key(code, mod)
                yield
                self.assertEqual(page.corner, "title", pg.key.name(code))
                key(code, kind=pg.KEYUP)

        self.visit(page, frames())

    def test_n5_settings_quit_warning(self):
        for apply in (True, False):
            with self.subTest(apply=apply):
                page = settings.Settings(self.canvas, 60, self.path)

                def frames():
                    yield
                    key(pg.K_RIGHT)
                    key(pg.K_ESCAPE)
                    yield
                    self.assertTrue(page.changed and page.quitting)
                    key(pg.K_RETURN if apply else pg.K_LEFT)
                    yield
                    self.assertFalse(page.changed)
                    self.assertEqual(page.quitting, 0, "предупреждение осталось после возврата к сохранённому")
                    key(pg.K_RIGHT)
                    key(pg.K_ESCAPE)
                    yield
                    self.assertTrue(page.changed and page.quitting)

                self.visit(page, frames())

    def test_m5_carousel_cancels_click(self):
        page = make_menu(self.canvas, 60, self.path)
        page.set_n(6)

        def frames():
            yield
            mouse(pg.MOUSEBUTTONDOWN, page.frame.center)
            yield
            self.assertEqual(page.n, 6)
            key(pg.K_RIGHT)
            key(pg.K_RIGHT, kind=pg.KEYUP)
            yield
            self.assertEqual(page.n, 7)
            mouse(pg.MOUSEBUTTONUP, page.frame.center)
            yield
            mouse(pg.MOUSEBUTTONDOWN, page.frame.center)
            key(pg.K_LEFT)
            key(pg.K_RIGHT)
            key(pg.K_RIGHT, kind=pg.KEYUP)
            mouse(pg.MOUSEBUTTONUP, page.frame.center)
            yield
            self.assertEqual(page.n, 7)
            self.assertFalse(page.done)
            key(pg.K_LEFT)
            key(pg.K_LEFT, kind=pg.KEYUP)
            yield
            mouse(pg.MOUSEBUTTONDOWN, page.frame.center)
            mouse(pg.MOUSEBUTTONUP, page.frame.center)
            yield
            self.fail("обычный клик не открыл «Обучение»")

        self.feed(frames())
        try:
            self.assertEqual(page.menu(), "Instruction")
        except Quit:
            self.fail("смена пункта превратила клик по вырезу в выход")

    def wear_first_title(self):
        stat = os.path.join(self.path, "statistic.json")
        base = os.path.join(self.path, "achievements.sqlite")
        first, second = list(storage.title_names(base))[:2]
        set_values(stat, {"title": first})
        return stat, second

    def test_m6_title_after_overlay(self):
        for is_menu in (True, False):
            with self.subTest(is_menu=is_menu):
                stat, second = self.wear_first_title()

                def new_page():
                    return (make_menu(self.canvas, 60, self.path) if is_menu
                            else menu.Statistic(self.canvas, 60, self.path))

                page = new_page()
                called = []

                def change_title(number):
                    called.append(number)
                    set_values(stat, {"title": second if number == 5 else "not"})

                def visible_title(page):
                    if is_menu:
                        if page.title_sprite is None:
                            return None
                        surface = page.title_sprite.image
                    else:
                        surface = page.lines[0][2][0]
                    return pg.image.tobytes(surface, "RGBA")

                def frames():
                    yield
                    if is_menu:
                        key(pg.K_TAB)
                        yield
                        self.assertEqual(page.corner, "title")
                    before = visible_title(page)
                    self.assertIsNotNone(before)
                    for number, worn in ((5, second), (6, "not")):
                        sprite = page.title_sprite if is_menu else None
                        notify.notify("Проба", number=number)
                        for _ in range(30):
                            yield
                        self.assertIsNotNone(notify.push_rect())
                        mouse(pg.MOUSEBUTTONDOWN, notify.push_rect().center)
                        yield
                        self.assertEqual(called[-1:], [number], "плашка не открыла список")
                        self.assertEqual(get_values(stat, "title"), [worn])
                        refreshed = new_page()
                        refreshed.build()
                        expected = visible_title(refreshed)
                        self.assertTrue(before != expected, "подмена титула не изменила строку")
                        self.assertTrue(visible_title(page) == expected, "после списка остался прежний титул")
                        before = expected
                        if is_menu:
                            self.assertNotIn(sprite, page.sprites)
                            self.assertEqual(page.corner, "title" if number == 5 else None)

                with patch.object(notify, "_open_achievements", change_title):
                    self.visit(page, frames())

    def test_held_arrow_is_dropped_by_overlay(self):
        # Отпускание достаётся списку, который открыла плашка
        page = menu.Instruction(self.canvas, 60, self.path)

        def swallow(_number):
            key(pg.K_DOWN, kind=pg.KEYUP)
            window.get_events()

        def frames():
            yield
            key(pg.K_DOWN)
            yield
            self.assertIsNotNone(page.held)
            notify.notify("Проба", number=5)
            for _ in range(30):
                yield
            spot = notify.push_rect().center
            self.assertIsNotNone(page.held, "стрелку отпустили раньше времени")
            page.stick_rest = 0.75
            mouse(pg.MOUSEBUTTONDOWN, spot)
            yield
            self.assertEqual((page.held, page.stick_rest), (None, None), "после списка экран листает сам")

        with patch.object(notify, "_open_achievements", swallow):
            self.visit(page, frames())

    def test_m8_banner_without_motion(self):
        self.addCleanup(draw.set_motion, draw.moving())
        draw.set_motion(False)
        notify.notify("Проба", is_award=False)
        notify.draw(self.canvas, window.design_size())
        self.assertIsNotNone(notify.push_rect())
        self.now += notify.HOLD - 1
        notify.draw(self.canvas, window.design_size())
        self.assertIsNotNone(notify.push_rect(), "плашка исчезла раньше срока")
        self.now += 1
        notify.draw(self.canvas, window.design_size())
        self.assertIsNone(notify.push_rect(), "плашка осталась на кадре окончания показа")


if __name__ == "__main__":
    unittest.main()
