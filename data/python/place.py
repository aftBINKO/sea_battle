"""Где на этой системе что лежит: файлы самой игры и папка для сохранений.

Игра писалась под Windows, и оба ответа были вшиты в неё: картинки и звуки
она брала из рабочей папки, а «Документы» спрашивала у самой Windows. На Mac
и Linux первое не находило ни одной картинки, а второе роняло игру раньше, чем
открывалось окно.
"""
import ctypes.wintypes
import os
import re
import ssl
import sys


def frozen():
    """Собрана ли игра в приложение. Тогда Python и `data` лежат внутри него"""
    return getattr(sys, "frozen", False)


def game_folder():
    """Папка, в которой лежит `data`.

    У собранной игры это не папка с программой: сборщик складывает всё, кроме
    неё самой, отдельно — в `_internal`, а на Mac внутрь приложения
    """
    if frozen():
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def enter_game_folder():
    """Встать в папку игры: пути к картинкам и звукам считаются от неё.

    Рабочую папку выбирает не игра, а тот, кто её запустил. Двойной щелчок в
    Windows ставит папку с программой, а на Mac — корень диска
    """
    if not frozen() and sys.argv and os.path.isfile(sys.argv[0]):
        # Этим же путём игра поднимает себя заново, а считался он от прежней
        # рабочей папки
        sys.argv[0] = os.path.abspath(sys.argv[0])
    os.chdir(game_folder())


def free_children():
    """Не навязывать библиотеки игры программам, которые она открывает.

    Собранная игра на Linux ищет библиотеки у себя, и это записано в
    окружении. Браузер, получив его в наследство, взял бы их вместо своих и
    мог не запуститься. Самой игре настройка уже не нужна: её читают один раз,
    на старте. Прежнее значение сборщик сохраняет рядом
    """
    if not frozen() or not sys.platform.startswith("linux"):
        return

    before = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
    if before:
        os.environ["LD_LIBRARY_PATH"] = before
    else:
        os.environ.pop("LD_LIBRARY_PATH", None)


#: Где системы держат список удостоверяющих центров: Mac, Debian и Ubuntu,
#: Fedora, openSUSE
CERTIFICATES = ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt",
                "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem")


def find_certificates():
    """Показать игре, кому верить в сети.

    Собранная игра ищет список там, где он лежал на машине сборщика. У игрока
    на Mac такого места нет: GitHub казался самозванцем, и о новой версии игра
    молчала. Windows отдаёт свой список сама
    """
    if sys.platform == "win32":
        return

    known = ssl.get_default_verify_paths()
    if known.cafile is None and known.capath is None:
        found = next((path for path in CERTIFICATES if os.path.isfile(path)), None)
        if found:
            os.environ["SSL_CERT_FILE"] = found


def right_click_with_control():
    """На Mac правая кнопка — это и щелчок с Control, как во всех программах"""
    if sys.platform == "darwin":
        os.environ.setdefault("SDL_MAC_CTRL_CLICK_EMULATE_RIGHT_CLICK", "1")


#: Как клавиши зовутся на Mac. Backspace там подписан Delete, листания
#: страницами и F-клавиш без fn на ноутбуке нет, а F11 занят системой
MAC_KEYS = {"Ctrl+Z": "Cmd+Z", "Backspace": "Delete", "DEL": "Delete", "F11": "Cmd+F",
            "F1": "fn+F1", "PgUp": "fn+вверх", "PgDn": "fn+вниз", "Home": "fn+влево",
            "End": "fn+вправо", "ПКМ": "двумя пальцами"}

#: Чем на Mac заменяют правую кнопку: у тачпада её не видно
MAC_RIGHT_CLICK = ("Два пальца, Control+клик", "то же, что правая кнопка")


def on_mac():
    return sys.platform == "darwin"


def key_names(text):
    """Надпись с клавишами — такими, какими их знает клавиатура игрока"""
    if not on_mac():
        return text
    return re.sub(r"\b(?:" + "|".join(map(re.escape, MAC_KEYS)) + r")\b",
                  lambda found: MAC_KEYS[found[0]], text)


#: Переменная, которой папку для сохранений можно назвать самому. Ею
#: пользуется сборщик: он запускает готовую игру, чтобы убедиться, что та
#: работает, и сохранение хозяина компьютера трогать не должен
HOME_ENV = "SEA_BATTLE_HOME"


def saves_home():
    """Папка, в которой игра заводит свою «Sea Battle» с сохранением"""
    chosen = os.environ.get(HOME_ENV, "")
    if os.path.isabs(chosen):
        return chosen

    if sys.platform == "win32":
        documents = ctypes.create_unicode_buffer(ctypes.wintypes.MAX_PATH)
        failed = ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, documents)

        # С пустым ответом сохранение легло бы внутрь самой игры: прогресс
        # на вид пропал бы, а новый стёрла бы следующая установка
        if failed or not os.path.isabs(documents.value):
            raise OSError("Windows не сказала, где «Документы»")
        return documents.value

    home = os.path.expanduser("~")
    if sys.platform == "darwin":
        # Не «Документы»: за доступ к ним Mac спрашивает разрешения, и отказ
        # оставил бы игру без сохранения
        return os.path.join(home, "Library", "Application Support")

    # По договорённости настольных систем Linux; относительный путь в этой
    # переменной она же велит не признавать
    data = os.environ.get("XDG_DATA_HOME", "")
    return data if os.path.isabs(data) else os.path.join(home, ".local", "share")
