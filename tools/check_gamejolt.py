"""Запросы к GameJolt строятся так же, как их строил py_gjapi.

Проверить их вживую нельзя — нужен ключ игры и сеть, — поэтому сверяем то,
что можно: адрес и подпись. Ошибка в подписи означала бы, что сервер молча
отвергает все трофеи.
"""
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import urllib.parse
from pathlib import Path

from harness import report

import build

from data.python import gamejolt, window

#: Чего через прокси быть не должно ни при каких обстоятельствах: ради этого
#: он и заведён — хранилище данных игры и таблицы рекордов
PROXY_SAFE = {"/data-store/", "/data-store/set/", "/data-store/remove/",
              "/scores/", "/scores/add/"}

#: Через сколько секунд без отметки GameJolt закрывает сессию
SESSION_LIMIT = 120

#: Ник латиницей — только такие py_gjapi и умел, поэтому сверяемся на нём
USERNAME, TOKEN, KEY, GAME = "binko", "token123", "key456", 790394


def like_py_gjapi(method, **values):
    """Как адрес собирал py_gjapi: руками, в порядке аргументов.

    Основу берём из самого модуля, а не зашиваем: py_gjapi ходил по открытому
    http, и с тех пор мы перешли на https — токен игрока не должен идти по
    сети открытым текстом. Схему стережёт отдельная проверка ниже, а здесь
    сверяются набор параметров, путь и подпись.
    """
    address = f"{gamejolt.API}{method}?format=json&game_id={GAME}" \
              f"&username={USERNAME}&user_token={TOKEN}"
    for key, value in values.items():
        address += f"&{key}={value}"

    signature = hashlib.md5((address + KEY).encode("ascii")).hexdigest()

    return f"{address}&signature={signature}"


client = gamejolt.Client(USERNAME, TOKEN, KEY, GAME)
problems = []

for method, values in (("/users/auth/", {}),
                       ("/trophies/", {}),
                       ("/trophies/add-achieved/", {"trophy_id": 12345})):
    ours = client.url(method, **values)
    theirs = like_py_gjapi(method, **values)

    # Порядок параметров свободен — подпись считается по тому адресу,
    # который мы и отправляем, — а вот набор и путь обязаны совпасть
    def parts(address):
        split = urllib.parse.urlsplit(address)
        query = dict(urllib.parse.parse_qsl(split.query))

        return (split.scheme, split.netloc, split.path,
                {key: value for key, value in query.items() if key != "signature"})

    same_call = parts(ours) == parts(theirs)

    signature = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(ours).query))["signature"]
    address = ours.rsplit("&signature=", 1)[0]
    correct = hashlib.md5((address + KEY).encode()).hexdigest() == signature

    print(f"  {method:<26} адрес {'совпадает' if same_call else 'РАСХОДИТСЯ'}, "
          f"подпись {'верна' if correct else 'НЕВЕРНА'}")
    if not same_call:
        problems.append(f"{method}: адрес {parts(ours)} против {parts(theirs)}")
    if not correct:
        problems.append(f"{method}: подпись")

# Ник кириллицей: py_gjapi собирал адрес в ascii и на таком нике падал внутрь
# своего except, то есть молча не отправлял ни одного трофея
cyrillic = gamejolt.Client("Роман", "токен", "ключ", GAME)
try:
    address = cyrillic.url("/trophies/add-achieved/", trophy_id=1)
    handled = "signature=" in address and "%" in address
except Exception as error:
    handled = False
    problems.append(f"кириллический ник: {type(error).__name__}")
print(f"  ник кириллицей: {'адрес собран' if handled else 'НЕ СОБРАН'}")

# Ответ разбирается так же: success приходит строкой
cases = ((None, False), ({"success": "false"}, False), ({"success": "true"}, True),
         ({"success": "false", "message": "нет такого трофея"}, False))
for response, expected in cases:
    if gamejolt.Client.succeeded(response) != expected:
        problems.append(f"разбор ответа {response}")
print(f"  разбор поля success: {'верен' if not problems else 'см. выше'} на {len(cases)} случаях")

