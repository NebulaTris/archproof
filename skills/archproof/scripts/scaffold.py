"""Build a starting model straight from the code, so the agent writes words, not structure.

Usage: python3 scaffold.py <folder> [--out <model.json>] [--force]

Reads the source files (git ls-files, code only), works out modules, the import graph between
them and the libraries they use, and the classes and functions with exact line ranges
(Python via ast; JavaScript/TypeScript and Go via their import and declaration syntax). It
writes a valid model with:

  - a level 1 system map (a caller, the repo as a hub, its main libraries)
  - a level 2 component map: one box per module, an edge per real import, each with evidence
  - level 3 class maps for the largest modules, members with real names
  - placeholders ("TODO: ...") for every summary, flow note and tour stop

Then the agent replaces every TODO with what the code does, adds flows and function pages,
and runs validate.py, which flags any TODO left. Nothing here is guessed: every edge points at
the import line that makes it true. Defaults to repo_info.py's mapPath; refuses to overwrite an
existing model without --force.
"""
import ast
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cloud  # noqa: E402  (services, infrastructure and their icons)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from coverage import files as source_files  # noqa: E402

STDLIB = set(getattr(sys, "stdlib_module_names", ())) | {"__future__"}


def slug(s):
    s = re.sub(r"[^A-Za-z0-9_.:-]+", "-", s).strip("-").lower()
    return s if s and s[0].isalnum() else "n" + s


# ---------- per-language readers: imports (target, line, text) and definitions ----------

def py_module_name(rel):
    p = PurePosixPath(rel).with_suffix("")
    parts = list(p.parts)
    if parts and parts[0] in ("src", "lib"):
        parts = parts[1:]
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def read_python(repo, rel, lines):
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


JS_IMPORT = re.compile(r"""(?:import\s[^'"]*?from\s*|import\s*\(\s*|require\s*\(\s*|export\s[^'"]*?from\s*|import\s+)['"]([^'"]+)['"]""")
JS_DEF = re.compile(r"^(?:export\s+)?(?:default\s+)?(?:(class)\s+([A-Za-z_$][\w$]*)|(?:async\s+)?(function)\s*\*?\s*([A-Za-z_$][\w$]*)|const\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>)")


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


JS_ASSIGN = re.compile(r"^([A-Za-z_$][\w$]*)\.(?:prototype\.)?([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?function\b")


def read_js(repo, rel, lines):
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


GO_IMPORT_BLOCK = re.compile(r"^import\s*\(")


def read_go(repo, rel, lines):
    imps, defs, inblock = [], [], False
    for i, l in enumerate(lines, 1):
        s = l.strip()
        if GO_IMPORT_BLOCK.match(s):
            inblock = True; continue
        if inblock:
            if s.startswith(")"):
                inblock = False; continue
            m = re.search(r'"([^"]+)"', s)
            if m:
                imps.append((m.group(1), i, s))
        else:
            m = re.match(r'^import\s+(?:\w+\s+)?"([^"]+)"', s)
            if m:
                imps.append((m.group(1), i, s))
        m = re.match(r"^func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)", l)
        if m:
            defs.append(("function", m.group(1), i, block_end(lines, i), []))
        m = re.match(r"^type\s+([A-Za-z_]\w*)\s+struct", l)
        if m:
            defs.append(("class", m.group(1), i, block_end(lines, i), []))
    return imps, defs


READERS = {".py": read_python, ".js": read_js, ".jsx": read_js, ".ts": read_js, ".tsx": read_js, ".mjs": read_js, ".cjs": read_js, ".go": read_go}


# ---------- resolve imports to repo files or libraries ----------

