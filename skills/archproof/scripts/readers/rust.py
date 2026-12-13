"""Rust: `use` trees, `mod` declarations, items (fn, struct, enum, trait, impl, mod, union,
macro_rules!) with exact line ranges, entry points, and a resolver over the crate module tree
and Cargo workspaces.

Regex over masked text (see common.mask), so braces in strings, raw strings, chars and
comments don't count; lifetimes are left alone. No macro expansion, no type resolution.
"""
import re
from pathlib import PurePosixPath

from .common import annotated_start, depths, find_end, mask

VIS = r"(?:pub(?:\s*\([^)]*\))?\s+)?"
ITEM = re.compile(r"^\s*" + VIS + r"(?:(?:default|const|async|unsafe|extern(?:\s+\"[^\"]*\")?)\s+)*"
                  r"(fn|struct|enum|trait|impl|mod|union|macro_rules!)(?![\w])\s*(.*)")
USE = re.compile(r"^\s*" + VIS + r"use\s+")
ATTR_INLINE = re.compile(r"^\s*#!?\[[^\]]*\]\s*")
STD = {"std", "core", "alloc", "proc_macro", "test"}


def _impl_name(rest):
    """`impl<T> Display for Job<T> where ...` -> 'impl Display for Job'."""
    s = rest
    if s.startswith("<"):
        d = 0
        for k, ch in enumerate(s):
            d += ch == "<"
            d -= ch == ">"
            if d == 0:
                s = s[k + 1:]
                break
    s = re.split(r"\{|\bwhere\b", s)[0]
    s = re.sub(r"<[^<>]*(?:<[^<>]*>[^<>]*)*>", "", s).strip()
    if " for " in s:
        tr, ty = s.split(" for ", 1)
        return f"impl {tr.split('::')[-1].strip()} for {ty.strip().lstrip('&').split('::')[-1].strip()}"
    return "impl " + s.lstrip("&").replace("mut ", "").split("::")[-1].strip()


def parse(lines):
    """{"items": [item], "uses": [(path, line, text)], "mods": [(name, line, text)], "masked"}.
    item: {"kind", "name", "start", "line", "end", "bd", "parent", "members": [(name, start, end)]}; lines 1-based."""
    masked = mask(lines, "rust")
    dep = depths(masked)
    items, uses, mods, stack, tests = [], [], [], [], []
    i = 0
    n = len(masked)
    while i < n:
        s = masked[i]
        while stack and i + 1 > stack[-1]["end"]:
            stack.pop()
        bd = dep[i][0]
        top = stack[-1] if stack else None
        at_item = (top is None and bd == 0) or (top is not None and bd == top["bd"] + 1)
        s2 = s
        while ATTR_INLINE.match(s2) and not s2.lstrip().startswith("#!"):
            s2 = s2[ATTR_INLINE.match(s2).end():]
        if at_item and USE.match(s2):
            j, buf = i, []
            while j < n:
                buf.append(masked[j])
                if ";" in masked[j]:
                    break
                j += 1
            text = " ".join(buf)
            tree = text[USE.match(text).end():text.index(";") if ";" in text else len(text)]
            inline = [it["name"] for it in stack if it["kind"] == "mod"]
            for path in (_rebase(p, inline) for p in expand(tree)):
                leaf = path.split("::")[-1]
                hit = next((k for k in range(i, j + 1) if re.search(r"(?<!\w)" + re.escape(leaf) + r"(?!\w)", masked[k])), i)
                uses.append((path, hit + 1, lines[hit].strip()))
            i = j + 1
            continue
        m = ITEM.match(s2) if at_item else None
        if m and not (top and top["kind"] in ("impl", "trait") and m.group(1) != "fn"):
            kind, rest = m.group(1), m.group(2)
            if kind == "impl":
                name = _impl_name(rest)
            else:
                nm = re.match(r"([A-Za-z_]\w*)", rest)
                if not nm:
                    i += 1
                    continue
                name = nm.group(1)
            if kind == "mod" and re.match(r"[A-Za-z_]\w*\s*;", rest):
                mods.append((name, i + 1, lines[i].strip()))
                i += 1
                continue
            start = annotated_start(masked, i, attr="#")
            end = find_end(masked, i, "rust")
            if kind == "mod" and (name == "tests" or any("cfg(test)" in re.sub(r"\s+", "", masked[k]) for k in range(start, i + 1))):
                tests.append((start + 1, end))
                i = max(end, i + 1)  # unit tests: not part of the architecture
                continue
            it = {"kind": kind.rstrip("!"), "name": name, "start": start + 1, "line": i + 1, "end": end, "bd": bd,
                  "parent": top["name"] if top else None, "members": []}
            if top is not None and top["kind"] in ("impl", "trait"):
                top["members"].append((name, start + 1, end))
                i = end if end > i + 1 else i + 1
                continue
            items.append(it)
            if kind in ("impl", "trait", "mod"):
                stack.append(it)
                i += 1
            else:
                i = max(end, i + 1)
            continue
        i += 1
    return {"items": items, "uses": uses, "mods": mods, "masked": masked, "tests": tests}


