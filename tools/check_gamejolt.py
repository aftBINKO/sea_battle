"""Запросы к GameJolt строятся так же, как их строил py_gjapi.

Проверить их вживую нельзя — нужен ключ игры и сеть, — поэтому сверяем то,
что можно: адрес и подпись. Ошибка в подписи означала бы, что сервер молча
отвергает все трофеи.
"""
import hashlib
import re
import sys
import tempfile
import urllib.parse
from pathlib import Path

from harness import report

import build

from data.python import gamejolt

#: Чего через прокси быть не должно ни при каких обстоятельствах: ради этого
#: он и заведён — хранилище данных игры и таблицы рекордов
PROXY_SAFE = {"/data-store/", "/data-store/set/", "/data-store/remove/",
              "/scores/", "/scores/add/"}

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
opened = set(re.findall(r'"(/[a-z-]+/(?:[a-z-]+/)?)"',
                        Path("server/worker.js").read_text(encoding="utf-8")))
needed = {"/users/auth/", "/trophies/", "/trophies/add-achieved/"}

print(f"  воркер открывает: {', '.join(sorted(opened))}")
if opened != needed:
    problems.append(f"воркер открывает {sorted(opened)}, а игре нужны {sorted(needed)}")

if not PROXY_SAFE.isdisjoint(opened):
    problems.append(f"через прокси открыто лишнее: {sorted(PROXY_SAFE & opened)}")

# И считает частоту. Адрес воркера виден в исходнике сборки: без счёта любой
# мог бы выбрать суточный лимит бесплатного тарифа, и синхронизация легла бы у
# всех до следующих суток
worker = Path("server/worker.js").read_text(encoding="utf-8")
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
if got != {187687: True, 187688: True, 187689: False}:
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

# Без учётных данных в сеть не ходим вовсе
gamejolt.read_credentials = lambda *a: (None, None)
gamejolt.read_key = lambda: None
if gamejolt.sign_in() is not None:
    problems.append("без учётных данных всё равно полез в сеть")
print("\n  без учётных данных: в сеть не ходит")

sys.exit(report("запросы к GameJolt", problems))
