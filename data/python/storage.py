"""Вся работа с базой достижений.

Здесь собраны все запросы к achievements.sqlite. Раньше они были раскиданы
по экранам, склеивались f-строками и обращались к колонкам по номерам —
после появления колонки gamejolt_id номера разъехались, и выполненные
достижения перестали подниматься наверх.

Схемы двух веток различаются: в версии для GameJolt у достижений есть
gamejolt_id и sync, в версии для GitHub их нет. Различие спрятано здесь:
экраны про него не знают, а has_column проверяет наличие по факту.
"""
import sqlite3
from contextlib import contextmanager


@contextmanager
def connect(path):
    """Соединение, которое закрывается.

    sqlite3.connect в роли контекстного менеджера фиксирует транзакцию, но
    файл держит открытым, а Windows не даст его перезаписать.
    """
    connection = sqlite3.connect(path)
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def has_column(path, table, column):
    """Есть ли колонка в таблице — схемы веток различаются"""
    with connect(path) as con:
        return any(row[1] == column for row in con.execute(f"PRAGMA table_info({table})"))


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


#: Поля достижения, которые можно спросить снаружи
ACHIEVEMENT_FIELDS = ("name", "description", "image", "difficulty", "experience")


def achievement(path, achievement_id, *fields):
    """Поля достижения по его номеру"""
    if not set(fields) <= set(ACHIEVEMENT_FIELDS):
        raise ValueError(f"неизвестные поля достижения: {set(fields) - set(ACHIEVEMENT_FIELDS)}")

    with connect(path) as con:
        return con.execute(f"""SELECT {', '.join(fields)} FROM achievements
WHERE id = ?""", (achievement_id,)).fetchone()


def unlock_title(path, title_id):
    """Открыть доступ к титулу"""
    with connect(path) as con:
        con.execute("""UPDATE titles
SET completed = 1
WHERE id = ?""", (title_id,))


def achievement_count(path):
    """Сколько всего достижений"""
    with connect(path) as con:
        return con.execute("""SELECT COUNT(*) FROM achievements""").fetchone()[0]


def completed_count(path):
    """Сколько достижений выполнено"""
    with connect(path) as con:
        return con.execute("""SELECT COUNT(*) FROM achievements
WHERE progress = 1""").fetchone()[0]


def progress(path, achievement_id):
    """Прогресс достижения; None, если такого достижения нет"""
    with connect(path) as con:
        row = con.execute("""SELECT progress FROM achievements
WHERE id = ?""", (achievement_id,)).fetchone()

    return float(row[0]) if row else None


def set_progress(path, achievement_id, value):
    """Записать прогресс"""
    with connect(path) as con:
        con.execute("""UPDATE achievements
SET progress = ?
WHERE id = ?""", (value, achievement_id))


def mark_completed(path, achievement_id, completed_on):
    """Проставить дату выполнения и вернуть награду.

    Возвращает (опыт, титул, gamejolt_id); gamejolt_id равен None на ветке,
    где такой колонки нет.
    """
    with connect(path) as con:
        con.execute("""UPDATE achievements
SET date_of_completion = ?
WHERE id = ?""", (completed_on, achievement_id))

        columns = "experience, title"
        if has_column(path, "achievements", "gamejolt_id"):
            columns += ", gamejolt_id"

        row = con.execute(f"""SELECT {columns} FROM achievements
WHERE id = ?""", (achievement_id,)).fetchone()

    return row if len(row) == 3 else (row[0], row[1], None)


def set_sync(path, achievement_id, synced):
    """Отметить, доехало ли достижение до GameJolt"""
    with connect(path) as con:
        con.execute("""UPDATE achievements
SET sync = ?
WHERE id = ?""", (1 if synced else 0, achievement_id))


def sync_state(path):
    """id, gamejolt_id, прогресс и отметку синхронизации по всем достижениям"""
    with connect(path) as con:
        return con.execute("""SELECT id, gamejolt_id, progress, sync
FROM achievements""").fetchall()


#: Что подтягиваем в базу игрока при обновлении игры. Прогресс, даты и
#: отметки синхронизации не трогаем — они принадлежат игроку.
ACHIEVEMENT_TEXTS = ("name", "description")


def texts(path):
    """Тексты достижений: id -> (название, описание)"""
    with connect(path) as con:
        rows = con.execute(f"""SELECT id, {', '.join(ACHIEVEMENT_TEXTS)}
FROM achievements""").fetchall()

    return {row[0]: row[1:] for row in rows}


def update_texts(path, fresh):
    """Заменить названия и описания на эталонные, вернуть изменённые id.

    Достижения, которых у игрока нет, не добавляем: набор достижений
    меняется вместе с версией базы, а не текстами.
    """
    current = texts(path)
    updated = []

    with connect(path) as con:
        for achievement_id, new in fresh.items():
            if achievement_id not in current or current[achievement_id] == new:
                continue

            con.execute(f"""UPDATE achievements
SET {', '.join(f'{column} = ?' for column in ACHIEVEMENT_TEXTS)}
WHERE id = ?""", (*new, achievement_id))
            updated.append(achievement_id)

    return updated


#: Колонки, без которых база достижений не годится этой сборке.
#:
#: Версии для GitHub и для GameJolt хранят достижения по-разному, и база
#: от другой сборки читается, но означает не то: под номером колонки
#: лежит соседнее поле. Поэтому сверяем набор колонок, а не только то,
#: что файл открывается.
REQUIRED_COLUMNS = ("id", "name", "description", "difficulty", "progress",
                    "date_of_completion", "experience", "image", "title")


def is_readable(path):
    """Годится ли база этой сборке — так проверяем файл сохранения"""
    try:
        with connect(path) as con:
            cursor = con.execute("""SELECT * FROM achievements LIMIT 1""")
            columns = {description[0] for description in cursor.description}
    except Exception:
        return False

    return set(REQUIRED_COLUMNS).issubset(columns)