# Ключ и учётные данные ищутся не только в рабочей папке, но и рядом с самой
# игрой: лаунчер GameJolt кладёт их туда, где лежит игра, а запустить её могут
# откуда угодно. Файл в стороне — и версия молча сидела офлайн.
print()
print("=== где ищутся ключ и учётные данные ===")

# Пути сравниваем как есть, без resolve: стенд запускают из корня проекта, он
# же и папка игры — разрешённый относительный путь совпал бы с абсолютным, и
# проверка сказала бы «ищется рядом с игрой» на голом имени файла
game_root = Path(gamejolt.__file__).resolve().parent.parent.parent
for name in (gamejolt.KEY_FILE, gamejolt.CREDENTIALS_FILE):
    places = [Path(place) for place in gamejolt.beside_game(name)]
    beside = any(place.is_absolute() and place == game_root / name for place in places)
    working = Path(name) in places

    print(f"  {name}: рядом с игрой — {'да' if beside else 'НЕТ'}, "
          f"в рабочей папке — {'да' if working else 'НЕТ'}")
    if not (beside and working):
        problems.append(f"{name} ищется не везде: {[str(p) for p in places]}")

# Учётные данные читаются оттуда, куда их кладёт лаунчер: три строки, из них
# вторая и третья — ник и токен
sample = Path(tempfile.mkdtemp()) / gamejolt.CREDENTIALS_FILE
sample.write_text("1\nБинко\nтокен\n", encoding="utf-8")
print(f"  разбор файла: {gamejolt.read_credentials(str(sample))}")
if gamejolt.read_credentials(str(sample)) != ("Бинко", "токен"):
    problems.append("учётные данные разобраны не так")

# Ключ не едет ни в одну сборку: его прочитал бы всякий, кто её скачает, и мог
# бы писать в хранилище данных игры и в таблицы рекордов. Подписывает прокси
print()
print("=== что не уезжает в сборку ===")
for platform in ("gamejolt", "github"):
    for name, what in ((build.KEY, "ключ игры"),
                       (build.CREDENTIALS, "учётные данные игрока"),
                       (Path("server/worker.js"), "прокси")):
        if build.takes(name, platform):
            problems.append(f"сборка {platform} тянет {what} ({name})")

print("  ключ игры, учётные данные и прокси: не берёт ни одна сборка")

# Через прокси игра ходит без ключа, а номер игры и подпись добавляет он.
# Просить у прокси можно только то, что он открывает, — хранилище данных и
# рекорды через него не позвать
print()
print("=== запрос через прокси ===")
# Ключ клиенту даём нарочно: даже когда он есть — а на своей машине он есть, —
# через прокси он уходить не должен. Без ключа в клиенте эта проверка ничего
# бы не значила: в адресе стояло бы «key=None», и утечка прошла бы мимо
proxy = gamejolt.Client(USERNAME, TOKEN, KEY, proxy="https://example.workers.dev")
sent = proxy.request("/trophies/add-achieved/", trophy_id=7)
body = sent.data.decode() if sent.data else ""

print(f"  {sent.get_method()} {sent.full_url}")
print(f"  телом: {body or 'ПУСТО'}")

if not body:
    problems.append("через прокси запрос уходит без тела")

for must in ("username=", "user_token=", "trophy_id=7"):
    if must not in body:
        problems.append(f"в теле запроса через прокси нет {must}")

for must_not in ("signature=", "game_id=", KEY):
    if must_not in body:
        problems.append(f"в теле запроса через прокси есть лишнее: {must_not}")

# Ник и токен — только телом. В адресе они попали бы в журналы Cloudflare и
# в вывод wrangler tail
for secret in (USERNAME, TOKEN, KEY):
    if secret in sent.full_url:
        problems.append(f"в адресе запроса через прокси видно «{secret}»")

if sent.get_method() != "POST":
    problems.append(f"через прокси идёт {sent.get_method()}, а не POST")

# А напрямую — по-прежнему GET с подписью в адресе: GameJolt иначе не умеет
straight = gamejolt.Client(USERNAME, TOKEN, KEY).request("/users/auth/")
if straight.get_method() != "GET" or straight.data is not None:
    problems.append("прямой путь перестал быть GET")

