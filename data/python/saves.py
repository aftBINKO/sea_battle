"""Файлы сохранения игрока и то, что в них считается допустимым.

Здесь нет ни окна, ни pygame — только чтение и запись того, что лежит у
игрока в папке, разбор эталонных пакетов и проверка, что сохранение годится
этой версии игры.
"""
import errno
import json
import math
import os
import tempfile
import shutil
import sqlite3
import threading
import time

from contextlib import contextmanager
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

from . import storage

if os.name == "nt":
    import msvcrt
else:
    import fcntl


SAVE_LOCK = ".sea-battle.lock"
_save_locks = {}


def lock_save_directory(path, restarted=False):
    """Ложь только если папку всё ещё держит другая копия игры."""
    path = os.path.normcase(os.path.realpath(path))
    if path in _save_locks:
        return True

    try:
        file = open(os.path.join(path, SAVE_LOCK), "a+b")
    except OSError:
        return True

    # На Windows можно запереть байт за концом пустого файла. Файл не
    # удаляем: иначе две копии могли бы запереть уже разные файлы по одному
    # пути. Дескриптор остаётся открыт даже при закрытии сессии GameJolt
    # на выходе, а после падения его освобождает сама система.
    deadline = time.monotonic() + (10 if restarted else 2.5)
    while True:
        try:
            if os.name == "nt":
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                file.close()
                return True
            left = deadline - time.monotonic()
            if left <= 0:
                file.close()
                return False
            time.sleep(min(0.05, left))
        else:
            _save_locks[path] = file
            return True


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


def replace_file(source, target):
    """Дать антивирусу или облачному клиенту время отпустить файл."""
    for pause in (0.05, 0.1, 0.2, 0.4, None):
        try:
            os.replace(source, target)
            return
        except OSError:
            if pause is None:
                raise
            time.sleep(pause)


