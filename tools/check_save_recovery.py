"""Регрессии запуска и сохранений из аудита 1.4."""
import builtins
import os
import shutil
import sqlite3
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from harness import click

import pygame

from data.python import assets, menu, notify, play, saves, settings, storage, window
from data.python.achievements import Achievements
from data.python.play import GameOver, save_battle_result
import run


FILES = ("config.json", "achievements.sqlite", "statistic.json")
GITHUB = Path("data/packages/files_github.zip")
GAMEJOLT = Path("data/packages/files_gamejolt.zip")


class Ending(GameOver):
    def menu(self):
        self.build()
        self.shown = True


class SaveRecovery(unittest.TestCase):
    def setUp(self):
        # Сборка GitHub открывает «Документы» даже при наличии модуля в исходниках.
        for change in (patch.object(run, "gamejolt", None),
                       patch.object(run, "lock_save_directory", return_value=True),
                       patch.object(saves, "_package", GITHUB),
                       patch.object(saves, "_version", "1.4"),
                       patch.object(storage, "REQUIRED_COLUMNS",
                                    tuple(key for key in storage.REQUIRED_COLUMNS
                                          if key not in ("sync", "gamejolt_id")))):
            change.start()
            self.addCleanup(change.stop)

        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root / "Sea Battle"
        self.path.mkdir()
        saves.extract_files(GITHUB, self.path, a=True)
        self.config, self.db, self.stat = (self.path / name for name in FILES)
        self._real_notify = notify.notify
        self.enterContext(patch.object(notify, "notify"))
        self.enterContext(patch.object(assets, "_sound_cache", {}))
        self.enterContext(patch.object(assets, "_font_cache", {}))
        for name in ("_window", "_canvas", "_view", "_screenmode", "_path_config"):
            self.enterContext(patch.object(window, name, None))
        self.addCleanup(pygame.quit)

    def screen(self):
        pygame.init()
        return window.create_window(self.path)[0]

    def snapshot(self):
        return {name: (self.path / name).read_bytes() for name in FILES}

    def values(self, path=None):
        return saves.get_values(path or self.stat, a=True, d=True)

    def repair(self):
        return saves.repair_saves(self.path, GITHUB, FILES)

    def refuse(self, path, *, failures=None):
        replace = os.replace

        def write(source, target):
            if Path(target) == path and (failures is None or attempts.call_count <= failures):
                raise PermissionError("файл занят")
            return replace(source, target)

        attempts = self.enterContext(patch.object(os, "replace", side_effect=write))
        return attempts

    def game(self, *, starts=True):
        # Настоящий run, но «Документы» во временной папке, окно без заставки,
        # фоновых запросов и главного цикла. Конструкторы экранов настоящие.
        with (patch.object(run, "saves_home", lambda: str(self.root)), patch.object(run, "restarted", return_value="menu"),
              patch.object(run.updates, "start_check"), patch.object(run, "remember_place"),
              patch.object(run.threading, "excepthook"),
              patch.object(run, "main_loop") as loop, patch.object(run, "save_unavailable", create=True) as unavailable,
              patch.object(window, "_path_config", None)):
            if starts:
                run.run()
                loop.assert_called_once()
                unavailable.assert_not_called()
            else:
                with self.assertRaises(SystemExit) as ended:
                    run.run()
                self.assertEqual(ended.exception.code, 1)
                loop.assert_not_called()
                unavailable.assert_called_once()

    @unittest.skipUnless(os.name == "nt", "ACL проверяются на Windows")
    def test_reset_preserves_inherited_acl(self):
        def acl(path):
            result = subprocess.check_output(["icacls", str(path)])
            lines = result.splitlines()
            self.assertTrue(lines[0].startswith(os.fsencode(path)))
            return [line.strip() for line in (lines[0][len(os.fsencode(path)):], *lines[1:])
                    if line.strip() and b"(" in line]

        # Не внутри self.root: у папки TemporaryDirectory права урезаны с
        # рождения, и файлы в ней одинаковы что с поломкой, что без неё
        folder = Path(tempfile.gettempdir()) / f"sea-battle-acl-{uuid4().hex}"
        folder.mkdir()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)

        plain = folder / "plain.txt"
        plain.write_text("test")
        saves.reset_saves(GITHUB, folder, a=True)
        for name in FILES:
            self.assertEqual(acl(folder / name), acl(plain), name)

    def test_repair_database_with_broken_pages(self):
        # Две таблицы на одних страницах: каждая читается, и поломку видит
        # только проверка всей базы — а игра упала бы позже, на записи
        with storage.connect(self.db) as con:
            con.execute("PRAGMA writable_schema = ON")
            con.execute("""UPDATE sqlite_master SET rootpage =
(SELECT rootpage FROM sqlite_master WHERE name = 'achievements') WHERE name = 'titles'""")
        self.assertEqual(self.repair()[0], ["achievements.sqlite"])

    def test_repair_database_with_invalid_text_or_format(self):
        for table, field in (("achievements", "description"), ("titles", "access"), (None, None)):
            with self.subTest(table=table):
                if table is None:
                    data = bytearray(self.db.read_bytes())
                    data[44:48] = (255).to_bytes(4, "big")
                    self.db.write_bytes(data)
                else:
                    with storage.connect(self.db) as con:
                        con.execute(f"UPDATE {table} SET {field} = CAST(X'FF' AS TEXT) WHERE id = 1")
                original = self.db.read_bytes()
                self.assertEqual(self.repair()[0], ["achievements.sqlite"])
                saves.sync_achievement_texts(self.db, GITHUB)
                copies = (self.path / "backup").glob("achievements.sqlite.*")
                self.assertIn(original, [file.read_bytes() for file in copies])

    def test_bad_rewarded_list_is_treated_as_legacy(self):
        storage.complete(self.db, 5, "28.12.2026")
        for value in (None, 5, "1", [None, 1], [[1]], {"1": 2}, ["1"], [True]):
            with self.subTest(value=value):
                saves.set_values(self.stat, {"XP": 5000, "rewarded": value})
                saves.reconcile_rewards(self.stat, self.db)
                self.assertEqual(saves.get_values(self.stat, "XP", "rewarded"), [5000, [5]])

    def recount_with_refusal(self, fail):
        canvas = self.screen()
        saves.set_values(self.stat, {"XP": 500000, "games": 1200, "victories": 1100,
                                     "defeats": 100, "mission": "8a", "rewarded": []})
        page = Achievements(canvas, 60, self.path)
        with fail, patch.object(page, "set_progress", wraps=page.set_progress) as award:
            began = time.monotonic()
            run.count_progress(self.path, award)
            self.assertLess(time.monotonic() - began, 2)
            award.assert_called_once()
        run.count_progress(self.path, page.set_progress)
        self.assertGreater(storage.completed_count(self.db), 1)

    def test_recount_stops_on_json_write_refusal(self):
        self.recount_with_refusal(patch.object(os, "replace",
                                               side_effect=PermissionError("файл занят")))

    def test_recount_stops_on_sqlite_lock(self):
        from contextlib import contextmanager

        @contextmanager
        def sqlite_lock():
            lock = sqlite3.connect(self.db, isolation_level=None)
            try:
                lock.execute("BEGIN EXCLUSIVE")
                yield
            finally:
                lock.close()

        self.recount_with_refusal(sqlite_lock())

    def test_save_notice_text_fits(self):
        canvas = self.screen()
        self.enterContext(patch.object(notify, "_push", None))
        self.enterContext(patch.object(notify, "_waiting", []))
        self.enterContext(patch.object(notify, "moving", return_value=False))
        with patch.object(notify, "notify", wraps=self._real_notify), \
                patch.object(notify, "fit_size", wraps=assets.fit_size) as fit:
            for caption in ("Не удалось сохранить", "Итог партии не записан", "Данные не сброшены",
                            "Достижения не открылись"):
                fit.reset_mock()
                notify.save_failed(caption)
                notify.draw(canvas, window.design_size())
                upper, lower = (call.args for call in fit.call_args_list)
                self.assertEqual((upper[0], upper[2]), (caption, 20))
                self.assertEqual((lower[0], lower[2]), ("Файл занят или закрыт для записи", 30))
                size = assets.fit_size(*lower, minimum=12)
                self.assertGreater(size, upper[2])
                self.assertLessEqual(assets.get_font(lower[1], size).size(lower[0])[0], lower[3])

    def test_story_endings(self):
        canvas = self.screen()
        for mission in ("8a", "8b"):
            for mode, index in ((None, 0), ("Play", 0), ("Play_With_Bot", 1), ("Farm", 2)):
                with self.subTest(mission=mission, mode=mode):
                    saves.set_values(self.stat, {"mission": mission})
                    saves.set_values(self.config, {menu.LAST_MODE_KEY: mode})
                    page = menu.Menu(canvas, 60, str(self.path))
                    page.build()
                    self.assertEqual(page.actions[1:3], ("Play_With_Bot", "Farm"))
                    self.assertEqual(page.get_n(), index)
                    self.assertIsNone(page.hint)
                    self.assertIn("Сюжет: 100%", menu.Statistic(canvas, 60, self.path).rows())

    def test_busy_read_retried(self):
        saves.set_values(self.stat, {"XP": 5000, "games": 77})
        before = self.snapshot()
        calls = 0

        def open_once(path, *args, **kwargs):
            nonlocal calls
            if Path(path) == self.stat:
                calls += 1
                if calls == 1:
                    raise PermissionError("антивирус читает сохранение")
            return builtins.open(path, *args, **kwargs)

        with patch.object(saves, "open", side_effect=open_once, create=True):
            self.repair()
        self.assertGreaterEqual(calls, 2)
        self.assertEqual(self.snapshot(), before)

    def test_start_exits_when_json_stays_busy(self):
        before = self.snapshot()

        def occupied(path, *args, **kwargs):
            if Path(path) == self.stat:
                raise PermissionError("файл занят")
            return builtins.open(path, *args, **kwargs)

        with patch.object(saves, "open", side_effect=occupied, create=True) as read:
            self.game(starts=False)
        self.assertGreater(sum(Path(call.args[0]) == self.stat for call in read.call_args_list), 1)
        self.assertEqual(self.snapshot(), before)

    def test_busy_sqlite_retried(self):
        storage.set_progress(self.db, 5, 1)
        before = self.snapshot()
        lock = sqlite3.connect(self.db, isolation_level=None)
        try:
            lock.execute("BEGIN EXCLUSIVE")
            with patch.object(time, "sleep",
                              side_effect=lambda _: lock.execute("ROLLBACK")) as wait:
                self.repair()
                wait.assert_called_once()
        finally:
            lock.close()
        self.assertEqual(self.snapshot(), before)

    def test_start_exits_when_sqlite_is_locked(self):
        storage.set_progress(self.db, 5, 1)
        before = self.snapshot()
        lock = sqlite3.connect(self.db, isolation_level=None)
        try:
            lock.execute("BEGIN EXCLUSIVE")
            self.game(starts=False)
        finally:
            lock.close()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(storage.completed_count(self.db), 1)

    def test_corrupt_copies_rotate(self):
        for index in range(4):
            self.stat.write_bytes(f'{{"XP": {index}'.encode())
            self.repair()
            self.assertEqual(self.values()["XP"], 0)
        copies = {file.read_text() for file in (self.path / "backup").glob("statistic.json.*")}
        self.assertEqual(copies, {'{"XP": 1', '{"XP": 2', '{"XP": 3'})
        self.stat.write_bytes(b"[")
        with patch.object(saves.shutil, "copyfile", side_effect=PermissionError):
            self.repair()
        self.assertEqual(self.values()["XP"], 0)

    def test_gamejolt_adopts_snapshot_after_github(self):
        from data.python import gamejolt

        required = tuple(key for key in storage.REQUIRED_COLUMNS if key not in ("gamejolt_id", "sync"))
        for xp in (5000, 9000):
            saves.extract_files(GAMEJOLT, self.path, a=True)
            saves.set_values(self.stat, {"XP": xp, "games": 77})
            saves.set_values(self.config, {"volume": 30})
            storage.set_progress(self.db, 5, 1)
            with patch.object(storage, "REQUIRED_COLUMNS", required):
                saves.repair_saves(self.path, GITHUB, FILES)
            self.assertEqual(storage.achievement_count(self.db), 30)

        saved = self.path / "gamejolt-backup"
        snapshots = [self.values(item / "statistic.json")["XP"] for item in saved.iterdir()]
        self.assertCountEqual(snapshots, [5000, 9000])
        with patch.object(storage, "REQUIRED_COLUMNS", (*required, "gamejolt_id", "sync")), \
                patch.object(saves, "_package", GAMEJOLT), \
                patch.dict(os.environ, {"APPDATA": str(self.root / "AppData")}):
            adopted = Path(gamejolt.save_directory(self.path))
        self.assertEqual(saves.get_values(adopted / "statistic.json", "XP", "games"), [9000, 77])
        self.assertEqual(saves.get_values(adopted / "config.json", "volume"), [30])
        self.assertEqual(storage.completed_count(adopted / "achievements.sqlite"), 1)
        self.assertEqual(len(list(saved.iterdir())), 2)

    def test_reward_recovers_once_at_startup(self):
        canvas = self.screen()
        storage.set_progress(self.db, 1, 1)  # Достижение за запуск уже получено.
        saves.set_values(self.stat, {"rewarded": [1], "XP": 5000})
        page = Achievements(canvas, 60, self.path)
        with storage.connect(self.db) as con:
            xp = con.execute("SELECT experience FROM achievements WHERE id=14").fetchone()[0]
        with patch.object(os, "replace", side_effect=PermissionError("запись опыта прервана")):
            page.set_progress(1, 14)
        self.assertEqual(storage.progress(self.db, 14), 1)
        self.assertEqual(saves.get_values(self.stat, "XP", "rewarded"), [5000, [1]])
        self.assertTrue(any(call.kwargs.get("is_award") is False
                            for call in notify.notify.call_args_list))
        self.game()
        self.game()
        self.assertEqual(saves.get_values(self.stat, "XP", "rewarded"), [5000 + xp, [1, 14]])
        storage.set_progress(self.db, 14, 0)
        page.set_progress(1, 14)
        self.assertEqual(saves.get_values(self.stat, "XP", "rewarded"), [5000 + 2 * xp, [1, 14]])

    def test_completion_database_rollback(self):
        saves.extract_files(GAMEJOLT, self.path, a=True)
        page = Achievements(self.screen(), 60, self.path)
        with storage.connect(self.db) as con:
            number, title = con.execute(
                "SELECT id, title FROM achievements WHERE title IS NOT NULL LIMIT 1").fetchone()
            con.execute("UPDATE achievements SET sync=1 WHERE id=?", (number,))
            con.execute("""CREATE TRIGGER stop_award BEFORE UPDATE ON titles
BEGIN SELECT RAISE(ABORT, 'сбой перед записью титула'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            page.set_progress(1, number)
        with storage.connect(self.db) as con:
            progress, date, sync = con.execute(
                "SELECT progress, date_of_completion, sync FROM achievements WHERE id=?",
                (number,)).fetchone()
            self.assertEqual(progress, 0)
            self.assertFalse(date)
            self.assertEqual(sync, 1)
            con.execute("DROP TRIGGER stop_award")
        page.set_progress(1, number)
        with storage.connect(self.db) as con:
            self.assertEqual(con.execute("SELECT sync FROM achievements WHERE id=?", (number,)).fetchone(), (0,))
            self.assertEqual(con.execute("SELECT completed FROM titles WHERE id=?", (title,)).fetchone(), (1,))

    def test_legacy_reward_migration(self):
        storage.set_progress(self.db, 1, 1)
        storage.set_progress(self.db, 5, 1)
        saves.set_values(self.stat, {"XP": 5000})
        self.assertNotIn("rewarded", self.values())
        self.game()
        self.assertEqual(saves.get_values(self.stat, "XP", "rewarded"), [5000, [1, 5]])
        self.assertNotIn("level_games", self.values())

    def test_repair_titles_only(self):
        for damage in ("DROP TABLE titles", "ALTER TABLE titles DROP COLUMN completed"):
            with self.subTest(damage=damage):
                with storage.connect(self.db) as con:
                    number, title = con.execute(
                        "SELECT id, title FROM achievements WHERE title IS NOT NULL LIMIT 1").fetchone()
                    con.execute("UPDATE achievements SET progress=1, date_of_completion='28.12.2026' WHERE id=?",
                                (number,))
                    con.execute(damage)
                self.game()
                with storage.connect(self.db) as con:
                    self.assertEqual(con.execute("SELECT completed FROM titles WHERE id=?", (title,)).fetchone(), (1,))
                    self.assertEqual(con.execute("SELECT date_of_completion FROM achievements WHERE id=?",
                                                 (number,)).fetchone(), ("28.12.2026",))

    def test_breakdown_preserves_counters(self):
        saves.set_values(self.stat, {"XP": 5000, "games": 77, "level_games": None,
                                     "level_victories": {"2": 1, "3": "нет", "4": True}})
        self.repair()
        page = menu.Statistic(self.screen(), 60, self.path)
        self.assertEqual(len(page.difficulty_rows()), 5)
        self.assertEqual(saves.get_values(self.stat, "XP", "games", "level_games", "level_victories"),
                         [5000, 77, {}, {"2": 1}])
        save_battle_result(self.stat, True, 0, 3, None, None, None)
        self.assertEqual(saves.get_values(self.stat, "games", "level_games"), [78, {"3": 1}])

    def test_battle_result_is_saved_whole_or_not_at_all(self):
        # Победа без опыта хуже незаписанной: миссию второй раз не пройти
        before = self.values() | {"mission": "8", "XP": 10, "best_streak": 2}
        write = saves.write_json

        def play_with_refusal(refused):
            saves.write_json(self.stat, before)
            writes = []

            def flaky(path, values):
                writes.append(path)
                if len(writes) == refused:
                    raise PermissionError("файл занят")
                write(path, values)

            with patch.object(saves, "write_json", flaky), patch.object(play, "write_json", flaky):
                result = save_battle_result(self.stat, True, 100000, 5, "8", None, (30, 20, 6))
            return result, len(writes)

        result, writes = play_with_refusal(None)
        whole = self.values()
        self.assertEqual(result, (10, 100010, True))
        self.assertEqual({key: whole[key] for key in ("XP", "mission", "games", "victories", "shots", "hits",
                                                      "best_streak", "impossible_levels")},
                         {"XP": 100010, "mission": "8a", "games": 1, "victories": 1, "shots": 30, "hits": 20,
                          "best_streak": 6, "impossible_levels": 1})
        for refused in range(1, writes + 1):
            with self.subTest(refused=refused):
                result, _ = play_with_refusal(refused)
                self.assertEqual(self.values(), before, "итог записан наполовину")
                self.assertEqual(result, (10, 10, False), "незаписанный рекорд объявлен")

    def test_battle_ends_when_statistic_is_closed(self):
        """Файл заперт и от чтения: бой кончается сообщением, а не падением"""
        saves.set_values(self.stat, {"XP": 10})
        before, opened = self.snapshot(), []

        def occupied(path, *args, **kwargs):
            if Path(path) == self.stat:
                opened.append(path)
                if busy(len(opened)):
                    raise PermissionError("файл занят")
            return builtins.open(path, *args, **kwargs)

        def finish():
            opened.clear()
            with patch.object(saves, "open", side_effect=occupied, create=True), \
                    patch.object(time, "sleep"), patch.object(play, "save_failed") as told, \
                    patch.object(run, "save_failed"), \
                    patch.object(play, "recount", lambda trophy: run.count_progress(
                        str(self.path), lambda *_: True, trophy)):
                return save_battle_result(self.stat, True, 5, 1, None, None, None), told

        def busy(_attempt):
            return True

        (_before, _after, record), told = finish()
        told.assert_called_once()
        self.assertFalse(record)
        self.assertEqual(self.snapshot(), before)

        # Заняли на мгновение — итог дождался и записан целиком
        def busy(attempt):
            return attempt == 1

        result, told = finish()
        told.assert_not_called()
        self.assertEqual(result, (10, 15, False))

        # Записали, а прочесть обратно уже не дали: опыт всё равно верный
        def busy(attempt):
            return attempt > 1

        result, _told = finish()
        self.assertEqual(result, (15, 20, False))

    def test_start_exits_when_base_is_taken_after_repair(self):
        with patch.object(run, "Achievements", side_effect=sqlite3.OperationalError("database is locked")):
            self.game(starts=False)

    def test_missed_story_awards_are_caught_up(self):
        page = Achievements(self.screen(), 60, self.path)
        for mission, story in (("1", []), ("3", [6, 7]), ("8", [*range(6, 13)]),
                               ("8b", [*range(6, 14)]), ("8a", [*range(6, 13), 14])):
            with self.subTest(mission=mission):
                saves.reset_saves(GITHUB, self.path, a=True)
                saves.set_values(self.stat, {"mission": mission})
                run.count_progress(self.path, page.set_progress)
                self.assertEqual([i for i in range(6, 15) if storage.progress(self.db, i) == 1], story)

    def test_busy_base_does_not_close_the_game(self):
        canvas = self.screen()
        connect = sqlite3.connect
        lock = connect(self.db, isolation_level=None)
        self.addCleanup(lock.close)
        lock.execute("BEGIN EXCLUSIVE")

        # Ждать занятую базу по пять секунд проверке незачем
        self.enterContext(patch.object(sqlite3, "connect", lambda path, timeout: connect(path, timeout=0)))
        for choice in ("Achievements", "Titles", "Statistic"):
            with self.subTest(choice=choice):
                notify.notify.reset_mock()
                page = menu.Menu(canvas, 60, str(self.path))
                answers = iter((choice, SystemExit))

                def ask():
                    answer = next(answers)
                    if answer is SystemExit:
                        raise SystemExit
                    return answer

                page.menu = ask
                with self.assertRaises(SystemExit):  # меню спросили второй раз
                    run.main_loop(canvas, 60, self.path, page, lambda *_: page, lambda *_: None,
                                  lambda: None, lambda: None)
                self.assertEqual(notify.notify.call_args.kwargs["subtitle"], "Достижения не открылись")

    def test_statistic_counts_completed_now(self):
        storage.set_progress(self.db, 5, 1)
        page = menu.Statistic(self.screen(), 60, self.path)
        self.assertIn("Достижений выполнено: 1/30", page.rows())

    def test_retry_json_and_delete_temporary(self):
        before = time.monotonic()
        attempts = self.refuse(self.stat, failures=2)
        saves.set_values(self.stat, {"XP": 5000})
        self.assertEqual(attempts.call_count, 3)
        self.assertLess(time.monotonic() - before, 1)
        self.assertEqual(self.values()["XP"], 5000)
        self.assertFalse(list(self.path.glob("*.tmp")))

    def test_f11_even_if_config_is_busy(self):
        self.screen()
        before = self.config.read_bytes()
        self.refuse(self.config)
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F11, mod=0, scancode=0, unicode=""))
        window.get_events()
        self.assertEqual(window.screen_mode(), "fullscreen")
        self.assertEqual(self.config.read_bytes(), before)
        self.assertTrue(any(call.kwargs.get("is_award") is False for call in notify.notify.call_args_list))
        self.assertFalse(list(self.path.glob("*.tmp")))

    def test_exit_even_if_config_is_busy(self):
        self.screen()
        before = self.config.read_bytes()
        self.refuse(self.config)
        with self.assertRaises(SystemExit):
            window.terminate()
        self.assertEqual(self.config.read_bytes(), before)
        notify.notify.assert_not_called()
        self.assertFalse(list(self.path.glob("*.tmp")))

    def test_apply_keeps_edits_until_retry(self):
        page = settings.Settings(self.screen(), 60, self.path)
        page.value_volume -= 1
        attempt = page.values()
        before = self.config.read_bytes()
        with patch.object(os, "replace", side_effect=PermissionError("файл занят")):
            page.confirm()
        self.assertFalse(page.done)
        self.assertTrue(page.changed)
        self.assertEqual(page.values(), attempt)
        self.assertEqual(self.config.read_bytes(), before)
        self.assertTrue(any(call.kwargs.get("is_award") is False for call in notify.notify.call_args_list))
        page.confirm()
        self.assertFalse(page.changed)
        self.assertEqual(self.values(self.config)["volume"], attempt["volume"])

    def test_battle_end_even_if_statistic_is_busy(self):
        canvas = self.screen()
        before = self.stat.read_bytes()
        self.refuse(self.stat)
        page = Ending(canvas, 60, self.path, True, 10, 100, 2, summary=(18, 10, 3))
        self.assertTrue(page.shown)
        self.assertEqual(self.stat.read_bytes(), before)
        self.assertTrue(any(call.kwargs.get("is_award") is False for call in notify.notify.call_args_list))

    def test_settings_reset_keeps_all_files(self):
        page = settings.Settings(self.screen(), 60, self.path)
        saves.set_values(self.stat, {"XP": 5000, "games": 77})
        saves.set_values(self.config, {"volume": 30})
        storage.set_progress(self.db, 5, 1)
        page.build()
        before = self.snapshot()
        for button, target in ((page.new_game, self.db), (page.recovery_settings, self.config)):
            with self.subTest(file=target.name):
                replace = os.replace

                def fail_for_target(src, dst):
                    if Path(dst) == target:
                        raise PermissionError("сбой на подмене файла")
                    return replace(src, dst)

                target.chmod(0o444)  # Прямую распаковку старого кода Windows тоже отклоняет.
                try:
                    with patch.object(os, "replace", side_effect=fail_for_target), \
                            patch.object(settings, "restart") as restart:
                        click(page, button, button=3)
                        restart.assert_not_called()
                finally:
                    target.chmod(0o666)
                self.assertEqual(self.snapshot(), before)
        self.assertTrue(any(call.kwargs.get("is_award") is False for call in notify.notify.call_args_list))

    def test_splash_reset_rolls_back_first_file(self):
        canvas = self.screen()
        saves.set_values(self.stat, {"XP": 5000, "mission": "5"})
        saves.set_values(self.config, {"volume": 30})
        storage.set_progress(self.db, 5, 1)
        before = self.snapshot()
        page = menu.Menu(canvas, 60, self.path)
        self.refuse(self.config)
        self.config.chmod(0o444)
        try:
            self.assertFalse(page.reset_data())
        finally:
            self.config.chmod(0o666)
        self.assertEqual(self.snapshot(), before)

    def test_repair_strict_booleans_only_if_present(self):
        config = self.values(self.config)
        config.update({"vsync": "false", "smoothing": 1, "animation": False, "rumble": 0})
        saves.write_json(self.config, config)
        self.repair()
        actual = self.values(self.config)
        self.assertIs(actual["vsync"], False)
        self.assertIs(actual["smoothing"], True)
        self.assertIs(actual["animation"], False)
        self.assertIs(actual["rumble"], True)
        del actual["rumble"]
        saves.write_json(self.config, actual)
        self.repair()
        self.assertNotIn("rumble", self.values(self.config))

    def test_real_start_without_sound_driver(self):
        pygame.quit()
        with patch.dict(os.environ, {"SDL_AUDIODRIVER": "sea-battle-no-such-driver"}):
            self.game()
            self.assertIsNone(pygame.mixer.get_init())
            sound = assets.get_sound("data/sound/click.ogg")
            sound.play()
            sound.fadeout(50)
            sound.set_volume(1)

    def test_missing_and_corrupt_splash_sound(self):
        page = menu.Menu(self.screen(), 60, self.path)
        broken = self.root / "broken.wav"
        broken.write_bytes(b"not a sound")
        for path in (self.root / "missing.wav", broken):
            with self.subTest(file=path.name), patch.object(menu, "now", side_effect=(0, 5000, 10000)):
                page.sound_screensaver = str(path)
                self.assertIsInstance(page.screensaver(), pygame.Surface)


if __name__ == "__main__":
    unittest.main()