# Прокси открывает ровно то, чем игра пользуется. Список сверяем с воркером:
# разойдись они — метод молча перестал бы работать, а лишний открыл бы
# хранилище данных
worker = Path("server/worker.js").read_text(encoding="utf-8")
opened = set(re.findall(r'"(/[a-z-]+/(?:[a-z-]+/)?)"', worker))
needed = {"/users/auth/", "/trophies/", "/trophies/add-achieved/",
          "/sessions/open/", "/sessions/ping/", "/sessions/close/"}

print(f"  воркер открывает: {', '.join(sorted(opened))}")
if opened != needed:
    problems.append(f"воркер открывает {sorted(opened)}, а игре нужны {sorted(needed)}")

if not PROXY_SAFE.isdisjoint(opened):
    problems.append(f"через прокси открыто лишнее: {sorted(PROXY_SAFE & opened)}")

# И передаёт всё, что игра шлёт. Чего нет в его списке, он молча отбрасывает —
# то есть запрос уходит в GameJolt без части того, что просили
asked = set()
for method, values in (("/users/auth/", {}), ("/trophies/", {}),
                       ("/trophies/add-achieved/", {"trophy_id": 1}),
                       ("/sessions/open/", {}), ("/sessions/close/", {}),
                       ("/sessions/ping/", {"status": "active"})):
    body = proxy.request(method, **values).data.decode()
    asked |= {pair.split("=")[0] for pair in body.split("&")}

passes = set(re.search(r"const PASS = \[([^\]]*)\]", worker).group(1).replace('"', "").split(", "))
print(f"  игра шлёт {sorted(asked)}, воркер передаёт {sorted(passes)}")
if asked - passes:
    problems.append(f"воркер отбрасывает то, что игра шлёт: {sorted(asked - passes)}")

# И считает частоту. Адрес воркера виден в исходнике сборки: без счёта любой
# мог бы выбрать суточный лимит бесплатного тарифа, и синхронизация легла бы у
# всех до следующих суток
settings = Path("server/wrangler.toml").read_text(encoding="utf-8")

limited = "LIMITER.limit(" in worker and "[[ratelimits]]" in settings

# И принимает только POST: разреши он заодно GET — токен снова оказался бы в
# адресе при первой же попытке что-нибудь проверить наспех
posts = 'const METHOD = "POST";' in worker
print(f"  воркер принимает: {'только POST' if posts else 'НЕ ТОЛЬКО POST'}")
if not posts:
    problems.append("воркер принимает не только POST — токен попадёт в адрес")

print(f"  ограничение частоты: {'есть' if limited else 'НЕТ'}")
if not limited:
    problems.append("воркер не считает частоту запросов")

# Полученный трофей API отмечает не «да», а когда он получен: «3 years ago»,
# «1 hour ago». С «false» сравнивать можно, с «true» — нет: игра считала, что
# на сервере у игрока нет ни одного трофея, и каждый раз слала все выполненные
# заново вместо «уже совпадает».
print()
print("=== разбор списка трофеев ===")

ANSWER = {"success": "true", "trophies": [
    {"id": "187687", "title": "Первый раз...", "achieved": "3 years ago"},
    {"id": "187688", "title": "Пролог", "achieved": "1 hour ago"},
    {"id": "187689", "title": "Идеальный побег", "achieved": "false"},
]}

listing = gamejolt.Client(USERNAME, TOKEN, KEY)
listing.ask = lambda *a, **k: ANSWER
got = listing.trophies()

print(f"  {got}")
if got != {187687: "3 years ago", 187688: "1 hour ago", 187689: None}:
    problems.append(f"список трофеев разобран как {got}")

# Токен игрока по сети открытым текстом не ходит: и прокси, и прямой путь
# работают по https. Прямым путём пользуются только при разработке, но токен
# там настоящий
print()
print("=== по чему ходим ===")
for name, address in (("прокси", gamejolt.PROXY), ("напрямую", gamejolt.API)):
    print(f"  {name}: {address or 'не настроен'}")
    if address and not address.startswith("https://"):
        problems.append(f"{name} ходит не по https: {address}")

# Представляемся своим именем. За прокси стоит Cloudflare, и подпись
# известного бота он отклоняет: на «Python-urllib/3.14», который urllib шлёт
# по умолчанию, приходил 403 с кодом 1010. Игра при этом молча сидела бы
# офлайн, и по ней это не отличить от «нет сети».
print()
print("=== чем игра представляется ===")

