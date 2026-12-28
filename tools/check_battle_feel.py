"""Боевые отметки, подсказки, награды и итог на холсте без окна."""
import os
import random
import sys
from unittest.mock import patch

from harness import Done, make_menu, resize, start

import pygame

import run
from data.python import draw, menu, play, window
from data.python.saves import get_values, set_values


VIEWS = ((1024, 768), (1280, 720), (1920, 1080), (2560, 1080), (2560, 1440))
path, canvas = start({"mission": "5", "title": "1"})
config = os.path.join(path, "config.json")
statistic = os.path.join(path, "statistic.json")


class Placement:
    left = False

    def __init__(self, _screen, _fps, _path, _theme):
        pass

    def result(self):
        return play.Bot(3, []).result()


class Battle(play.PlayWithBot):
    def menu(self):
        self.build()

    def release(self):
        # Продолжаем вести экран сами после конструктора.
        pass


class Over(play.GameOver):
    def menu(self):
        self.build()
        self.outcome = None


def battle(day, xp=600, difficulty=3, mission=None):
    random.seed(1812)
    with patch.object(play, "Customization", Placement):
        return Battle(canvas, 200, path, xp, difficulty, day, mission=mission)


def shot(game, cell):
    game.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1,
                                   pos=game.layout_bot.cell_rect(*cell).center))


def empty(board, excluded=()):
    return next((x, y) for y, row in enumerate(board)
                for x, deck in enumerate(row) if not deck and (x, y) not in excluded)


def pixels(surface):
    return pygame.image.tobytes(surface, "RGB")


def miss_check():
    draw.set_motion(False)
    for day in (True, False):
        resize(1024, 768)
        game = battle(day)
        state = game.battle
        own, enemy = empty(game.board), empty(game.board_bot)
        shot(game, enemy)
        state.open_cell_bot.append(own)
        game.all_sprites_1.update(game.board, own, play.BOT_SHOT)
        # Отдельно проверяем обе волны вокруг потопленного: у них свой способ
        # оказаться на поле и свой список, который переживает пересборку.
        around_own = empty(game.board, (own,))
        around_enemy = empty(game.board_bot, (enemy,))
        game.all_sprites_1.update(game.board, [(around_own, 0)], play.AROUND_OWN)
        game.all_sprites_2.update(game.board_bot, [(around_enemy, 0)], play.AROUND_ENEMY)

        for width, height in VIEWS:
            if (width, height) != VIEWS[0]:
                resize(width, height)
                game.size = window.design_size()
                game.place_close()
                game.relayout()

            seen = []
            for group, positions in ((game.all_sprites_1, (own, around_own)),
                                     (game.all_sprites_2, (enemy, around_enemy))):
                for cell in group:
                    if cell.pos not in positions:
                        continue
                    seen.append(cell.image)
                    # Дневной штрих темнее белого, ночной светлее чёрного.
                    # Рисунок должен отличаться от сплошной серой подсветки.
                    values = pixels(cell.image)[::3]
                    legacy = pygame.transform.scale(draw.load_image("nepopal.png"), cell.image.get_size())
                    original = pixels(legacy)[::3]
                    base = cell.color[0]
                    strength = sum(abs(v - base) for v in values)
                    old_strength = sum(abs(v - base) for v in original)
                    assert 0.25 * old_strength <= strength <= 0.5 * old_strength, (
                        f"штриховка {day=} {width}x{height}: {strength / old_strength:.2f} от прежней")
                    assert 45 <= max(values) - min(values) <= 120, "нет тихой штриховки"
                    assert all(value > 128 if day else value < 128 for value in values), (
                        "промах сливается с наведением")
            assert len(seen) == 4 and all(image is seen[0] for image in seen), (
                "четыре пути отметки промаха расходятся")

        pos = empty(game.board_bot, state.open_cell_player)
        cell = game.layout_bot.cell_rect(*pos)
        game.marks.add(pos)
        game.paint()
        assert tuple(canvas.get_at(cell.center)[:3]) == game.t[1], "пометка слилась с фоном"
        game.marks.clear()
        game.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=cell.center))
        game.paint()
        assert tuple(canvas.get_at(cell.center)[:3]) == draw.CELL_POINTED, (
            "промах изменил подсветку указателя")
        play.PlayWithBot.release(game)


