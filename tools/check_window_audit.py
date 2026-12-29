"""О1, О4–О6 и М3, М4, М7 со стендом SDL без окна и подменённой сетью."""
import os
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from harness import Done, Ticking, make_menu
from check_battle_audit import Ready

import pygame as pg

import run as game
from data.python import menu, play, screen, updates, window
from data.python.saves import get_values, package, reset_saves, set_values, version


def post(kind, **fields):
    pg.event.post(pg.event.Event(kind, **fields))


def f11():
    post(pg.KEYDOWN, key=pg.K_F11, mod=0, unicode="")


class Scene:
    """Синяя заставка на четыре десятых секунды"""
    LENGTH = 400

    def __init__(self, size, theme, shaking=True):
        self.size = size

    def fit(self, size):
        self.size = size

    def draw(self, target, moment):
        target.fill((30, 80, 140), pg.Rect((0, 0), self.size))


class WindowAudit(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        pg.quit()

    def setUp(self):
        pg.init()
        for name in ("_canvas", "_view", "_window", "_screenmode", "_path_config", "_overlay_draw"):
            self.enterContext(patch.object(window, name, None))
        self.path = self.enterContext(TemporaryDirectory())
        self.config = os.path.join(self.path, "config.json")
        reset_saves(package(), self.path, a=True)
        set_values(self.config, {"version": version(), "screenmode": "fullscreen",
                                 "screensize": "1280x720", "vsync": False,
                                 "windowsize": "1366x768", "windowpos": "60,50"})
        self.desktops = [(1280, 720)]
        self.enterContext(patch.object(pg.display, "get_desktop_sizes", lambda: self.desktops))
        self.enterContext(patch.object(window, "monitor_rects", return_value=[]))
        # У dummy полноэкранный set_mode привязан к его неизменному рабочему
        # столу. Оставляем поверхности и события SDL, эмулируем только режим.
        set_mode = pg.display.set_mode
        self.enterContext(patch.object(pg.display, "set_mode",
                                       lambda size, flags: set_mode(size, flags & ~pg.FULLSCREEN)))
        self.clock = 0

        class Clock(Ticking):
            def tick(clock, fps=0):
                self.clock += clock.passed
                return clock.passed

        self.enterContext(patch.object(pg.time, "Clock", Clock))
        self.enterContext(patch.object(menu, "now", lambda: self.clock))
        self.enterContext(patch.object(menu, "Splash", Scene))
        self.enterContext(patch.object(menu, "key_held", return_value=False))

    def open(self, **values):
        if values:
            set_values(self.config, values)
        canvas, _fps = window.create_window(self.path)
        pg.event.clear()
        return canvas

    def assert_frame(self, canvas, mode):
        self.assertEqual(window.screen_mode(), mode)
        self.assertEqual(window._window.get_size(), (1366, 768) if mode == "window" else (1280, 720))
        self.assertIs(window.current_canvas(), canvas, "F11 заменил холст открытого экрана")
        view = window.design_size()
        self.assertLessEqual(view[1], 720)
        rect = window.canvas_rect()
        # Берём окно, которое предъявил present, и рисуемую часть холста.
        frame = window._window.subsurface(rect)
        expected = pg.transform.smoothscale(canvas.subsurface((0, 0, *view)), rect.size)
        self.assertEqual(pg.image.tobytes(frame, "RGB"), pg.image.tobytes(expected, "RGB"),
                         "SDL показал не кадр открытого экрана")
        self.assertNotEqual(pg.image.tobytes(frame, "RGB"), bytes(rect.width * rect.height * 3),
                            "SDL показал чёрный кадр")
        # Координаты берём там, куда реально попадает центр видимой области.
        post(pg.MOUSEMOTION, pos=rect.center, rel=(0, 0), buttons=(0, 0, 0))
        events = window.get_events()
        mouse = next(event for event in events if event.type == pg.MOUSEMOTION)
        self.assertEqual(mouse.pos, (view[0] // 2, view[1] // 2))

    def test_o1_menu_and_battle(self):
        for kind in ("меню", "бой"):
            with self.subTest(screen=kind):
                self.desktops[:] = [(1280, 720)]
                window._canvas = None
                canvas = self.open(screenmode="fullscreen")
                self.assertEqual(canvas.get_height(), 720)
                frames = iter(("window", "fullscreen"))

                def events():
                    mode = next(frames, None)
                    if mode is None:
                        raise Done
                    if mode == "fullscreen":
                        self.desktops.append((1920, 1080))
                    f11()
                    return window.get_events()

                shown = iter(("window", "fullscreen"))

                def present():
                    window.present()
                    self.assert_frame(canvas, next(shown))

                with patch.object(screen, "get_events", events), patch.object(screen, "present", present):
                    with self.assertRaises(Done):
                        if kind == "меню":
                            make_menu(canvas, 60, self.path).menu()
                        else:
                            with patch.object(play, "Customization", Ready):
                                play.PlayWithBot(canvas, 60, self.path, 300, 2, True)
                    self.assertIsNone(next(shown, None))

    def test_o1_splash(self):
        canvas = self.open()
        self.assertEqual(canvas.get_height(), 720)
        shown = []

        def events():
            if len(shown) == 1:
                f11()
            elif len(shown) == 2:
                self.desktops.append((2560, 1080))
                f11()
            return window.get_events()

        def present():
            window.present()
            mode = "window" if len(shown) == 1 else "fullscreen"
            self.assert_frame(canvas, mode)
            shown.append(mode)

        with patch.object(menu, "get_events", events), patch.object(menu, "present", present):
            last = make_menu(canvas, 60, self.path).screensaver()
        self.assertEqual(shown[:3], ["fullscreen", "window", "fullscreen"])
        self.assertEqual(last.get_size(), (1280, 720))
        grown, _fps = window.create_window(self.path)
        self.assertEqual(grown.get_height(), 1080, "между экранами холст должен вырасти")

    def test_o4_title_on_a_monitor(self):
        self.desktops[:] = [(1920, 1080), (1920, 1080)]
        window.monitor_rects.return_value = [pg.Rect(1920, 0, 1920, 1080), pg.Rect(0, 0, 1920, 1080)]
        self.assertEqual(window.visible_spot(-1800, 100, (1366, 768)), (277, 156),
                         "после перестановки монитора заголовок остался слева за экраном")
        window.monitor_rects.return_value[0].x = -1920
        self.assertEqual(window.visible_spot(-1800, 100, (1366, 768)), (-1800, 100))
        self.assertEqual(window.visible_spot(100, -100, (1366, 768)), (277, 156),
                         "содержимое видно, но заголовок недоступен")

    def test_o5_minimize_preserves_maximize_and_normal_geometry(self):
        self.desktops[:] = [(1920, 1080)]
        self.open(screenmode="window", windowsize="1200x760")
        for maximized in (False, True):
            if maximized:
                post(pg.WINDOWMAXIMIZED)
            post(pg.WINDOWMINIMIZED)
            post(pg.WINDOWMOVED, x=-32000, y=-32000)
            window.get_events()
            minimized = SimpleNamespace(get_size=lambda: (160, 28))
            with patch.object(window, "_window", minimized), \
                    patch.object(pg.display, "get_window_position", return_value=(-32000, -32000)):
                window.remember_window()
            self.assertEqual(get_values(self.config, "windowmax", "windowsize", "windowpos"),
                             [int(maximized), "1200x760", "60,50"],
                             "свёрнутое окно затёрло геометрию или признак разворота")
            post(pg.WINDOWRESTORED)
            if maximized:
                post(pg.WINDOWMAXIMIZED)
            window.get_events()

    def test_o6_window_geometry_in_windows_event_batches(self):
        self.desktops[:] = [(2560, 1440)]
        moved, resized = pg.WINDOWMOVED, pg.VIDEORESIZE
        maximize, minimize, restore = pg.WINDOWMAXIMIZED, pg.WINDOWMINIMIZED, pg.WINDOWRESTORED

        def place(pos, size):
            return [(moved, dict(x=pos[0], y=pos[1])),
                    (resized, dict(w=size[0], h=size[1], size=size))]

        drag = place((200, 150), (1000, 700))
        large = place((0, 23), (2560, 1359)) + [(maximize, {})]
        back = place((255, 160), (1500, 900)) + [(restore, {})]
        drag_again = place((295, 175), (1700, 950))
        lifted = [(restore, {}), (maximize, {})]

        for scenario, batches, wanted in (
                ("разворот после растягивания", [drag, large], ["1024x720", "200,150"]),
                ("растягивание и разворот в одной пачке", [drag + large], ["1024x720", "200,150"]),
                ("разворот, сворачивание, подъём", [drag + large, [(minimize, {})], lifted],
                 ["1024x720", "200,150"]),
                ("возврат, растягивание и повторный разворот", [large, back + drag_again + large],
                 ["1700x950", "295,175"]),
                ("возврат из развёрнутого перед новым разворотом", [large, back, large],
                 ["1500x900", "255,160"])):
            with self.subTest(scenario=scenario):
                window._window = None
                self.open(screenmode="window", windowsize="1200x760", windowpos="60,50", windowmax=0)
                for batch in batches:
                    # К чтению очереди поверхность SDL уже последнего
                    # размера, даже если в пачке есть более ранние размеры.
                    final_sizes = [fields["size"] for kind, fields in batch if kind == resized]
                    if final_sizes:
                        window._window = pg.display.set_mode(final_sizes[-1], pg.RESIZABLE)
                    pg.event.clear()
                    for kind, fields in batch:
                        post(kind, **fields)
                    window.get_events()
                    if batch[-1][0] == maximize and final_sizes:
                        self.assertEqual(window._window.get_size(), (2560, 1359),
                                         "старое событие размера отменило разворот")
                self.assertEqual(get_values(self.config, "windowsize", "windowpos"),
                                 ["1200x760", "60,50"], "движение окна записало файл")
                window.remember_window()
                self.assertEqual(get_values(self.config, "windowmax", "windowsize", "windowpos"),
                                 [1, *wanted], "потеряна геометрия обычного окна")

    def test_o6_reopen_maximized_and_close(self):
        self.desktops[:] = [(2560, 1440)]
        real_set_mode = pg.display.set_mode
        called = []

        def maximize():
            window._window = real_set_mode((2560, 1359), pg.RESIZABLE)
            pg.display.set_window_position((0, 23))
            called.append(True)

        wrapper = SimpleNamespace(from_display_module=lambda: SimpleNamespace(maximize=maximize))
        with patch.object(pg, "Window", wrapper):
            self.open(screenmode="window", windowsize="1200x760", windowpos="200,150", windowmax=1)
        self.assertEqual(called, [True])
        window.remember_window()
        self.assertEqual(get_values(self.config, "windowmax", "windowsize", "windowpos"),
                         [1, "1200x760", "200,150"])

    def test_m4_quit_after_reset(self):
        self.desktops[:] = [(1920, 1080)]
        canvas = self.open(screenmode="window", screensize="1280x720")
        page = make_menu(canvas, 60, self.path)

        def events():
            if page.wiped:
                post(pg.QUIT)
            if self.clock > 4000:
                raise Done("надпись об удачном сбросе не появилась")
            return window.get_events()

        with patch.object(menu, "get_events", events), patch.object(menu, "key_held", return_value=True), \
                patch.object(pg.display, "list_modes", return_value=[(1920, 1080), (1280, 720)]), \
                patch.object(pg, "quit"):
            with self.assertRaises(SystemExit):
                page.screensaver()
        values = get_values(self.config, a=True, d=True)
        self.assertNotIn("windowpos", values, "выход записал позицию окна, только что сброшенную")
        self.assertNotIn("windowsize", values, "выход записал размер окна, только что сброшенный")
        self.assertEqual((values["screenmode"], values["screensize"]), ("fullscreen", "1920x1080"),
                         "при закрытии остался шаблонный режим")

    def test_m3_offline_menu_before_retry(self):
        marks = []
        job = None
        player = SimpleNamespace(username="Моряк")

        def thread(target, **_kwargs):
            nonlocal job
            job = target
            return SimpleNamespace(start=lambda: None)

        def film(_page):
            job()
            marks.append("заставка")

        # Просим планировщик провести проверку ожидания после первого
        # отказа, в момент начала паузы перед второй попыткой.
        def retry(_seconds):
            self.assertTrue(signal.is_set(), "меню ждало бы весь таймаут после отказа входа")
            marks.append("повтор")

        def loop(_canvas, _fps, _path, _menu, _make, _award, _recount, nickname, **_kwargs):
            self.assertEqual(nickname(), "Моряк")
            marks.append("меню")

        signal = game.Event()
        attempts = iter((None, player))
        fake = SimpleNamespace(save_directory=lambda path: path,
                               read_credentials=lambda: ("Моряк", "проверка"),
                               sign_in=lambda: next(attempts),
                               sync=lambda *_: marks.append("сверка"),
                               Session=lambda _: SimpleNamespace(open=lambda: marks.append("сессия")))
        docs = SimpleNamespace(create_unicode_buffer=lambda _: SimpleNamespace(value=self.path),
                               wintypes=SimpleNamespace(MAX_PATH=260),
                               windll=SimpleNamespace(shell32=SimpleNamespace(SHGetFolderPathW=lambda *_: 0)))
        with patch.object(game, "gamejolt", fake), patch.object(game, "ctypes", docs), \
                patch.object(game, "lock_save_directory", return_value=True), \
                patch.object(game, "Thread", thread), patch.object(game.Menu, "screensaver", film), \
                patch.object(game, "main_loop", loop), patch.object(game, "restarted", return_value=None), \
                patch.object(game, "Event", return_value=signal), patch.object(game.time, "sleep", retry), \
                patch.object(signal, "wait", side_effect=lambda _: self.assertTrue(signal.is_set())), \
                patch.object(game.threading, "excepthook", game.threading.excepthook):
            game.run()
        self.assertEqual(marks, ["повтор", "сверка", "сессия", "заставка", "меню"])

    def test_m7_only_release_tags(self):
        for tag, wanted in (("v1.4", None), ("v1.4.1", ("1.4.1", "страница")),
                            ("1.5", ("1.5", "страница")), ("backup-2026-12-28", None),
                            ("v1.4-rc1", None), ("v2.0_gj", None), ("v2.0.0.1", None)):
            with self.subTest(tag=tag), patch.object(updates, "_found", [None]):
                updates.check("1.4", ask=lambda: (tag, "страница"))
                self.assertEqual(updates.available(), wanted)


if __name__ == "__main__":
    unittest.main()