asked = {}


def catch(request, timeout=None):
    asked["headers"] = dict(request.headers)
    raise OSError("дальше не ходим")


real_urlopen = gamejolt.urllib.request.urlopen
gamejolt.urllib.request.urlopen = catch
gamejolt.Client(USERNAME, TOKEN, proxy="https://example.workers.dev").ask("/users/auth/")
gamejolt.urllib.request.urlopen = real_urlopen

agent = asked.get("headers", {}).get("User-agent", "")
print(f"  User-Agent: {agent or 'НЕ ЗАДАН'}")
if not agent or "urllib" in agent.lower() or "python" in agent.lower():
    problems.append(f"User-Agent «{agent}» — Cloudflare отклонит его как бота")

# Сессия: отметка «в игру играют», по ней GameJolt считает время на странице.
# Открылась — отмечается сама, раз в PING секунд; закрылась — перестаёт.
print()
print("=== сессия ===")

pinged = []
marked = []


class Fake:
    """Клиент, который отвечает успехом и запоминает, о чём его просили"""

    succeeded = staticmethod(gamejolt.Client.succeeded)

    def ask(self, method, timeout=None, **values):
        pinged.append(method)
        if values.get("status"):
            marked.append(values["status"])

        return {"success": "true"}


was, gamejolt.PING = gamejolt.PING, 0.05
session = gamejolt.Session(Fake())
opened = session.open()
time.sleep(0.15)

# Свёрнутую и забытую игру площадка не должна считать игрой: у отметки для
# того и есть «отвлёкся». Иначе оставленное на ночь окно накрутило бы восемь
# часов игрового времени.
window._focused = False
time.sleep(0.15)
window._focused = True

session.close()
after = len(pinged)
time.sleep(0.15)
gamejolt.PING = was

print(f"  открылась: {opened}; за 0.25 с отметок {pinged.count('/sessions/ping/')}")
if not opened or "/sessions/open/" not in pinged:
    problems.append("сессия не открылась")
if pinged.count("/sessions/ping/") < 2:
    problems.append(f"отметок всего {pinged.count('/sessions/ping/')} — сессия не отмечается")
if "/sessions/close/" not in pinged:
    problems.append("сессия не закрылась")

print(f"  отметки по ходу: {marked}")
if "active" not in marked:
    problems.append("сессия не отмечается как «играют»")
if "idle" not in marked:
    problems.append("отвлёкшийся игрок всё равно считается играющим")
if len(pinged) != after:
    problems.append("после закрытия сессия всё равно отмечается")

# Отметка, начатая до закрытия, не уходит после него. Поток проходил
# ожидание, игра закрывала сессию, и начатая отметка шла следом по уже
# закрытой. Окно у этой гонки узкое, и ловилась она случаем — под нагрузкой
# параллельного прогона. Растягиваем его медленной отметкой, как по плохой
# сети, и закрываем посреди неё: так гонка видна каждый раз.
print()
print("=== отметка не уходит после закрытия ===")

said = []


class Slow:
    """Клиент, у которого отметка идёт долго"""

    succeeded = staticmethod(gamejolt.Client.succeeded)

    def ask(self, method, timeout=None, **values):
        if method == "/sessions/ping/":
            time.sleep(0.03)
        said.append(method)

        return {"success": "true"}


#: Сколько раз закрываем посреди отметки. Одного мало: закрыть можно и между
#: отметками, и тогда гонке неоткуда взяться
TRIES = 20

gamejolt.PING = 0.01
late = 0
for _ in range(TRIES):
    said.clear()
    slow = gamejolt.Session(Slow())
    slow.open()
    time.sleep(0.025)
    slow.close()
    time.sleep(0.06)

    closed_at = said.index("/sessions/close/") if "/sessions/close/" in said else None
    if closed_at is not None and "/sessions/ping/" in said[closed_at:]:
        late += 1

gamejolt.PING = was

print(f"  закрыли посреди отметки {TRIES} раз, отметка ушла после закрытия: {late}")
if late:
    problems.append(f"отметка уходит после закрытия сессии — {late} раз из {TRIES}")

