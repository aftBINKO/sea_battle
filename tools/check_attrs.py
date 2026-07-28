"""Ищет self.X, которые читаются, но нигде в классе не присваиваются.

Ровно этот класс ошибок дал AttributeError на self.co в PlayWithBot.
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


total = 0
for path in sorted(Path(sys.argv[1]).rglob("*.py")):
    if "__pycache__" in str(path) or "modules" in path.parts:
        continue
    for cls, attr, line in check(path):
        print(f"  {path.name}:{line}  {cls}.{attr} читается, но не присваивается")
        total += 1

print(f"найдено: {total}" if total else "  чисто")