def write_json(path, data):
    """Подменить сохранение только после полной записи временного файла.

    Прежняя запись с «w» сначала обнуляла файл. Обрыв оставлял обрезанный
    JSON, и при следующем запуске эталон стирал весь прогресс.
    """
    directory = os.path.dirname(path) or "."
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=directory,
                                         delete=False, suffix=".tmp") as file:
            temporary = file.name
            json.dump(data, file, ensure_ascii=False, indent="\t")
            file.flush()
            os.fsync(file.fileno())
        replace_file(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                pass  # отказ уборки не должен заслонить ошибку записи


#: Трофеи, которые площадка уже засчитала игроку. Лежат рядом с сохранением
#: отдельным файлом, а не колонкой в базе: колонка потребовала бы миграции у
#: всех, кто уже играет, а без этого списка игра просто не рисует пометок.
EARNED_FILE = "earned.json"

#: База и очередь меняются при выдаче, сверке и сбросе. Сетевой запрос
#: держать под этим замком нельзя: он задержал бы выдачу в главном потоке.
PENDING_FILE = "pending-trophies.json"
PENDING_LOCK = threading.Lock()


def pending_owners(path):
    """Номер местного достижения → ник. У старых сохранений файла нет.

    Испорченный файл — всё равно что никакого: владельцы забыты, и трофеи
    уйдут тому, кто вошёл, как уходили раньше. Отказ стоил бы дороже — файл
    читают при каждой выдаче, и игра перестала бы выдавать достижения вовсе.
    """
    try:
        with open(os.path.join(path, PENDING_FILE), encoding="utf-8") as file:
            owners = json.load(file)
    except (FileNotFoundError, ValueError):
        return {}
    if not isinstance(owners, dict):
        return {}
    return {key: name for key, name in owners.items() if isinstance(name, str)}


def remember_pending(path, achievement_id, player):
    """Записать владельца перед выдачей достижения, под PENDING_LOCK."""
    owners = pending_owners(path)
    key = str(achievement_id)
    if player:
        owners[key] = player
    elif key in owners:
        del owners[key]
    else:
        return
    write_json(os.path.join(path, PENDING_FILE), owners)


def owns_trophy(owner, player):
    return not owner or owner.casefold() == player.casefold()


def mark_trophy_synced(base, achievement_id, progress, player):
    """Проверить владельца и прогресс ещё раз после запроса к площадке."""
    path = os.path.dirname(base)
    with PENDING_LOCK:
        owners = pending_owners(path)
        key = str(achievement_id)
        owner = owners.get(key) if progress == 1 else None
        if owns_trophy(owner, player) and storage.set_synced_if(base, achievement_id, progress):
            if owner:
                del owners[key]
                write_json(os.path.join(path, PENDING_FILE), owners)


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


def refresh_config(path):
    """Добавить настройки новой версии одной атомарной подменой."""
    with ZipFile(package()) as archive:
        settings = json.loads(archive.read("config.json"))
    settings.update(get_values(path, a=True, d=True))
    settings["version"] = version()
    write_json(path, settings)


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


def add_game(statistic, win, difficulty):
    """Добавить партию в общий итог и разбивку. Пишет файл тот, кто зовёт."""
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


def reward_achievement(path, achievement_id, xp):
    """Опыт и отметка о награде должны пережить запись вместе."""
    statistic = get_values(path, a=True, d=True)
    rewarded = set(statistic.get("rewarded", []))
    rewarded.add(achievement_id)
    statistic["XP"] = int(statistic["XP"]) + xp
    statistic["rewarded"] = sorted(rewarded)
    write_json(path, statistic)


def reconcile_rewards(path, achievements):
    """Закончить выдачу опыта, если игра закрылась после записи базы."""
    statistic = read_with_retries(get_values, path, a=True, d=True)
    completed = read_with_retries(storage.completed_rewards, achievements)
    recorded = statistic.get("rewarded")
    if not isinstance(recorded, list) or any(type(number) is not int for number in recorded):
        # В старой версии отметок не было: исторический опыт уже начислен.
        statistic["rewarded"] = sorted(completed)
    else:
        rewarded = set(recorded)
        pending = completed.keys() - rewarded
        if not pending:
            return
        statistic["XP"] = int(statistic["XP"]) + sum(completed[i] for i in pending)
        statistic["rewarded"] = sorted(rewarded | pending)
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


def make_staging(path, prefix):
    """На Windows сохранить наследуемые права папки сохранения."""
    # mkdtemp задаёт закрытый ACL, который при подмене переезжает с файлом.
    staging = os.path.join(path, f"{prefix}{uuid4().hex}")
    os.mkdir(staging)
    return staging


@contextmanager
def staging_directory(path, prefix):
    staging = make_staging(path, prefix)
    try:
        yield staging
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def reset_saves(archive, path, *names, a=False, prepare=None):
    """Распаковать сброс рядом и вернуть прежние файлы при отказе подмены."""
    with PENDING_LOCK:
        _reset_saves(archive, path, names, a, prepare)


def _reset_saves(archive, path, names, a, prepare):
    staging = make_staging(path, ".reset-")
    keep_originals = False
    try:
        incoming = os.path.join(staging, "incoming")
        originals = os.path.join(staging, "originals")
        os.mkdir(originals)
        try:
            extract_files(archive, incoming, *names, a=a)
        except (BadZipFile, KeyError) as error:
            raise OSError("Не удалось распаковать эталонное сохранение") from error
        names = tuple(os.listdir(incoming)) if a else names
        if prepare is not None:
            prepare(incoming)

        # Очередь относится к старой базе. Подменяем её вместе с базой,
        # чтобы при отказе сброса сохранились и достижения, и их владельцы.
        if "achievements.sqlite" in names and os.path.isfile(os.path.join(path, PENDING_FILE)):
            write_json(os.path.join(incoming, PENDING_FILE), {})
            names = (*names, PENDING_FILE)

        existing = set()
        if len(names) > 1:
            for name in names:
                try:
                    shutil.copy2(os.path.join(path, name), os.path.join(originals, name))
                except FileNotFoundError:
                    continue
                existing.add(name)

        replaced = []
        try:
            for name in names:
                replace_file(os.path.join(incoming, name), os.path.join(path, name))
                replaced.append(name)
        except OSError:
            for name in reversed(replaced):
                target = os.path.join(path, name)
                try:
                    if name in existing:
                        replace_file(os.path.join(originals, name), target)
                    else:
                        os.unlink(target)
                except OSError as error:
                    keep_originals = True
                    print(f"Не удалось вернуть {name}: {error}. Копии в {originals}")
            raise
    finally:
        if not keep_originals:
            shutil.rmtree(staging, ignore_errors=True)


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
    "vsync": ([False, True], False),
    "smoothing": ([False, True], True),
    "animation": ([False, True], True),
    "rumble": ([False, True], True),
}


#: Настройки, от которых зависит, каким окном откроется игра. Потеряв их,
#: запуск подбирает режим под монитор заново — как при самом первом.
SCREEN_SETTINGS = ("screensize", "screenmode")


def repair_settings(path_config):
    """Заменить незнакомые значения настроек исходными, вернуть их имена"""
    values = read_with_retries(get_values, path_config, a=True, d=True)
    fixed = {key: default for key, (allowed, default) in SETTING_VALUES.items()
             if key in values and (values[key] not in allowed or
                                   isinstance(default, bool) and type(values[key]) is not bool)}

    if fixed:
        values.update(fixed)
        write_json(path_config, values)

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


#: Снимки прежних сохранений GameJolt из общей папки «Документы».
GAMEJOLT_BACKUP = "gamejolt-backup"
SAVE_FILES = ("config.json", "achievements.sqlite", "statistic.json")


def foreign_achievements(path_achievements, archive):
    """Есть ли в базе достижения, которых эта сборка не знает.

    База GameJolt может содержать все нужные GitHub-версии колонки. По
    одним колонкам она проходит проверку, а игра падает на чужой картинке.
    """
    with reference_database(archive) as reference:
        return not storage.achievement_ids(path_achievements) <= storage.achievement_ids(reference)


