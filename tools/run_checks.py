"""Прогнать все проверки подряд.

Запускать из корня проекта: `python tools/run_checks.py`. Каждая проверка —
отдельный процесс: они подменяют события и время внутри игры, и в одном
процессе мешали бы друг другу.
"""
import os
import subprocess
import sys

#: Порядок от быстрого к долгому: разбор кода, вёрстка, поведение, фаззинг
CHECKS = (
    ("несуществующие поля объектов", ["check_attrs.py", "data/python"]),
    ("перекрытые методы", ["check_shadow.py"]),
    ("повторное открытие экрана", ["check_reenter.py"]),
    ("главный цикл", ["check_loop.py"]),
    ("геометрия расстановки", ["check_place.py"]),
    ("окно и разрешения", ["check_screensizes.py"]),
    ("экран настроек", ["check_settings.py"]),
    ("карусель меню", ["check_menu.py"]),
    ("надписи мимо подложки", ["check_contrast.py"]),
    ("высота холста 1440", ["check_height.py"]),
    ("запросы к GameJolt", ["check_gamejolt.py"]),
    ("две сборки из одного кода", ["check_builds.py"]),
    ("где лежит сохранение", ["check_saves.py"]),
    ("сохранение против базы", ["check_stale.py"]),
    ("указатель на нажимаемом", ["check_pointer.py"]),
    ("экраны достижений", ["check_scroll.py"]),
    ("текстовые экраны", ["check_text.py"]),
    ("возврат к заданию", ["check_story.py"]),
    ("достижения за режим", ["check_achievements.py"]),
    ("достижения за посещение", ["check_visits.py"]),
    ("плашка с наградой", ["check_notify.py"]),
    ("пересборка поля", ["check_relayout.py"]),
    ("холостой кадр", ["check_frames.py"]),
    ("случайный ввод по экранам", ["fuzz.py"]),
)

tools = os.path.dirname(os.path.abspath(__file__))
failed = []

for name, command in CHECKS:
    print(f"\n=== {name} ===", flush=True)  # иначе заголовок отстанет от вывода
    result = subprocess.run([sys.executable, "-X", "utf8", os.path.join(tools, command[0])]
                            + command[1:])
    if result.returncode:
        failed.append(name)

if failed:
    print(f"\nНЕ ПРОЙДЕНО: {', '.join(failed)}")
else:
    print(f"\nвсе проверки пройдены ({len(CHECKS)})")

sys.exit(1 if failed else 0)
