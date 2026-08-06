"""Поле объекта не должно перекрывать метод того же класса.

При переводе экранов на общий каркас это случилось четырежды: спрайт
кнопки `apply` закрыл метод `apply()` в настройках, спрайт `surrender` —
метод `surrender()` в заданиях, поле каркаса `result` — метод `result()` у
расстановки, кортеж `update` — крючок каркаса `update()`. Питон о таком
молчит, а падает оно только тогда, когда до перекрытого метода дойдут —
клик по «Применить» с изменёнными настройками ловился лишь фаззером.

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

if not problems:
    print("  ни одно поле не перекрывает метод")

sys.exit(report("перекрытые методы", problems))
