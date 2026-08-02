"""Запросы к GameJolt строятся так же, как их строил py_gjapi.

Проверить их вживую нельзя — нужен ключ игры и сеть, — поэтому сверяем то,
что можно: адрес и подпись. Ошибка в подписи означала бы, что сервер молча
отвергает все трофеи.
"""
import hashlib
import sys
import urllib.parse

from harness import report

from data.python import gamejolt

#: Ник латиницей — только такие py_gjapi и умел, поэтому сверяемся на нём
USERNAME, TOKEN, KEY, GAME = "binko", "token123", "key456", 790394


def like_py_gjapi(method, **values):
    """Как адрес собирал py_gjapi: руками, в порядке аргументов"""
    address = f"http://gamejolt.com/api/game/v1{method}?format=json&game_id={GAME}" \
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

# Без учётных данных в сеть не ходим вовсе
gamejolt.read_credentials = lambda *a: (None, None)
gamejolt.read_key = lambda: None
if gamejolt.sign_in() is not None:
    problems.append("без учётных данных всё равно полез в сеть")
print("  без учётных данных: в сеть не ходит")

sys.exit(report("запросы к GameJolt", problems))
