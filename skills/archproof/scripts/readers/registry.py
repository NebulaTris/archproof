"""Per-language readers for scaffold.py and entities.py.

Each reader module exposes `read(repo, rel, lines) -> (imports, defs)`:
  imports: [(target, line, text)]   target as the source spells it, 1-based line, the stripped line text
  defs:    [(kind, name, start, end, members)]   kind "class" or "function"; start/end 1-based inclusive,
           start on the first decorator/annotation/attribute; members [(name, start, end)]
Java, Kotlin, Rust and Go readers also expose `entries(rel, lines) -> [(line, label, text)]`
(routes, listeners, schedules, main), and each language has a resolver that maps an import
target to ("file", repo_path) | ("lib", name) | (None, None).
"""
from pathlib import PurePosixPath

from . import go, javascript, jvm, python, rust

READERS = {".py": python.read, ".js": javascript.read, ".jsx": javascript.read, ".ts": javascript.read,
           ".tsx": javascript.read, ".mjs": javascript.read, ".cjs": javascript.read, ".go": go.read,
           ".java": jvm.read, ".kt": jvm.read, ".rs": rust.read}
ENTRIES = {".java": jvm.entries, ".kt": jvm.entries, ".rs": rust.entries, ".go": go.entries}
LANG = {".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
        ".mjs": "JavaScript", ".cjs": "JavaScript", ".go": "Go", ".java": "Java", ".kt": "Kotlin", ".rs": "Rust"}


def resolver(files, text, all_files, read_text):
    """One resolve(src, target) for every language in the repo; built lazily per language."""
    exts = {PurePosixPath(f).suffix for f in files}
    py = python.make_resolver(files)
    js = javascript.make_resolver(files)
    gor = go.make_resolver(files, all_files, read_text) if ".go" in exts else None
    jv = jvm.make_resolver(files, text) if exts & {".java", ".kt"} else None
    rs = rust.make_resolver(files, all_files, read_text) if ".rs" in exts else None

    def resolve(src, target):
        ext = PurePosixPath(src).suffix
        if ext == ".py":
            return py(src, target)
        if ext == ".go":
            return gor(src, target)
        if ext in (".java", ".kt"):
            return jv(src, target)
        if ext == ".rs":
            return rs(src, target)
        return js(src, target)

    resolve.jvm, resolve.rust = jv, rs
    return resolve
