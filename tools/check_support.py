"""Discord и падение игры: куда писать об ошибках и с чем.

Упавшая игра раньше молча закрывала окно. Теперь она кладёт журнал рядом с
сохранением, закрывает окно и спрашивает, открыть ли наш Discord. Смотрим,
что журнал лёг куда надо и в нём есть сама ошибка, что игроку назвали файл,
что «Да» открывает сервер и показывает журнал, а «Нет» — ничего. И что
точка входа в run.py и правда ловит падение: без неё всё это мёртвый код.

Рядом — две соседние вещи. Упавший фоновый поток пишет свой журнал и без
окна: игра продолжает работать. И перезапуск из настроек: игра поднимается
заново сама, с меткой, куда открыться, а не поднявшись — говорит об этом.
"""
import ast
import os
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace

from harness import opened_links, report

from data.python import support
from data.python.support import CRASH_LOG, DISCORD_URL, THREAD_LOG

problems = []
shown = []


def popen(command, *args, **kwargs):
    shown.append(command)


# Проводник проверке не нужен. Подменяем только у support: через тот же запуск
# на Linux узнаётся название системы для журнала
support.subprocess = SimpleNamespace(Popen=popen)


def crash(asking):
    """Уронить кусок кода и отдать падение как отдаёт его run.py"""
    try:
        {}["нет такого ключа"]
    except KeyError:
        return support.report_crash(*sys.exc_info(), asking=asking)


# --- журнал ложится рядом с сохранением -----------------------------------
print("=== журнал падения ===")

place = tempfile.mkdtemp(prefix="sea_battle_crash_")
support.remember_place(place)

asked = []
log = crash(lambda title, text: asked.append((title, text)) or True)

wanted = os.path.join(place, CRASH_LOG)
text = open(log, encoding="utf-8").read() if log and os.path.exists(log) else ""
print(f"  журнал: {log}")
if log != wanted:
    problems.append(f"журнал лёг не рядом с сохранением: {log}, ждали {wanted}")
if "KeyError" not in text or "нет такого ключа" not in text or "Sea Battle" not in text:
    problems.append("в журнале нет самой ошибки или версии игры")

# Игроку назвали файл и позвали в Discord; «Да» открыл сервер и журнал
message = asked[0][1] if asked else ""
print(f"  окно: {len(asked)} раз, файл назван: {wanted in message}, "
      f"Discord упомянут: {'Discord' in message}")
if len(asked) != 1 or wanted not in message or "Discord" not in message:
    problems.append(f"окно падения не назвало файл или Discord: {message!r}")

print(f"  ответили «Да»: ссылки {opened_links}, проводник {shown}")
if opened_links != [DISCORD_URL]:
    problems.append(f"«Да» открыл не наш Discord: {opened_links}")
opener = {"win32": ["explorer", "/select,", wanted], "darwin": ["open", "-R", wanted]}
if shown != [opener.get(sys.platform, ["xdg-open", os.path.dirname(wanted)])]:
    problems.append(f"«Да» не показал журнал в проводнике: {shown}")

# «Нет» — ничего не открываем
opened_links.clear()
shown.clear()
crash(lambda title, text: False)
print(f"  ответили «Нет»: ссылки {opened_links}, проводник {shown}")
if opened_links or shown:
    problems.append("«Нет» всё равно что-то открыл")

# Папка сохранения недоступна — журнал уходит во временную, а не теряется
support.remember_place(os.path.join(place, "нет такой папки"))
spare = crash(lambda title, text: False)
print(f"  папки сохранения нет: журнал в {spare}")
if spare != os.path.join(tempfile.gettempdir(), CRASH_LOG):
    problems.append(f"без папки сохранения журнал лёг в {spare}")
elif os.path.exists(spare):
    os.remove(spare)

# Не записался никуда — окно всё равно зовёт в Discord, без пути к файлу
support.write_crash, real_write = (lambda text: None), support.write_crash
asked.clear()
crash(lambda title, text: asked.append(text) and False)
support.write_crash = real_write
print(f"  журнал не записать: окно {'есть' if asked else 'НЕТ'}")
if not asked or "Discord" not in asked[0]:
    problems.append("журнал не записался — и игрока не позвали в Discord")

# --- значок в меню открывает тот же сервер ----------------------------------
print()
print("=== ссылка на Discord ===")
opened_links.clear()
support.open_discord()
for _ in range(100):  # открывает отдельным потоком
    if opened_links:
        break
    time.sleep(0.01)
