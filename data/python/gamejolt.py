"""Всё, что касается GameJolt: вход, трофеи, синхронизация.

Версия для GameJolt — эксклюзив платформы, поэтому в ней есть ник игрока и
достижения, которых нет в сборке для GitHub. Различие держится здесь: этого
модуля в сборке для GitHub просто нет, а остальная игра его подключает
необязательно и без него работает офлайн.

Запросы к API — четыре штуки, поэтому свои. Раньше их делал py_gjapi:
364 строки на двадцать методов, из которых игра звала три, без таймаута
(его приходилось ставить глобально через socket) и с ошибками, которые он
возвращал словарём вместо исключения.
"""
import atexit
import datetime
import hashlib
import json
import os
import shutil
import sys
import threading
import urllib.parse
import urllib.request

from . import storage
from .place import HOME_ENV, frozen, game_folder
from .saves import (GAMEJOLT_BACKUP, PENDING_LOCK, SAVE_LOCK, foreign_achievements,
                    mark_trophy_synced, owns_trophy, package, pending_owners,
                    read_with_retries, remember_earned, staging_directory, use_package)
from .window import focused

#: Игра на GameJolt
GAME_ID = 790394

#: Учётные данные игрока кладёт рядом с игрой лаунчер GameJolt
CREDENTIALS_FILE = ".gj-credentials"

#: Приватный ключ игры. В коде его держать нельзя: он подписывает запросы от
#: имени игры, и всякий, кто его увидит, сможет выдавать трофеи и очки любому
#: игроку. В сборку он не едет — там его прочитал бы любой скачавший.
KEY_FILE = ".gj-key"
KEY_ENV = "SEA_BATTLE_GJ_KEY"

#: Прокси, который держит ключ у себя и подписывает запросы вместо игры.
#: Пустая строка — прокси не настроен; тогда игра подписывает сама, если ключ
#: лежит рядом (так удобно проверять правки на своей машине), а без ключа
#: сидит офлайн. Как поднять — server/README.md.
#:
#: Не секрет: адрес всё равно виден в исходнике сборки. Секрет — ключ, и он
#: лежит в секретах Cloudflare, куда игре ходу нет.
PROXY = "https://sb-api.zerofantasy.ru"

#: Сколько ждём ответа. Без явного таймаута urllib ждёт ответа операционной
#: системы — около 21 секунды, причём с уже открытым окном игры.
TIMEOUT = 5

#: Чем представляемся. Обязательно своим именем: за прокси стоит Cloudflare, а
#: он отклоняет запросы с подписью известных ботов. `urllib` по умолчанию шлёт
#: «Python-urllib/3.14», и на него приходил 403 с кодом 1010 — то есть игра
#: молча сидела бы офлайн, и по ней это не отличить от «нет сети».
USER_AGENT = "SeaBattle"

#: Как часто отмечаться, что игра идёт. GameJolt закрывает сессию, если её не
#: трогали две минуты, и советует отмечаться раз в полминуты.
PING = 30

#: Сколько ждём ответа, закрывая сессию на выходе. Меньше обычного: игрок уже
#: закрыл окно, и держать его ради отметки нельзя. Не успели — GameJolt
#: закроет сессию сам через две минуты без отметок.
CLOSE_WAIT = 2

#: Куда ходим напрямую, когда ключ лежит рядом (проверка правок на своей
#: машине). По https: раньше здесь стоял открытый http, и токен игрока шёл по
#: сети открытым текстом. Оба адреса проверены живьём, подпись принимается и
#: тем и другим — подпись считается по всему адресу целиком, поэтому смена
#: схемы могла что-то поломать, но не поломала.
API = "https://api.gamejolt.com/api/game/v1"

# У достижений этой сборки есть свои колонки, и база от сборки для GitHub
# сюда не годится: под номером колонки лежало бы соседнее поле
storage.require_columns("gamejolt_id", "sync")
use_package("files_gamejolt.zip", suffix="_gj")


def save_directory(shared):
    """Куда эта версия кладёт сохранение.

    Версии живут на разных площадках, но папка у них называлась одинаково и
    лежала в одном месте — «Документы/Sea Battle», — поэтому они наступали
    друг другу на сохранения: достижений у них разное число, и база одной в
    другой не годится. Эксклюзивная версия хранит своё в AppData, под тем же
    именем.
    """
    chosen = os.environ.get(HOME_ENV, "")
    root = chosen if os.path.isabs(chosen) else os.environ.get("APPDATA") or os.path.dirname(shared)
    path = os.path.join(root, os.path.basename(shared))
    if os.path.normcase(os.path.realpath(path)) == os.path.normcase(os.path.realpath(shared)):
        path += " GameJolt"

    if not os.path.isdir(path) and os.path.isdir(shared):
        adopt(shared, path)

    return path


