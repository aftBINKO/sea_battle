"""Поле объекта не должно перекрывать ни метод того же класса, ни поле каркаса.

При переводе экранов на общий каркас это случилось четырежды: спрайт
кнопки `apply` закрыл метод `apply()` в настройках, спрайт `surrender` —
метод `surrender()` в заданиях, поле каркаса `result` — метод `result()` у
расстановки, кортеж `update` — крючок каркаса `update()`. Питон о таком
молчит, а падает оно только тогда, когда до перекрытого метода дойдут —
клик по «Применить» с изменёнными настройками ловился лишь фаззером.

Второе — про экраны: каркас держит в `self.size` размер холста и каждый кадр
сверяет его с настоящим. Расстановка и бой звали так же размер клетки, и
сверка не сходилась никогда: экран пересобирался на каждом кадре. В бою это
стоило двух сотен клеток впустую, а на расстановке — самой расстановки:
корабль в руке пропадал вместе с флотом, и мышью нельзя было поставить ни
одного.

Разбираем исходники, а не импортируем: присваивание в методе видно только
в тексте, до запуска его нет.
"""
import ast
import pathlib
import sys

from harness import report

problems = []

for path in sorted(pathlib.Path("data/python").glob("*.py")):
    tree = ast.parse(path.read_text(encoding="utf-8"))

    for cls in [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]:
        methods = {node.name for node in cls.body if isinstance(node, ast.FunctionDef)}

        assigned = set()
        for node in ast.walk(cls):
            if (isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store)
                    and isinstance(node.value, ast.Name) and node.value.id == "self"):
                assigned.add(node.attr)

        for name in sorted(methods & assigned):
            problems.append(f"{path.name}: {cls.name}.{name}")
            print(f"  {path.name}: поле {cls.name}.{name} перекрывает одноимённый метод")

#: Поля, которые каркас экрана заводит себе сам. Занять их своим значением —
#: значит сломать каркас: `size` он сверяет с размером холста, за `done` и
#: `outcome` смотрит после каждого события.
FRAME_FIELDS = {"size", "screen", "fps", "clock", "sprites", "close_button",
                "outcome", "done", "sound"}

for path in sorted(pathlib.Path("data/python").glob("*.py")):
    if path.name == "screen.py":
        continue  # сам каркас эти поля и заводит

    tree = ast.parse(path.read_text(encoding="utf-8"))

    for cls in [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]:
        if not any(isinstance(base, ast.Name) and base.id == "Screen" for base in cls.bases):
            continue

        taken = set()
        for node in ast.walk(cls):
            if (isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store)
                    and isinstance(node.value, ast.Name) and node.value.id == "self"
                    and node.attr in FRAME_FIELDS):
                taken.add(node.attr)

        for name in sorted(taken):
            problems.append(f"{path.name}: {cls.name}.{name}")
            print(f"  {path.name}: экран {cls.name} занял поле каркаса {name}")

if not problems:
    print("  ни одно поле не перекрывает метод и не занимает поле каркаса")

sys.exit(report("перекрытые методы", problems))