# Сессия пропала посреди игры — её открывают заново. Площадка закрывает её
# сама после двух минут без отметок (ноутбук спал, пропадала сеть), а при
# перезапуске закрытие от прежней копии может дойти позже нашего открытия.
# Ответ на отметку прежде не смотрели, и время не считалось до конца игры
print()
print("=== пропавшую сессию открывают заново ===")


class Server:
    """Площадка: помнит, открыта ли сессия, и на отметку без неё отвечает
    отказом — как в документации GameJolt. Без сети не отвечает вовсе"""

    succeeded = staticmethod(gamejolt.Client.succeeded)

    def __init__(self):
        self.open = False
        self.online = True
        self.opened = 0

    def ask(self, method, timeout=None, **values):
        if method == "/sessions/open/":
            self.opened += 1  # считаем и попытки без сети
        if not self.online:
            return None
        if method == "/sessions/open/":
            self.open = True
        elif method == "/sessions/close/":
            self.open = False
        elif not self.open:
            return {"success": "false",
                    "message": "Could not find an open session. You must open a new one."}

        return {"success": "true"}


gamejolt.PING = 0.02
server = Server()
session = gamejolt.Session(server)
session.open()
time.sleep(0.1)
steady = server.opened

server.open = False  # закрыла площадка или прежняя копия игры
time.sleep(0.15)
healed, reopened = server.open, server.opened

server.online = False  # нет сети — это не отказ, открывать нечем и незачем
time.sleep(0.1)
server.online = True
time.sleep(0.1)
offline = server.opened - reopened

session.close()
time.sleep(0.1)
gamejolt.PING = was

print(f"  открытий: сразу {steady}, после пропажи {reopened} (сессия "
      f"{'снова открыта' if healed else 'НЕ ОТКРЫТА'}), из-за сети лишних {offline}; "
      f"после выхода сессия {'ОТКРЫТА' if server.open else 'закрыта'}")
if steady != 1:
    problems.append(f"живую сессию открывали {steady} раз вместо одного")
if not healed or reopened != 2:
    problems.append(f"пропавшую сессию не открыли заново: открытий {reopened}")
if offline:
    problems.append("молчание сети приняли за закрытую сессию")
if server.open:
    problems.append("после выхода из игры сессия осталась открытой")

# Отмечаться надо чаще, чем GameJolt закрывает сессию: без отметки две минуты
# — и она закроется сама
print(f"  отметка раз в {was} с при пределе {SESSION_LIMIT} с")
if was >= SESSION_LIMIT / 2:
    problems.append(f"отмечаемся раз в {was} с — слишком редко")

# Закрытие ждёт меньше обычного: игрок уже закрыл окно
print(f"  ждём при закрытии {gamejolt.CLOSE_WAIT} с против обычных {gamejolt.TIMEOUT} с")
if gamejolt.CLOSE_WAIT >= gamejolt.TIMEOUT:
    problems.append("выход из игры ждёт закрытия сессии столько же, сколько обычный запрос")

# Пометка «есть на GameJolt» на достижении, которое площадка засчитала, а в
# игре его заработали заново после «Начать новую игру». Она стоит там, где у
# выполненного стоит дата, и идёт навстречу колонке «Награда»: элемент от
# левого края и элемент от правого рано или поздно встречаются.
#
# Сохранение разворачиваем здесь, а не в начале: пакет выбирает подключённый
# модуль, и до его импорта достался бы набор сборки для GitHub — без колонки
# с номером трофея.
print()
print("=== пометка «есть на GameJolt» ===")

from harness import WIDTHS, resize, start

from data.python.achievements import (Achievements, EARNED_NOTE, EARNED_STEP, EARNED_TEXT,
                                      EARNED_TOP, ROW_PROGRESS, ROW_REWARD)
from data.python.assets import custom_font, fit_size, get_font
from data.python.saves import remember_earned

#: Наименьший зазор от пометки до колонки «Награда» и до низа строки
NOTE_GAP = 5

#: Самые длинные вторые строки, какие может выдать перевод: месяц с годом и
#: дата прошлого года — какая из них шире, зависит от шрифта
LONGEST = ("около сент. 2025", "около нояб. 2025", "около февр. 2025",
           "28 сент. 2025", "около 28 сент.")