def adopt(shared, path):
    """Забрать сохранение из общей папки, если оно от этой версии.

    Так игрок не теряет прогресс при обновлении: до сих пор его сохранение
    лежало в общей папке. Чужое не трогаем — оно принадлежит той версии.
    """
    def suitable(source):
        achievements = os.path.join(source, "achievements.sqlite")
        try:
            with open(achievements, "rb"):
                pass
        except FileNotFoundError:
            return False
        ids, _titles_ok = storage.inspect_schema(achievements)
        return ids is not None and not foreign_achievements(achievements, package())

    sources = [shared]
    backup = os.path.join(shared, GAMEJOLT_BACKUP)
    if os.path.isdir(backup):
        sources.extend(os.path.join(backup, entry) for entry in sorted(os.listdir(backup), reverse=True)
                       if entry.isdecimal())

    for source in sources:
        if read_with_retries(suitable, source):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            # Иначе отказ на одном файле выглядел бы как состоявшийся переезд.
            with staging_directory(os.path.dirname(path), ".adopt-") as staging:
                incoming = os.path.join(staging, "save")
                shutil.copytree(source, incoming,
                                ignore=shutil.ignore_patterns(GAMEJOLT_BACKUP, SAVE_LOCK))
                try:
                    os.rename(incoming, path)
                except OSError:
                    if not os.path.isdir(path):
                        raise
                    # Другая копия успела перенести папку первой. Дальше
                    # обе попросят замок уже по одному и тому же пути.
            break


def beside_game(name):
    """Где искать файл, положенный рядом с игрой.

    Сперва в рабочей папке — оттуда игра берёт и `data`, — а потом там, где
    лежит сама игра. Второе нужно, когда её запускают из другого места:
    лаунчер GameJolt кладёт учётные данные рядом с игрой, а не туда, откуда
    её позвали, и файл тогда просто не находился.

    У собранной игры «рядом» — это рядом с программой: `data` и этот модуль
    сборщик прячет глубже, в папку, о которой лаунчер не знает.
    """
    root = os.path.dirname(sys.executable) if frozen() else game_folder()

    return name, os.path.join(root, name)


def read_credentials(filename=CREDENTIALS_FILE):
    """Ник и токен игрока; (None, None), если файла нет"""
    for place in beside_game(filename):
        try:
            with open(place, encoding="utf-8") as file:
                lines = file.read().split("\n")
            return lines[1].strip(), lines[2].strip()
        except (OSError, IndexError):
            continue

    return None, None


def read_key():
    """Приватный ключ игры — из окружения или из файла рядом с игрой"""
    key = os.environ.get(KEY_ENV)
    if key:
        return key.strip()

    for place in beside_game(KEY_FILE):
        try:
            with open(place, encoding="utf-8") as file:
                return file.read().strip()
        except OSError:
            continue

    return None


