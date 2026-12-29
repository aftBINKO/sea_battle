"""Вся работа с базой достижений.

Здесь собраны все запросы к achievements.sqlite. Раньше они были раскиданы
по экранам, склеивались f-строками и обращались к колонкам по номерам —
после появления колонки gamejolt_id номера разъехались, и выполненные
достижения перестали подниматься наверх.

Схемы двух веток различаются: в версии для GameJolt у достижений есть
gamejolt_id и sync, в версии для GitHub их нет. Различие спрятано здесь:
экраны про него не знают, а запросы смотрят на список колонок по факту.
"""
import sqlite3
from contextlib import contextmanager

#: Сколько ждать занятую базу посреди игры, с. Обычные пять секунд — это
#: замерший экран, а совсем коротко нельзя: в сборке для GameJolt базу на
#: мгновение занимает поток, который отмечает отправленные трофеи, и награда
#: сорвалась бы на ровном месте
GAME_WAIT = 1


@contextmanager
def connect(path, timeout=5):
    """Соединение, которое закрывается.

    sqlite3.connect в роли контекстного менеджера фиксирует транзакцию, но
    файл держит открытым, а Windows не даст его перезаписать.
    """
    connection = sqlite3.connect(path, timeout=timeout)
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def fetch_achievements(path):
    """Все достижения: строки и карта «имя колонки — номер».

    Карту отдаём наружу, чтобы обращаться по именам, а не по номерам.
    """
    with connect(path) as con:
        cursor = con.execute("""SELECT * FROM achievements""")
        columns = {description[0]: i for i, description in enumerate(cursor.description)}
        return cursor.fetchall(), columns


def fetch_titles(path):
    """Все титулы: строки и карта колонок"""
    with connect(path) as con:
        cursor = con.execute("""SELECT * FROM titles""")
        columns = {description[0]: i for i, description in enumerate(cursor.description)}
        return cursor.fetchall(), columns


def title_names(path):
    """Названия титулов по id.

    Читаем разом: запрос на каждое достижение в каждом кадре стоил кадров.
    """
    with connect(path) as con:
        return dict(con.execute("""SELECT id, name FROM titles""").fetchall())


def title_dates(path):
    """Когда открыт каждый титул: id титула -> дата.

    Дату берём у достижения, которое титул и даёт: связь в базе обратная —
    это у достижения есть поле title, а у титула поля с достижением нет.
    Невыполненные отсеиваем: у них дата пустая.
    """
    with connect(path) as con:
        rows = con.execute("""SELECT title, date_of_completion FROM achievements
WHERE title IS NOT NULL""").fetchall()

    return {title: date for title, date in rows if date}


def title_field(path, title_id, field):
    """Одно поле титула; None, если титула нет или таблицы нет"""
    if field not in ("name", "image", "access"):
        raise ValueError(f"неизвестное поле титула: {field}")

    try:
        with connect(path) as con:
            row = con.execute(f"""SELECT {field} FROM titles
WHERE id = ?""", (title_id,)).fetchone()
    except sqlite3.OperationalError:
        return None

    return row[0] if row else None


def achievement_count(path):
    """Сколько всего достижений"""
    with connect(path) as con:
        return con.execute("""SELECT COUNT(*) FROM achievements""").fetchone()[0]


def completed_count(path, timeout=5):
    """Сколько достижений выполнено"""
    with connect(path, timeout=timeout) as con:
        return con.execute("""SELECT COUNT(*) FROM achievements
WHERE progress = 1""").fetchone()[0]


def completed_rewards(path):
    """Номер и опыт каждого выполненного достижения."""
    with connect(path) as con:
        return dict(con.execute("""SELECT id, experience FROM achievements
WHERE progress = 1"""))


def achievement_ids(path):
    """Номера всех достижений в базе"""
    with connect(path) as con:
        return {row[0] for row in con.execute("""SELECT id FROM achievements""")}


