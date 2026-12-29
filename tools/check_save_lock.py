"""Запуск двух настоящих процессов с одной папкой сохранения."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

import harness  # noqa: F401

import run
from data.python import saves, storage, window


def child(root, mode):
    root = Path(root)
    original_restarted = run.restarted

    def restarted():
        (root / f"{mode}.starting").touch()
        return original_restarted()

    def stop_before_window(_path):
        (root / f"{mode}.ready").touch()
        if mode == "holder":
            sys.stdin.readline()
        sys.exit(0)

    if mode != "gamejolt":
        run.gamejolt = None
        saves.use_package("files_github.zip")
        storage.REQUIRED_COLUMNS = tuple(key for key in storage.REQUIRED_COLUMNS
                                         if key not in ("sync", "gamejolt_id"))
    run.ctypes = SimpleNamespace(
        create_unicode_buffer=lambda _: SimpleNamespace(value=str(root)),
        wintypes=SimpleNamespace(MAX_PATH=260),
        windll=SimpleNamespace(shell32=SimpleNamespace(SHGetFolderPathW=lambda *_: 0)))
    run.restarted = restarted
    run.create_window = stop_before_window
    run.already_running = lambda: (root / f"{mode}.busy").touch()
    run.save_unavailable = lambda: (root / f"{mode}.unavailable").touch()
    run.run()


class SaveLock(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.save = self.root / "Sea Battle"

    def start(self, mode, *, restarted=False):
        env = os.environ.copy()
        env.pop(window.RESTART_ENV, None)
        env["APPDATA"] = str(self.root / "AppData")
        if restarted:
            env[window.RESTART_ENV] = "settings"
        game = subprocess.Popen([sys.executable, __file__, "--child", str(self.root), mode],
                                env=env, stdin=subprocess.PIPE)
        self.addCleanup(game.__exit__, None, None, None)
        self.addCleanup(self.kill, game)
        return game

    def kill(self, game):
        if game.poll() is None:
            game.kill()
        game.wait(timeout=3)

    def wait_for(self, mode, event, game):
        marker = self.root / f"{mode}.{event}"
        deadline = time.monotonic() + 5
        while not marker.exists() and game.poll() is None and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(marker.exists(), f"{mode}: нет отметки {event}, код {game.poll()}")

    def test_second_copy_leaves_live_draft_and_kill_frees_lock(self):
        first = self.start("holder")
        self.wait_for("holder", "ready", first)
        draft = self.save / "live.tmp"
        draft.write_bytes(b"writing")
        other_edition = self.start("gamejolt")
        self.assertEqual(other_edition.wait(timeout=5), 0)
        self.assertTrue((self.root / "AppData" / self.save.name / "config.json").is_file())
        second = self.start("ordinary")
        code = second.wait(timeout=6)
        self.assertTrue((self.root / "ordinary.busy").exists() and code == 1
                        and not (self.root / "ordinary.ready").exists() and draft.exists(),
                        "вторая копия дошла до окна или починки занятого сохранения")

        self.kill(first)
        recovery = self.start("recovery")
        self.assertEqual(recovery.wait(timeout=5), 0)
        self.assertTrue((self.root / "recovery.ready").exists())
        self.assertFalse(draft.exists(), "после гибели первой копии починка не запустилась")

    def test_restart_waits_longer_than_ordinary_launch(self):
        first = self.start("holder")
        self.wait_for("holder", "ready", first)
        restart = self.start("restart", restarted=True)
        self.wait_for("restart", "starting", restart)
        # Прежняя копия ещё выходит. Обычный запуск к этому моменту уже
        # отказался бы ждать, а при перезапуске обе копии должны быть живы.
        time.sleep(3)
        self.assertIsNone(restart.poll(), "перезапуск не дождался закрытия прежней копии")
        self.assertFalse((self.root / "restart.ready").exists())
        first.stdin.close()
        self.assertEqual(first.wait(timeout=3), 0)
        self.assertEqual(restart.wait(timeout=5), 0)
        self.assertTrue((self.root / "restart.ready").exists())

    def test_unavailable_lock_file_does_not_prevent_play(self):
        self.save.mkdir()
        (self.save / ".sea-battle.lock").mkdir()
        game = self.start("unwritable")
        self.assertEqual(game.wait(timeout=5), 0)
        self.assertTrue((self.root / "unwritable.ready").exists())


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        child(*sys.argv[2:])
    else:
        unittest.main()
