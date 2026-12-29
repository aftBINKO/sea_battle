"""Прогнать проверки — все разом или выбранные.

Запускать из корня проекта:

    python tools/run_checks.py              все, параллельно, по строке на проверку
    python tools/run_checks.py relayout     только те, в чьём имени или файле есть слово
    python tools/run_checks.py -v           подряд и с полным выводом, как раньше

Каждая проверка — отдельный процесс: они подменяют события и время внутри
игры, и в одном процессе мешали бы друг другу. Раз процессы всё равно
отдельные, гоняем их сразу по нескольку: подряд полный прогон шёл минутами,
и почти всё это время ядра стояли без дела.

Полный вывод каждой проверки ложится в файл, а на экран от неё идёт одна
строка: прошла или нет, сколько шла и почему не прошла. Раньше на экран
сыпались тысячи строк, а читать из них нужно было одну-две.
"""
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

#: Порядок от быстрого к долгому: разбор кода, вёрстка, поведение, фаззинг
CHECKS = (
    ("несуществующие поля объектов", ["check_attrs.py", "data/python"]),
    ("перекрытые методы", ["check_shadow.py"]),
    ("повторное открытие экрана", ["check_reenter.py"]),
    ("главный цикл", ["check_loop.py"]),
    ("Discord и падение игры", ["check_support.py"]),
    ("заставка и переход в меню", ["check_splash.py"]),
    ("сцена заставки", ["check_splash_scene.py"]),
    ("сигнальный фонарь в меню", ["check_signal.py"]),
    ("проверка обновлений", ["check_updates.py"]),
    ("геометрия расстановки", ["check_place.py"]),
    ("окно и разрешения", ["check_screensizes.py"]),
    ("F11, геометрия окна и запуск без сети", ["check_window_audit.py"]),
    ("экран настроек", ["check_settings.py"]),
    ("карусель меню", ["check_menu.py"]),
    ("подсказка по клавишам и геймпад", ["check_help.py"]),
    ("надписи мимо подложки", ["check_contrast.py"]),
    ("высота холста 1440", ["check_height.py"]),
    ("запросы к GameJolt", ["check_gamejolt.py"]),
    ("две сборки из одного кода", ["check_builds.py"]),
    ("где лежит сохранение", ["check_saves.py"]),
    ("запуск и восстановление сохранений", ["check_save_recovery.py"]),
    ("две копии игры", ["check_save_lock.py"]),
    ("Windows, Mac и Linux", ["check_platforms.py"]),
    ("владельцы трофеев GameJolt", ["check_trophy_owners.py"]),
    ("сохранение против базы", ["check_stale.py"]),
    ("указатель на нажимаемом", ["check_pointer.py"]),
    ("нажатие и отпускание", ["check_press.py"]),
    ("экраны достижений", ["check_scroll.py"]),
    ("текстовые экраны", ["check_text.py"]),
    ("возврат к заданию", ["check_story.py"]),
    ("достижения за режим", ["check_achievements.py"]),
    ("достижения за посещение", ["check_visits.py"]),
    ("плашка с наградой", ["check_notify.py"]),
    ("пересборка поля", ["check_relayout.py"]),
    ("холостой кадр", ["check_frames.py"]),
    ("боевые отметки, награда и итог", ["check_battle_feel.py"]),
    ("решающий выстрел, ввод и пересборка флота", ["check_battle_audit.py"]),
    ("ввод в бою, вкладки, меню и плашки", ["check_input_audit.py"]),
    ("уровень после партии и победы по сложности", ["check_level_stats.py"]),
)

#: Экраны фаззера — каждый своим процессом. Одним куском фаззер шёл две
#: минуты и один тянул за собой весь прогон; порознь экраны идут разом, а
#: гоняются так же: каждый стартует заново и получает свои четыреста кадров.
#:
#: Имена обязаны совпадать с теми, что в fuzz.py: чужое имя он считает
#: ошибкой, так что переименованный экран здесь не пропадёт молча
FUZZED = ("меню", "настройки", "титры", "достижения", "титулы", "статистика",
          "обучение", "задания", "завершение", "расстановка", "бой")

CHECKS += tuple((f"случайный ввод: {screen}", ["fuzz.py", "1", "400", screen])
                for screen in FUZZED)

#: Проверки, которые нельзя гонять рядом с другими. Сборка на время прогона
#: уносит из репозитория модуль GameJolt, чтобы изобразить версию для GitHub:
#: соседние проверки в эти секунды увидели бы игру без него и падали бы — или,
#: что хуже, проходили бы не на том пакете. Её гоняем первой и одну.
ALONE = ("две сборки из одного кода",)