def feedback_check():
    draw.set_motion(False)
    names = ("однопалубный", "двухпалубный", "трёхпалубный", "четырёхпалубный")
    for day in (True, False):
        resize(1024, 768)
        game = battle(day, mission="5")
        state = game.battle
        own_deck = state.ship_cells_player[0][0]
        state.turn = 1

        def bot_shot(open_cells):
            open_cells.append(own_deck)
            return own_deck

        game.bot.shoot = bot_shot
        game.last_turn = state.turn
        game.last_shot = -10000
        game.bot_turn()
        assert state.hits_by_bot == 1 and game.shot_picture is None, "строка о выстреле бота"
        state.turn = 0

        streak = 0
        for length in (4, 3, 2, 1):
            ship = next(ship for ship in state.ship_cells_bot if len(ship) == length)
            for i, cell in enumerate(ship):
                shot(game, cell)
                expected = "Ранен!" if i < length - 1 else f"Потоплен {names[length - 1]}!"
                streak += 1
                if streak >= 3:
                    expected += f" Серия: {streak}"
                assert game.shot_text == expected, f"{expected!r}, показано {game.shot_text!r}"
                assert game.shot_picture is not None

        # Снимаем геометрию по самой длинной строке, включая сохранение
        # состояния на настоящих пересборках экрана.
        game.streak = 12
        game.report_shot(True, 4)
        game.move_lit(400)
        for width, height in VIEWS:
            resize(width, height)
            game.size = window.design_size()
            game.place_close()
            game.build()
            expected = "Потоплен четырёхпалубный! Серия: 12"
            assert game.shot_text == expected and game.shot_elapsed == 400, (
                "растягивание сбросило строку или её время")
            assert game.shot_picture is not None
            layout = game.layout_bot
            label = game.font.render("0", True, game.t[1]).get_rect(
                centery=layout.y - layout.label // 2)
            title = game.title_font.render("Противник", True, game.t[1]).get_rect(
                centery=game.title_height // 2)
            rect = game.shot_picture.get_rect(center=game.shot_center)
            assert rect.centerx == layout.rect.centerx and rect.width <= layout.rect.width, (
                f"строка не по центру поля на {width}x{height}")
            assert title.bottom < rect.top < rect.bottom < label.top, (
                f"на {width}x{height} строка задела имя или номера: {title}, {rect}, {label}")
            assert not rect.colliderect(game.close_button.rect), f"на {width}x{height} задет крестик"
            assert game.shot_font is play.get_font(game.font_2, game.shot_font_size), (
                "строка набрана не игровым шрифтом")
            assert rect.height >= 14, f"строка слишком мелкая на {width}x{height}"
            canvas.fill(game.t[0])
            game.map_draw()
            region = canvas.subsurface(rect)
            assert pixels(region) != bytes(game.t[0]) * (rect.width * rect.height), (
                "строка не отрисовалась")

        shot(game, empty(game.board_bot, state.open_cell_player))
        assert not game.shot_text and game.shot_picture is None, "промах оставил прежнюю строку"
        assert game.streak == 0 and state.turn % 2 == 1, "промах не передал ход"
        play.PlayWithBot.release(game)

    game = battle(True)
    cell = next(ship[0] for ship in game.battle.ship_cells_bot if len(ship) > 1)
    shot(game, cell)
    assert game.shot_opacity.at == 1, "без анимаций строка не появилась сразу"
    game.move_lit(1450)
    assert game.shot_opacity.at == 1 and game.shot_picture is not None, (
        "без анимаций строка погасла плавно или раньше времени")
    game.move_lit(150)
    assert game.shot_picture is None, "без анимаций строка не исчезла"

    draw.set_motion(True)
    by_rate = {}
    for rate in (30, 120):
        game.report_shot(True, 0)
        passed = 0
        fades = []
        for mark in (1100, 1300, 1480, 1600):
            while passed < mark:
                frame = min(1000 / rate, mark - passed)
                game.move_lit(frame)
                passed += frame
            fades.append(round(game.shot_opacity.at, 4))
        by_rate[rate] = fades
    assert by_rate[30] == by_rate[120], f"затухание зависит от кадров: {by_rate}"
    full, first, last, gone = by_rate[30]
    assert full == 1 and 0 < last < first < full and gone == 0, f"неверное затухание: {by_rate}"
    play.PlayWithBot.release(game)


def award_mode(available, day, difficulty):
    before = get_values(statistic, "XP")[0]

    def finish(screen, fps, path, xp, level, theme, **options):
        game = battle(day, xp, level)
        game.battle.hits_by_player = 14 if available == "Farm" else 20
        game.battle.hits_by_bot = 20 if available == "Farm" else 13
        game.skipped = True
        game.bot_turn()
        assert game.finished and game.done and game.difficulty == difficulty
        expected = ("Подбито 14 из 20 палуб" if available == "Farm"
                    else "Уцелело 7 из 20 ваших палуб")
        assert game.outcome.decks_text() == expected, (
            f"бой передал неверный итог: {game.outcome.decks_text()!r}")
        play.PlayWithBot.release(game)
        return game

    first = make_menu(canvas, 200, path)
    # Настоящий цикл выдаёт награду режиму, настоящий bot_turn завершает бой,
    # а настоящий конструктор результата пишет XP в сохранение.
    with patch.object(run, "PlayWithBot", finish), patch.object(play, "GameOver", Over), \
            patch.object(run, "Settings"), patch.object(run, "Achievements"), \
            patch.object(menu.Menu, "menu", side_effect=Done), patch.object(play, "recount"):
        try:
            run.main_loop(canvas, 200, path, first, lambda *_: first,
                          lambda *_: None, lambda: None, lambda: "Игрок", start=available)
        except Done:
            pass

    return get_values(statistic, "XP")[0] - before


def rewards_check():
    modes = ("Play_With_Bot", "Farm")
    levels = ("easiest", "easy", "normal", "hard", "impossible")
    names = ("Самый лёгкий", "Лёгкий", "Нормальный", "Сложный", "Невозможный")
    rewards = ((150, 300, 600, 1200, 10000), (5, 10, 20, 40, 500))
    draw.set_motion(False)
    for level, name, index in zip(levels, names, range(1, 6)):
        set_values(config, {"difficulty": level, "theme": "day"})
        page = make_menu(canvas, 200, path)
        with patch.object(menu, "blit_text") as blit:
            page.build()
        for mode, amounts, unit in zip(modes, rewards, ("за победу", "за попадание")):
            amount = amounts[index - 1]
            lines = [call.args[2] for call in blit.call_args_list
                     if call.args[0] is page.mode_rewards[mode]]
            assert lines == [name, f" — {amount} XP {unit}"], f"{level} {mode}: {lines}"
            assert award_mode(mode, True, index) == amount * (14 if mode == "Farm" else 1), (
                f"{level} {mode}: начислено не то, что в меню")

    for theme in ("day", "night"):
        set_values(config, {"difficulty": "normal", "theme": theme, "last_mode": "Play"})
        for width, height in VIEWS:
            resize(width, height)
            page = make_menu(canvas, 200, path)
            draw.set_motion(False)
            page.build()
            canvas.fill((0, 0, 0))
            view = canvas.subsurface((0, 0, *page.size))
            page.paint_reward()
            assert not any(pixels(view)), "под кнопкой «Играть» появилась награда"

            draw.set_motion(True)
            for index, mode in enumerate(modes, start=1):
                line = page.mode_rewards[mode]
                page.jump(index)
                page.move_lit(70)
                page.paint_reward()
                assert 0 < line.get_alpha() < 255, "награда не проявляется вместе с каруселью"
                page.move_lit(800)
                page.move_lit(0)
                canvas.fill((0, 0, 0))
                page.paint_reward()
                rect = pygame.mask.from_threshold(view, (0, 0, 0), (1, 1, 1, 255))
                rect.invert()
                visible = rect.get_bounding_rects()
                assert visible and line.get_alpha() == 255, "награда не показана"
                top = min(box.top for box in visible)
                bottom = max(box.bottom for box in visible)
                left = min(box.left for box in visible)
                right = max(box.right for box in visible)
                assert top >= page.hint_spot[1] + 25 and bottom < height - 25, (
                    f"на {width}x{height} награда задела подсказку или offline")
                assert abs((left + right) / 2 - page.frame.centerx) <= 4, "награда не в центре"
                assert right < page.title_sprite.rect.left or bottom < page.title_sprite.rect.top, (
                    f"на {width}x{height} награда задела титул")


def results_check():
    expected = {
        1: "осталась 1 палуба", 2: "осталось 2 палубы", 4: "осталось 4 палубы",
        5: "осталось 5 палуб", 11: "осталось 11 палуб", 12: "осталось 12 палуб",
        13: "осталось 13 палуб", 14: "осталось 14 палуб", 21: "осталась 21 палуба",
    }
    for count, suffix in expected.items():
        assert play.remaining_decks(count) == f"У противника {suffix}", count

    cases = (
        (True, 20, 7, "Уцелело 7 из 20 ваших палуб"),
        (True, 20, 1, "Уцелела 1 из 20 ваших палуб"),
        (True, 20, None, ""),
        (False, 19, None, "У противника осталась 1 палуба"),
        (False, 18, None, "У противника осталось 2 палубы"),
        (False, 15, None, "У противника осталось 5 палуб"),
        (None, 14, None, "Подбито 14 из 20 палуб"),
    )
    with patch.object(play, "recount"):
        for theme in ("day", "night"):
            set_values(config, {"theme": theme})
            for width, height in VIEWS:
                resize(width, height)
                for win, hits, own, expected in cases:
                    page = Over(canvas, 200, path, win, hits, 0, 3, own_decks=own,
                                summary=(52, hits, 12))
                    assert page.decks_text() == expected, (win, hits, own, page.decks_text())
                    assert len(page.texts) == 3 + bool(expected), "пустое место вместо строки"
                    rects = [rect for _, rect in page.texts]
                    xp_rects = [rect for _, rect in page.level_texts(*page.level_progress()[:2])]
                    assert all(a.bottom <= b.top for a, b in zip(rects, rects[1:]))
                    assert all(page.panel.contains(rect) for rect in rects + xp_rects)
                    assert rects[-1].bottom < xp_rects[0].top < page.xp_bar.top
                    assert page.xp_bar.bottom < xp_rects[-1].top < xp_rects[-1].bottom < page.again.rect.top
                    page.paint()


checks = {"miss": miss_check, "feedback": feedback_check, "rewards": rewards_check,
          "results": results_check}
for name in sys.argv[1:] or checks:
    checks[name]()
    print(f"{name}: пройдено")