def archive_gamejolt(path):
    """Сохранить комплект целиком до замены чужой базы."""
    directory = os.path.join(path, GAMEJOLT_BACKUP)
    os.makedirs(directory, exist_ok=True)
    with staging_directory(directory, ".copy-") as staging:
        snapshot = os.path.join(staging, "save")
        os.mkdir(snapshot)
        for name in SAVE_FILES:
            try:
                shutil.copy2(os.path.join(path, name), os.path.join(snapshot, name))
            except FileNotFoundError:
                # У старого сохранения часть файлов могла уже отсутствовать.
                continue
        os.rename(snapshot, os.path.join(directory, str(time.time_ns())))


def backup_corrupted(path, name):
    """Оставить до трёх последних версий повреждённого файла."""
    directory = os.path.join(path, "backup")
    try:
        os.makedirs(directory, exist_ok=True)
        with staging_directory(directory, ".copy-") as staging:
            copy = os.path.join(staging, name)
            shutil.copyfile(os.path.join(path, name), copy)
            os.rename(copy, os.path.join(directory, f"{name}.{time.time_ns()}"))
        copies = sorted(entry for entry in os.listdir(directory)
                        if entry.startswith(f"{name}."))
        for old in copies[:-3]:
            os.unlink(os.path.join(directory, old))
    except OSError as error:
        print(f"Не удалось сохранить копию {name}: {error}")


def inspect_save(target, name, reference_ids):
    """Отличить отсутствие файла, порчу и чужую базу от отказа чтения."""
    try:
        with open(target, encoding="utf-8") as file:
            if name in SAVE_KEYS:
                data = json.load(file)
                if not isinstance(data, dict) or not all(key in data for key in SAVE_KEYS[name]):
                    return "broken"
                return "ok"

        ids, titles_ok = storage.inspect_schema(target)
        if ids is None:
            return "broken"
        if not ids <= reference_ids:
            return "foreign"
        return "ok" if titles_ok else "titles"
    except FileNotFoundError:
        return "missing"
    except ValueError:
        return "broken"


def read_with_retries(read, *args, **kwargs):
    """Повторить чтение занятого файла, не принимая отказ за порчу."""
    for pause in (0.2, 0.45, 0.75, None):
        try:
            return read(*args, **kwargs)
        except (OSError, sqlite3.DatabaseError) as error:
            if pause is None or (isinstance(error, sqlite3.DatabaseError)
                                 and not storage.busy(error)):
                raise
            time.sleep(pause)


def repair_breakdown(path):
    """Убрать повреждённые счётчики, сохранив пригодные значения разбивки."""
    statistic = read_with_retries(get_values, path, a=True, d=True)
    changed = False
    for key in ("level_games", "level_victories"):
        if key not in statistic:
            continue
        value = statistic[key]
        cleaned = ({level: count for level, count in value.items()
                    if type(count) is int or type(count) is float and math.isfinite(count)}
                   if isinstance(value, dict) else {})
        if cleaned != value:
            statistic[key] = cleaned
            changed = True
    if changed:
        write_json(path, statistic)


def repair_saves(path, archive, names):
    """Восстановить повреждённое и вернуть признак потери настроек экрана.

    Одной проверки наличия файла мало: оборванная запись статистики роняла
    запуск. Настройки окна подбираются заново, если починка их сбросила.
    """
    with reference_database(archive) as reference:
        reference_ids = storage.achievement_ids(reference)
        # Сначала прочесть весь комплект: занятый файл не должен приводить
        # к замене соседних файлов до того, как об этом узнает игрок.
        states = {name: read_with_retries(inspect_save, os.path.join(path, name),
                                         name, reference_ids) for name in names}
        if "foreign" in states.values():
            archive_gamejolt(path)

        # После обрыва процесса временный файл могла оставить сама игра.
        for leftover in os.listdir(path):
            if leftover.endswith(".tmp"):
                try:
                    os.unlink(os.path.join(path, leftover))
                except OSError:
                    pass

        broken, restored = [], []
        for name, state in states.items():
            if state == "titles":
                backup_corrupted(path, name)
                read_with_retries(storage.restore_titles, os.path.join(path, name), reference)
            elif state in ("missing", "broken", "foreign"):
                if state != "missing":
                    if state == "broken":
                        backup_corrupted(path, name)
                    print(f"Восстанавливаем {name} из эталона")
                    broken.append(name)
                reset_saves(archive, path, name)
                restored.append(name)

    fixed = repair_settings(os.path.join(path, "config.json"))
    if fixed:
        print(f"настройки с неизвестными значениями сброшены: {', '.join(fixed)}")
    if "statistic.json" in states:
        repair_breakdown(os.path.join(path, "statistic.json"))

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