def _rebase(path, inline):
    """A `use` inside inline `mod a { mod b { ... } }` blocks, rewritten relative to the file's module."""
    if not inline:
        return path
    segs = path.split("::")
    if segs[0] not in ("self", "super"):
        return path
    rest, scope = list(segs), list(inline)
    if rest[0] == "self":
        rest = rest[1:]
    else:
        while rest and rest[0] == "super" and scope:
            scope.pop()
            rest = rest[1:]
    return "::".join(["self", *scope, *rest])


def expand(tree):
    """'crate::{a::B, c::{D, E as F}}' -> ['crate::a::B', 'crate::c::D', 'crate::c::E']."""
    tree = re.sub(r"\s+as\s+[A-Za-z_]\w*", "", tree)  # aliases don't change what is imported
    tree = re.sub(r"\s+", "", tree)
    out = []

    def walk(prefix, s):
        parts, depth, cur = [], 0, ""
        for ch in s:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            if ch == "," and depth == 0:
                parts.append(cur)
                cur = ""
            else:
                cur += ch
        if cur:
            parts.append(cur)
        for p in parts:
            if "{" in p:
                head, body = p.split("{", 1)
                walk(prefix + head, body[:-1] if body.endswith("}") else body)
            else:
                full = (prefix + p).rstrip(":")
                if full.endswith("::self"):
                    full = full[:-6]
                if full and not full.endswith("*"):
                    out.append(full)
                elif full.endswith("::*"):
                    out.append(full[:-3])

    walk("", tree)
    return out


# ---------- scaffold interface ----------

def read(repo, rel, lines):
    info = parse(lines)
    imps = [(p, ln, t) for p, ln, t in info["uses"]]
    imps += [("self::" + name, ln, t) for name, ln, t in info["mods"]]
    # paths used in code without a `use`: crate::x::y(), super::z
    for i, s in enumerate(info["masked"]):
        if USE.match(s) or any(a <= i + 1 <= b for a, b in info["tests"]):
            continue
        for m in re.finditer(r"(?<![\w:])((?:crate|super|self)(?:::[A-Za-z_]\w*)+)", s):
            imps.append((m.group(1), i + 1, lines[i].strip()))
    defs = []
    for it in info["items"]:
        if it["kind"] == "mod":
            continue
        kind = "function" if it["kind"] == "fn" else "class"
        defs.append((kind, it["name"], it["start"], it["end"], list(it["members"])))
    return imps, defs


ROUTE = re.compile(r"\.route\(\s*\"([^\"]+)\"\s*,\s*(?:[\w:]+::)?(get|post|put|delete|patch|any)\b")
ACTIX = re.compile(r"#\[(?:actix_web::)?(get|post|put|delete|patch)\(\s*\"([^\"]+)\"")
RUNTIME = re.compile(r"#\[(tokio::main|actix_web::main|async_std::main)\b")


