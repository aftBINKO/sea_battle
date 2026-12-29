"""Два аккаунта GameJolt и одно локальное сохранение."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import harness  # noqa: F401

from data.python import achievements, gamejolt, saves, storage


class Player:
    def __init__(self, username, trophies, earned=(), accepts=True):
        self.username = username
        self.available = {trophy: "1 day ago" if trophy in earned else None for trophy in trophies}
        self.accepts = accepts
        self.sent = []

    def trophies(self):
        return self.available

    def add_achieved(self, trophy):
        self.sent.append(trophy)
        return self.accepts


class TrophyOwners(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory()))
        saves.extract_files(saves.package(), self.path, a=True)
        self.base = self.path / "achievements.sqlite"
        self.queue = self.path / "pending-trophies.json"
        self.trophies = {i: trophy for i, trophy, _, _ in storage.sync_state(self.base)}
        self.page = SimpleNamespace(path=self.path, path_achievements=self.base,
                                    path_statistic=self.path / "statistic.json")
        self.enterContext(patch.object(achievements, "notify"))
        self.addCleanup(achievements.set_player, None)

    def award(self, player, number, user=None):
        achievements.set_player(player)
        self.assertTrue(achievements.Achievements.set_progress(self.page, 1, number, user=user))

    def synced(self, number):
        return {i: sync for i, _, _, sync in storage.sync_state(self.base)}[number]

    def test_foreign_trophies_wait_for_owner(self):
        for number in (1, 2):
            self.award("Моряк", number)
        self.award("Анна", 3)
        anna = Player("Анна", self.trophies.values(), earned=[self.trophies[2]])
        gamejolt.sync(self.base, anna)
        self.assertEqual(anna.sent, [self.trophies[3]], "чужой трофей отправили на второй аккаунт")
        self.assertEqual((self.synced(1), self.synced(2), self.synced(3)), (0, 0, 1),
                         "сверка пометила чужой трофей отправленным")
        self.assertEqual(json.loads(self.queue.read_bytes()), {"1": "Моряк", "2": "Моряк"})

        sailor = Player("мОРЯК", self.trophies.values(), accepts=False)
        gamejolt.sync(self.base, sailor)
        self.assertEqual(set(sailor.sent), {self.trophies[1], self.trophies[2]})
        self.assertEqual((self.synced(1), self.synced(2)), (0, 0))
        self.assertEqual(len(json.loads(self.queue.read_bytes())), 2)

        sailor.accepts = True
        sailor.sent.clear()
        sailor.available[self.trophies[2]] = "1 day ago"
        gamejolt.sync(self.base, sailor)
        self.assertEqual(sailor.sent, [self.trophies[1]])
        self.assertEqual((self.synced(1), self.synced(2)), (1, 1))
        self.assertEqual(json.loads(self.queue.read_bytes()), {})

    def test_old_save_and_no_credentials(self):
        storage.complete(self.base, 1, "28.12.2026")
        self.award(None, 2)
        self.assertFalse(self.queue.exists())
        player = Player("Анна", self.trophies.values())
        gamejolt.sync(self.base, player)
        self.assertEqual(set(player.sent), {self.trophies[1], self.trophies[2]})
        self.assertEqual((self.synced(1), self.synced(2)), (1, 1))

    def test_broken_queue_does_not_stop_awards(self):
        # После обрыва питания от файла остаются нули или обрезок. Очередь
        # потеряна, но достижения игра обязана выдавать и дальше
        broken = (b"", b"\0" * 20, b"\xff\xfe", b"[1]", b'{"9": 5}', '{"1": "Ан'.encode())
        for number, content in enumerate(broken, 1):
            with self.subTest(content=content):
                self.queue.write_bytes(content)
                self.award("Анна", number)
                self.assertEqual(storage.progress(self.base, number), 1)
                self.assertEqual(json.loads(self.queue.read_bytes()), {str(number): "Анна"})

    def test_immediate_send_clears_owner(self):
        player = Player("Анна", self.trophies.values())
        self.page.sync = lambda *args: achievements.Achievements.sync(self.page, *args)
        workers = []
        real_thread = achievements.Thread

        def thread(*args, **kwargs):
            worker = real_thread(*args, **kwargs)
            workers.append(worker)
            return worker

        with patch.object(achievements, "Thread", thread):
            self.award("Анна", 1, user=player)
            for worker in workers:
                worker.join(timeout=3)
                self.assertFalse(worker.is_alive())
        self.assertEqual(player.sent, [self.trophies[1]])
        self.assertEqual(self.synced(1), 1)
        self.assertEqual(json.loads(self.queue.read_bytes()), {})

    def test_resets_clear_queue_with_achievements(self):
        self.award("Анна", 1)
        saves.reset_saves(saves.package(), self.path, "config.json")
        self.assertEqual(json.loads(self.queue.read_bytes()), {"1": "Анна"})
        for reset in ({"a": True}, {}):
            with self.subTest(reset=reset):
                names = () if reset else ("statistic.json", "achievements.sqlite")
                saves.reset_saves(saves.package(), self.path, *names, **reset)
                self.assertEqual(storage.progress(self.base, 1), 0)
                self.assertEqual(json.loads(self.queue.read_bytes()), {})
                self.award("Анна", 1)

    def test_adoption_skips_lock_file(self):
        shared = self.path / "Sea Battle"
        shared.mkdir()
        saves.extract_files(saves.package(), shared, a=True)
        (shared / ".sea-battle.lock").touch()
        appdata = self.path / "AppData"
        with patch.dict(os.environ, {"APPDATA": str(appdata)}):
            adopted = Path(gamejolt.save_directory(shared))
        self.assertEqual(adopted, appdata / shared.name)
        self.assertTrue((adopted / self.base.name).is_file())
        self.assertFalse((adopted / ".sea-battle.lock").exists())


if __name__ == "__main__":
    unittest.main()
