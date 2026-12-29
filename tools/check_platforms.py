"""Windows, Mac и Linux: откуда игра берёт свои файлы и куда кладёт сохранение.

Под рукой обычно одна система из трёх, поэтому две другие изображаем: подменяем
её имя и смотрим, что игра собралась сделать. Рядом — собранная игра: файлы у
неё лежат не там, где программа, а запускают её из чужой рабочей папки.

Настоящую сборку на каждой системе проверяет `tools/pack.py`.
"""
import ast
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import harness  # noqa: F401 — глушит браузер и окно раньше, чем их позовут

import pygame

from data.python import custom_map, gamejolt, menu, place, screen, settings, support, window
from data.python.saves import set_values
from data.python.settings import Settings
import run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Platforms(unittest.TestCase):
    def setUp(self):
        self.folder = os.path.realpath(self.enterContext(tempfile.TemporaryDirectory()))
        self.addCleanup(os.chdir, os.getcwd())
        self.enterContext(patch.dict(os.environ))

    def system(self, name):
        self.enterContext(patch.object(sys, "platform", name))
        self.enterContext(patch.object(os.path, "expanduser", lambda _: "/home/moryak"))

    def packed(self, inside):
        """Изобразить собранную игру, у которой `data` лежит в этой папке"""
        self.enterContext(patch.object(sys, "frozen", True, create=True))
        self.enterContext(patch.object(sys, "_MEIPASS", inside, create=True))

    def slashes(self, path):
        return path.replace("\\", "/")

    # --- сохранения ---------------------------------------------------------
    def test_saves_on_mac_avoid_documents(self):
        self.system("darwin")
        self.assertEqual(self.slashes(place.saves_home()), "/home/moryak/Library/Application Support")

    def test_saves_on_linux(self):
        self.system("linux")
        shared = "/home/moryak/.local/share"
        for value, wanted in ((None, shared), ("", shared), ("рядом", shared),
                              (self.folder, self.slashes(self.folder))):
            with self.subTest(XDG_DATA_HOME=value):
                os.environ.pop("XDG_DATA_HOME", None)
                if value is not None:
                    os.environ["XDG_DATA_HOME"] = value
                self.assertEqual(self.slashes(place.saves_home()), wanted)

    @unittest.skipUnless(sys.platform == "win32", "«Документы» спрашивают у самой Windows")
    def test_saves_on_windows_stay_in_documents(self):
        # Второе мнение — реестр: оттуда же «Документы» берёт проводник. Уедет
        # папка — игроки 1.3 решат, что прогресс пропал
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion"
                                                      r"\Explorer\User Shell Folders") as key:
            documents = os.path.expandvars(winreg.QueryValueEx(key, "Personal")[0])
        self.assertEqual(os.path.normcase(place.saves_home()), os.path.normcase(documents))

    def test_missing_documents_stop_the_game(self):
        """Без «Документов» игра не заводит сохранение внутри себя"""
        self.system("win32")
        os.environ.pop(place.HOME_ENV, None)
        shell = SimpleNamespace(SHGetFolderPathW=lambda *_: -2147024893)
        with patch.object(place.ctypes, "windll", SimpleNamespace(shell32=shell), create=True):
            self.assertRaises(OSError, place.saves_home)
            with patch.object(run, "enter_game_folder"), patch.object(run, "save_unavailable") as told, \
                    patch.object(run.os, "makedirs") as made:
                self.assertRaises(SystemExit, run.run)
        told.assert_called_once()
        made.assert_not_called()

    # --- файлы игры ---------------------------------------------------------
    def test_game_starts_from_foreign_folder(self):
        # Настоящий запуск из чужой папки: до сохранения дошли — значит, эталон
        # из data/packages нашёлся
        probe = (
            "import os, sys, runpy\n"
            "sys.path[:0] = [{root!r}, os.path.join({root!r}, 'tools')]\n"
            "os.environ.update(SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy')\n"
            "import webbrowser; webbrowser.open = lambda *a, **k: True\n"
            "import run\n"
            "run.saves_home = lambda: {home!r}\n"
            "run.gamejolt = None\n"
            "def stop(path): print('дошли', sorted(os.listdir(path)), sys.argv[0]); sys.exit(0)\n"
            "run.create_window = stop\n"
            # Иначе при поломке встало бы настоящее окно и ждало ответа
            "run.save_unavailable = lambda: print('сохранение недоступно')\n"
            "run.run()\n").format(root=ROOT, home=self.folder)
        away = os.path.join(self.folder, "чужая папка")
        os.mkdir(away)
        started = os.path.join(away, "probe.py")
        with open(started, "w", encoding="utf-8") as file:
            file.write(probe)
        done = subprocess.run([sys.executable, "-X", "utf8", "probe.py"], cwd=away,
                              capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertIn("дошли", done.stdout, done.stderr[-600:])
        self.assertIn("config.json", done.stdout)
        # Путь к себе считался от чужой папки, а игра оттуда ушла: останься он
        # коротким, перезапуск из настроек искал бы файл не там
        self.assertIn(started, done.stdout)

    def test_packed_game_enters_its_insides(self):
        inside = os.path.join(self.folder, "_internal")
        os.mkdir(inside)
        self.packed(inside)
        before = list(sys.argv)
        place.enter_game_folder()
        self.assertEqual(os.path.realpath(os.getcwd()), inside)
        self.assertEqual(sys.argv, before)
        os.chdir(ROOT)  # временную папку, в которой стоят, Windows не удалит

    def test_packed_gamejolt_looks_beside_program(self):
        self.packed(os.path.join(self.folder, "_internal"))
        self.enterContext(patch.object(sys, "executable", os.path.join(self.folder, "Sea Battle.exe")))
        self.assertIn(os.path.join(self.folder, ".gj-credentials"),
                      gamejolt.beside_game(".gj-credentials"))

    # --- чужие программы ----------------------------------------------------
    def test_linux_children_get_their_own_libraries(self):
        self.packed(self.folder)
        for system, before, wanted in (("linux", None, None), ("linux", "/usr/lib/own", "/usr/lib/own"),
                                       ("win32", None, "/игра"), ("darwin", None, "/игра")):
            with self.subTest(system=system, before=before), patch.object(sys, "platform", system):
                os.environ["LD_LIBRARY_PATH"] = "/игра"
                os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
                if before:
                    os.environ["LD_LIBRARY_PATH_ORIG"] = before
                place.free_children()
                self.assertEqual(os.environ.get("LD_LIBRARY_PATH"), wanted)

    def test_sources_keep_player_libraries(self):
        with patch.object(sys, "platform", "linux"):
            os.environ["LD_LIBRARY_PATH"] = "/своё"
            place.free_children()
            self.assertEqual(os.environ.get("LD_LIBRARY_PATH"), "/своё")

    def test_crash_log_is_shown_by_system(self):
        for system, wanted in (("win32", ["explorer", "/select,", "/save/crash.log"]),
                               ("darwin", ["open", "-R", "/save/crash.log"]),
                               ("linux", ["xdg-open", "/save"])):
            with self.subTest(system=system), patch.object(sys, "platform", system), \
                    patch.object(support, "subprocess", SimpleNamespace(Popen=lambda c: opened.append(c))):
                opened = []
                support.show_file("/save/crash.log")
                self.assertEqual(opened, [wanted])

    def test_question_outside_windows(self):
        for buttons, answer, wanted, choices in (
                (support.MB_YESNO, 0, True, 2), (support.MB_YESNO, 1, False, 2),
                (support.MB_OK, 0, False, 1)):
            with self.subTest(buttons=buttons, answer=answer), \
                    patch.object(sys, "platform", "linux"), \
                    patch.object(pygame.display, "message_box", return_value=answer) as box:
                self.assertIs(support.ask("Имя", "Текст", buttons), wanted)
                self.assertEqual(box.call_args.args[:2], ("Имя", "Текст"))
                self.assertEqual(len(box.call_args.kwargs["buttons"]), choices)
                # Esc и крестик — это отказ, а не согласие
                self.assertEqual(box.call_args.kwargs["escape_button"], choices - 1)

    def test_fullscreen_keeps_mac_monitor(self):
        """На Mac полный экран берёт монитор как есть, выбирать размер не дают"""
        path, canvas = harness.start()
        config = os.path.join(path, "config.json")
        set_values(config, {"screenmode": "fullscreen", "screensize": "1280x800"})
        for system, wanted in (("darwin", (1470, 956)), ("win32", (1280, 800)), ("linux", (1280, 800))):
            with self.subTest(system=system), patch.object(sys, "platform", system), \
                    patch.object(window, "desktop_size", return_value=(1470, 956)), \
                    patch.object(pygame.display, "set_mode", wraps=pygame.display.set_mode) as opened:
                window.create_window(path)
                self.assertEqual(opened.call_args.args, (wanted, pygame.FULLSCREEN))

                page = Settings(canvas, 60, path)
                chooses = system != "darwin"
                self.assertIs(page.chooses_size, chooses)
                self.assertEqual(page.size_instead, None if chooses else "во весь экран")
                self.assertIs(page.needs_restart({**page.values(), "screensize": "другой"}), chooses)

    def test_window_shrinks_after_full_screen_on_linux(self):
        """X11 первым ответом оставляет окну размер монитора — просим ещё раз"""
        path, _canvas = harness.start()
        set_mode = pygame.display.set_mode
        # Сравниваем с Mac, а не с Windows: там окно спрашивает мониторы у самой
        # системы, и на чужой проверка падала бы на этом вызове
        for system, stubborn, wanted, calls in (("linux", 1, (1366, 768), 2), ("linux", 0, (1366, 768), 1),
                                                ("darwin", 1, (1920, 1080), 1)):
            set_values(os.path.join(path, "config.json"), {"screenmode": "fullscreen", "screensize": "1920x1080"})
            asked = []

            def answer(size, flags=0, **more):
                asked.append(size)
                return set_mode((1920, 1080) if len(asked) <= stubborn else size, flags, **more)

            with self.subTest(system=system, stubborn=stubborn), patch.object(sys, "platform", system):
                window.create_window(path)
                set_values(os.path.join(path, "config.json"), {"screenmode": "window"})
                with patch.object(pygame.display, "set_mode", answer), \
                        patch.object(window, "saved_window_size", lambda _: (1366, 768)):
                    window.create_window(path)
                self.assertEqual((window._window.get_size(), len(asked)), (wanted, calls))

    # --- клавиши ------------------------------------------------------------
    def press(self, key, place_, mod):
        return window.translate(pygame.event.Event(pygame.KEYDOWN, key=key, mod=mod, scancode=place_,
                                                   unicode=""))

    def test_command_keys_on_mac(self):
        """Cmd+F — полный экран, Cmd+Z — отмена; и в русской раскладке тоже"""
        toggled = []
        self.enterContext(patch.object(window, "toggle_fullscreen", lambda: toggled.append(True)))
        for system, full, ctrl in (("darwin", 1, True), ("win32", 0, False)):
            with self.subTest(system=system), patch.object(sys, "platform", system):
                toggled.clear()
                self.press(ord("а"), pygame.KSCAN_F, pygame.KMOD_LMETA)
                self.assertEqual(len(toggled), full)
                undo = self.press(ord("я"), pygame.KSCAN_Z, pygame.KMOD_LMETA)
                self.assertEqual(bool(undo.mod & pygame.KMOD_CTRL), ctrl)
                self.press(pygame.K_f, pygame.KSCAN_F, 0)
                self.assertEqual(len(toggled), full, "F без Cmd полный экран не трогает")

    def test_key_names_on_mac(self):
        """Ни на одном экране Mac не зовёт клавиш, которых у него нет"""
        foreign = ("Backspace", "Ctrl+Z", "PgUp", "PgDn", "Home", "End", "F11", "DEL", "ПКМ")
        path, canvas = harness.start()
        help_page = menu.Instruction(canvas, 60, path)
        page = Settings(canvas, 60, path)
        for system, ours in (("darwin", True), ("win32", False)):
            with self.subTest(system=system), patch.object(sys, "platform", system):
                shown = " ".join([*help_page.paragraphs(), place.key_names(menu.RESET_HINT),
                                  *map(place.key_names, page.WARNING),
                                  *(f"{keys} {what}" for keys, what in page.help_pages()[0][1])])
                self.assertEqual([word for word in foreign if word in shown],
                                 [] if ours else list(foreign))
                self.assertEqual(place.MAC_RIGHT_CLICK in page.help_pages()[0][1], ours)
                self.assertEqual("касание двумя пальцами" in shown, ours)
                self.assertEqual("fn+F1 " in shown, ours)

    def test_delete_resets_on_mac(self):
        """Delete ноутбука — это Backspace: на Mac сбрасывает и он"""
        for system, wanted in (("darwin", True), ("win32", False)):
            path, canvas = harness.start()
            page = menu.Menu(canvas, 60, path)
            wiped = []
            with self.subTest(system=system), patch.object(sys, "platform", system), \
                    patch.object(menu, "key_held", lambda _: False), \
                    patch.object(menu, "keyboard_held", lambda key: key == pygame.K_BACKSPACE), \
                    patch.object(menu, "buttons_held", lambda _: False), \
                    patch.object(menu, "get_events", lambda: []), \
                    patch.object(menu, "now", self.fast_clock()), \
                    patch.object(menu.pygame.time, "Clock", lambda: SimpleNamespace(
                        tick=lambda _fps: 50, get_time=lambda: 50)), \
                    patch.object(menu.Menu, "reset_data", lambda _: wiped.append(True) or True):
                page.screensaver()
                self.assertEqual(bool(wiped), wanted)

    def test_pad_is_not_the_mac_delete(self):
        """Y геймпада — тоже Backspace, но на заставке это отдельная кнопка"""
        pad = SimpleNamespace(get_button=lambda button: button == pygame.CONTROLLER_BUTTON_Y)
        with patch.object(window, "_gamepads", {0: pad}):
            self.assertTrue(window.key_held(pygame.K_BACKSPACE))
            self.assertFalse(menu.keyboard_held(pygame.K_BACKSPACE))

    def test_short_holds_do_not_add_up(self):
        """Delete и Y по секунде подряд данных не сбрасывают ни на одной системе"""
        moment = [0]

        def tick(_fps):
            moment[0] += 50

        class Keys(tuple):
            def __getitem__(self, key):
                return key in (pygame.K_BACKSPACE, pygame.K_DELETE) and 100 <= moment[0] < 1000

        pad = SimpleNamespace(get_button=lambda button: button == pygame.CONTROLLER_BUTTON_Y
                              and 950 <= moment[0] < 1800)
        for system in ("darwin", "win32"):
            path, canvas = harness.start()
            page = menu.Menu(canvas, 60, path)
            moment[0], wiped = 0, []
            with self.subTest(system=system), patch.object(sys, "platform", system), \
                    patch.object(menu, "get_events", lambda: []), \
                    patch.object(menu, "now", lambda: moment[0]), \
                    patch.object(menu.pygame.time, "Clock", lambda: SimpleNamespace(
                        tick=tick, get_time=lambda: 50)), \
                    patch.object(window, "_gamepads", {0: pad}), \
                    patch.object(pygame.key, "get_focused", lambda: True), \
                    patch.object(pygame.key, "get_pressed", lambda: Keys([0] * 512)), \
                    patch.object(menu.Menu, "reset_data", lambda _: wiped.append(moment[0]) or True):
                page.screensaver()
                self.assertEqual(wiped, [])

    def fast_clock(self):
        """Часы заставки, у которых кадр — двадцатая доля секунды"""
        passed = [0]

        def now():
            passed[0] += 50
            return passed[0]
        return now

    def test_swipe_turns_ship_once_on_mac(self):
        """Одно проведение по тачпаду Mac — один поворот; зубцы мыши — каждый"""
        for system, wanted in (("darwin", 2), ("win32", 6)):
            path, canvas = harness.start()
            # Экран открывает себя сам, прямо при создании, — не даём
            with patch.object(custom_map.Customization, "menu", lambda _: None):
                page = custom_map.Customization(canvas, 60, path, True)
            page.build()
            turned, ticks = [], [0]
            page.keyed = SimpleNamespace(segment_points=lambda: ())
            page.key_turn = lambda: turned.append(True)
            with self.subTest(system=system), patch.object(sys, "platform", system), \
                    patch.object(custom_map.pg.time, "get_ticks", lambda: ticks[0]), \
                    patch.object(page.placement.ship_group, "update", lambda *_: None):
                for pause in (0, 17, 86, 600, 17, 86):
                    ticks[0] += pause
                    page.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=5, pos=(1, 1)))
                self.assertEqual(len(turned), wanted)

    def test_mac_has_no_borderless(self):
        """Режим «Без рамки» на Mac не показывают, а записанный — полный экран"""
        path, canvas = harness.start()
        set_values(os.path.join(path, "config.json"), {"screenmode": "noframe"})
        for system, modes, wanted in (("darwin", ["window", "fullscreen"], "fullscreen"),
                                      ("win32", ["window", "noframe", "fullscreen"], "noframe")):
            with self.subTest(system=system), patch.object(sys, "platform", system):
                window.create_window(path)
                page = Settings(canvas, 60, path)
                self.assertEqual(page.values_screenmode, modes)
                self.assertEqual(page.values()["screenmode"], wanted)
                self.assertEqual(window.screen_mode(), wanted)

    def test_scroll_does_not_cancel_a_press(self):
        """Прокрутка между нажатием и отпусканием кнопку не отменяет"""
        path, canvas = harness.start()
        page = Settings(canvas, 60, path)
        page.build()
        spot = getattr(page.new_game, "rect", page.new_game).center
        frames = [[pygame.event.Event(kind, pos=spot, button=button) for kind, button in (
            (pygame.MOUSEBUTTONDOWN, 3), (pygame.MOUSEBUTTONDOWN, 5),
            (pygame.MOUSEBUTTONUP, 5), (pygame.MOUSEBUTTONUP, 3))]]

        def events():
            if not frames:
                raise harness.Done
            return frames.pop()

        restarted = []
        with patch.object(settings, "restart", lambda **_: restarted.append(True)), \
                patch.object(screen, "get_events", events), \
                self.assertRaises(harness.Done):
            page.menu()
        self.assertEqual(restarted, [True])

    def test_certificates_are_found(self):
        own = os.path.join(self.folder, "cert.pem")
        Path(own).write_text("", encoding="utf-8")
        nowhere = SimpleNamespace(cafile=None, capath=None)
        for system, known, wanted in (
                ("darwin", nowhere, own), ("linux", nowhere, own), ("win32", nowhere, None),
                ("linux", SimpleNamespace(cafile=None, capath="/etc/ssl/certs"), None)):
            with self.subTest(system=system, known=known), \
                    patch.object(sys, "platform", system), \
                    patch.object(place, "CERTIFICATES", ("/нет", own)), \
                    patch.object(place.ssl, "get_default_verify_paths", return_value=known):
                os.environ.pop("SSL_CERT_FILE", None)
                place.find_certificates()
                self.assertEqual(os.environ.get("SSL_CERT_FILE"), wanted)

    def test_surfaces_do_not_copy_the_window(self):
        """Прозрачность поверхности называют сами, а не берут у окна.

        На Mac у окна есть альфа, здесь её нет, и разницу не увидеть: ошибка
        проявлялась только там, кадрами поверх кадров
        """
        loose = []
        for file in [Path(ROOT, "run.py"), Path(ROOT, "tools", "harness.py"),
                     *Path(ROOT, "data", "python").glob("*.py")]:
            for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                    continue
                if (node.func.attr == "Surface" and len(node.args) + len(node.keywords) < 2
                        or node.func.attr == "convert" and not node.args):
                    loose.append(f"{file.name}:{node.lineno}")
        self.assertEqual(loose, [])

    @unittest.skipUnless(sys.platform == "darwin", "нужно настоящее окно Mac")
    def test_mac_window_shows_the_canvas(self):
        """Второй кадр закрывает первый целиком, полупрозрачное тоже"""
        script = (
            "import sys\n"
            f"sys.path[:0] = [{ROOT!r}]\n"
            "import pygame\n"
            "from data.python import assets, window\n"
            "pygame.display.init()\n"
            "window._window = pygame.display.set_mode((640, 400))\n"
            "window._canvas = canvas = assets.solid((700, 500))\n"
            "window._view = (640, 400)\n"
            "canvas.fill((255, 0, 0)); window.present()\n"
            "picture = pygame.Surface((640, 400), pygame.SRCALPHA)\n"
            "picture.fill((0, 255, 0, 100))\n"
            "canvas.blit(assets.opaque(picture), (0, 0))\n"
            "picture.fill((0, 0, 255, 100)); canvas.blit(picture, (0, 0))\n"
            "window.present()\n"
            "print(pygame.display.get_driver(), window._window.get_at((9, 9))[:3] == canvas.get_at((9, 9))[:3]"
            " and canvas.get_at((9, 9))[0] == 0)\n")
        done = subprocess.run([sys.executable, "-X", "utf8", "-c", script], cwd=self.folder,
                              env={**os.environ, "SDL_VIDEODRIVER": "cocoa"},
                              capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertIn("cocoa True", done.stdout, done.stderr[-600:])


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    print("три системы:", "пройдено" if result.wasSuccessful() else "НЕ ПРОЙДЕНО")
    sys.exit(not result.wasSuccessful())
