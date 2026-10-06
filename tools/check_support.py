"""Discord и падение игры: куда писать об ошибках и с чем.

Упавшая игра раньше молча закрывала окно. Теперь она кладёт журнал рядом с
сохранением, закрывает окно и спрашивает, открыть ли наш Discord. Смотрим,
что журнал лёг куда надо и в нём есть сама ошибка, что игроку назвали файл,
что «Да» открывает сервер и показывает журнал, а «Нет» — ничего. И что
точка входа в run.py и правда ловит падение: без неё всё это мёртвый код.
"""
import ast
import os
import shutil
import sys
import tempfile
import time

from harness import opened_links, report

from data.python import support
from data.python.support import CRASH_LOG, DISCORD_URL

problems = []
shown = []


def popen(command, *args, **kwargs):
    shown.append(command)


support.subprocess.Popen = popen  # проводник проверке не нужен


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
if shown != [["explorer", "/select,", wanted]]:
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

shutil.rmtree(place, ignore_errors=True)
sys.exit(report("Discord и падение игры", problems))
