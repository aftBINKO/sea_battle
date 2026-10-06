"""Холостой кадр должен быть дешёвым: ни пересборок экрана, ни чтений с диска.

Экран пересобирается, когда меняется размер холста, — раз на растягивание
окна. Расстановка и бой звали размер клетки тем же именем, каким каркас зовёт
размер холста, сверка не сходилась никогда, и пересборка шла каждый кадр: в
бою впустую собирались две сотни клеток, а на расстановке пропадал корабль,
который держали мышью, — перенести его на поле было нельзя вовсе.

Диск — та же история: настройки открывали config.json на каждом кадре,
статистика открывала сохранение дважды и ходила в базу за титулом, а экран
задания читал файл миссии. Всё это меняется не чаще, чем экран собирается.

Меряем по каждому экрану: сколько кадров, сколько пересборок, сколько чтений
после первого кадра.
"""
import os
import sys

from harness import Done, make_menu, report, resize, patch_events, set_events, start

import pygame

from data.python import window
from data.python.saves import set_values

#: Сколько холостых кадров крутим и сколько пересборок при этом позволено:
#: одна — та, с которой экран начинается
FRAMES = 6
BUILDS = 1

#: Где стоит крестик: отступ от правого верхнего угла холста. Число своё, а
#: не из каркаса: сверять экран с его же настройкой — значит не сверять
CLOSE_CORNER = (100, 50)

path, canvas = start({"XP": 3000, "games": 8, "victories": 3, "defeats": 4, "mission": "4"})
set_values(os.path.join(path, "config.json"), {"theme": "day"})
resize(1366, 768)
patch_events(lambda: [])
problems = []

counters = {"frames": 0, "builds": 0, "reads": 0}

#: Считаем ли кадры прямо сейчас. Бой открывается через расстановку, а
#: экран завершения — из боя: их кадры считать нельзя, пока не дошли
counting = [True]

#: Модули с циклом кадра — в них и подменяем показ кадра
SCREENS = ("menu", "settings", "achievements", "play", "custom_map", "screen")

for name in SCREENS:
    module = __import__(f"data.python.{name}", fromlist=["x"])

    def counted():
        # Пока считать нечего — экран ещё только открывается, — кадры
        # пропускаем: бою предшествует расстановка, ей нужны свои
        if not counting[0]:
            return

        counters["frames"] += 1
        if counters["frames"] > FRAMES:
            raise Done

    module.present = counted

    # Чтение сохранений на первом кадре законно: экран как раз собирается
    for reader in ("get_values", "get_setting", "format_xp"):
        if not hasattr(module, reader):
            continue

        original = getattr(module, reader)

        def counting_read(*args, _original=original, **kwargs):
            if counters["frames"] >= 2:
                counters["reads"] += 1
            return _original(*args, **kwargs)

        setattr(module, reader, counting_read)

# Запросы в базу достижений считаем там же, где их задают экраны
from data.python import menu as menu_module
from data.python import storage

for query in ("title_field", "achievement_count", "fetch_achievements"):
    original = getattr(storage, query)

    def counting_query(*args, _original=original, **kwargs):
        if counters["frames"] >= 2:
            counters["reads"] += 1
        return _original(*args, **kwargs)

    setattr(storage, query, counting_query)
    setattr(menu_module.storage, query, getattr(storage, query))

from data.python.menu import Instruction, Statistic
from data.python.settings import About, Settings
from data.python.achievements import Achievements, Titles
from data.python.play import Play
from data.python.custom_map import Customization


