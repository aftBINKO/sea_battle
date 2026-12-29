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

from data.python import gamejolt, place, support, window
from data.python.saves import set_values
from data.python.settings import Settings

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
