"""Файлы сохранения игрока и то, что в них считается допустимым.

Здесь нет ни окна, ни pygame — только чтение и запись того, что лежит у
игрока в папке, разбор эталонных пакетов и проверка, что сохранение годится
этой версии игры.
"""
import json
import os
import tempfile

from contextlib import contextmanager
from zipfile import ZipFile

from . import storage


#: Версия сохранений. У сборки для GameJolt к ней дописан суффикс: наборы
#: достижений у изданий разные, и по версии в config.json видно, из какого
#: издания сохранение. Пока обе сборки собирались из своих исходников,
#: суффикс просто стоял в этой строке; с объединением кода он потерялся.
_version = "1.4"

#: Эталонные сохранения. У сборки для GameJolt свой набор достижений, поэтому
#: и пакет свой: её модуль подменяет этот путь при подключении.
_package = os.path.join("data", os.path.join("packages", "files_github.zip"))


def use_package(name, suffix=""):
    """Взять эталонные сохранения другого издания и пометить его версию"""
    global _package, _version

    _package = os.path.join("data", os.path.join("packages", name))
    _version = _version.split("_")[0] + suffix


def version():
    """Версия сохранений этого издания.

    Функцией, а не строкой: издание подключается позже, чем окно, и
    импортированное значение осталось бы от версии для GitHub.
    """
    return _version


def package():
    """Путь к эталонным сохранениям этой сборки"""
    return _package


def write_json(path, data):
    """Записать файл сохранения так, чтобы он не мог остаться недописанным.

    Пишем рядом во временный файл и подменяем им старый одним движением —
    os.replace атомарен. Прежняя запись открывала файл на «w», то есть
    сначала обнуляла его: обрыв на середине (выключили питание, сняли
    процесс) оставлял обрезанный файл, а он потом заменялся эталонным —
    вместе со всем прогрессом игрока.
    """
    directory = os.path.dirname(path) or "."
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=directory,
                                     delete=False, suffix=".tmp") as file:
        json.dump(data, file, ensure_ascii=False, indent="\t")
        file.flush()
        os.fsync(file.fileno())  # иначе подменим файл содержимым из кэша
        temporary = file.name

    try:
        os.replace(temporary, path)
    except OSError:
        os.unlink(temporary)
        raise


#: Трофеи, которые площадка уже засчитала игроку. Лежат рядом с сохранением
#: отдельным файлом, а не колонкой в базе: колонка потребовала бы миграции у
#: всех, кто уже играет, а без этого списка игра просто не рисует пометок.
EARNED_FILE = "earned.json"


def remember_earned(path, trophies, player=None):
    """Запомнить, что у игрока уже есть на площадке и когда получено.

    `trophies` — номер трофея и когда он получен, готовой строкой. Когда
    площадка времени не сказала или сказала непонятно, кладём пустое: пометка
    будет без времени. `player` — чьи это трофеи: файл один на всю папку
    сохранений, а играть на одном компьютере могут разные люди.
    """
    try:
        with open(os.path.join(path, EARNED_FILE), "w", encoding="utf-8") as file:
            json.dump({"player": player or "",
                       "trophies": {str(trophy): when or ""
                                    for trophy, when in trophies.items()}},
                      file, ensure_ascii=False)
    except OSError:
        pass  # не записалось — в следующий раз; пометок просто не будет


def earned_before(path, player=None):
    """Что площадка засчитала и когда: номер трофея -> строка.

    Пусто, если не знаем — файла нет, игра ни разу не выходила в сеть — или
    файл записан для другого игрока: без сети иначе второй игрок на том же
    компьютере видел бы пометки первого. Файл прежней версии не знает, чей
    он: его показываем как раньше, до первой сверки, которая его перепишет
    """
    try:
        with open(os.path.join(path, EARNED_FILE), encoding="utf-8") as file:
            data = json.load(file)

        if isinstance(data, dict) and isinstance(data.get("trophies"), dict):
            owner, trophies = data.get("player") or "", data["trophies"]
        else:
            owner, trophies = "", data

        if owner and owner != player:
            return {}

        return {int(trophy): when for trophy, when in trophies.items()}
    except (OSError, ValueError, AttributeError):
        return {}


def get_values(path, *values, a=False, d=False):  # a = all, d = dict
    """Функция получает значения переменных в файле"""
    with open(path, encoding="utf-8") as file:
        js = json.load(file)

        if d:
            vals = {}
            if a:
                for key in js.keys():
                    vals[key] = js[key]
            else:
                for value in values:
                    vals[value] = js[value]
        else:
            vals = []
            if a:
                for value in js.values():
                    vals.append(value)
            else:
                for value in values:
                    vals.append(js[value])

        return vals