def entries(rel, lines):
    masked = mask(lines, "rust")
    out = []
    for i, line in enumerate(lines):
        s = masked[i]
        if not s.strip():
            continue
        if re.search(r"\bfn\s+main\s*\(", s):
            out.append((i + 1, "main()", line.strip()))
        if ".route(" in s:
            m = ROUTE.search(line)
            if m:
                out.append((i + 1, f"{m.group(2).upper()} {m.group(1)}"[:40], line.strip()))
        if s.lstrip().startswith("#["):
            m = ACTIX.search(line)
            if m:
                out.append((i + 1, f"{m.group(1).upper()} {m.group(2)}"[:40], line.strip()))
            m = RUNTIME.search(line)
            if m:
                out.append((i + 1, "#[" + m.group(1) + "]", line.strip()))
        if "HttpServer::new" in s:
            out.append((i + 1, "actix HttpServer", line.strip()))
    return out


# ---------- resolver: crates, module tree, workspace members ----------

def crates(all_files, read_text):
    """[(crate_dir, crate_name)] from every Cargo.toml with a [package] name (dir '' is the repo root)."""
    out = []
    for f in all_files:
        if PurePosixPath(f).name != "Cargo.toml":
            continue
        try:
            txt = read_text(f)
        except OSError:
            continue
        m = re.search(r"^\[package\][^\[]*?^name\s*=\s*\"([^\"]+)\"", txt, re.M | re.S)
        if m:
            d = str(PurePosixPath(f).parent)
            out.append(("" if d == "." else d, m.group(1).replace("-", "_")))
    return sorted(out, key=lambda x: -len(x[0]))


def module_path(f, cdir):
    """Module path of a .rs file inside a crate: src/lib.rs -> (), src/a/mod.rs -> ('a',), src/a/b.rs -> ('a','b')."""
    rel = f[len(cdir) + 1:] if cdir else f
    p = PurePosixPath(rel)
    parts = list(p.parts)
    if parts and parts[0] == "src":
        parts = parts[1:]
    else:
        return None
    if parts and parts[0] == "bin":
        return ("bin:" + PurePosixPath(parts[-1]).stem,) if len(parts) == 2 else None
    if parts[-1] in ("lib.rs", "main.rs") and len(parts) == 1:
        return ()
    if parts[-1] == "mod.rs":
        return tuple(parts[:-1])
    return tuple(parts[:-1]) + (PurePosixPath(parts[-1]).stem,)


def make_resolver(files, all_files, read_text):
    cs = crates(all_files, read_text)
    names = {name: d for d, name in cs}
    idx, of = {}, {}
    for f in files:
        if not f.endswith(".rs"):
            continue
        for d, name in cs:
            if d == "" or f.startswith(d + "/"):
                mp = module_path(f, d)
                if mp is not None:
                    key = (name, mp)
                    if key not in idx or f.endswith("lib.rs"):
                        idx[key] = f
                    of[f] = (name, mp, PurePosixPath(f).name in ("mod.rs", "lib.rs", "main.rs") or mp[:1] and mp[0].startswith("bin:"))
                break

    def resolve(src, target):
        segs = [s for s in target.split("::") if s]
        if not segs or src not in of:
            top = segs[0] if segs else ""
            return ("lib", top) if top and top not in STD and top not in ("crate", "self", "super") else (None, None)
        crate, mp, is_dir = of[src]
        here = list(mp) if is_dir or not mp else list(mp)  # a.rs is module a; its children are a::x
        if segs[0] == "crate":
            base, rest = [], segs[1:]
        elif segs[0] in ("self", "super"):
            base = list(here)
            rest = list(segs)
            while rest and rest[0] in ("self", "super"):
                if rest[0] == "super":
                    base = base[:-1]
                rest = rest[1:]
        elif segs[0] in names and segs[0] != crate:
            crate, base, rest = segs[0], [], segs[1:]
        elif (crate, (segs[0],)) in idx:
            base, rest = [], segs
        else:
            top = segs[0]
            return ("lib", top) if top not in STD else (None, None)
        for k in range(len(rest), -1, -1):
            hit = idx.get((crate, tuple(base + rest[:k])))
            if hit and hit != src:
                return "file", hit
            if hit == src:
                return None, None
        return None, None

    resolve.crate_of = lambda f: of.get(f, (None,))[0]
    resolve.crates = cs
    return resolve
