"""Поддержка игроков: куда писать об ошибках и что делать, когда игра упала.

Прежде упавшая игра просто закрывала окно — без журнала и без слова. Игроку
нечего было прислать, кроме «вылетело», а нам — нечего разобрать. Теперь
ошибка ложится в файл рядом с сохранением, а игрок видит окно Windows: что
случилось, куда написать и что приложить.
"""
import datetime
import os
import platform
import subprocess
import sys
import tempfile
import threading
import traceback
import webbrowser
from threading import Thread

#: Наш сервер в Discord: туда пишут об ошибках. Одна ссылка на всю игру —
#: её открывают значок на главном меню, «Разработчики» и окно падения
DISCORD_URL = "https://discord.gg/scu923dpdA"

#: Куда ведёт «Сказать спасибо» в «Разработчиках». Прежде — DonationAlerts
BOOSTY_URL = "https://boosty.to/aftbinko"

#: Строка, которой игра зовёт писать об ошибках, — на главном меню, пока на
#: значке Discord мышь или рамка
BUG_HINT = "Нашёл ошибку? Напиши нам в Discord"

#: Файл с последним падением — рядом с сохранением. Пишем последнее, а не
#: копим все: приложить нужно одно, и самое свежее
CRASH_LOG = "crash.log"

#: Флаги окна Windows: значок ошибки, кнопки «Да» и «Нет», поверх всех окон.
#: Ответ «Да» — шестёрка
MB_ICONERROR = 0x10
MB_YESNO = 0x04
MB_TOPMOST = 0x40000
IDYES = 6

#: Где лежит сохранение, — туда и журнал. До того как это стало известно,
#: падать тоже можно: тогда журнал ляжет во временную папку системы
_place = [None]


def open_discord():
    """Открыть наш Discord. Отдельным потоком: запуск браузера отдаёт
    управление не сразу, и игра замирала бы на секунды"""
    Thread(target=webbrowser.open, args=(DISCORD_URL,),
           kwargs={"new": 0}, daemon=True).start()


def remember_place(path):
    """Запомнить папку сохранения: журнал падения ляжет туда"""
    _place[0] = path


def crash_text(error_type, error, trace):
    """Журнал падения: когда, на чём и что именно"""
    try:
        from .saves import version
        edition = version()
    except Exception:
        edition = "?"

    lines = [f"Sea Battle {edition}, {datetime.datetime.now():%Y-%m-%d %H:%M:%S}",
             f"{platform.platform()}, Python {platform.python_version()}", ""]

    return "\n".join(lines) + "".join(traceback.format_exception(error_type, error, trace))


def write_crash(text):
    """Положить журнал рядом с сохранением; не вышло — во временную папку.
    Вернуть путь к файлу или None, если не записался никуда"""
    for folder in (_place[0], tempfile.gettempdir()):
        if not folder:
            continue
        place = os.path.join(folder, CRASH_LOG)
        try:
            with open(place, "w", encoding="utf-8") as file:
                file.write(text)
            return place
        except OSError:
            continue

    return None


def crash_message(log):
    """Что сказать игроку, когда игра упала"""
    attach = (f"Напиши нам в Discord и приложи файл:\n{log}" if log
              else "Напиши нам в Discord, что ты делал, когда это случилось.")

    return f"Игра упала из-за ошибки.\n\n{attach}\n\nОткрыть наш Discord сейчас?"


def ask(title, text):
    """Окно Windows с вопросом; правда — нажали «Да». Не Windows — молчим"""
    try:
        import ctypes
        answer = ctypes.windll.user32.MessageBoxW(
            None, text, title, MB_ICONERROR | MB_YESNO | MB_TOPMOST)
    except Exception:
        print(text, file=sys.stderr)
        return False

    return answer == IDYES


def thread_crash(args):
    """Ошибка в фоновом потоке: в журнал, но без окна и без выхода.

    Фоном идут вход в GameJolt, сверка и отправка трофеев, отметка сессии.
    Упав, такой поток умирал молча: трофеи переставали доезжать, а игра
    продолжала работать, и понять, почему, было не из чего. Игра и теперь
    продолжает — пугать окном незачем, — но журнал остаётся, и с ним можно
    прийти в Discord. Для threading.excepthook
    """
    if issubclass(args.exc_type, SystemExit):
        return  # поток просто закончился — как и у стандартного обработчика

    name = args.thread.name if args.thread is not None else "?"
    write_crash(f"Фоновый поток «{name}» упал, игра продолжала работать.\n"
                + crash_text(args.exc_type, args.exc_value, args.exc_traceback))

    # И в консоль, как стандартный обработчик: при запуске из неё видно сразу
    threading.__excepthook__(args)


def report_crash(error_type, error, trace, asking=ask):
    """Игра упала: записать журнал, сказать игроку, куда писать.

    Окно игры сперва закрываем: во весь экран оно легло бы поверх окна с
    сообщением, и игрок увидел бы зависшую картинку. Ответил «Да» —
    открываем Discord и показываем файл журнала в проводнике, чтобы его
    оставалось только перетащить в сообщение. Вернуть путь к журналу
    """
    log = write_crash(crash_text(error_type, error, trace))

    try:
        import pygame
        pygame.quit()
    except Exception:
        pass

    if asking("Sea Battle — ошибка", crash_message(log)):
        # Здесь — без отдельного потока: игра сейчас завершится, и фоновый
        # поток погиб бы вместе с ней раньше, чем браузер успел открыться
        try:
            webbrowser.open(DISCORD_URL)
            if log:
                subprocess.Popen(["explorer", "/select,", log])
        except Exception:
            pass

    return log