def progress(path, achievement_id):
    """Прогресс достижения; None, если такого достижения нет"""
    with connect(path, timeout=GAME_WAIT) as con:
        row = con.execute("""SELECT progress FROM achievements
WHERE id = ?""", (achievement_id,)).fetchone()

    return float(row[0]) if row else None


def set_progress(path, achievement_id, value):
    """Записать прогресс"""
    with connect(path, timeout=GAME_WAIT) as con:
        con.execute("""UPDATE achievements
SET progress = ?
WHERE id = ?""", (value, achievement_id))


def complete(path, achievement_id, completed_on):
    """Отметить достижение выполненным и вернуть всё, что о нём нужно знать.

    Одной транзакцией: дата, награда, отметка синхронизации, открытый титул
    и подпись для плашки. Раньше на это уходило пять отдельных подключений,
    и каждое сбрасывало базу на диск — из этого и складывалась заминка в тот
    момент, когда игрок получал достижение.

    Возвращает (опыт, титул, gamejolt_id, название, картинка); gamejolt_id
    равен None на ветке, где такой колонки нет.
    """
    with connect(path, timeout=GAME_WAIT) as con:
        columns = {row[1] for row in con.execute("""PRAGMA table_info(achievements)""")}
        fields = "experience, title, name, image"
        if "gamejolt_id" in columns:
            fields += ", gamejolt_id"

        con.execute("""UPDATE achievements
SET progress = 1, date_of_completion = ?
WHERE id = ?""", (completed_on, achievement_id))

        row = con.execute(f"""SELECT {fields} FROM achievements
WHERE id = ?""", (achievement_id,)).fetchone()

        if "sync" in columns:
            # Отправку в GameJolt ждать нельзя, поэтому помечаем неотправленным
            con.execute("""UPDATE achievements
SET sync = 0
WHERE id = ?""", (achievement_id,))

        experience, title, name, image = row[:4]
        if title is not None:
            con.execute("""UPDATE titles
SET completed = 1
WHERE id = ?""", (title,))

    return experience, title, (row[4] if len(row) == 5 else None), name, image


def set_sync(path, achievement_id, synced):
    """Отметить, доехало ли достижение до GameJolt"""
    with connect(path) as con:
        con.execute("""UPDATE achievements
SET sync = ?
WHERE id = ?""", (1 if synced else 0, achievement_id))


def set_synced_if(path, achievement_id, progress):
    """Отметить достижение сверенным — если прогресс всё ещё тот, что видели.

    Сверка при запуске идёт своим потоком по снимку, прочитанному заранее, а
    главный поток тем временем может выдать достижение: тогда отметка «не
    отправлено» и отправка — его, и затирать её по старому снимку нельзя.
    Иначе неудачная отправка оставалась бы помеченной отправленной навсегда.
    Правда — отметку поставили.
    """
    with connect(path) as con:
        return con.execute("""UPDATE achievements
SET sync = 1
WHERE id = ? AND progress = ?""", (achievement_id, progress)).rowcount > 0


def sync_state(path):
    """id, gamejolt_id, прогресс и отметку синхронизации по всем достижениям"""
    with connect(path) as con:
        return con.execute("""SELECT id, gamejolt_id, progress, sync
FROM achievements""").fetchall()


#: Что подтягиваем в базу игрока при обновлении игры. Прогресс, даты и
#: отметки синхронизации не трогаем — они принадлежат игроку.
ACHIEVEMENT_TEXTS = ("name", "description")

#: То же у титулов: название и чем он открывается. Прежде их не подтягивали
#: вовсе, и условие титула оставалось у игрока тем, с каким он начинал
TITLE_TEXTS = ("name", "access")


def texts(path, table="achievements", columns=ACHIEVEMENT_TEXTS):
    """Тексты записей: id -> (поля по порядку). По умолчанию — названия и
    описания достижений"""
    with connect(path) as con:
        rows = con.execute(f"""SELECT id, {', '.join(columns)}
FROM {table}""").fetchall()

    return {row[0]: row[1:] for row in rows}