#: Сколько проверок разом. Больше восьми не берём: каждая держит свой холст
#: под самый большой экран, и на памяти это сказывается раньше, чем на ядрах
WORKERS = min(8, os.cpu_count() or 1)

#: Сколько ждать одну проверку, секунд. Проверки уже зависали насмерть — на
#: подменённых событиях, до которых экран не доходил, — и прогон вставал
#: вместе с ними, ничего не сказав
TIMEOUT = 15 * 60

tools = os.path.dirname(os.path.abspath(__file__))
logs = os.path.join(tempfile.gettempdir(), "sea-battle-checks")
os.makedirs(logs, exist_ok=True)

# Вывод — в UTF-8, куда бы его ни направили. В консоли Windows печать и так
# идёт юникодом, а перенаправленная в файл уходила в cp1251, и итог прогона
# читался кракозябрами
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def verdict(output):
    """Почему проверка не прошла — её собственными словами.

    Каждая кончается строкой «имя: пройдено» или «имя: НЕ ПРОЙДЕНО — что».
    Упавшая с исключением такой строки не печатает, и тогда причина — в
    последней строке трассировки.
    """
    lines = output.splitlines()

    for line in reversed(lines):
        if "НЕ ПРОЙДЕНО" in line:
            return line.split("НЕ ПРОЙДЕНО", 1)[1].lstrip(" —:")

    for line in reversed(lines):
        if line.strip():
            return "упала: " + line.strip()

    return "упала молча"


def run(name, command):
    """Прогнать одну проверку в своём процессе; вернуть итог и путь к логу"""
    # У экранов фаззера файл один, а логи должны быть свои
    log = os.path.join(logs, "-".join([command[0].replace(".py", "")]
                                      + command[3:]) + ".log")
    started = time.monotonic()

    try:
        result = subprocess.run([sys.executable, "-X", "utf8",
                                 os.path.join(tools, command[0])] + command[1:],
                                capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=TIMEOUT)
        output = result.stdout + result.stderr
        passed = result.returncode == 0
        why = "" if passed else verdict(output)

    except subprocess.TimeoutExpired as hung:
        output = "".join(part.decode("utf-8", "replace") if isinstance(part, bytes)
                         else part for part in (hung.stdout or "", hung.stderr or ""))
        passed, why = False, f"зависла — не кончилась за {TIMEOUT} с"

    with open(log, "w", encoding="utf-8") as sink:
        sink.write(output)

    return name, passed, why, time.monotonic() - started


def say(name, passed, why, spent):
    """Одна строка на проверку: что с ней и сколько она шла"""
    mark = "пройдено" if passed else "ПРОВАЛ  "
    print(f"  {mark} {spent:6.1f} с  {name}" + ("" if passed else f" — {why}"),
          flush=True)


def verbose(chosen):
    """Подряд и с полным выводом — как было до параллельного прогона"""
    failed = []
    for name, command in chosen:
        print(f"\n=== {name} ===", flush=True)  # иначе заголовок отстанет от вывода
        result = subprocess.run([sys.executable, "-X", "utf8",
                                 os.path.join(tools, command[0])] + command[1:])
        if result.returncode:
            failed.append(name)

    return failed


def quiet(chosen):
    """Разом и по строке на проверку; вернуть имена не прошедших"""
    alone = [pair for pair in chosen if pair[0] in ALONE]
    together = [pair for pair in chosen if pair[0] not in ALONE]
    results = []

    for name, command in alone:
        results.append(run(name, command))
        say(*results[-1])

    # Долгие — первыми: список идёт от быстрых к долгим, и пусти мы его как
    # есть, фаззер начинался бы последним и один тянул бы весь хвост прогона
    with ThreadPoolExecutor(WORKERS) as pool:
        for outcome in pool.map(lambda pair: run(*pair), reversed(together)):
            results.append(outcome)
            say(*outcome)

    failed = [name for name, passed, _why, _spent in results if not passed]
    if failed:
        print(f"\n  полные логи: {logs}")

    return failed


words = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
chosen = [(name, command) for name, command in CHECKS
          if not words or any(word in name or word in command[0] for word in words)]

if not chosen:
    print(f"под {words} не подошла ни одна проверка")
    sys.exit(2)

began = time.monotonic()
failed = verbose(chosen) if "-v" in sys.argv else quiet(chosen)

spent = time.monotonic() - began
took = f"{int(spent // 60)} мин {int(spent % 60)} с"

if failed:
    print(f"\nНЕ ПРОЙДЕНО ({len(failed)} из {len(chosen)}) за {took}: {', '.join(failed)}")
else:
    print(f"\nвсе проверки пройдены ({len(chosen)}) за {took}")

sys.exit(1 if failed else 0)
