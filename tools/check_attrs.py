"""Три проверки исходников игры.

Первая ищет self.X, которые читаются, но нигде в классе не присваиваются —
ровно этот класс ошибок дал AttributeError на self.co в PlayWithBot.

Вторая ищет while True без выхода: такой цикл не разбирает события и не
рисует, игра встаёт намертво. Один такой уже уехал в экран титулов.

Третья следит, чтобы кегль подписи кнопкам не задавали поштучно: он один на
всю игру. Пока кнопки были картинками, экраны набирали тридцатым кеглем, а
лента карусели меню — полусотенным, и рядом это бросалось в глаза.

Первые две только докладывают: там есть чего разбирать, но не всё из
найденного — поломка. Третья роняет проверку.
"""
import ast
import sys
from pathlib import Path


def check(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    problems = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue

        assigned = {n.name for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        assigned |= {t.id for n in node.body if isinstance(n, ast.Assign)
                     for t in n.targets if isinstance(t, ast.Name)}
        read = {}

        for sub in ast.walk(node):
            if not (isinstance(sub, ast.Attribute) and isinstance(sub.value, ast.Name)
                    and sub.value.id == "self"):
                continue
            if isinstance(sub.ctx, (ast.Store, ast.Del)):
                assigned.add(sub.attr)
            else:
                read.setdefault(sub.attr, sub.lineno)

        for name, line in sorted(read.items(), key=lambda item: item[1]):
            if name not in assigned:
                problems.append((node.name, name, line))

    return problems


def button_sizes(tree):
    """Button(..., size=...) — кегль, заданный в обход общего"""
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "Button"):
            continue

        for keyword in node.keywords:
            if keyword.arg == "size":
                yield node.lineno


def endless_loops(tree):
    """while True, из которого невозможно выйти"""
    for node in ast.walk(tree):
        if not (isinstance(node, ast.While) and isinstance(node.test, ast.Constant)
                and node.test.value is True):
            continue

        if not any(isinstance(inner, (ast.Break, ast.Return, ast.Raise))
                   for inner in ast.walk(node)):
            yield node.lineno


total = own_size = 0
for path in sorted(Path(sys.argv[1]).rglob("*.py")):
    if "__pycache__" in str(path) or "modules" in path.parts:
        continue
    for cls, attr, line in check(path):
        print(f"  {path.name}:{line}  {cls}.{attr} читается, но не присваивается")
        total += 1

    tree = ast.parse(path.read_text(encoding="utf-8"))
    for line in endless_loops(tree):
        print(f"  {path.name}:{line}  while True без выхода — игра здесь зависнет")
        total += 1

    for line in button_sizes(tree):
        print(f"  {path.name}:{line}  кнопке задан свой кегль — он один на всю игру")
        own_size += 1

print(f"найдено: {total}" if total else "  чисто")
print(f"  кнопок со своим кеглем: {own_size}")

sys.exit(1 if own_size else 0)
