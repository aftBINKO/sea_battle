"""Решающие выстрелы, закрытие окна, ввод и пересборка флота."""
import os
import unittest
from unittest.mock import patch

from harness import Done, Quit, Ticking, resize, start

import pygame as pg

from data.python import custom_map, notify, play, saves, screen, storage, window
from data.python.achievements import Achievements, on_recount
from data.python.saves import get_values
from run import count_progress


def post(kind, **fields):
    pg.event.post(pg.event.Event(kind, **fields))


def key(code, kind=pg.KEYDOWN):
    post(kind, key=code, mod=0, scancode=0, unicode="")


def mouse(kind, pos, button=1):
    origin, sample = window.to_canvas((0, 0)), window.to_canvas((1000, 500))
    x, y = pos
    point = (round((x - origin[0]) * 1000 / (sample[0] - origin[0])),
             round((y - origin[1]) * 500 / (sample[1] - origin[1])))
    if kind == pg.MOUSEMOTION:
        post(kind, pos=point, rel=(1, 1), buttons=(0, 0, 0))
    else:
        post(kind, pos=point, button=button)


def quit_window():
    raise Quit


class Ready:
    left = False

    def __init__(self, *_args):
        pass

    def result(self):
        return play.Bot(3, []).result()


class BattleAudit(unittest.TestCase):
    def setUp(self):
        self.path, self.canvas = start({"mission": "8"})
        self.stat = os.path.join(self.path, "statistic.json")
        self.before = self.stats()
        self.now = 1000
        self.game = self.arrangement = self.ending = None
        self.recounts = []
        resize(1366)
        window.close_help()
        pg.event.clear()

        class Clock(Ticking):
            def tick(clock, fps=0):
                self.now += clock.passed
                return clock.passed

        class Battle(play.PlayWithBot):
            def menu(page):
                self.game = page
                return super().menu()

        class Ending(play.GameOver):
            def menu(page):
                self.ending = page
                return super().menu()

        class Arrangement(custom_map.Customization):
            def menu(page):
                self.arrangement = page
                return super().menu()

        self.Battle, self.Arrangement = Battle, Arrangement
        self.enterContext(patch.object(pg.time, "Clock", Clock))
        self.enterContext(patch.object(pg.time, "get_ticks", lambda: self.now))
        self.enterContext(patch.object(play, "Customization", Ready))
        self.enterContext(patch.object(play, "GameOver", Ending))
        self.enterContext(patch.object(screen, "terminate", quit_window))
        self.enterContext(patch.object(screen, "mouse_spot", lambda: (5, 5)))
        self.addCleanup(window.close_help)
        self.addCleanup(on_recount, None)

    def stats(self):
        return get_values(self.stat, a=True, d=True)

    def feed(self, frames):
        def events():
            try:
                next(frames)
            except StopIteration:
                raise Done from None
            return window.get_events()

        self.enterContext(patch.object(screen, "get_events", events))

    def battle(self, frames, xp=300, mission=None):
        self.feed(frames)
        return self.Battle(self.canvas, 60, self.path, xp, 2, True, mission=mission)

    def mission(self, frames, page):
        self.feed(frames)
        return page.menu()

    def place(self, frames):
        self.feed(frames)
        return self.Arrangement(self.canvas, 60, self.path, True)

    def shoot(self, cell):
        mouse(pg.MOUSEBUTTONDOWN, self.game.layout_bot.cell_rect(*cell).center)

    def leave_last_deck(self, player_wins):
        state = self.game.battle
        if player_wins:
            fleet, opened = state.ship_cells_bot, state.open_cell_player
            state.hits_by_player = 19
        else:
            fleet, opened = state.ship_cells_player, state.open_cell_bot
            state.hits_by_bot = 19

        keep = tuple(fleet[0][-1])
        opened.extend(tuple(cell) for ship in fleet for cell in ship if tuple(cell) != keep)
        del fleet[1:]
        return keep

    def test_b1_stop_marking_when_aim_disappears(self):
        self.enterContext(patch.object(play, "key_held", lambda code: code == play.MARK_KEY))

        def frames():
            yield
            key(pg.K_RIGHT)
            yield
            key(pg.K_RIGHT, pg.KEYUP)
            key(play.MARK_KEY)
            yield
            self.assertIsNotNone(self.game.key_marking, "протяжка не началась")
            mouse(pg.MOUSEMOTION, (20, 700))
            yield
            self.assertIsNone(self.game.aim)
            self.assertIsNone(self.game.key_marking, "протяжка не кончилась с уходом прицела")
            key(pg.K_TAB)
            yield
            self.assertIsNone(self.game.key_marking, "протяжка пережила уход прицела")

        with self.assertRaises(Done):
            self.battle(frames())

    def test_b1_mouse_release_reaches_battle_under_help(self):
        def frames():
            yield
            point = self.game.layout_bot.cell_rect(5, 5).center
            mouse(pg.MOUSEBUTTONDOWN, point, play.MARK_BUTTON)
            yield
            self.assertIsNotNone(self.game.mouse_marking)
            key(pg.K_F1)
            mouse(pg.MOUSEBUTTONUP, point, play.MARK_BUTTON)
            yield
            self.assertTrue(window.help_shown())
            self.assertIsNone(self.game.mouse_marking, "подсказка проглотила отпускание")

        with self.assertRaises(Done):
            self.battle(frames())

    def closing_battle(self, outcome, open_ending=False, same_frame=False):
        achievements = Achievements(self.canvas, 60, self.path)

        def recount(trophy):
            self.recounts.append(self.stats())
            count_progress(self.path, achievements.set_progress, trophy)

        on_recount(recount)
        win = outcome in ("win", "story")
        farm = outcome == "farm"
        unresolved = outcome == "unfinished"
        xp = "Farm" if farm else 300
        mission = "8" if outcome == "story" else None

        def frames():
            yield
            if unresolved:
                post(pg.QUIT)
                yield
                return

            keep = self.leave_last_deck(win)
            if win:
                self.shoot(keep)
            else:
                self.game.battle.hits_by_player = 7
                self.game.battle.turn = 1
                self.enterContext(patch.object(self.game.bot, "shoot", return_value=keep))

            if same_frame:
                # Закрытие пришло с решающим кликом в одной порции событий.
                post(pg.QUIT)
                yield
                return

            yield
            if not win:
                for _ in range(60):
                    if self.game.battle.hits_by_bot == 20:
                        break
                    yield
                self.assertEqual(self.game.battle.hits_by_bot, 20, "бот не попал в последнюю палубу")

            if open_ending:
                for _ in range(180):
                    if self.ending is not None:
                        break
                    yield
                self.assertIsNotNone(self.ending, "экран итога не открылся после паузы")
            else:
                self.assertIsNone(self.ending, "пропущена пауза перед итогом")

            post(pg.QUIT)
            yield

        with self.assertRaises(Quit):
            self.battle(frames(), xp, mission)

        if unresolved:
            self.assertEqual(self.stats(), self.before)
            self.assertEqual(self.recounts, [])
            return

        self.assertEqual(self.stats()["games"], self.before["games"] + 1,
                         "итог доигранной партии должен записаться один раз")
        self.assertEqual(len(self.recounts), 1, "достижения пересчитываются ровно один раз")
        self.assertEqual(storage.progress(achievements.path_achievements, 15), 1)
        if not farm:
            self.assertEqual(storage.progress(achievements.path_achievements, 20 if win else 25), 1)
        result = self.recounts[0]
        self.assertEqual(result["mission"], "8a" if mission else "8")
        if mission:
            self.assertEqual(storage.progress(achievements.path_achievements, 14), 1)
        self.assertEqual(result["victories"], self.before["victories"] + int(win))
        self.assertEqual(result["defeats"], self.before["defeats"] + int(not win and not farm))
        reward = 300 if win else 70 if farm else 0
        self.assertEqual(result["XP"], self.before["XP"] + reward)
        self.assertEqual(result["shots"], int(win))
        self.assertEqual(result["hits"], 20 if win else 7)

    def test_b2_win_during_pause(self):
        self.closing_battle("win")

    def test_b2_loss_during_pause(self):
        self.closing_battle("loss")

    def test_b2_farm_during_loss_pause(self):
        self.closing_battle("farm")

    def test_b2_story_during_pause(self):
        self.closing_battle("story")

    def test_b2_story_on_same_frame(self):
        self.closing_battle("story", same_frame=True)

    def test_b2_close_from_result_screen(self):
        self.closing_battle("win", open_ending=True)

    def test_b2_close_unfinished(self):
        self.closing_battle("unfinished")

    def test_b5_ignore_extra_shot(self):
        def frames():
            yield
            keep = self.leave_last_deck(True)
            state = self.game.battle
            # Подальше от всего корабля, а не от одной палубы: потопив его,
            # игра сама открывает клетки вокруг, и это не лишний выстрел
            free = next((x, y) for y in range(10) for x in range(10)
                        if not self.game.board_bot[y][x]
                        and all(max(abs(x - deck[0]), abs(y - deck[1])) > 1
                                for deck in state.ship_cells_bot[0]))
            self.shoot(keep)
            self.shoot(free)
            yield
            self.assertEqual(state.hits_by_player, 20)
            self.assertNotIn(free, state.open_cell_player, "дошёл выстрел после победы")
            self.assertEqual(self.game.shots, 1, "лишний выстрел попал в счёт")

        with self.assertRaises(Done):
            self.battle(frames())

    def test_b5_second_escape_cannot_leave_victory(self):
        def frames():
            yield
            keep = self.leave_last_deck(True)
            key(pg.K_ESCAPE)
            yield
            self.assertGreater(self.game.quitting, 0)
            self.shoot(keep)
            key(pg.K_ESCAPE)
            yield
            self.assertEqual(self.game.battle.hits_by_player, 20)
            self.assertIsNotNone(self.game.over_at)

        with self.assertRaises(Done, msg="второй Esc увёл из выигранного боя"):
            self.battle(frames())

    def test_b5_bot_starts_pause_at_last_hit(self):
        def frames():
            yield
            keep = self.leave_last_deck(False)
            self.game.battle.turn = 1
            self.enterContext(patch.object(self.game.bot, "shoot", return_value=keep))
            for _ in range(60):
                tick = self.now
                yield
                if self.game.battle.hits_by_bot == 20:
                    break
            self.assertEqual(self.game.battle.hits_by_bot, 20)
            self.assertEqual(self.game.over_at, tick, "ход бота не начал паузу в момент попадания")

        with self.assertRaises(Done):
            self.battle(frames())

    def test_b3_story_does_not_repeat_key_from_previous_visit(self):
        page = play.Play(self.canvas, 60, self.path)

        def first_visit():
            yield
            key(pg.K_LEFT)
            yield
            for _ in range(12):
                yield
            spot = page.play.rect.center
            mouse(pg.MOUSEMOTION, spot)
            mouse(pg.MOUSEBUTTONDOWN, spot)
            mouse(pg.MOUSEBUTTONUP, spot)
            yield

        self.mission(first_visit(), page)
        self.assertEqual(page.held.key, pg.K_LEFT, "стрелка не осталась зажатой")
        self.assertGreater(page.held_for, 0)
        key(pg.K_LEFT, pg.KEYUP)
        window.get_events()  # отпускание разобрал другой экран, пока задание было закрыто

        # Стик тоже может накопить дробный шаг к моменту выхода с экрана.
        page.stick_rest = 0.75
        entry = []

        def second_visit():
            entry.append((page.held, page.held_for, page.stick_rest))
            yield
            for _ in range(60):
                yield
            key(pg.K_RETURN)
            yield

        self.mission(second_visit(), page)
        self.assertEqual(self.stats()["mission"], "8", "зажатая стрелка увела к сдаче")
        self.assertEqual(entry, [(None, 0, None)], "состояние повтора пережило повторный вход")

    def test_b4_surrender_release_behind_help(self):
        page = play.Play(self.canvas, 60, self.path)

        def frames():
            yield
            spot = page.surrender.rect.center
            mouse(pg.MOUSEBUTTONDOWN, spot)
            yield
            self.assertIs(page.armed, page.surrender)
            key(pg.K_F1)
            mouse(pg.MOUSEBUTTONUP, spot)
            yield
            self.assertTrue(window.help_shown())

        with self.assertRaises(Done, msg="отпускание за подсказкой нажало «Сдаться»"):
            self.mission(frames(), page)
        self.assertEqual(self.stats()["mission"], "8")

    def test_b4_help_opens_and_closes_in_same_frame(self):
        page = play.Play(self.canvas, 60, self.path)

        def frames():
            yield
            spot = page.surrender.rect.center
            mouse(pg.MOUSEBUTTONDOWN, spot)
            key(pg.K_F1)
            key(pg.K_F1)
            mouse(pg.MOUSEBUTTONUP, spot)
            yield
            self.assertFalse(window.help_shown())

        with self.assertRaises(Done, msg="подсказка открылась между нажатием и отпусканием"):
            self.mission(frames(), page)
        self.assertEqual(self.stats()["mission"], "8")

    def test_b6_backspace_after_resize(self):
        def frames():
            yield
            page = self.arrangement
            for length, cell in ((1, (0, 0)), (4, (3, 7))):
                ship = next(one for one in page.placement.ship_group
                            if one.length == length and not one.installed_map)
                mouse(pg.MOUSEMOTION, ship.rect.center)
                yield
                mouse(pg.MOUSEBUTTONDOWN, ship.rect.center)
                yield
                target = page.layout.cell_rect(*cell).center
                mouse(pg.MOUSEMOTION, target)
                yield
                mouse(pg.MOUSEBUTTONUP, target)
                yield

            self.assertEqual([len(cells) for cells in page.placement.placed_cells], [1, 4])
            resize(1024)
            yield
            key(pg.K_BACKSPACE)
            yield
            self.assertEqual(page.keyed.length, 4, "Backspace поднял не последний корабль")
            self.assertEqual(page.placement.placed_cells, [[(0, 0)]])

        with self.assertRaises(Done):
            self.place(frames())

    def test_b7_extra_enter_keeps_just_placed_ship_after_resize(self):
        def frames():
            yield
            page = self.arrangement
            key(pg.K_RETURN)
            yield
            key(pg.K_RETURN)
            yield
            placed = page.placement.placed_cells[:]
            self.assertEqual(len(placed), 1)
            held = page.keyed.length, page.key_cell, page.key_flip
            resize(1024)
            yield
            key(pg.K_RETURN)
            yield
            self.assertEqual(page.placement.placed_cells, placed, "лишний Enter снял корабль")
            self.assertEqual((page.keyed.length, page.key_cell, page.key_flip), held)

        with self.assertRaises(Done):
            self.place(frames())

    def test_modifier_keeps_picked_ship(self):
        # Shift приходит отдельным нажатием, раньше стрелки или Enter
        def frames():
            yield
            page = self.arrangement
            for modifier in window.MODIFIER_KEYS:
                key(pg.K_r)
                yield
                key(pg.K_SPACE)
                yield
                key(pg.K_RIGHT)
                yield
                picked = page.picked
                self.assertIsNotNone(picked)
                key(modifier)
                key(modifier, pg.KEYUP)
                yield
                self.assertIs(page.picked, picked, "модификатор погасил рамку")
                key(pg.K_RETURN)
                yield
                self.assertEqual(page.placement.placed_count, 9, "Enter не поднял корабль")
                key(pg.K_RETURN)
                yield

        with self.assertRaises(Done, msg="после модификатора Enter увёл в бой"):
            self.place(frames())

    def test_refused_fleet_memory_does_not_stop_battle(self):
        self.enterContext(patch.object(notify, "notify"))
        self.enterContext(patch.object(saves, "write_json", side_effect=PermissionError("файл занят")))

        def frames():
            yield
            key(pg.K_SPACE)
            yield
            key(pg.K_RETURN)
            yield
            self.fail("с готовым флотом в бой не пустили")

        page = self.place(frames())
        self.assertEqual(page.placement.placed_count, 10)
        self.assertIs(notify.notify.call_args.kwargs["is_award"], False)

    def test_refused_surrender_stays_on_mission(self):
        self.enterContext(patch.object(notify, "notify"))
        page = play.Play(self.canvas, 60, self.path)
        write = saves.write_json

        def surrender():
            spot = page.surrender.rect.center
            mouse(pg.MOUSEBUTTONDOWN, spot)
            mouse(pg.MOUSEBUTTONUP, spot)

        def frames():
            yield
            with patch.object(saves, "write_json", side_effect=PermissionError("файл занят")):
                surrender()
                yield
            self.assertEqual(self.stats()["mission"], "8")
            notify.notify.assert_called_once()
            self.assertIs(saves.write_json, write)
            surrender()
            yield

        self.assertEqual(self.mission(frames(), page), "replay", "отказ записи закрыл задание")
        self.assertEqual(self.stats()["mission"], "8b")

    def test_b7_picked_ship_keeps_frame_after_resize(self):
        def frames():
            yield
            page = self.arrangement
            key(pg.K_SPACE)
            yield
            self.assertEqual(page.placement.placed_count, 10)
            key(pg.K_RIGHT)
            yield
            picked = page.picked
            self.assertIsNotNone(picked)
            cells = picked.cells[:]
            resize(1024)
            yield
            self.assertIsNotNone(page.picked, "пересборка потеряла рамку выбора")
            self.assertIsNot(page.picked, picked)
            self.assertEqual(page.picked.cells, cells)
            key(pg.K_RETURN)
            yield
            self.assertEqual(page.placement.placed_count, 9)
            self.assertEqual(page.key_cell, min(cells), "Enter поднял другой корабль")

        with self.assertRaises(Done):
            self.place(frames())


if __name__ == "__main__":
    unittest.main()