def cross_in_corner(name, page):
    """Крестик в одном и том же углу и не сливается с фоном"""
    if page is None or page.close_button is None:
        return []

    bad = []
    corner = (page.size[0] - CLOSE_CORNER[0], CLOSE_CORNER[1])
    if page.close_button.rect.topleft != corner:
        bad.append(f"{name}: крестик в {page.close_button.rect.topleft}, ждали {corner}")

    # Под крестиком своя подложка: он стоит поверх чего угодно, и на светлом
    # фоне сливался с ним — особенно жёлтый под мышью
    plate = page.close_button.image.get_at((CLOSE_CORNER[1] // 2, CLOSE_CORNER[1] // 2))
    if plate[3] == 0:
        bad.append(f"{name}: под крестиком пусто, подложки нет")

    return bad


def spin(name, make, opens_itself=False):
    """Покрутить экран вхолостую и посчитать, во что обошлись кадры"""
    counters.update(frames=0, builds=0, reads=0)

    page = None
    try:
        page = make()
    except (Done, SystemExit):
        pass  # расстановка крутит свой цикл прямо из конструктора

    if page is not None and not opens_itself:
        screen_class = type(page)
        original = screen_class.build

        def counted_build(self, _original=original):
            counters["builds"] += 1
            return _original(self)

        screen_class.build = counted_build
        try:
            page.menu()
        except (Done, SystemExit):
            pass
        finally:
            screen_class.build = original

    bad = []
    if counters["builds"] > BUILDS:
        bad.append(f"{name}: пересборок {counters['builds']} за {counters['frames']} кадров")
    if counters["reads"]:
        bad.append(f"{name}: чтений сохранений после сборки {counters['reads']}")

    bad.extend(cross_in_corner(name, page))

    print(f"  {name:12}: кадров {counters['frames']}, пересборок {counters['builds']}, "
          f"чтений после сборки {counters['reads']}"
          f"{' — ' + '; '.join(bad) if bad else ''}")
    problems.extend(bad)


config = os.path.join(path, "config.json")

spin("меню", lambda: make_menu(canvas, 200, path))
spin("настройки", lambda: Settings(canvas, 200, path))
spin("титры", lambda: About(canvas, 200, config))
spin("статистика", lambda: Statistic(canvas, 200, path))
spin("обучение", lambda: Instruction(canvas, 200, path))
spin("достижения", lambda: Achievements(canvas, 200, path))
spin("титулы", lambda: Titles(canvas, 200, path))
spin("задания", lambda: Play(canvas, 200, path))


# Расстановка открывает свой цикл прямо из конструктора, поэтому пересборки
# считаем на самом классе, а не на объекте
placement_builds = [0]
_original_build = Customization.build
opened = {}


def counted_placement(self):
    placement_builds[0] += 1
    opened["расстановка"] = self
    return _original_build(self)


Customization.build = counted_placement
counters.update(frames=0, builds=0, reads=0)
try:
    Customization(canvas, 200, path, True)
except (Done, SystemExit):
    pass
finally:
    Customization.build = _original_build

bad = []
if placement_builds[0] > BUILDS:
    bad.append(f"расстановка: пересборок {placement_builds[0]} за {counters['frames']} кадров")
if counters["reads"]:
    bad.append(f"расстановка: чтений сохранений после сборки {counters['reads']}")

bad.extend(cross_in_corner("расстановка", opened.get("расстановка")))

print(f"  {'расстановка':12}: кадров {counters['frames']}, пересборок {placement_builds[0]}, "
      f"чтений после сборки {counters['reads']}{' — ' + '; '.join(bad) if bad else ''}")
problems.extend(bad)


# --- бой и экран завершения ------------------------------------------------

# Обоим нужна целая партия, поэтому считаем не с первого кадра: до боя надо
# пройти расстановку, а до завершения — доиграть
from data.python.play import GameOver, PlayWithBot

battle = {"builds": 0, "started": False}


class BattleProbe(PlayWithBot):
    """Бой, который сообщает о своих пересборках и о своём первом кадре"""

    def build(self):
        battle["builds"] += 1
        super().build()

    def map_draw(self):
        battle["page"] = self
        if not battle["started"]:
            # Расстановка позади: с этого кадра и считаем
            battle["started"] = True
            counting[0] = True
            counters.update(frames=0, reads=0)

        super().map_draw()


def battle_events():
    """Расстановку проходим кубиком и «В бой», дальше не трогаем ничего"""
    if battle["started"]:
        return []

    battle["step"] = battle.get("step", 0) + 1
    if battle["step"] == 1:
        return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE)]
    if battle["step"] == 2:
        return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)]

    return []


set_events(battle_events, "play", "custom_map")
counting[0] = False
counters.update(frames=0, reads=0)

try:
    BattleProbe(canvas, 200, path, 300, 1, True, name="Игрок", trophy=36)
except (Done, SystemExit):
    pass

bad = cross_in_corner("бой", battle.get("page"))
if battle["builds"] > BUILDS:
    bad.append(f"бой: пересборок {battle['builds']} за {counters['frames']} кадров")
if counters["reads"]:
    bad.append(f"бой: чтений сохранений после сборки {counters['reads']}")

print(f"  {'бой':12}: кадров {counters['frames']}, пересборок {battle['builds']}, "
      f"чтений после сборки {counters['reads']}{' — ' + '; '.join(bad) if bad else ''}")
problems.extend(bad)

