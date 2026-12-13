"""Python: imports and top-level definitions via the ast module, and module-name resolution."""
import ast
import sys
from pathlib import PurePosixPath

STDLIB = set(getattr(sys, "stdlib_module_names", ())) | {"__future__"}


def py_module_name(rel):
    p = PurePosixPath(rel).with_suffix("")
    parts = list(p.parts)
    if parts and parts[0] in ("src", "lib"):
        parts = parts[1:]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def read(repo, rel, lines):
    try:
        tree = ast.parse("\n".join(lines))
    except SyntaxError:
        return [], []
    imps, defs = [], []
    pkg = py_module_name(rel).rsplit(".", 1)[0] if "." in py_module_name(rel) else ""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                imps.append((a.name, node.lineno))
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                up = pkg.split(".") if pkg else []
                up = up[: max(0, len(up) - (node.level - 1))]
                base = ".".join([*up, base] if base else up)
            imps.append((base, node.lineno))
            for a in node.names:
                imps.append((f"{base}.{a.name}" if base else a.name, node.lineno))
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            start = node.decorator_list[0].lineno if node.decorator_list else node.lineno
            members = []
            if isinstance(node, ast.ClassDef):
                for m in node.body:
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and not (m.name.startswith("__") and m.name != "__init__"):
                        members.append((m.name, m.decorator_list[0].lineno if m.decorator_list else m.lineno, m.end_lineno))
            defs.append(("class" if isinstance(node, ast.ClassDef) else "function", node.name, start, node.end_lineno, members))
    return [(t, n, lines[n - 1].strip()) for t, n in imps], defs


def make_resolver(files):
    py = {}
    for f in files:
        if f.endswith(".py"):
            py[py_module_name(f)] = f

    def resolve(src, target):
        parts = target.split(".")
        for k in range(len(parts), 0, -1):
            name = ".".join(parts[:k])
            if name in py:
                return "file", py[name]
        top = parts[0]
        return ("lib", top) if top and top not in STDLIB else (None, None)

    return resolve
