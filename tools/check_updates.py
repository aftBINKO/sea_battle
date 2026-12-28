"""Вышла ли новая версия: сравнение версий, ответ GitHub, значок в меню и
кнопка в «Разработчиках».

Игра сама в сеть здесь не ходит — ответ GitHub подменён. Смотрим:

- версии сравниваются числами, а не строками: 1.10 новее 1.9, а 1.4 и
  1.4.0 — одно и то же;
- любая беда с ответом — молчание, а не падение и не ложная строка;
- значок новой версии стоит слева от значка Discord, в один с ним ряд и того
  же размера, отзывается на мышь и Tab, нажимается мышью и Enter, а внизу
  называет версию; нет новой версии — нет и значка, и Tab его не находит;
- в «Разработчиках» всегда виден номер версии, а с новой — кнопка «Скачать»:
  мышью и стрелками до неё доходят, нажатие открывает страницу выпуска;
- проверка идёт только в сборке для GitHub, и нажатие открывает страницу.
"""
import os
import sys
import time

from harness import (Done, Quit, TICK, click, make_menu, opened_links, report, resize,
                     start)

import pygame

from data.python import updates
from data.python.menu import UPDATE_GAP, UPDATE_HINT

path, canvas = start({"mission": "5"})
problems = []

# --- сравнение версий ---------------------------------------------------------
print("=== сравнение версий ===")

CASES = (("v1.4.1", "1.4", True), ("v1.4", "1.4", False), ("v1.4.0", "1.4", False),
         ("v1.3", "1.4", False), ("v1.10", "1.9", True), ("v2.0", "1.4.5", True),
         ("1.4.2", "1.4.1", True), ("beta", "1.4", False), ("v1.4.1", "1.4_gj", True))
wrong = [(tag, current) for tag, current, wanted in CASES
         if updates.newer(tag, current) != wanted]
print(f"  {len(CASES) - len(wrong)} из {len(CASES)} верно" + (f"; мимо: {wrong}" if wrong else ""))
if wrong:
    problems.append(f"версии сравниваются не так: {wrong}")

# --- разбор ответа ------------------------------------------------------------
print()
print("=== что делать с ответом GitHub ===")

PAGE = "https://github.com/aftBINKO/sea_battle/releases/tag/v1.4.1"


def broken():
    raise OSError("нет сети")


for name, ask, wanted in (
        ("новее", lambda: ("v1.4.1", PAGE), ("1.4.1", PAGE)),
        ("та же", lambda: ("v1.4", PAGE), None),
        ("старее", lambda: ("v1.3", PAGE), None),
        ("для GameJolt", lambda: ("v1.5_gj", PAGE), None),
        ("ничего", lambda: None, None),
        ("нет сети", broken, None)):
    updates._found[0] = None
    updates.check("1.4", ask)
    got = updates.available()
    print(f"  {name}: {got}")
    if got != wanted:
        problems.append(f"ответ «{name}» дал {got}, ждали {wanted}")

# Настоящий разбор ответа — на подменённом urlopen: тег и адрес достаются
# из JSON, а кривой JSON или ответ без тега — молчание


class Reply:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, *args):
        return self.body


from harness import real_ask_github  # noqa: E402

asked_with = []
standing_open = updates.urllib.request.urlopen
for name, body, wanted in (
        ("выпуск", b'{"tag_name": "v1.4.1", "html_url": "' + PAGE.encode() + b'"}',
         ("v1.4.1", PAGE)),
        ("без тега", b'{"html_url": "x"}', None),
        ("не JSON", b"<html>rate limit</html>", "ошибка")):
    def fake_open(request, timeout=None, body=body):
        asked_with.append((request.full_url, request.get_header("User-agent"), timeout))
        return Reply(body)

    updates.urllib.request.urlopen = fake_open
    try:
        got = real_ask_github()
    except Exception:
        got = "ошибка"
    print(f"  ответ «{name}»: {got}")
    if got != wanted:
        problems.append(f"ответ «{name}» разобран как {got}, ждали {wanted}")
updates.urllib.request.urlopen = standing_open

url, agent, timeout = asked_with[0]
print(f"  спрашиваем {url}, User-Agent {agent!r}, ждём {timeout} с")
if url != updates.RELEASES_URL or not agent or not timeout:
    problems.append(f"запрос к GitHub собран не так: {asked_with[0]}")

# --- значок в меню --------------------------------------------------------------
print()
print("=== значок в меню ===")
resize(1366)


def key(page, code, mod=0):
    page.handle(pygame.event.Event(pygame.KEYDOWN, key=code, mod=mod, unicode="", scancode=0))


def move(page, spot):
    page.handle(pygame.event.Event(pygame.MOUSEMOTION, pos=spot, rel=(0, 0), buttons=(0, 0, 0)))


def frame(page):
    canvas.fill((0, 0, 0))
    page.paint()
    return pygame.image.tobytes(canvas.subsurface(pygame.Rect((0, 0), page.size)), "RGB")


