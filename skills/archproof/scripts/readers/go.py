"""Go: imports, funcs/methods, struct and interface types with exact line ranges, entry points,
and a resolver that maps import paths to package directories through every go.mod in the repo.

Regex over masked text (see common.mask): braces in strings, raw `backtick` strings, runes
and comments don't count.
"""
import re
from pathlib import PurePosixPath

from .common import find_end, mask

IMPORT_BLOCK = re.compile(r"^import\s*\(")
FUNC = re.compile(r"^func\s+(?:\(\s*\w*\s*\*?\s*([A-Za-z_]\w*)(?:\[[^\]]*\])?\s*\)\s*)?([A-Za-z_]\w*)")
TYPE = re.compile(r"^type\s+([A-Za-z_]\w*)(?:\[[^\]]*\])?\s+(struct|interface)\b")
HANDLE = re.compile(r"\.(HandleFunc|Handle|GET|POST|PUT|DELETE|PATCH|Get|Post|Put|Delete|Patch|Group|Route)\(\s*\"([^\"]*)\"")
HANDLE_CODE = re.compile(r"\.(HandleFunc|Handle|GET|POST|PUT|DELETE|PATCH|Get|Post|Put|Delete|Patch|Group|Route)\(\s*\"")


def read(repo, rel, lines):
    masked = mask(lines, "go")
    imps, defs, inblock = [], [], False
    for i, l in enumerate(lines, 1):
        ms = masked[i - 1]
        s = l.strip()
        if IMPORT_BLOCK.match(ms.strip()):
            inblock = True
            continue
        if inblock:
            if ms.strip().startswith(")"):
                inblock = False
                continue
            m = re.search(r'"([^"]+)"', s)
            if m and ms.strip():
                imps.append((m.group(1), i, s))
            continue
        m = re.match(r'^import\s+(?:[\w.]+\s+)?"([^"]+)"', s)
        if m:
            imps.append((m.group(1), i, s))
        m = FUNC.match(ms)
        if m:
            name = f"{m.group(1)}.{m.group(2)}" if m.group(1) else m.group(2)
            defs.append(("function", name, i, find_end(masked, i - 1, "go"), []))
        m = TYPE.match(ms)
        if m:
            defs.append(("class", m.group(1), i, find_end(masked, i - 1, "go"), []))
    return imps, defs


def entries(rel, lines):
    masked = mask(lines, "go")
    out = []
    for i, l in enumerate(lines):
        s = masked[i]
        if re.match(r"^func\s+main\s*\(", s):
            out.append((i + 1, "main()", l.strip()))
        m = HANDLE.search(l)
        if m and HANDLE_CODE.search(s):  # the call is code, not a comment
            verb = m.group(1).upper() if m.group(1) not in ("HandleFunc", "Handle", "Group", "Route") else m.group(1)
            out.append((i + 1, f"{verb} {m.group(2)}"[:40], l.strip()))
        if re.search(r"\bhttp\.ListenAndServe(?:TLS)?\(", s):
            out.append((i + 1, "http.ListenAndServe", l.strip()))
    return out


def make_resolver(files, all_files, read_text):
    """Import path -> a file in that package directory, for every module (go.mod) in the repo."""
    mods = []
    for f in all_files:
        if PurePosixPath(f).name != "go.mod":
            continue
        try:
            m = re.search(r"^module\s+(\S+)", read_text(f), re.M)
        except OSError:
            continue
        if m:
            d = str(PurePosixPath(f).parent)
            mods.append((m.group(1), "" if d == "." else d))
    mods.sort(key=lambda x: -len(x[0]))
    bydir = {}
    for f in files:
        if f.endswith(".go"):
            bydir.setdefault(str(PurePosixPath(f).parent), f)

    def resolve(src, target):
        for path, d in mods:
            if target == path or target.startswith(path + "/"):
                sub = target[len(path) + 1:]
                key = "/".join(x for x in (d, sub) if x) or "."
                hit = bydir.get(key)
                return ("file", hit) if hit else (None, None)
        return ("lib", "/".join(target.split("/")[:3])) if "." in target.split("/")[0] else (None, None)

    return resolve