print(f"  open_discord: {opened_links}")
if opened_links != [DISCORD_URL]:
    problems.append(f"open_discord открыл {opened_links}")

# --- точка входа ловит падение ----------------------------------------------
print()
print("=== run.py ловит падение ===")

with open("run.py", encoding="utf-8") as source:
    tree = ast.parse(source.read())

entry = next((node for node in tree.body if isinstance(node, ast.If)
              and "__main__" in ast.unparse(node.test)), None)
guarded = entry is not None and any(
    isinstance(node, ast.Try) and "run()" in ast.unparse(node.body[0])
    and any("report_crash" in ast.unparse(handler) for handler in node.handlers)
    for node in entry.body)
print(f"  run() под report_crash: {'да' if guarded else 'НЕТ'}")
if not guarded:
    problems.append("точка входа в run.py не отдаёт падение report_crash")

places = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
          and ast.unparse(node.func) == "remember_place"]
print(f"  папка сохранения запомнена: {'да' if places else 'НЕТ'}")
if not places:
    problems.append("run.py не говорит, где сохранение: журнал уйдёт во временную папку")

# --- ошибка в фоновом потоке -------------------------------------------------
# Фоновый поток — вход и сверка с GameJolt, отправка трофея — падал молча.
# Теперь он оставляет журнал, но ни окна, ни выхода: игра продолжает
print()
print("=== ошибка в фоновом потоке ===")

import threading  # noqa: E402

support.remember_place(place)

# Рядом уже лежит журнал упавшей игры — фоновая ошибка не должна его затереть:
# окно падения предлагает приложить именно его
game_log = os.path.join(place, CRASH_LOG)
with open(game_log, "w", encoding="utf-8") as file:
    file.write("журнал падения игры")

log_file = os.path.join(place, THREAD_LOG)
if os.path.exists(log_file):
    os.remove(log_file)

standing_hook, threading.excepthook = threading.excepthook, support.thread_crash
standing_print, threading.__excepthook__ = threading.__excepthook__, lambda args: None
asked.clear()


def broken():
    raise ValueError("сверка трофеев сломалась")


worker = threading.Thread(target=broken, name="вход в GameJolt")
worker.start()
worker.join()
written = open(log_file, encoding="utf-8").read() if os.path.exists(log_file) else ""

if os.path.exists(log_file):
    os.remove(log_file)
finished = threading.Thread(target=sys.exit, name="закончился")
finished.start()
finished.join()
quiet_exit = not os.path.exists(log_file)

threading.excepthook, threading.__excepthook__ = standing_hook, standing_print

print(f"  поток упал: журнал {'есть' if written else 'НЕТ'}, имя потока в нём "
      f"{'есть' if 'вход в GameJolt' in written else 'НЕТ'}, окно {len(asked)} раз; "
      f"поток просто закончился — журнал {'не тронут' if quiet_exit else 'ЗАПИСАН'}")
if "ValueError" not in written or "сверка трофеев сломалась" not in written:
    problems.append("ошибка фонового потока не попала в журнал")
if "вход в GameJolt" not in written or "продолжала работать" not in written:
    problems.append("по журналу не понять, что упал фоновый поток, а не игра")
if asked:
    problems.append("ошибка фонового потока открыла окно падения")
if not quiet_exit:
    problems.append("обычное завершение потока записалось как падение")

kept = open(game_log, encoding="utf-8").read()
print(f"  журнал упавшей игры рядом: {'цел' if kept == 'журнал падения игры' else 'ЗАТЁРТ'}")
if kept != "журнал падения игры":
    problems.append("ошибка фонового потока затёрла журнал падения игры")

# Два падения внахлёст: второе пишется целиком, пока первое на середине.
# Журнал обязан остаться одной целой записью, а не кашей из двух — и
# черновиков рядом быть не должно. Наложение устраиваем сами, а не ждём
# случая: первая запись, дойдя до середины, зовёт вторую
long_text, short_text = "первая " * 200, "вторая"
real_open = open
nested = []