class Client:
    """Запросы к GameJolt: напрямую с ключом или через прокси без него"""

    def __init__(self, username, token, key=None, game_id=GAME_ID, proxy=""):
        self.username = username
        self.token = token
        self.key = key
        self.game_id = game_id
        self.proxy = proxy

    def url(self, method, **values):
        """Адрес запроса.

        Через прокси — только сам метод: ник, токен и что просим уезжают
        телом, а номер игры и подпись добавит он. Ключа у игры при этом нет
        вовсе, и подделать запрос из неё нечем.

        Напрямую — как раньше: подпись это md5 от адреса вместе с приватным
        ключом, так GameJolt отличает запрос от игры от запроса от кого
        угодно. Этот путь остался для проверки правок на своей машине; в
        сборку ключ не едет.
        """
        if self.proxy:
            return f"{self.proxy.rstrip('/')}{method}"

        query = urllib.parse.urlencode({"format": "json", "game_id": self.game_id,
                                        "username": self.username, "user_token": self.token,
                                        **values})
        address = f"{API}{method}?{query}"

        return f"{address}&signature={hashlib.md5((address + self.key).encode()).hexdigest()}"

    def request(self, method, **values):
        """Запрос целиком: куда, чем и с чем.

        Через прокси ник и токен идут телом, а не в адресе: адреса попадают в
        журналы — и Cloudflare, и `wrangler tail`, — а тела нет. Токен игрока
        хоть и не пароль, но с ним можно выдавать трофеи от его имени.
        """
        address = self.url(method, **values)
        headers = {"User-Agent": USER_AGENT}

        if not self.proxy:
            return urllib.request.Request(address, headers=headers)

        body = urllib.parse.urlencode({"username": self.username,
                                       "user_token": self.token, **values})

        return urllib.request.Request(address, data=body.encode("utf-8"), headers=headers)

    def ask(self, method, timeout=None, **values):
        """Ответ API; None, если не дозвонились или ответ невнятный"""
        try:
            with urllib.request.urlopen(self.request(method, **values),
                                        timeout=timeout or TIMEOUT) as answer:
                return json.loads(answer.read().decode("utf-8"))["response"]
        except Exception:
            return None  # сеть подвела — игра продолжается офлайн

    @staticmethod
    def succeeded(response):
        """API отдаёт success строкой, а непустая строка "false" истинна"""
        return response is not None and response.get("success") == "true"

    def authenticate(self):
        """Проверить, что ник и токен настоящие"""
        return self.succeeded(self.ask("/users/auth/"))

    def add_achieved(self, trophy_id):
        """Выдать трофей"""
        return self.succeeded(self.ask("/trophies/add-achieved/", trophy_id=trophy_id))

    def trophies(self):
        """Какие трофеи у игрока уже есть: id -> когда получен или None.

        `achieved` — не «да/нет», а либо строка «false», либо когда получен:
        «3 years ago», «1 hour ago». Сравнение с «true» не совпадало никогда,
        и игра считала, что на сервере у игрока нет ни одного трофея: вместо
        «уже совпадает» она каждый раз отправляла все выполненные заново.

        Точной даты API не отдаёт вовсе — у трофея всего шесть полей, и
        времени среди них только эта фраза.
        """
        response = self.ask("/trophies/")
        if not self.succeeded(response):
            return None

        return {int(trophy["id"]): None if str(trophy["achieved"]) == "false"
                else str(trophy["achieved"])
                for trophy in response["trophies"]}


def sign_in():
    """Войти на GameJolt; None, если не с чем или не вышло.

    Без ника и токена в сеть не ходим вовсе. Подписать запрос нужно чем-то
    одним: либо прокси делает это за нас, либо ключ лежит рядом.
    """
    username, token = read_credentials()
    if not (username and token):
        return None

    key = None if PROXY else read_key()
    if not (PROXY or key):
        return None

    client = Client(username, token, key, proxy=PROXY)

    return client if client.authenticate() else None


#: Как API называет единицы времени. Точной даты он не отдаёт, только такую
#: фразу — «3 years ago», — и разбор держим здесь, чтобы английские причуды
#: не расползались по игре.
UNITS = ("second", "minute", "hour", "day", "week", "month", "year")

#: Месяцы коротко: в дате — родительным («28 сент.»), рядом с годом —
#: именительным («около авг. 2025»)
MONTHS = ("янв.", "февр.", "марта", "апр.", "мая", "июня",
          "июля", "авг.", "сент.", "окт.", "нояб.", "дек.")
MONTHS_ALONE = ("янв.", "февр.", "март", "апр.", "май", "июнь",
                "июль", "авг.", "сент.", "окт.", "нояб.", "дек.")


def earned_on(phrase, today=None):
    """«3 years ago» — примерной датой: «около 2023 г.»; None, если фраза
    незнакомая.

    Прежде фразу переводили как есть — «3 года назад» — и клали в файл
    готовым текстом. Без сети она так и висела: полгода спустя пометка всё
    ещё говорила «1 год назад» на день последней сверки. Дату считаем от дня
    сверки, сейчас, пока он точно известен, — и она уже не стареет.

    Точность — та, что отдала площадка: годы и месяцы она округляет, поэтому
    там «около»; дни точны до дня. Незнакомую фразу не показываем вовсе:
    лучше пометка без времени, чем английская строка или неправда.
    """
    parts = str(phrase).split()
    if len(parts) != 3 or parts[2] != "ago":
        return None

    try:
        count = int(parts[0])
    except ValueError:
        return None

    unit = parts[1].rstrip("s")
    if unit not in UNITS:
        return None

    today = today or datetime.date.today()
    if unit == "year":
        return f"около {today.year - count} г."

    if unit == "month":
        month = today.month - 1 - count
        return f"около {MONTHS_ALONE[month % 12]} {today.year + month // 12}"

    days = {"week": 7 * count, "day": count}.get(unit, 0)
    when = today - datetime.timedelta(days=days)
    text = f"{when.day} {MONTHS[when.month - 1]}"
    if when.year != today.year:
        return f"{text} {when.year}"  # «около» здесь не влезло бы в колонку

    return f"около {text}" if unit == "week" else text