path, canvas = start()

narrow = []
for width in WIDTHS:
    for height in (720, 768, 1080, 1440):
        resize(width, height)
        page = Achievements(canvas, 200, path)
        page.build()

        right = page.content_x + page.content_width
        progress_x = right - page.column(ROW_PROGRESS)
        reward_x = right - page.column(ROW_REWARD)
        room = reward_x - progress_x - page.column(10)

        for line in (EARNED_NOTE, *LONGEST):
            font = get_font(custom_font(2),
                            fit_size(line, custom_font(2), page.inside(EARNED_TEXT), room))
            gap = reward_x - progress_x - font.size(line)[0]

            if gap < NOTE_GAP:
                narrow.append(f"{width}x{height}: «{line}» до «Награды» {gap}")

        # Вторая строка не должна вылезать из строки списка
        below = page.row_height - (page.inside(EARNED_TOP + EARNED_STEP) + font.get_height())
        if below < NOTE_GAP:
            narrow.append(f"{width}x{height}: до низа строки {below}")

print(f"  две строки пометки на {len(WIDTHS) * 4} размерах: "
      f"{'везде помещаются' if not narrow else narrow}")
problems.extend(narrow)

# Список засчитанного читается оттуда, куда его кладёт синхронизация
page = Achievements(canvas, 200, path)
trophies = [row[page.columns["gamejolt_id"]] for row in page.achievements]
remember_earned(path, {trophy: "3 года назад" for trophy in trophies[:5]})

again = Achievements(canvas, 200, path)
print(f"  засчитано площадкой: {len(again.earned)} из {len(trophies)}")
if set(again.earned) != set(trophies[:5]):
    problems.append(f"список засчитанных прочитан как {sorted(again.earned)}")

# А кладёт его туда синхронизация — из того, что ответила площадка. Половину
# трофеев объявляем полученными, половину нет
remember_earned(path, {})


class Answering:
    """Площадка, у которой первые трофеи получены, а прочие нет"""

    username = "BINKO"
    succeeded = staticmethod(gamejolt.Client.succeeded)

    def trophies(self):
        return {trophy: "3 years ago" if index < 7 else None
                for index, trophy in enumerate(trophies)}

    def add_achieved(self, _trophy):
        return True


import datetime  # noqa: E402

from data.python.achievements import set_player  # noqa: E402

set_player("BINKO")
gamejolt.sync(os.path.join(path, "achievements.sqlite"), Answering())
kept = Achievements(canvas, 200, path).earned

print(f"  синхронизация запомнила: {len(kept)}, например {sorted(kept.items())[:2]}")
if set(kept) != set(trophies[:7]):
    problems.append(f"синхронизация запомнила {sorted(kept)}, ждали первые семь")

# Гонка: сверка идёт своим потоком по снимку, а игра тем временем выдаёт
# достижение и отправляет трофей сама. Отправка не прошла — отметка должна
# остаться «не отправлено»; прежде сверка затирала её по старому снимку, и
# трофей не уезжал уже никогда. Соседнее, не тронутое игрой, сверка отмечает
storage = gamejolt.storage
base = os.path.join(path, "achievements.sqlite")
waiting = [row for row in storage.sync_state(base)
           if row[1] in trophies[7:] and row[2] < 1]
racer, calm = waiting[0], waiting[1]
for row in (racer, calm):
    storage.set_sync(base, row[0], False)

real_state = storage.sync_state


def racing(where):
    """Снимок прочитан — и тут игра выдаёт достижение"""
    snapshot = real_state(where)
    storage.set_progress(where, racer[0], 1)
    storage.complete(where, racer[0], "04.10.2026")
    return snapshot


class Unreachable(Answering):
    """Площадка, до которой трофей в момент выдачи не доехал"""

    def add_achieved(self, _trophy):
        return False


storage.sync_state = racing
try:
    gamejolt.sync(base, Unreachable())
finally:
    storage.sync_state = real_state
marks = {row[0]: row[3] for row in storage.sync_state(base)}
print(f"  гонка сверки с выдачей: выданное во время сверки — отметка {marks[racer[0]]}, "
      f"нетронутое — {marks[calm[0]]}")