def set_values(path, values: dict):
    """Функция ставит переменные в файле"""
    with open(path, encoding="utf-8") as file_read:
        js = json.load(file_read)

    for value in values.keys():
        js[value] = values[value]

    write_json(path, js)


def set_statistic(path, value, key="XP", add=True, t=None):
    """Функция устанавливает либо добавляет значение статистики"""
    if t is None:
        t = type(value)
    with open(path, encoding="utf-8") as statistic_for_read:
        statistic = json.load(statistic_for_read)

    # Счётчика может не быть: новые ключи приходят с версией, а сохранение
    # остаётся от прежней — тогда начинаем с нуля
    if add:
        statistic[key] = t(int(statistic.get(key, 0)) + value)
    else:
        statistic[key] = t(value)

    write_json(path, statistic)


def record_game(path, win, difficulty):
    """Записать общий итог и разбивку партии одной записью сохранения."""
    statistic = get_values(path, a=True, d=True)
    statistic["games"] = int(statistic["games"]) + 1

    if win is not None:
        key = "victories" if win else "defeats"
        statistic[key] = int(statistic[key]) + 1

        # В старых сохранениях разбивки нет, а у «Добычи» нет побед и поражений.
        level = str(difficulty)
        games = statistic.setdefault("level_games", {})
        victories = statistic.setdefault("level_victories", {})
        games[level] = games.get(level, 0) + 1
        if win:
            victories[level] = victories.get(level, 0) + 1

    write_json(path, statistic)


MAX_LEVEL = 100


def xp_level(xp):
    """Уровень, опыт внутри уровня и порог. На потолке XP остаётся сверх порога."""
    for level in range(MAX_LEVEL):
        requirement = 100 * (level + 1)
        if xp < requirement:
            return level, xp, requirement
        xp -= requirement
    return MAX_LEVEL, xp, requirement


def format_xp(path):
    """Функция возвращает отформатированный уровень"""
    level, xp, requirement = xp_level(get_values(path, "XP")[0])
    progress = f"{xp}/{requirement}" if level < MAX_LEVEL else str(xp)
    return f"{level} LVL\n{progress} XP", level, xp, requirement


def get_setting(path_config, key, default):
    """Значение настройки; отсутствующий ключ — не повод падать.

    Новые настройки приезжают в config.json вместе со сменой версии, но
    файл может прийти и от сборки, где их ещё не было.
    """
    try:
        return get_values(path_config, key)[0]
    except KeyError:
        return default


def extract_files(path_archive, path_extract, *values, a=False):
    """Функция распаковывает нужные файлы"""
    with ZipFile(path_archive, "r") as archive:
        if a:
            archive.extractall(path_extract)
        else:
            for file in values:
                archive.extract(file, path_extract)


#: Ключи, без которых файл сохранения считается испорченным
SAVE_KEYS = {
    "config.json": ("version", "screensize", "screenmode", "fps", "difficulty", "theme"),
    "statistic.json": ("XP", "title", "games", "victories", "defeats",
                       "impossible_levels", "completed_achievements", "mission"),
}


#: Полноэкранные разрешения и пропорции, которые они дают. Все укладываются
#: в диапазон, который холст умеет занимать целиком, — от 5:4 до 32:9; за ним
#: остались бы поля по краям.
#:
#: 1280x1024 добавлено последним, вместе с нижним пределом 5:4. До того у
#: монитора этой формы своего разрешения в списке не было вовсе: при первом
#: запуске игра предлагала ему 1280x800, то есть 16:10 на экране 5:4, и
#: растягивал картинку уже сам монитор.
SCREEN_SIZES = {
    "1024x768": "4:3",
    "1280x720": "16:9",
    "1280x800": "16:10",
    "1280x1024": "5:4",
    "1366x768": "16:9",
    "1440x900": "16:10",
    "1600x900": "16:9",
    "1600x1200": "4:3",
    "1680x1050": "16:10",
    "1920x1080": "16:9",
    "1920x1200": "16:10",
    "2560x1080": "21:9",
    "2560x1440": "16:9",
}


