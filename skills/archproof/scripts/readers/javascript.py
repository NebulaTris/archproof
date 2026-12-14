"""JavaScript / TypeScript: imports and declarations by regex, and relative-path resolution."""
import os
import re
from pathlib import PurePosixPath

JS_IMPORT = re.compile(r"""(?:import\s[^'"]*?from\s*|import\s*\(\s*|require\s*\(\s*|export\s[^'"]*?from\s*|import\s+)['"]([^'"]+)['"]""")
JS_DEF = re.compile(r"^(?:export\s+)?(?:default\s+)?(?:(class)\s+([A-Za-z_$][\w$]*)|(?:async\s+)?(function)\s*\*?\s*([A-Za-z_$][\w$]*)|const\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>)")
JS_ASSIGN = re.compile(r"^([A-Za-z_$][\w$]*)\.(?:prototype\.)?([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?function\b")
NODE_BUILTINS = ("fs", "path", "os", "http", "https", "url", "util", "crypto", "events", "stream", "child_process", "assert", "buffer", "zlib", "net")


def block_end(lines, start):
    depth, seen = 0, False
    for i in range(start - 1, len(lines)):
        for ch in lines[i]:
            if ch == "{":
                depth += 1; seen = True
            elif ch == "}":
                depth -= 1
        if seen and depth <= 0:
            return i + 1
    return start


def read(repo, rel, lines):
    imps, defs = [], []
    # `app.use = function ...` / `res.send = function ...`: methods attached to an object
    assigned = {}
    for i, l in enumerate(lines, 1):
        m = JS_ASSIGN.match(l)
        if m and m.group(1) not in ("module", "exports"):
            assigned.setdefault(m.group(1), []).append((m.group(2), i, block_end(lines, i)))
        elif m:
            defs.append(("function", m.group(2), i, block_end(lines, i), []))
    for obj, members in assigned.items():
        if len(members) >= 3:
            defs.append(("class", obj, members[0][1], max(e for _, _, e in members), members))
        else:
            defs.extend(("function", f"{obj}.{n}", a, e, []) for n, a, e in members)
    in_block = False
    for i, l in enumerate(lines, 1):
        st = l.strip()
        if in_block:
            if "*/" in st:
                in_block = False
            continue
        if st.startswith("/*"):
            in_block = "*/" not in st
            continue
        if st.startswith(("//", "*")):
            continue
        for m in JS_IMPORT.finditer(l.split("//")[0] if "://" not in l else l):
            imps.append((m.group(1), i, l.strip()))
        d = JS_DEF.match(l)
        if d:
            kind = "class" if d.group(1) else "function"
            name = d.group(2) or d.group(4) or d.group(5)
            end = block_end(lines, i)
            members = []
            if kind == "class":
                for j in range(i, min(end, len(lines))):
                    mm = re.match(r"^\s+(?:static\s+|async\s+|get\s+|set\s+)*([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{", lines[j])
                    if mm and mm.group(1) not in ("if", "for", "while", "switch", "catch", "function"):
                        members.append((mm.group(1), j + 1, block_end(lines, j + 1)))
            defs.append((kind, name, i, end, members))
    return imps, defs


def make_resolver(files):
    fileset = set(files)

    def resolve(src, target):
        if target.startswith("."):
            base = PurePosixPath(src).parent.joinpath(target)
            norm = os.path.normpath(str(base))
            for cand in [norm, *(norm + e for e in (".ts", ".tsx", ".js", ".jsx", ".mjs")), *(norm + "/index" + e for e in (".ts", ".tsx", ".js", ".jsx"))]:
                if cand in fileset:
                    return "file", cand
            return None, None
        if target.startswith("node:") or target in NODE_BUILTINS:
            return None, None
        top = "/".join(target.split("/")[:2]) if target.startswith("@") else target.split("/")[0]
        return "lib", top

    return resolve