# Экран завершения крутит свой цикл из конструктора, как расстановка
patch_events(lambda: [])
over_builds = [0]
_over_build = GameOver.build


def counted_over(self):
    over_builds[0] += 1
    return _over_build(self)


GameOver.build = counted_over
counting[0] = True
counters.update(frames=0, reads=0)
try:
    GameOver(canvas, 200, path, True, 14, 300, 3)
except (Done, SystemExit):
    pass
finally:
    GameOver.build = _over_build

bad = []
if over_builds[0] > BUILDS:
    bad.append(f"завершение: пересборок {over_builds[0]} за {counters['frames']} кадров")
if counters["reads"]:
    bad.append(f"завершение: чтений сохранений после сборки {counters['reads']}")

print(f"  {'завершение':12}: кадров {counters['frames']}, пересборок {over_builds[0]}, "
      f"чтений после сборки {counters['reads']}{' — ' + '; '.join(bad) if bad else ''}")
problems.extend(bad)

# Счёт на экране завершения набегает по времени, а не по числу кадров. Рос
# он по единице за кадр: сотня шагов занимала 3.3 секунды при тридцати
# кадрах и 0.8 при ста двадцати. Тем же болели стрелка меню, плашка награды
# и карусель — это последнее такое место.
print()
print("=== счёт набегает по времени, а не по кадрам ===")

from data.python.play import OVER_COUNT

#: Сколько времени даём счёту и какой счёт берём — с запасом, чтобы он не
#: успел добежать до конца и упереться
SECOND = 1000
BIG = 40


class Steady:
    """Часы, у которых кадр длится ровно столько"""

    def __init__(self, passed):
        self.passed = passed

    def get_time(self):
        return self.passed

    def tick(self, fps=0):
        return self.passed


def counted(fps):
    """Докуда добежит счёт за секунду при такой частоте кадров"""
    page = held["page"]
    page.shown = 0

    for _ in range(fps):
        page.move_lit(round(1000 / fps))

    return round(page.shown)


held = {}
_build = GameOver.build


def keep(self):
    held["page"] = self
    return _build(self)


GameOver.build = keep
try:
    GameOver(canvas, 200, path, False, BIG, 0, 3)
except (Done, SystemExit):
    pass
finally:
    GameOver.build = _build

speeds = {fps: counted(fps) for fps in (30, 60, 120)}

print(f"  за секунду счёт добегает до {speeds} при 30, 60 и 120 кадрах")
if max(speeds.values()) - min(speeds.values()) > OVER_COUNT * 0.1:
    problems.append(f"скорость счёта зависит от кадров: {speeds}")

# Каждая анимация за одно и то же время уезжает одинаково далеко, сколько бы
# кадров в это время ни уместилось. Считать шаг от кадра, а не от времени —
# ошибка, на которой в этой игре обжигались дважды: стрелка меню и плашка с
# наградой летели вчетверо быстрее на ста двадцати кадрах, чем на тридцати.
print()
print("=== за одно время — одинаково далеко ===")

from data.python import custom_map, play  # noqa: E402
from data.python.draw import Button, Glide, Glow, Scrollbar  # noqa: E402

#: Сколько времени отмеряем каждой частоте и какие частоты берём
SPAN = 240
RATES = (30, 60, 120, 200)


def driven(rate, step):
    """Прогнать SPAN миллисекунд кадрами такой частоты"""
    size = 1000 // rate
    passed = 0

    while passed < SPAN:
        tick = min(size, SPAN - passed)  # ровно SPAN каждой частоте, без перебора
        step(tick)
        passed += tick


def sweep(name, start, read):
    """Куда доедет эта анимация за SPAN при каждой из частот"""
    seen = {}
    for rate in RATES:
        one = start()
        driven(rate, one)
        seen[rate] = round(read(), 4)

    spread = max(seen.values()) - min(seen.values())
    print(f"  {name:24s} {seen}")

    if spread:
        problems.append(f"{name}: за {SPAN} мс уезжает по-разному — {seen}")


held = {}


def glide_start():
    held["glide"] = Glide(0)

    return lambda ms: held["glide"].step(10, ms)


def glow_start():
    held["glow"] = Glow()

    return lambda ms: held["glow"].step({"один"}, ms)


def button_start():
    one = held["button"] = Button("Проверка")
    one.hover = True

    return one.move


def ship_start():
    place = custom_map.Placement()
    one = held["ship"] = custom_map.Ship(place, 44, 4, 300, 200, place.ship_group)
    one.rotate()
    one.rect.x, one.rect.y = 800, 500

    return one.move


