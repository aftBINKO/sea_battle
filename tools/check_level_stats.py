"""Опыт на экране завершения и статистика по сложностям."""
import os
import unittest
from functools import partial

from harness import click_events, resize, start

import pygame

from data.python import draw, storage
from data.python.achievements import Achievements, on_recount
from data.python.menu import Statistic
from data.python.play import GameOver
from data.python.saves import format_xp, get_values, package, repair_saves, set_values
from run import count_progress


class Ending(GameOver):
    def menu(self):
        # Оставляем настоящий экран открытым, чтобы самим отмерять время и ввод.
        self.build()


class LevelAndStats(unittest.TestCase):
    def setUp(self):
        self.path, self.canvas = start()
        self.save = os.path.join(self.path, "statistic.json")
        self.addCleanup(draw.set_motion, draw.moving())
        self.addCleanup(on_recount, None)
        draw.set_motion(True)
        on_recount(None)

    def finish(self, before, xp, win=True, difficulty=3, mission=None):
        set_values(self.save, {"XP": before})
        return Ending(self.canvas, 60, self.path, win, 14, xp, difficulty,
                      mission=mission, summary=(34, 14, 6))

    def labels(self, page):
        level, progress, _fraction = page.level_progress()
        return [rect for _, rect in page.level_texts(level, progress)]

    def statistic(self):
        page = Statistic(self.canvas, 60, self.path)
        page.build()
        return page

    def test_one_level(self):
        page = self.finish(90, 50)
        self.assertEqual(page.level_progress(), (0, "90/100 XP", 0.9))
        self.assertEqual(len(self.labels(page)), 2, "о новом уровне сказали раньше времени")
        page.move_lit(640)
        self.assertEqual(page.level_progress(), (0, "100/100 XP", 1))
        page.paint()
        self.assertEqual(self.canvas.get_at((page.xp_bar.right - 8, page.xp_bar.centery))[:3],
                         draw.HIGHLIGHT, "полоса должна быть полной перед переходом")
        page.move_lit(60)
        self.assertEqual(page.level_progress(), (1, "0/200 XP", 0))
        self.assertEqual(len(self.labels(page)), 3, "о новом уровне не сказали")
        page.move_lit(800)
        self.assertEqual(page.level_progress(), (1, "40/200 XP", 0.2))

    def test_several_levels(self):
        page = self.finish(90, 560)
        levels = []
        for _ in range(150):
            level, _text, _fraction = page.level_progress()
            if not levels or level != levels[-1]:
                levels.append(level)
            page.move_lit(10)
        self.assertEqual(levels, [0, 1, 2, 3])
        self.assertEqual(page.level_progress(), (3, "50/400 XP", 0.125))

    def test_level_cap(self):
        page = self.finish(504990, 60)
        self.assertEqual(page.level_progress()[0], 99)
        page.move_lit(1500)
        self.assertEqual(page.level_progress(), (100, "50 XP", 1))
        self.assertEqual(format_xp(self.save), ("100 LVL\n50 XP", 100, 50, 10000))
        already = self.finish(505050, 10)
        already.move_lit(1500)
        self.assertEqual(len(self.labels(already)), 2)
        self.assertEqual(already.level_progress(), (100, "60 XP", 1))

    def test_loss_without_xp(self):
        page = self.finish(125, 0, win=False)
        self.assertEqual(len(self.labels(page)), 2)
        self.assertEqual(page.level_progress(), (1, "25/200 XP", 0.125))
        page.paint()
        # Пустой конец полосы виден: тёмное внутри, светлая рамка снаружи
        middle, right = page.xp_bar.centery, page.xp_bar.right
        inside, edge = (sum(self.canvas.get_at((x, middle))[:3]) for x in (right - 8, right))
        self.assertGreater(edge - inside, 300, "у полосы не видно конца")
        page.move_lit(200)
        self.assertEqual(page.level_progress(), (1, "25/200 XP", 0.125))

    def test_xp_from_achievements(self):
        achievements = Achievements(self.canvas, 60, self.path)
        on_recount(partial(count_progress, self.path, achievements.set_progress))
        page = self.finish(95, 10)
        self.assertEqual(storage.progress(achievements.path_achievements, 15), 1)
        self.assertGreater(get_values(self.save, "XP")[0], 105)
        self.assertEqual(page.level_progress(), (0, "95/100 XP", 0.95))

        text, level, xp, required = format_xp(self.save)
        page.move_lit(1500)
        self.assertEqual(page.level_progress(), (level, text.splitlines()[1], xp / required))

    def test_motion_off(self):
        draw.set_motion(False)
        page = self.finish(90, 50)
        self.assertEqual(page.level_progress(), (1, "40/200 XP", 0.2))
        draw.set_motion(True)
        page = self.finish(90, 50)
        draw.set_motion(False)
        page.move_lit(1)
        self.assertEqual(page.level_progress(), (1, "40/200 XP", 0.2))

    def test_frame_rate(self):
        def progress(fps):
            page = self.finish(90, 560)
            elapsed = 0
            samples = []
            for frame in range(1, fps * 3 // 2 + 1):
                now = round(frame * 1000 / fps)
                page.move_lit(now - elapsed)
                elapsed = now
                if frame % (fps // 10) == 0:
                    samples.append(page.level_progress())
            return samples

        slow, fast = progress(30), progress(120)
        self.assertEqual(slow, fast)
        self.assertNotEqual(slow[0], slow[-1])
        self.assertEqual(slow[-1], (3, "50/400 XP", 0.125))

    def test_buttons_during_progress(self):
        page = self.finish(90, 50)
        page.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        self.assertTrue(page.done)
        self.assertEqual(page.outcome, "again")

    def test_legacy_save(self):
        names = ("statistic.json",)
        set_values(self.save, {"victories": 18})
        self.assertEqual(repair_saves(self.path, package(), names), ([], False))
        page = self.statistic()
        self.assertIn("Побед: 18", page.rows())
        self.assertEqual([result for _name, result, _colour in page.difficulty_rows()], ["—"] * 5)

    def test_count_bot_win(self):
        set_values(self.save, {"level_games": {"3": 14}, "level_victories": {"3": 11}})
        self.finish(0, 0)
        page = self.statistic()
        self.assertEqual(get_values(self.save, "level_games", "level_victories"),
                         [{"3": 15}, {"3": 12}])
        self.assertEqual(page.difficulty_rows()[2],
                         ("Нормальный: ", "побед 12 из 15 (80%)", (255, 255, 0)))
        self.assertEqual(len(page.difficulty_rows()), 5)
        self.assertEqual(page.difficulty_rows()[0][0], "Самый лёгкий: ")

    def test_count_story_loss(self):
        self.finish(0, 0, win=False, difficulty=4, mission="2")
        self.assertEqual(get_values(self.save, "level_games", "level_victories"),
                         [{"4": 1}, {}])
        self.assertEqual(self.statistic().difficulty_rows()[3][1], "побед 0 из 1 (0%)")

    def test_ignore_loot(self):
        self.finish(0, 100, win=None, difficulty=3)
        data = get_values(self.save, a=True, d=True)
        self.assertEqual(data["games"], 1)
        self.assertEqual(data.get("level_games", {}), {})
        self.assertEqual(data.get("level_victories", {}), {})

    def test_tab_keyboard(self):
        page = self.statistic()
        self.assertEqual(page.tab, 0)
        page.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB, mod=0))
        self.assertEqual(page.tab, 1)
        page.handle(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB, mod=pygame.KMOD_SHIFT))
        self.assertEqual(page.tab, 0)
        self.assertIn(("Tab, Shift+Tab", "сменить вкладку"), page.key_help())

    def test_tab_mouse(self):
        page = self.statistic()
        press, release = click_events(page.tabs[1])
        page.handle(press)
        self.assertEqual(page.tab, 0)
        page.handle(release)
        self.assertEqual(page.tab, 1)

    def test_layout(self):
        set_values(self.save, {"level_games": {"3": 15}, "level_victories": {"3": 12}})
        for width, height in ((1024, 768), (1280, 720), (1920, 1080), (2560, 1080), (2560, 1440)):
            with self.subTest(size=(width, height)):
                resize(width, height)
                page = self.finish(90, 50)
                page.move_lit(1500)  # к концу надписей больше всего
                labels = self.labels(page)
                content = [*(rect for _, rect in page.texts), *labels, page.xp_bar]
                buttons = [button.rect for button in page.row()]
                self.assertTrue(all(page.panel.contains(rect) for rect in content + buttons))
                self.assertLess(page.texts[-1][1].bottom, labels[0].top)
                self.assertLess(max(rect.bottom for rect in content),
                                min(rect.top for rect in buttons))

                stats = self.statistic()
                self.assertTrue(all(stats.panel.contains(tab) for tab in stats.tabs))
                for lines in stats.lines:
                    self.assertLess(max(tab.bottom for tab in stats.tabs), lines[0][1].top)
                    self.assertTrue(all(stats.panel.contains(rect) for _, rect in lines))


if __name__ == "__main__":
    unittest.main()

