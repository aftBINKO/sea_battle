"""Что игра видит на GameJolt: вошли ли и какие трофеи ещё не получены.

Живая проверка прокси: идёт тем же кодом, что и сама игра, с настоящими
учётными данными. Токен никуда не печатается и никуда, кроме GameJolt, не
уезжает.

    python tools/gj_status.py                      — учётные данные рядом с игрой
    python tools/gj_status.py output/gamejolt      — или в этой папке
"""
import os
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, os.getcwd())

from data.python import gamejolt


def local_achievements():
    """Название и условие каждого трофея — из эталонной базы этой сборки"""
    unpacked = tempfile.mkdtemp()
    zipfile.ZipFile(os.path.join("data", "packages", "files_gamejolt.zip")).extractall(unpacked)

    with sqlite3.connect(os.path.join(unpacked, "achievements.sqlite")) as con:
        return {trophy: (name, about) for trophy, name, about in con.execute(
            "SELECT gamejolt_id, name, description FROM achievements")}


def main():
    where = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if where is not None:
        # Учётные данные лежат рядом с собранной игрой, а запускают проверку
        # из корня проекта
        gamejolt.beside_game = lambda name: (str(where / name), name)

    username, _token = gamejolt.read_credentials()
    if not username:
        print("учётных данных не нашлось — укажите папку, где лежит "
              f"{gamejolt.CREDENTIALS_FILE}")
        return 1

    print(f"игрок: {username}")
    print(f"прокси: {gamejolt.PROXY or 'не настроен, подписываем сами'}")

    player = gamejolt.sign_in()
    if player is None:
        print("вход НЕ выполнен — игра показала бы метку offline")
        return 1

    print("вход выполнен")

    by_trophy = player.trophies()
    if by_trophy is None:
        print("список трофеев не пришёл")
        return 1

    # Площадка отвечает не «да/нет», а когда трофей получен: «3 years ago»
    # либо ничего. Складывать это числами нельзя — так проверка и падала.
    known = local_achievements()
    left = sorted((known.get(trophy, ("?", "?")), trophy)
                  for trophy, when in by_trophy.items() if when is None)
    got = sum(when is not None for when in by_trophy.values())

    print(f"\nполучено {got} из {len(by_trophy)}; осталось:")
    for (name, about), trophy in left:
        print(f"  {name:<22} {about:<44} трофей {trophy}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
