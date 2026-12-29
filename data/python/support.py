"""Поддержка игроков: куда писать об ошибках и что делать, когда игра упала.

Прежде упавшая игра просто закрывала окно — без журнала и без слова. Игроку
нечего было прислать, кроме «вылетело», а нам — нечего разобрать. Теперь
ошибка ложится в файл рядом с сохранением, а игрок видит окно системы: что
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

#: Ошибка фонового потока — в свой файл. Лежи они вместе, поток, упавший
#: следом за игрой, затёр бы её журнал, а окно падения предлагает приложить
#: именно его
THREAD_LOG = "crash-thread.log"

#: Флаги окна Windows: значок ошибки, кнопки «Да» и «Нет» или одна «ОК»,
#: поверх всех окон. Ответ «Да» — шестёрка
MB_ICONERROR = 0x10
MB_YESNO = 0x04
MB_OK = 0x00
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


def write_crash(text, name=CRASH_LOG):
    """Положить журнал рядом с сохранением; не вышло — во временную папку.
    Вернуть путь к файлу или None, если не записался никуда.

    Пишем в соседний файл и подменяем им журнал разом: два потока, упавших
    одновременно, писали бы в один файл внахлёст, и в журнале осталась бы
    каша из двух ошибок. Так целой остаётся та, что записалась последней
    """
    for folder in (_place[0], tempfile.gettempdir()):
        if not folder:
            continue
        place = os.path.join(folder, name)
        draft = f"{place}.{os.getpid()}-{threading.get_ident()}.tmp"
        try:
            with open(draft, "w", encoding="utf-8") as file:
                file.write(text)
            os.replace(draft, place)
            return place
        except OSError:
            try:
                os.remove(draft)
            except OSError:
                pass  # до черновика дело не дошло

    return None


def crash_message(log):
    """Что сказать игроку, когда игра упала"""
    attach = (f"Напиши нам в Discord и приложи файл:\n{log}" if log
              else "Напиши нам в Discord, что ты делал, когда это случилось.")

    return f"Игра упала из-за ошибки.\n\n{attach}\n\nОткрыть наш Discord сейчас?"


def ask(title, text, buttons=MB_YESNO):
    """Окно системы с вопросом; правда — нажали «Да».

    Windows спрашиваем саму: её окно встаёт поверх всех. На Mac и Linux окно
    рисует SDL. Не вышло ни так ни так — пишем в консоль
    """
    try:
        if sys.platform == "win32":
            import ctypes
            answer = ctypes.windll.user32.MessageBoxW(
                None, text, title, MB_ICONERROR | buttons | MB_TOPMOST)
            return answer == IDYES

        import pygame
        choices = ("Да", "Нет") if buttons == MB_YESNO else ("ОК",)
        answer = pygame.display.message_box(title, text, "error", buttons=choices,
                                            escape_button=len(choices) - 1)
        return buttons == MB_YESNO and answer == 0
    except Exception:
        print(text, file=sys.stderr)
        return False


def show_file(path):
    """Показать файл в проводнике системы — чтобы его осталось перетащить"""
    if sys.platform == "win32":
        command = ["explorer", "/select,", path]
    elif sys.platform == "darwin":
        command = ["open", "-R", path]
    else:  # выделить файл проводники Linux умеют не все, открываем папку
        command = ["xdg-open", os.path.dirname(path)]
    subprocess.Popen(command)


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
                + crash_text(args.exc_type, args.exc_value, args.exc_traceback),
                THREAD_LOG)

    # И в консоль, как стандартный обработчик: при запуске из неё видно сразу
    threading.__excepthook__(args)


def save_unavailable(telling=None):
    """Занятое сохранение останется на месте до следующего запуска."""
    (telling or ask)("Sea Battle — сохранение",
                     "Сохранение недоступно. Если его держит другая программа, "
                     "закрой её и запусти игру ещё раз.", MB_OK)


def already_running():
    """Другая копия ещё держит сохранение."""
    ask("Sea Battle — запуск", "Sea Battle уже запущена", MB_OK)


def restart_failed(error, telling=ask):
    """Игра закрылась, чтобы подняться заново, а новая копия не запустилась.

    Окна уже нет, и без слова это выглядело как вылет: применил разрешение —
    и игра исчезла. Говорим, что запустить её надо самому и что правки не
    пропали: они записаны до перезапуска. Причина — в журнале
    """
    log = write_crash("Игра не смогла перезапуститься.\n"
                      + crash_text(type(error), error, error.__traceback__))
    reason = f"\n\nПричина записана в файл:\n{log}" if log else ""

    telling("Sea Battle — перезапуск",
            "Игра закрылась, чтобы перезапуститься, но сама подняться не смогла.\n\n"
            f"Запусти её ещё раз: все изменения сохранены.{reason}", MB_OK)

    return log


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
                show_file(log)
        except Exception:
            pass

    return log