def hint_frame(page):
    """Полоса подсказки внизу слева — какой её видит игрок"""
    canvas.fill((0, 0, 0))
    page.paint()
    room = pygame.Rect(page.hint_spot, (page.size[0] // 2, 40))
    return pygame.image.tobytes(canvas.subsurface(room), "RGB")


# Нового нет — значка нет, Tab его не находит
updates._found[0] = None
page = make_menu(canvas, 60, path)
page.build()
plain = frame(page)
stops = []
for _ in range(4):
    key(page, pygame.K_TAB)
    stops.append(page.corner)
print(f"  нового нет: значок {page.update_spot()}, Tab ходит {stops}")
if page.update_spot() is not None or "update" in stops:
    problems.append("значок новой версии есть, хотя новой нет")

# Новая вышла — значок слева от Discord, в ряд и того же размера, на экране.
# С ником (сборка для GameJolt) и без него — где бы Discord ни стоял
updates._found[0] = ("1.4.1", PAGE)
from data.python.menu import Menu  # noqa: E402

for name in ("Игрок", None):
    page = Menu(canvas, 60, path, name)
    page.build()
    spot = page.update_spot()
    icon = page.discord_sprite.rect
    print(f"  вышла 1.4.1, ник {name!r}: значок {tuple(spot)}, Discord {tuple(icon)}")
    beside = spot.size == icon.size and spot.top == icon.top \
        and spot.right == icon.left - UPDATE_GAP
    if not beside or not pygame.Rect((0, 0), page.size).contains(spot):
        problems.append(f"ник {name!r}: значок новой версии не в ряд с Discord: {tuple(spot)}")

page = make_menu(canvas, 60, path)
page.build()
spot = page.update_spot()
shown = frame(page)
if shown == plain:
    problems.append("значка новой версии не видно")

# Под мышью — подложка и подсказка; ушла мышь — гаснет
calm = frame(page)
move(page, spot.center)
lit = frame(page)
hint = page.update_active()
move(page, (5, 300))
print(f"  мышь на значке: {'отзывается' if lit != calm else 'НЕ ОТЗЫВАЕТСЯ'}, "
      f"подсказка {'про GitHub' if hint else 'НЕТ'}; ушла — "
      f"{'погасла' if frame(page) == calm else 'ГОРИТ'}")
if lit == calm or not hint:
    problems.append("значок новой версии не отзывается на мышь")
if frame(page) != calm:
    problems.append("мышь ушла, а значок горит")

# Подсказка внизу — та самая, с номером версии
page.hint = UPDATE_HINT.format("1.4.1")
page.update_lit = False
wanted_hint = hint_frame(page)
page.hint = None
move(page, spot.center)
if hint_frame(page) != wanted_hint:
    problems.append("под мышью внизу не сказано, какая версия вышла и куда ведёт значок")
move(page, (5, 300))

# Клик и Enter с Tab — открывают страницу выпуска
click(page, spot)
clicked = page.outcome
page = make_menu(canvas, 60, path)
page.build()
walk = []
for _ in range(3):
    key(page, pygame.K_TAB)
    walk.append(page.corner)
while page.corner != "update":
    key(page, pygame.K_TAB)
tabbed = frame(page)
key(page, pygame.K_RETURN)
print(f"  клик: {clicked!r}; Tab ходит {walk}, Enter на значке: {page.outcome!r}")
if clicked != "Update" or page.outcome != "Update":
    problems.append(f"значок не нажимается: клик {clicked!r}, Enter {page.outcome!r}")
if "update" not in walk:
    problems.append(f"Tab не доходит до значка новой версии: {walk}")
if tabbed == calm:
    problems.append("значок под рамкой Tab выглядит так же, как без неё")

# --- «Разработчики»: номер версии и кнопка «Скачать» ----------------------------
print()
print("=== «Разработчики» ===")

from data.python.saves import version  # noqa: E402
from data.python.settings import About  # noqa: E402

config = os.path.join(path, "config.json")
awarded = []


def about():
    page = About(canvas, 60, config, lambda *values: awarded.append(values))
    page.build()
    return page


def wait_link():
    for _ in range(100):  # ссылки открываются отдельным потоком
        if opened_links:
            break
        time.sleep(0.01)


# Номер версии — всегда, и без хвоста издания
updates._found[0] = None
page = about()
told = page.version_text
print(f"  без новой версии: «{told}», кнопки нет — {page.download is None}, "
      f"стрелки ходят по {len(page.key_order)} ссылкам")
if told != f"Версия {version().split('_')[0]}":
    problems.append(f"в «Разработчиках» номер версии «{told}»")
if page.download is not None or len(page.key_order) != 5:
    problems.append("кнопка «Скачать» есть, хотя новой версии нет")

# В сборке для GameJolt версия — «1.4_gj»: игроку хвост ни к чему
from data.python import settings as settings_module  # noqa: E402

standing_version, settings_module.version = settings_module.version, lambda: "1.4_gj"
told_gj = about().version_text
settings_module.version = standing_version
print(f"  сборка для GameJolt: «{told_gj}»")
if told_gj != "Версия 1.4":
    problems.append(f"в сборке для GameJolt номер версии «{told_gj}»")

# Новая вышла — кнопка у правого края ряда, номер левее неё
updates._found[0] = ("1.4.1", PAGE)
page = about()
button = page.download
print(f"  вышла 1.4.1: кнопка {'«' + button.caption + '»' if button else 'НЕТ'}, "
      f"номер левее неё — {page.version_spot[0] <= button.rect.left if button else '—'}")
if button is None or button.caption != "Скачать 1.4.1":
    problems.append("в «Разработчиках» нет кнопки «Скачать 1.4.1»")
else:
    level = abs(button.rect.centery - page.discord.rect.centery) <= 1
    if button.rect.right != page.panel.right - page.INSET or not level:
        problems.append(f"кнопка «Скачать» не у правого края верхнего ряда: {tuple(button.rect)}")
    if page.version_spot[0] > button.rect.left:
        problems.append("номер версии налез на кнопку «Скачать»")

    # Стрелки: Discord, VK, «Скачать» — третьей; Enter открывает страницу
    opened_links.clear()
    for _ in range(3):
        key(page, pygame.K_RIGHT)
    on_button = page.key_order[page.link_focus] is button
    key(page, pygame.K_RETURN)
    wait_link()
    print(f"  стрелками третьей — «Скачать»: {on_button}; Enter открыл {opened_links}")
    if not on_button or opened_links != [PAGE]:
        problems.append(f"стрелками до «Скачать» не дойти или Enter открыл {opened_links}")

    # Мышью: наливается и нажимается; за неё достижения нет
    page = about()
    opened_links.clear()
    awarded.clear()
    move(page, page.download.rect.center)
    lit = page.download.hover
    click(page, page.download)
    wait_link()
    print(f"  мышью: подсветка {lit}, открыто {opened_links}, достижений {awarded}")
    if not lit or opened_links != [PAGE]:
        problems.append("мышью кнопка «Скачать» не подсветилась или не открыла страницу")
    if awarded:
        problems.append(f"за «Скачать» выдано достижение: {awarded}")

updates._found[0] = None

# --- в главном цикле и при запуске --------------------------------------------
print()
print("=== в игре ===")

updates._found[0] = ("1.4.1", PAGE)
opened_links.clear()
updates.open_release()
for _ in range(100):  # открывает отдельным потоком
    if opened_links:
        break
    time.sleep(0.01)
print(f"  нажали значок: открыто {opened_links}")
if opened_links != [PAGE]:
    problems.append(f"нажатый значок открыл {opened_links}, а не страницу выпуска")

updates._found[0] = None
opened_links.clear()
updates.open_release()
time.sleep(0.1)
if opened_links:
    problems.append("без новой версии open_release всё равно что-то открыл")

# Весь путь, как при запуске: настоящий start_check() со своим потоком и
# настоящим запросом, подменена одна сеть. Выше отказ сети проверяется
# прямым вызовом check() — до потока он не доходит, а упади поток, игрок
# получил бы журнал ошибки за то, что у него нет интернета
import socket  # noqa: E402
import threading  # noqa: E402
import urllib.error  # noqa: E402

fallen = []
standing_hook, threading.excepthook = threading.excepthook, fallen.append
standing_ask, updates.ask_github = updates.ask_github, real_ask_github


def answering(body):
    return lambda request, timeout=None: Reply(body)


def failing(error):
    def fail(request, timeout=None):
        raise error
    return fail


NEWER = b'{"tag_name": "v1.4.1", "html_url": "' + PAGE.encode() + b'"}'
for name, network, wanted in (
        ("вышла новая", answering(NEWER), ("1.4.1", PAGE)),
        ("нет сети", failing(urllib.error.URLError("нет сети")), None),
        ("GitHub молчит", failing(socket.timeout("истекло время")), None),
        ("отказ GitHub", failing(urllib.error.HTTPError(PAGE, 403, "limit", None, None)), None)):
    updates._found[0] = None
    opened_links.clear()
    fallen.clear()
    updates.urllib.request.urlopen = network
    before = set(threading.enumerate())
    updates.start_check("1.4")
    for thread in set(threading.enumerate()) - before:
        thread.join(5)
    got = updates.available()
    print(f"  запуск, {name}: {got}, упавших потоков {len(fallen)}, ссылок {len(opened_links)}")
    if got != wanted or fallen or opened_links:
        problems.append(f"запуск, {name}: нашлось {got}, упавших потоков {len(fallen)}, "
                        f"открыто {opened_links}")

updates.urllib.request.urlopen = standing_open
updates.ask_github, threading.excepthook = standing_ask, standing_hook
updates._found[0] = None

sys.exit(report("проверка обновлений", problems))