class HalfWay:
    """Файл, который пишет половину, пропускает вперёд вторую запись и
    дописывает остальное"""

    def __init__(self, file):
        self.file = file

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.file.close()

    def write(self, text):
        self.file.write(text[:len(text) // 2])
        self.file.flush()
        other = threading.Thread(target=support.write_crash, args=(short_text,))
        nested.append(other)
        other.start()
        other.join()
        self.file.write(text[len(text) // 2:])


def halfway_open(*args, **kwargs):
    file = real_open(*args, **kwargs)
    return HalfWay(file) if not nested else file


support.open = halfway_open
support.write_crash(long_text)
del support.open

mixed = open(game_log, encoding="utf-8").read()
drafts = [name for name in os.listdir(place) if name.endswith(".tmp")]
print(f"  две записи внахлёст: журнал {'целый' if mixed in (long_text, short_text) else 'ИСПОРЧЕН'}"
      f", черновиков {len(drafts)}")
if not nested or mixed not in (long_text, short_text):
    problems.append(f"два падения разом испортили журнал: {mixed[:40]!r}…, длина {len(mixed)}")
if drafts:
    problems.append(f"рядом с журналом остались черновики: {drafts}")

# --- перезапуск -----------------------------------------------------------------
# Смена разрешения в полноэкранном режиме, опасная зона настроек и сброс на
# заставке вступают в силу только при запуске. Прежде игра просто
# закрывалась; теперь она поднимается заново тем же Python и тем же файлом, с
# меткой, по которой новая копия открывается без заставки — в настройках или
# в меню
print()
print("=== перезапуск ===")

from harness import real_restart  # noqa: E402
from data.python import window  # noqa: E402

launched = []


def launch(command, **kwargs):
    launched.append((command, kwargs))


def refuse(command, **kwargs):
    raise OSError("не запустилось")


# Окно Windows проверке открывать нельзя — слова ловим себе
told = []
real_failed = window.restart_failed
window.restart_failed = lambda error: real_failed(
    error, telling=lambda title, text, buttons: told.append((text, buttons)))

for launcher, name, code in ((launch, "поднялась", None), (refuse, "не поднялась", 1)):
    told.clear()
    if os.path.exists(game_log):
        os.remove(game_log)

    ended = "не закрылась"
    try:
        real_restart(remember=False, launch=launcher)
    except SystemExit as exit_:
        ended = exit_.code
    written = open(game_log, encoding="utf-8").read() if os.path.exists(game_log) else ""

    print(f"  {name}: старая копия кончила с кодом {ended}, игроку сказано {len(told)} раз, "
          f"журнал {'есть' if written else 'нет'}")
    if ended != code:
        problems.append(f"перезапуск ({name}) кончился с {ended!r}, ждали код {code!r}")

    # Не поднялась — окна уже нет, и молчание выглядело бы вылетом
    if launcher is refuse:
        text, buttons = told[0] if told else ("", None)
        if "Запусти её ещё раз" not in text or game_log not in text:
            problems.append(f"игра не перезапустилась, а игроку сказано: {text!r}")
        if buttons != support.MB_OK:
            problems.append("на отказ перезапуска выходит вопрос, а не сообщение")
        if "не запустилось" not in written:
            problems.append("причина отказа перезапуска не попала в журнал")
    elif told or written:
        problems.append("удачный перезапуск сказал игроку об ошибке")

window.restart_failed = real_failed

command, kwargs = launched[0] if launched else ([], {})
env = kwargs.get("env", {})
print(f"  команда {command}, папка {kwargs.get('cwd')}, метка "
      f"{env.get(window.RESTART_ENV)!r}")
if command != [sys.executable, *sys.argv]:
    problems.append(f"перезапуск поднимает не то: {command}")
if kwargs.get("cwd") != os.getcwd():
    problems.append(f"перезапуск поднимает игру не из её папки: {kwargs.get('cwd')}")
if env.get(window.RESTART_ENV) != "settings":
    problems.append("новая копия не узнает, что её подняли перезапуском")
if env.get("PATH") != os.environ.get("PATH"):
    problems.append("новая копия теряет окружение старой")

# Куда открыться — метка в окружении; чужое значение — обычный запуск
launched.clear()
try:
    real_restart(remember=False, launch=launch, opening="menu")
except SystemExit:
    pass
to_menu = launched[0][1]["env"].get(window.RESTART_ENV) if launched else None

answers_of = {}
for value in (None, "settings", "menu", "что-то своё"):
    os.environ.pop(window.RESTART_ENV, None)
    if value is not None:
        os.environ[window.RESTART_ENV] = value
    answers_of[value] = window.restarted()
os.environ.pop(window.RESTART_ENV, None)
print(f"  в меню — метка {to_menu!r}; restarted(): {answers_of}")
if to_menu != "menu":
    problems.append(f"перезапуск в меню ставит метку {to_menu!r}")
if answers_of != {None: None, "settings": "settings", "menu": "menu", "что-то своё": None}:
    problems.append(f"restarted() отвечает не так: {answers_of}")

shutil.rmtree(place, ignore_errors=True)
sys.exit(report("Discord и падение игры", problems))