class Session:
    """Отметка «в игру играют»: по ней GameJolt считает время на странице.

    Открывается после входа, отмечается раз в полминуты своим потоком и
    закрывается на выходе. Не закроем — GameJolt закроет сам, если отметки
    не было две минуты, поэтому здесь не за что цепляться: не дозвонились и
    ладно.

    Поток демонский: он не должен держать выход из игры.
    """

    def __init__(self, client):
        self.client = client
        self.stop = threading.Event()

        #: Отметка и закрытие не идут внахлёст. Поток мог пройти ожидание,
        #: и тут игра закрывала сессию: закрытие уходило, а начатая отметка —
        #: следом за ним, по уже закрытой сессии. Закрытие ждёт, пока отметка
        #: договорит, а отметка, дождавшись очереди, смотрит, не закрыли ли
        self.talking = threading.Lock()

    def open(self):
        """Открыть сессию и начать отмечаться; False — не вышло"""
        if not self.client.succeeded(self.client.ask("/sessions/open/")):
            return False

        threading.Thread(target=self.keep, daemon=True).start()
        atexit.register(self.close)

        return True

    def keep(self):
        """Отмечаться, пока игра идёт"""
        while not self.stop.wait(PING):
            with self.talking:
                if self.stop.is_set():
                    return  # закрыли, пока ждали очереди, — отмечать нечего

                # Свёрнутую и забытую игру площадка не должна считать игрой:
                # у отметки для того и есть «отвлёкся». Иначе оставленное на
                # ночь окно накрутило бы восемь часов игрового времени.
                answer = self.client.ask("/sessions/ping/",
                                         status="active" if focused() else "idle")

                # Отказ на отметку значит, что сессии больше нет, — площадка
                # так и отвечает: «откройте новую». Две минуты без отметок —
                # ноутбук спал, пропадала сеть — или перезапуск, при котором
                # закрытие от прежней копии игры дошло позже нашего открытия.
                # Прежде ответ не смотрели, и время больше не считалось до
                # конца игры. Не дозвонились вовсе (None) — это не отказ
                if answer is not None and not self.client.succeeded(answer) \
                        and not self.stop.is_set():
                    self.client.ask("/sessions/open/")

    def close(self):
        """Закрыть сессию. Ждём мало: игрок уже закрыл окно"""
        if self.stop.is_set():
            return

        self.stop.set()

        # Начатую отметку дослушиваем, но не дольше, чем ждём само закрытие:
        # повисшая на сети отметка не должна держать выход из игры
        waited = self.talking.acquire(timeout=CLOSE_WAIT)
        try:
            self.client.ask("/sessions/close/", timeout=CLOSE_WAIT)
        finally:
            if waited:
                self.talking.release()


def sync(path_achievements, client):
    """Свести локальные достижения с трофеями GameJolt.

    Сюда попадает то, что не доехало раньше: игра не ждёт ответа сервера в
    момент выдачи, поэтому неотправленное лежит с отметкой sync = 0 до
    следующего запуска.
    """
    by_trophy = client.trophies()
    if by_trophy is None:
        return

    # Что площадка уже засчитала, запоминаем рядом с сохранением. «Начать
    # новую игру» стирает достижения начисто, и заработать их придётся
    # заново — но на GameJolt они остаются, и списку стоит об этом сказать:
    # иначе кажется, будто пропали и там.
    #
    # Чьи они — тоже: файл лежит в общей папке, и без имени второй игрок на
    # том же компьютере без сети видел бы пометки первого
    remember_earned(os.path.dirname(path_achievements),
                    {trophy: earned_on(when) for trophy, when in by_trophy.items()
                     if when is not None},
                    player=client.username)

    with PENDING_LOCK:
        rows = storage.sync_state(path_achievements)
        owners = pending_owners(os.path.dirname(path_achievements))

    for achievement_id, trophy_id, progress, synced in rows:
        if synced or trophy_id not in by_trophy:
            continue

        # Уже совпадает — отмечаем, но только если игра не выдала достижение,
        # пока мы шли по снимку: тогда отправка уже её забота
        completed_here = progress == 1
        if completed_here and not owns_trophy(owners.get(str(achievement_id)), client.username):
            continue
        if (completed_here == (by_trophy[trophy_id] is not None)
                or completed_here and client.add_achieved(trophy_id)):
            mark_trophy_synced(path_achievements, achievement_id, progress, client.username)