def mark_start():
    one = held["mark"] = play.Cell(play.Battle(), (0, 0), 50, 0, 0, (0, 0, 0))
    one.stamp(pygame.Surface((49, 49)), 120)  # отметка из середины волны

    return one.move_mark


def bar_start():
    one = held["bar"] = Scrollbar()
    one.place(0, 0, 200, 18)
    one.follow(0, 30, 5)
    one.pointed = "thumb"

    return one.move


sweep("переезд списка", glide_start, lambda: held["glide"].at)
sweep("подсветка", glow_start, lambda: held["glow"].share("один"))
sweep("заливка кнопки", button_start, lambda: held["button"].lit.at)
sweep("полёт корабля", ship_start, lambda: held["ship"].at_x.at)
sweep("доворот корабля", ship_start, lambda: held["ship"].spin.at)
sweep("наплыв отметки", mark_start, lambda: held["mark"].pop.at)
sweep("ползунок под мышью", bar_start, lambda: held["bar"].glow.share("thumb"))

# Подсветка гоняет значок через полсотни оттенков. Кубик рисуется в
# двенадцать раз крупнее и сжимается с усреднением — собери мы его на каждый
# оттенок заново, кадр стоил бы под тридцать миллисекунд вместо трёх. Он
# собирается белым один раз, а цвет получает умножением.
print()
print("=== значки не пересобираются на каждый оттенок ===")

from data.python.draw import die_glyph, arrow_glyph  # noqa: E402
from data.python import draw as drawing  # noqa: E402

SHADES = [(255, 210 + shade, shade) for shade in range(0, 45)]

drawing._die_glyphs.clear()
for shade in SHADES:
    die_glyph(shade)

dice = len(drawing._die_glyphs)

drawing._arrow_glyphs.clear()
for shade in SHADES:
    arrow_glyph(1, shade)

arrows = len(drawing._arrow_glyphs)

print(f"  {len(SHADES)} оттенков: кубиков собрано {dice}, стрелок {arrows} "
      f"(край {drawing.ARROW_CACHE})")

#: Кубик держим один на размер: цвет ему дают умножением, а не сборкой
if dice > 1:
    problems.append(f"кубик собирается на каждый оттенок: {dice} штук на "
                    f"{len(SHADES)} цветов")

if arrows > drawing.ARROW_CACHE:
    problems.append(f"значков стрелок {arrows} при крае {drawing.ARROW_CACHE}")

# И кэш стрелок не растёт без края: гоняем оттенков больше, чем он держит
for size in (18, 25, 50):
    for shade in SHADES:
        arrow_glyph(1, shade, size=size)
        arrow_glyph(-1, shade, size=size)

print(f"  после {len(SHADES) * 6} сборок в кэше {len(drawing._arrow_glyphs)}")
if len(drawing._arrow_glyphs) > drawing.ARROW_CACHE:
    problems.append(f"кэш стрелок разросся до {len(drawing._arrow_glyphs)} "
                    f"при крае {drawing.ARROW_CACHE}")

# --- фоны непрозрачны ---------------------------------------------------------

# Фоны лежат в PNG с альфой, и после обрезки smoothscale оставлял её 251–253
# из 255 по всему кадру, а по правому краю — около 200. Каждый кадр фон
# примешивал к себе прошлый: картинка зависела от того, что было на холсте до
# неё. Кладём фон на два разных холста — выйти должно одно и то же
print()
print("=== фоны непрозрачны ===")

from data.python.assets import cover  # noqa: E402

for number in range(1, 7):
    for size in ((1366, 768), (1920, 1080), (2560, 1080)):
        fon = cover(f"fon_{number}.png", size)
        shots = []
        for under in ((0, 0, 0), (255, 0, 255)):
            sheet = pygame.Surface(size)
            sheet.fill(under)
            sheet.blit(fon, (0, 0))
            shots.append(pygame.image.tobytes(sheet, "RGB"))
        see_through = bool(fon.get_flags() & pygame.SRCALPHA) or shots[0] != shots[1]
        if see_through:
            problems.append(f"fon_{number} на {size[0]}x{size[1]} просвечивает")

print(f"  fon_1…fon_6 на трёх размерах: "
      f"{'все непрозрачны' if not any('просвечивает' in one for one in problems) else 'ЕСТЬ ПРОЗРАЧНЫЕ'}")

sys.exit(report("холостой кадр", problems))