#: Допустимые значения настроек. Экран настроек подставляет вместо чужого
#: значения исходное, но в самом файле оставалось прежнее, и остальная игра
#: продолжала его читать: тема «чтоугодно» давала ночной фон, пока игрок не
#: нажмёт «Применить».
SETTING_VALUES = {
    "screensize": (list(SCREEN_SIZES), "1366x768"),
    "screenmode": (["window", "noframe", "fullscreen"], "window"),
    "fps": ([30, 60, 90, 120], 60),
    "volume": (list(range(0, 101, 10)), 100),
    "difficulty": (["easiest", "easy", "normal", "hard", "impossible"], "normal"),
    "theme": (["day", "night", "by_time_of_day"], "by_time_of_day"),
}


#: Настройки, от которых зависит, каким окном откроется игра. Потеряв их,
#: запуск подбирает режим под монитор заново — как при самом первом.
SCREEN_SETTINGS = ("screensize", "screenmode")


def repair_settings(path_config):
    """Заменить незнакомые значения настроек исходными, вернуть их имена"""
    values = get_values(path_config, a=True, d=True)
    fixed = {key: default for key, (allowed, default) in SETTING_VALUES.items()
             if values.get(key) not in allowed}

    if fixed:
        set_values(path_config, fixed)

    return sorted(fixed)


@contextmanager
def reference_database(archive):
    """Эталонная база достижений из пакета, распакованная во временный файл"""
    with ZipFile(archive) as package:
        reference = package.read("achievements.sqlite")

    with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as file:
        file.write(reference)
        path = file.name

    try:
        yield path
    finally:
        os.unlink(path)


def foreign_achievements(path_achievements, archive):
    """Есть ли в базе достижения, которых эта сборка не знает.

    Версии для GitHub и для GameJolt пишут в одну папку сохранений, а
    достижений у них разное число. Проверки колонок мало: у базы от GameJolt
    их даже больше, чем нужно сборке для GitHub, и та бралась за неё охотно —
    а потом падала на первой же картинке достижения, которого у неё нет.
    """
    try:
        with reference_database(archive) as reference:
            return not storage.achievement_ids(path_achievements) <= \
                storage.achievement_ids(reference)
    except Exception:
        return False  # прочесть не вышло — этим займётся проверка читаемости


def repair_saves(path, archive, names):
    """Заменить испорченные файлы сохранений эталонными.

    Раньше при запуске проверялось только наличие файлов. Статистика
    переписывается после каждой партии, и файл, оборванный на середине
    записи (выключили питание, снял процесс), ронял игру на старте с
    JSONDecodeError. Починить это из игры было нельзя — она не запускалась.

    Возвращает испорченные файлы и признак того, что настройки экрана
    потерялись: config.json подменили эталонным или его значения сбросили.
    По этому признаку запуск подбирает режим под монитор заново — иначе
    после починки игрок оказывался в окне 1366x768 на любом мониторе.
    """
    # Хвосты от записи, оборванной вместе с игрой: сама запись их подменой
    # убирает, но упавший процесс оставляет их лежать у игрока в папке
    for leftover in os.listdir(path):
        if leftover.endswith(".tmp"):
            os.unlink(os.path.join(path, leftover))

    broken, restored = [], []
    for name in names:
        target = os.path.join(path, name)

        if not os.path.isfile(target):
            extract_files(archive, path, name)
            restored.append(name)
            continue

        try:
            if name in SAVE_KEYS:
                with open(target, encoding="utf-8") as file:
                    data = json.load(file)
                missing = [key for key in SAVE_KEYS[name] if key not in data]
                if missing:
                    raise ValueError(f"нет ключей: {', '.join(missing)}")
            elif not storage.is_readable(target):
                raise ValueError("база достижений не читается")
            elif foreign_achievements(target, archive):
                raise ValueError("база достижений от другой версии игры")
        except Exception as error:
            print(f"{name} повреждён ({error}), восстанавливаем исходный")
            extract_files(archive, path, name)
            broken.append(name)
            restored.append(name)

    fixed = repair_settings(os.path.join(path, "config.json"))
    if fixed:
        print(f"настройки с неизвестными значениями сброшены: {', '.join(fixed)}")

    screen_lost = "config.json" in restored or any(key in fixed for key in SCREEN_SETTINGS)

    return broken, screen_lost


def sync_achievement_texts(path_achievements, archive):
    """Обновить названия и описания достижений — и названия и условия
    титулов — из эталонной базы. Вернуть изменённые достижения.

    Миграция версии переносит только config.json, поэтому переименованное
    достижение у старых игроков так и осталось бы под прежним именем.
    """
    with reference_database(archive) as reference:
        updated = storage.update_texts(path_achievements, storage.texts(reference))
        titles = ("titles", storage.TITLE_TEXTS)
        storage.update_texts(path_achievements, storage.texts(reference, *titles), *titles)

    return updated