def update_texts(path, fresh, table="achievements", columns=ACHIEVEMENT_TEXTS):
    """Заменить тексты на эталонные, вернуть изменённые id.

    Записи, которых у игрока нет, не добавляем: набор достижений и титулов
    меняется вместе с версией базы, а не текстами.
    """
    current = texts(path, table, columns)
    updated = []

    with connect(path) as con:
        for row_id, new in fresh.items():
            if row_id not in current or current[row_id] == new:
                continue

            con.execute(f"""UPDATE {table}
SET {', '.join(f'{column} = ?' for column in columns)}
WHERE id = ?""", (*new, row_id))
            updated.append(row_id)

    return updated


#: Колонки, без которых база достижений не годится этой сборке.
#:
#: База от другой сборки читается, но означает не то: под номером колонки
#: лежит соседнее поле. Поэтому сверяем набор колонок, а не только то, что
#: файл открывается. Сборка для GameJolt дописывает сюда свои через
#: require_columns.
REQUIRED_COLUMNS = ("id", "name", "description", "difficulty", "progress",
                    "date_of_completion", "experience", "image", "title")


def require_columns(*columns):
    """Добавить колонки, без которых база не годится этой сборке"""
    global REQUIRED_COLUMNS

    REQUIRED_COLUMNS = tuple(dict.fromkeys(REQUIRED_COLUMNS + columns))


def busy(error):
    """SQLite различает временную блокировку и повреждение базы."""
    code = getattr(error, "sqlite_errorcode", None)
    if code is not None:
        return code & 0xFF in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
    return any(word in str(error).lower() for word in ("busy", "locked"))


TITLE_COLUMNS = {"id", "name", "access", "image", "completed"}


def inspect_schema(path):
    """Вернуть номера достижений и пригодность таблицы титулов."""
    try:
        # Занятую базу проверяем несколько раз на уровне сохранения.
        with connect(path, timeout=0.1) as con:
            if con.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                return None, False
            columns = {row[1] for row in con.execute("PRAGMA table_info(achievements)")}
            if not set(REQUIRED_COLUMNS) <= columns:
                return None, False
            # quick_check читает структуру страниц, но не декодирует тексты.
            ids = {row[0] for row in con.execute("SELECT id, * FROM achievements")}
            titles = {row[1] for row in con.execute("PRAGMA table_info(titles)")}
            if titles:
                con.execute("SELECT * FROM titles").fetchall()
            return ids, TITLE_COLUMNS <= titles
    except sqlite3.DatabaseError as error:
        code = (getattr(error, "sqlite_errorcode", None) or 0) & 0xFF
        if busy(error) or code in (sqlite3.SQLITE_CANTOPEN, sqlite3.SQLITE_PERM,
                                   sqlite3.SQLITE_READONLY, sqlite3.SQLITE_IOERR,
                                   sqlite3.SQLITE_AUTH):
            raise
        return None, False
    except MemoryError:
        # Из повреждённого файла SQLite может прочитать неверный размер записи.
        return None, False


def restore_titles(path, reference):
    """Вернуть таблицу титулов, сохранив достижения и открытые ими титулы."""
    with connect(reference) as con:
        schema = con.execute("SELECT sql FROM sqlite_master WHERE name = 'titles'").fetchone()[0]
        cursor = con.execute("SELECT * FROM titles")
        columns = ", ".join(column[0] for column in cursor.description)
        rows = cursor.fetchall()
        placeholders = ", ".join("?" for _ in cursor.description)
    with connect(path, timeout=0.1) as con:
        con.execute("BEGIN")
        con.execute("DROP TABLE IF EXISTS titles")
        con.execute(schema)
        con.executemany(f"INSERT INTO titles ({columns}) VALUES ({placeholders})", rows)
        con.execute("""UPDATE titles
SET completed = id IN (SELECT title FROM achievements WHERE progress = 1 AND title IS NOT NULL)""")


def is_readable(path):
    """Годится ли база этой сборке — так проверяем файл сохранения."""
    ids, titles_ok = inspect_schema(path)
    return ids is not None and titles_ok