def resolver(repo, files):
    py = {}
    for f in files:
        if f.endswith(".py"):
            py[py_module_name(f)] = f
    gomod = ""
    gm = Path(repo, "go.mod")
    if gm.is_file():
        m = re.search(r"^module\s+(\S+)", gm.read_text(), re.M)
        gomod = m.group(1) if m else ""
    fileset = set(files)

    def resolve(src, target):
        ext = PurePosixPath(src).suffix
        if ext == ".py":
            parts = target.split(".")
            for k in range(len(parts), 0, -1):
                name = ".".join(parts[:k])
                if name in py:
                    return "file", py[name]
            top = parts[0]
            return ("lib", top) if top and top not in STDLIB else (None, None)
        if ext == ".go":
            if gomod and target.startswith(gomod + "/"):
                d = target[len(gomod) + 1:]
                hit = next((f for f in files if str(PurePosixPath(f).parent) == d), None)
                return ("file", hit) if hit else (None, None)
            return ("lib", "/".join(target.split("/")[:3])) if "." in target.split("/")[0] else (None, None)
        if target.startswith("."):
            base = PurePosixPath(src).parent.joinpath(target)
            norm = os.path.normpath(str(base))
            for cand in [norm, *(norm + e for e in (".ts", ".tsx", ".js", ".jsx", ".mjs")), *(norm + "/index" + e for e in (".ts", ".tsx", ".js", ".jsx"))]:
                if cand in fileset:
                    return "file", cand
            return None, None
        if target.startswith("node:") or target in ("fs", "path", "os", "http", "https", "url", "util", "crypto", "events", "stream", "child_process", "assert", "buffer", "zlib", "net"):
            return None, None
        top = "/".join(target.split("/")[:2]) if target.startswith("@") else target.split("/")[0]
        return "lib", top

    return resolve


# ---------- modules: group files into 6-14 boxes ----------