if (marks[racer[0]], marks[calm[0]]) != (0, 1):
    problems.append(f"гонка сверки: выданное {marks[racer[0]]}, нетронутое {marks[calm[0]]}, "
                    f"ждали 0 и 1")

# Пометки — только свои: файл один на папку сохранений, и без сети второй
# игрок на том же компьютере видел бы пометки первого. Файл прежней версии
# не знает, чей он, — его показываем, пока сверка не перепишет
owners = {}
for name in ("BINKO", "ANNA", None):
    set_player(name)
    owners[name] = len(Achievements(canvas, 200, path).earned)
with open(os.path.join(path, "earned.json"), "w", encoding="utf-8") as old:
    json.dump({str(trophies[0]): "3 года назад"}, old)
set_player("ANNA")
old_format = len(Achievements(canvas, 200, path).earned)
set_player("BINKO")
print(f"  пометки по игрокам: {owners}; файл прежней версии у чужого игрока — {old_format}")
if owners != {"BINKO": 7, "ANNA": 0, None: 0} or old_format != 1:
    problems.append(f"пометки показаны не тому игроку: {owners}, прежний файл {old_format}")

# Время площадки — не дата, а фраза. Переводим её в примерную дату от дня
# сверки: фраза, записанная как есть, без сети так и говорила бы «1 год
# назад» на день сверки. Незнакомую не показываем вовсе
DAY = datetime.date(2026, 10, 4)
for phrase, today, want in (
        ("3 years ago", DAY, "около 2023 г."), ("1 year ago", DAY, "около 2025 г."),
        ("11 months ago", DAY, "около нояб. 2025"), ("2 months ago", DAY, "около авг. 2026"),
        ("3 weeks ago", DAY, "около 13 сент."), ("5 days ago", DAY, "29 сент."),
        ("21 hours ago", DAY, "4 окт."), ("1 minute ago", DAY, "4 окт."),
        ("1 week ago", datetime.date(2026, 1, 3), "27 дек. 2025"),
        ("2 months ago", datetime.date(2026, 1, 3), "около нояб. 2025"),
        ("just now", DAY, None), ("false", DAY, None), ("", DAY, None)):
    got = gamejolt.earned_on(phrase, today)
    if got != want:
        problems.append(f"«{phrase}» на {today} переведено как «{got}», ждали «{want}»")

print(f"  перевод времени на 4 окт. 2026: «1 year ago» -> «{gamejolt.earned_on('1 year ago', DAY)}», "
      f"«5 days ago» -> «{gamejolt.earned_on('5 days ago', DAY)}», "
      f"незнакомое -> {gamejolt.earned_on('just now', DAY)}")

# Живая проверка `gj_status` должна пережить то, чем отвечает площадка. Она
# считала трофеи числами и падала, когда `trophies()` стала отдавать не «да»,
# а «3 years ago»: инструмент разошёлся с игрой молча, и увидели мы это только
# вживую, на настоящих учётных данных.
print()
print("=== живая проверка gj_status ===")

import gj_status


class Signed:
    """Игрок, у которого часть трофеев получена, а часть нет"""

    username = "BINKO"

    @staticmethod
    def trophies():
        return {trophy: "3 years ago" if index % 2 else None
                for index, trophy in enumerate(trophies)}


real_sign_in, real_credentials = gamejolt.sign_in, gamejolt.read_credentials
gamejolt.sign_in = lambda: Signed()
gamejolt.read_credentials = lambda *a: ("BINKO", "токен")

argv, sys.argv = sys.argv, ["gj_status.py"]
try:
    code = gj_status.main()
except Exception as error:
    code = f"{type(error).__name__}: {error}"
finally:
    sys.argv = argv
    gamejolt.sign_in, gamejolt.read_credentials = real_sign_in, real_credentials

print(f"  код возврата: {code}")
if code != 0:
    problems.append(f"gj_status не отработал: {code}")

# Без учётных данных в сеть не ходим вовсе
gamejolt.read_credentials = lambda *a: (None, None)
gamejolt.read_key = lambda: None
if gamejolt.sign_in() is not None:
    problems.append("без учётных данных всё равно полез в сеть")
print("\n  без учётных данных: в сеть не ходит")

sys.exit(report("запросы к GameJolt", problems))