def modules_of(files):
    if len(files) <= 14:
        return {f: f for f in files}
    def key(f, depth):
        p = PurePosixPath(f).parts
        p = p[1:] if p and p[0] in ("src", "lib", "app", "pkg", "internal") and len(p) > 2 else p
        return "/".join(p[:depth]) + ("/" if len(p) > depth else "") if len(p) > 1 else p[0]
    for depth in (1, 2, 3):
        groups = {f: key(f, depth) for f in files}
        n = len(set(groups.values()))
        if 6 <= n <= 14 or depth == 3:
            if n > 14:  # keep the 13 biggest, fold the rest into "other"
                big = {g for g, _ in Counter(groups.values()).most_common(13)}
                groups = {f: (g if g in big else "other/") for f, g in groups.items()}
            return groups
    return groups


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__.strip())
    repo = Path(args[0]).resolve()
    info = json.loads(subprocess.check_output([sys.executable, str(HERE / "repo_info.py"), str(repo)]))
    out = Path(args[args.index("--out") + 1]) if "--out" in args else Path(info["mapPath"])
    if out.exists() and "--force" not in args:
        sys.exit(f"scaffold: {out} exists; update it instead, or pass --force to start over")

    sizes = source_files(repo)
    files = sorted(f for f in sizes if PurePosixPath(f).suffix in READERS)
    if not files:
        sys.exit("scaffold: no Python, JavaScript/TypeScript or Go source found; write the model by hand from references/schema.md")
    resolve = resolver(repo, files)
    text = {f: Path(repo, f).read_text(encoding="utf-8", errors="replace").splitlines() for f in files}
    imports, defs = {}, {}
    for f in files:
        imports[f], defs[f] = READERS[PurePosixPath(f).suffix](repo, f, text[f])

    mod = modules_of(files)
    mods = sorted(set(mod.values()))
    msize = Counter()
    for f in files:
        msize[mod[f]] += sizes.get(f, 0)
    # module -> module edges with the first import line as evidence; libraries by usage
    medges, libuse, libev = {}, Counter(), {}
    for f in files:
        for target, line, src in imports[f]:
            kind, hit = resolve(f, target)
            if kind == "file" and hit in mod and mod[hit] != mod[f]:
                medges.setdefault((mod[f], mod[hit]), {"file": f, "lines": str(line), "match": src[:120]})
            elif kind == "lib":
                libuse[(mod[f], hit)] += 1
                libev.setdefault((mod[f], hit), {"file": f, "lines": str(line), "match": src[:120]})
    # cloud services the code talks to (boto3.client("s3"), import redis, ...) and what Terraform /
    # docker-compose declare; a service replaces the generic library box it came from
    services = cloud.detect_code(files, text)
    infra = cloud.detect_infra(repo, lambda rel: False)
    covered = set().union(*(s["packages"] for s in services.values())) if services else set()
    libs = [l for l, _ in Counter(l for (_, l) in libuse.elements() if l not in covered).most_common(5)]
    deployed = {}  # code file -> the infra declaration that runs it (a Lambda handler, say)
    for k, s in list(services.items()):
        for eq in cloud.EQUIVALENT.get(k, ()):
            decl = next((r for r in infra if r["key"] == eq), None)
            if decl:  # Redis in the code, ElastiCache in Terraform: one box, the cloud icon, proven twice
                s.update(icon=decl["icon"], label=decl["label"], decl=decl)
                infra = [r for r in infra if r is not decl]
        same = [r for r in infra if r["key"] == k]  # e.g. a redis image in docker-compose for local runs
        if same and not s.get("decl"):
            s["decl"] = next((r for r in same if r["file"].endswith(".tf")), same[0])
        infra = [r for r in infra if r not in same]
    for r in list(infra):
        code_file = cloud.handler_file(repo, r, set(files))
        if code_file:
            deployed[code_file] = r
            infra.remove(r)

    # layout: modules nobody imports are entry points (left); the rest by dependency depth
    imported = {b for (_, b) in medges}
    entry = [m for m in mods if m not in imported] or mods[:1]
    depth = {m: 0 for m in entry}
    for _ in range(len(mods)):
        for (a, b) in medges:
            if a in depth and depth.get(b, -1) < depth[a] + 1 and depth[a] < 4:
                depth[b] = depth[a] + 1
    for m in mods:
        depth.setdefault(m, 1)
    # three column bands: entry points (cols 0-1), the rest (cols 2-4), libraries (col 6)
    ent = [m for m in mods if depth[m] == 0]
    core = sorted((m for m in mods if depth[m] > 0), key=lambda m: (depth[m], m))
    pos = {}
    for i, m in enumerate(ent):
        pos[m] = (i // 5, i % 5)
    for i, m in enumerate(core):
        pos[m] = (2 + i // 5, i % 5)
    ids = {m: slug(m.rstrip("/").split("/")[-1].rsplit(".", 1)[0] or m) for m in mods}
    seen = Counter()
    for m in mods:  # unique ids
        seen[ids[m]] += 1
        if seen[ids[m]] > 1:
            ids[m] = f"{ids[m]}-{seen[ids[m]]}"

    def label(m):
        s = m.rstrip("/")
        s = s.split("/")[-1] + ("/" if m.endswith("/") else "")
        return s[:19]

    comp_nodes, comp_edges = [], []
    for m in mods:
        g = "entry" if m in ent else "core"
        node = {"id": ids[m], "label": label(m), "sub": f"{msize[m]} lines", "shape": "box", "group": g,
                "col": pos[m][0], "row": pos[m][1], "summary": f"TODO: what {m} does, in 1-2 sentences."}
        node["file"] = m if m.endswith("/") or m == "other/" else m
        if m == "other/":
            node.pop("file")
        runs = next((deployed[f] for f in files if mod[f] == m and f in deployed), None)
        if runs:
            node["icon"], node["sub"] = runs["icon"], f"runs as {runs['label']}"
        comp_nodes.append(node)
    svc_ids = {}
    # the most-used services first; up to 10 fit beside the modules (columns 5 and 6)
    ranked = sorted(services.items(), key=lambda kv: (-len(kv[1]["uses"]), kv[0]))
    services = dict(ranked)
    room = 10 if len(services) > 5 else 5
    if len(services) > room:
        print("scaffold: more services than fit on one map; add these by hand or split the map: " +
              ", ".join(sv["label"] for _, sv in ranked[room:]))
    if len(services) > 5:
        libs = []  # column 6 holds services instead of libraries
    for i, (k, sv) in enumerate(list(services.items())[:room]):
        svc_ids[k] = "svc-" + k
        node = {"id": "svc-" + k, "label": sv["label"][:19], "sub": cloud.provider(sv["icon"]) or "service", "shape": "store" if any(
            w in sv["icon"] for w in (".database.", ".storage.", ".inmemory.")) else "external", "group": "cloud", "col": 5 + i // 5, "row": i % 5,
            "icon": sv["icon"], "summary": f"TODO: what {sv['label']} holds or does for this repo."}
        if sv.get("decl"):
            node["file"], node["lines"] = sv["decl"]["file"], sv["decl"]["lines"]
        comp_nodes.append(node)
    for i, l in enumerate(libs):
        comp_nodes.append({"id": "lib-" + slug(l), "label": l[:19], "sub": "library", "shape": "external", "group": "libs",
                           "col": 6, "row": i, "summary": f"TODO: what {l} is used for here."})
    for (a, b), ev in sorted(medges.items()):
        comp_edges.append({"from": ids[a], "to": ids[b], "label": "imports", "kind": "use", "evidence": ev})
    for (m, l), ev in sorted(libev.items()):
        if l in libs:
            comp_edges.append({"from": ids[m], "to": "lib-" + slug(l), "label": "uses", "kind": "lib", "evidence": ev})
    for k, sv in services.items():
        if k not in svc_ids:
            continue
        per_mod = {}
        for f, ev in sorted(sv["uses"].items()):
            per_mod.setdefault(mod[f], ev)
        for m, ev in sorted(per_mod.items()):
            comp_edges.append({"from": ids[m], "to": svc_ids[k], "label": "TODO: what it does with " + sv["label"][:20], "kind": "lib", "evidence": ev})
    groups = [{"id": "entry", "label": "Entry points", "sub": "nothing in the repo imports these", "color": "flow"}]
    if core:
        groups.append({"id": "core", "label": "Modules", "sub": "imported by the entry points", "color": "t1"})
    if svc_ids:
        groups.append({"id": "cloud", "label": "Cloud & services", "sub": "what the code talks to", "color": "t2"})
    if libs:
        groups.append({"id": "libs", "label": "Libraries", "sub": "outside the repo", "color": "hi"})
    first_flow = {"id": "main", "name": "TODO: the main path", "description": "TODO: one line",
                  "steps": [{"edge": 0, "note": "TODO: what happens at this hop."}]} if comp_edges else None
    comp = {"type": "map", "level": 2, "title": f"Inside {info['name']}", "subtitle": "TODO: one line", "parent": "system",
            "groups": groups, "nodes": comp_nodes, "edges": comp_edges, "flows": [first_flow] if first_flow else []}

    # level 3: classes and functions of the three biggest modules with definitions
    views, opens = {}, {}
    for m in [m for m, _ in msize.most_common() if any(defs[f] for f in files if mod[f] == m)][:3]:
        items = [(f, d) for f in files if mod[f] == m for d in defs[f]]
        items = sorted(items, key=lambda fd: -(fd[1][3] - fd[1][2]))[:6]
        vid = "c-" + ids[m]
        nodes = []
        for k, (f, (kind, name, a, b, members)) in enumerate(items):
            n = {"id": slug(name) + f"-{k}", "label": name[:24], "shape": "class" if kind == "class" else "box", "group": "g",
                 "col": (k % 3) * 2, "row": k // 3, "file": f, "lines": f"{a}-{b}", "summary": f"TODO: what {name} does."}
            if kind == "class":
                biggest = sorted(members, key=lambda x: -(x[2] - x[1]))[:5]
                n["members"] = [{"name": f"{mn}()"[:27]} for mn, _, _ in sorted(biggest, key=lambda x: x[1])] or [{"name": name}]
            else:
                n["sub"] = f"{PurePosixPath(f).name}:{a}"
            nodes.append(n)
        views[vid] = {"type": "map", "level": 3, "title": label(m), "subtitle": "TODO: one line", "parent": "comp",
                      "groups": [{"id": "g", "label": label(m), "sub": "largest definitions", "color": "t3"}], "nodes": nodes, "edges": []}
        opens[ids[m]] = vid
    for n in comp_nodes:
        if n["id"] in opens:
            n["opens"] = opens[n["id"]]

    outside_nodes, outside_edges = [], []
    for k, sv in list(services.items())[:5]:
        n = {"id": "x-" + k, "label": sv["label"][:19], "sub": cloud.provider(sv["icon"]) or "service", "shape": "external", "group": "outside",
             "col": 4, "row": len(outside_nodes), "icon": sv["icon"], "summary": f"TODO: what {sv['label']} does for this repo."}
        if sv.get("decl"):
            n["file"], n["lines"] = sv["decl"]["file"], sv["decl"]["lines"]
        outside_nodes.append(n)
        outside_edges.append({"from": "repo", "to": "x-" + k, "label": "TODO", "kind": "lib", "evidence": next(iter(sorted(sv["uses"].items())))[1]})
    for l in libs[:max(0, 5 - len(outside_nodes))]:
        outside_nodes.append({"id": "x-" + slug(l), "label": l[:19], "shape": "external", "group": "outside", "col": 4, "row": len(outside_nodes),
                              "summary": f"TODO: what {l} is used for."})
        outside_edges.append({"from": "repo", "to": "x-" + slug(l), "label": "uses", "kind": "lib",
                              "evidence": next(ev for (mm, ll), ev in libev.items() if ll == l)})
    system = {"type": "map", "level": 1, "title": info["name"], "subtitle": "TODO: what this repo is, in one line", "parent": None,
              "groups": [{"id": "people", "label": "Users", "sub": "TODO", "color": "acc"},
                         {"id": "repo", "label": "The repo", "sub": f"{len(files)} source files", "color": "flow"}] +
                        ([{"id": "outside", "label": "Outside", "sub": "services and libraries", "color": "hi"}] if (libs or services) else []) +
                        ([{"id": "infra", "label": "Infrastructure", "sub": "declared, not called from code", "color": "t2"}] if infra else []),
              "nodes": [{"id": "user", "label": "TODO: who uses it", "shape": "actor", "group": "people", "col": 0, "row": 1},
                        {"id": "repo", "label": info["name"][:19], "sub": "TODO", "shape": "hub", "group": "repo", "col": 2, "row": 1, "opens": "comp",
                         "summary": "TODO: what the repo does."}] + outside_nodes +
                       [{"id": "i-" + slug(r["key"] + "-" + r["name"]), "label": r["label"][:19], "sub": r["name"][:28], "shape": "external",
                         "group": "infra", "col": 6, "row": i, "icon": r["icon"], "file": r["file"], "lines": r["lines"],
                         "summary": f"TODO: what {r['label']} '{r['name']}' is for."} for i, r in enumerate(infra[:5])],
              "edges": [{"from": "user", "to": "repo", "label": "TODO: how they use it", "kind": "use"}] + outside_edges,
              "flows": [{"id": "use", "name": "TODO: the main use", "description": "TODO", "steps": [{"edge": 0, "note": "TODO"}]}]}
    model = {
        "repo": {"name": info["name"], "tagline": "TODO: one line", "path": info["path"], "commit": info["commit"],
                 "sourceBase": info["sourceBase"], "sourceStyle": info["sourceStyle"]},
        "legend": [{"kind": "use", "label": "imports / calls", "color": "flow"}, {"kind": "lib", "label": "uses a library", "color": "t1"}],
        "root": "system",
        "tour": [{"view": "system", "title": "TODO: start here", "text": "TODO: what the repo is and who it's for.", "node": "repo"},
                 {"view": "comp", "title": "TODO: the main parts", "text": "TODO: how the modules fit together."}],
        "views": {"system": system, "comp": comp, **views},
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(model, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    todo = json.dumps(model).count("TODO")
    print(f"scaffold: wrote {out}")
    print(f"  {len(files)} source files → {len(mods)} modules, {len(comp_edges)} evidence-backed edges, {len(libs)} libraries, {len(services)} cloud services, {len(infra)} other declared resources, {len(views)} class maps")
    if (services or infra or deployed) and not cloud.diagrams_installed():
        print("  cloud services found: `pip install diagrams` lets build.py show their real logos (optional)")
    print(f"  {todo} TODO placeholders to replace with what the code does; then run validate.py")


if __name__ == "__main__":
    main()
