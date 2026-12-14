"""Find structural problems in a map from its proven edges: import or reference cycles, hubs, god files,
layer breaks and orphan boxes.

Usage: python3 diagnose.py <model.json> <repo-dir> [--write] [--check] [--json] [--rules <rules.json>]

Only edges that carry evidence count (an edge the code does not prove proves nothing), and PR
ghosts (change: "removed") are ignored. File sizes and definition counts are read from the repo
as committed at repo.commit, so the result is the same on any machine.

Rules (all on by default; thresholds and layers live in diagnosis.rules, or --rules <file>):
  cycle     error    a strongly connected set of boxes in one view (a -> b -> c -> a): an "import cycle"
                     when every link is an import line, else a "reference cycle"; a warning when it is
                     two classes in one package (a JPA Order <-> OrderLine pair, say)
  layer     error    an edge against rules.layers order, or matching a rules.forbid pair
  hub       warning  fan-in or fan-out >= max(hubMin = 5, mean + 2 sigma) among the view's parts
  god-file  warning  a mapped file over godLines = 800 lines or godDefs = 40 definitions
  orphan    info     a box, class or hub with no lines on a level 2 or 3 map that has lines

rules.layers is a list of ordered lists, e.g. [["controller", "service", "repository"]]: each
part may depend only on parts in the same or a later layer. rules.forbid is a list of
[from, to] pairs. Both match a box by group id or label, or by box id, label or file, using
case-insensitive globs ("*Controller", "web/*").

diagnosis.allow lists findings to skip: a finding's `where` ("comp/order,events"), or
{"code": "diagnose-cycle" or "cycle", "where": ...} to skip only that rule there. It is kept on --write.

--write stores the result as the model's top-level "diagnosis" (the chart draws it on key G).
--check exits 1 when there is an error-severity finding. --json prints {diagnosis, diagnostics},
each diagnostic shaped {code, severity, where, msg, fix, fixes, evidence}. Exit 2 = unreadable model.
"""
import fnmatch
import json
import math
import re
import sys
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from validate import Source, git  # noqa: E402

DEFAULTS = {"godLines": 800, "godDefs": 40, "hubMin": 5}
SEVERITY = {"cycle": "error", "layer": "error", "hub": "warning", "god-file": "warning", "orphan": "info"}
PARTS = {"box", "class", "hub"}
JVM = (r"^\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:(?:public|private|protected|internal|static|final|abstract|open|override|"
       r"suspend|data|sealed|inline|inner|enum|annotation|companion|operator|default)\s+)*"
       r"(?:class|interface|enum|record|object|fun|trait)\s+\w+"
       r"|^\s*(?:(?:public|private|protected|static|final|abstract|synchronized|native|default)\s+)+[\w<>\[\],.?\s]+\s+\w+\s*\([^;]*$")
DEFS = {
    ".py": r"^\s*(?:async\s+)?def\s+\w+|^\s*class\s+\w+",
    ".js": r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\b|^\s*(?:export\s+)?(?:default\s+)?class\s+\w+"
           r"|^\s*(?:export\s+)?(?:const|let|var)\s+\w+\s*=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>"
           r"|^\s+(?:async\s+)?(?:static\s+)?(?!(?:if|for|while|switch|catch|return|function)\b)\w+\s*\([^)]*\)\s*\{",
    ".go": r"^func\s|^type\s+\w+\s+(?:struct|interface)\b",
    ".java": JVM, ".kt": JVM, ".kts": JVM, ".scala": JVM, ".cs": JVM,
    ".rs": r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:const\s+)?(?:unsafe\s+)?(?:fn|struct|enum|trait|impl)\b",
    ".rb": r"^\s*(?:def|class|module)\s",
    ".php": r"^\s*(?:(?:public|private|protected|static|abstract|final)\s+)*(?:function|class|interface|trait)\s",
    ".swift": r"^\s*(?:(?:public|private|internal|fileprivate|open|static|final|override)\s+)*(?:func|class|struct|enum|protocol|extension)\s",
}
for _ext in (".jsx", ".ts", ".tsx", ".mjs", ".cjs"):
    DEFS[_ext] = DEFS[".js"]
FIX = {
    "cycle": "break the cycle: move what both sides share into its own module, or invert one dependency (pass it in instead of importing it)",
    "layer": "route the call through the layer in between, or move the code into the layer it belongs to",
    "hub": "split it by responsibility, or keep it on purpose as a facade and say so in its summary",
    "god-file": "split the file into smaller modules along its classes or features",
    "orphan": "connect it with a proven edge, or drop it from this map",
}


def definitions(lines, path):
    rx = DEFS.get(PurePosixPath(path).suffix)
    if not rx:
        return 0
    c = re.compile(rx)
    return sum(1 for l in lines if c.search(l))


def proven(v):
    """Map view -> (live node ids, [(from, to, edge)]) over edges with evidence, ghosts left out."""
    nodes = {n["id"]: n for n in v.get("nodes", []) if isinstance(n, dict) and "id" in n and n.get("change") != "removed"}
    edges = [(e["from"], e["to"], e) for e in v.get("edges", [])
             if e.get("evidence") and e.get("change") != "removed" and e.get("from") in nodes and e.get("to") in nodes]
    return nodes, edges


def sccs(ids, adj):
    """Tarjan's strongly connected components, iterative."""
    index, low, on, stack, out, counter = {}, {}, set(), [], [], [0]
    for root in ids:
        if root in index:
            continue
        work = [(root, iter(adj.get(root, ())))]
        index[root] = low[root] = counter[0]
        counter[0] += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            nxt = next(it, None)
            if nxt is not None:
                if nxt not in index:
                    index[nxt] = low[nxt] = counter[0]
                    counter[0] += 1
                    stack.append(nxt)
                    on.add(nxt)
                    work.append((nxt, iter(adj.get(nxt, ()))))
                elif nxt in on:
                    low[v] = min(low[v], index[nxt])
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                out.append(comp)
    return out


def cycle_path(start, members, adj):
    """A shortest cycle through start inside one component: [start, ..., start]."""
    prev, queue = {start: None}, [start]
    for v in queue:
        for w in adj.get(v, ()):
            if w == start:
                path = [v]
                while prev[path[-1]] is not None:
                    path.append(prev[path[-1]])
                return list(reversed(path)) + [start]
            if w in members and w not in prev:
                prev[w] = v
                queue.append(w)
    return [start, start]


def matcher(v):
    groups = {g.get("id"): g for g in v.get("groups", [])}

    def match(node, pattern):
        g = groups.get(node.get("group"), {})
        keys = [node.get("id"), node.get("label"), node.get("file"), node.get("group"), g.get("label")]
        p = str(pattern).lower()
        return any(k and fnmatch.fnmatchcase(str(k).lower(), p) for k in keys)
    return match


def layer_breaks(rules, a, b, match):
    """Why the edge a -> b breaks rules.layers or rules.forbid, or [] when it does not."""
    out = []
    for order in rules.get("layers", []) or []:
        ia = next((i for i, p in enumerate(order) if match(a, p)), None)
        ib = next((i for i, p in enumerate(order) if match(b, p)), None)
        if ia is not None and ib is not None and ia > ib:
            out.append(f"{order[ia]} may not depend on {order[ib]} (layers {' → '.join(order)})")
    for pair in rules.get("forbid", []) or []:
        if len(pair) == 2 and match(a, pair[0]) and match(b, pair[1]):
            out.append(f"{pair[0]} → {pair[1]} is forbidden")
    return out


IMPORT_LINE = re.compile(r"^\s*(?:import|from\s+\S+\s+import|use|using|#include|require)\b|\brequire\(|\bimport\(")


def is_import(e):
    """The edge's evidence is an import/use line, not a reference in the body."""
    return bool(IMPORT_LINE.search(str((e.get("evidence") or {}).get("match", ""))))


def same_package(nodes):
    """Two classes whose files sit in one folder (one Java/Kotlin package, one Python package)."""
    files = [n.get("file") for n in nodes]
    return len(nodes) == 2 and all(n.get("shape") == "class" for n in nodes) and all(files) and \
        len({str(PurePosixPath(f).parent) for f in files}) == 1


def allowed(allow, code, where):
    """Is a finding listed in diagnosis.allow (by where, or by code/rule and where)?"""
    for a in allow:
        if isinstance(a, str) and a == where:
            return True
        if isinstance(a, dict) and a.get("where") == where and a.get("code") in (None, code, "diagnose-" + code):
            return True
    return False


def ev_of(e):
    ev = e.get("evidence") or {}
    return {k: ev[k] for k in ("file", "lines", "match") if k in ev}


def compute(model, repo=None, rules=None):
    """The diagnosis block for a model, plus the same findings as structured diagnostics."""
    rules = dict(rules if rules is not None else (model.get("diagnosis") or {}).get("rules") or {})
    allow = (model.get("diagnosis") or {}).get("allow") or []
    allow = allow if isinstance(allow, list) else []
    lim = {k: rules.get(k, d) for k, d in DEFAULTS.items()}
    commit = (model.get("repo", {}).get("commit") or "").strip()
    findings, counter = [], {}

    def add(rule, view, nodes, message, evidence, fixes=(), severity=None):
        if allowed(allow, rule, f"{view}/{','.join(map(str, nodes))}"):
            return
        counter[rule] = counter.get(rule, 0) + 1
        f = {"id": f"{rule}-{counter[rule]}", "rule": rule, "severity": severity or SEVERITY[rule], "view": view,
             "nodes": nodes, "message": message, "evidence": evidence}
        f["_fixes"] = list(fixes)
        findings.append(f)

    views = model.get("views", {})
    maps = sorted(((vid, v) for vid, v in views.items() if v.get("type") == "map"), key=lambda kv: (kv[1].get("level", 9), kv[0]))
    for vid, v in maps:
        nodes, edges = proven(v)
        label = lambda i: nodes[i].get("label", i)  # noqa: E731
        parts = {i for i, n in nodes.items() if n.get("shape") in PARTS}
        adj, ev = {}, {}
        for a, b, e in edges:
            if a in parts and b in parts:
                adj.setdefault(a, [])
                if b not in adj[a]:
                    adj[a].append(b)
                ev.setdefault((a, b), e)
        order = [i for i in nodes if i in parts]
        for comp in sccs(order, adj):
            if len(comp) < 2 and comp[0] not in adj.get(comp[0], ()):
                continue
            members = set(comp)
            start = next(i for i in order if i in members)
            path = cycle_path(start, members, adj)
            hops = list(zip(path, path[1:]))
            ids = sorted(members, key=order.index)
            inner = [ev[(a, b)] for a in ids for b in ids if (a, b) in ev]
            kind = "import cycle" if inner and all(is_import(e) for e in inner) else "reference cycle"
            extra = f" ({len(members)} parts in the loop: {', '.join(label(i) for i in ids)})" if len(members) > len(path) - 1 else ""
            pair = same_package([nodes[i] for i in ids])
            add("cycle", vid, ids, " → ".join(label(i) for i in path) + f" {kind}{extra}",
                [ev_of(ev[h]) for h in hops if h in ev],
                [f"drop or invert {label(a)} → {label(b)} ({ev[(a, b)]['evidence'].get('file')}:{ev[(a, b)]['evidence'].get('lines')})" for a, b in hops if (a, b) in ev]
                + ([f"if they are one aggregate on purpose, add \"{vid}/{','.join(ids)}\" to diagnosis.allow"] if pair else []),
                severity="warning" if pair else None)
        if parts:
            fin = {i: len({a for a, b, _ in edges if b == i and a in parts}) for i in parts}
            fout = {i: len({b for a, b, _ in edges if a == i and b in parts}) for i in parts}
            for name, fan in (("fan-in", fin), ("fan-out", fout)):
                vals = list(fan.values())
                mean = sum(vals) / len(vals)
                sd = math.sqrt(sum((x - mean) ** 2 for x in vals) / len(vals))
                bar = max(lim["hubMin"], mean + 2 * sd)
                for i in order:
                    if fan.get(i, 0) >= bar:
                        side = [e for a, b, e in edges if (b == i if name == "fan-in" else a == i)]
                        add("hub", vid, [i], f"{label(i)} has {name} {fan[i]} (threshold {bar:.1f}: max({lim['hubMin']}, mean {mean:.1f} + 2σ {sd:.1f}))",
                            [ev_of(e) for e in side[:5]])
        match = matcher(v)
        for a, b, e in edges:
            why = layer_breaks(rules, nodes[a], nodes[b], match)
            if why:
                ee = ev_of(e)
                add("layer", vid, [a, b], f"{label(a)} → {label(b)}: " + "; ".join(why), [ee],
                    [f"remove or reroute the dependency at {ee.get('file')}:{ee.get('lines')}"])
        if v.get("level") in (2, 3) and v.get("edges"):  # a map with no lines at all is a catalogue, not orphans
            touched = {x for e in v.get("edges", []) if e.get("change") != "removed" for x in (e.get("from"), e.get("to"))}
            for i in order:
                if i not in touched:
                    n = nodes[i]
                    add("orphan", vid, [i], f"{label(i)} has no lines on this map",
                        [{"file": n["file"], "lines": n["lines"]}] if n.get("file") and n.get("lines") else [])

    # god files: every mapped file (not folders, not ghosts), sized at the mapped commit
    if repo:
        src = Source(repo, commit if commit and git(repo, "cat-file", "-e", f"{commit}^{{commit}}") is not None else "")
        seen = {}
        for vid, v in maps:
            for n in v.get("nodes", []):
                f = n.get("file")
                if f and not str(f).endswith("/") and n.get("change") != "removed":
                    seen.setdefault(f, (vid, []))
                    if seen[f][0] == vid:
                        seen[f][1].append(n["id"])
        for vid, v in views.items():
            for en in v.get("entities", []):
                if en.get("file") and en.get("change") != "removed":
                    seen.setdefault(en["file"], (vid, [en.get("id")]))
        for f, (vid, ids) in seen.items():
            body = src.lines(f)
            if body is None:
                continue
            n, d = len(body), definitions(body, f)
            if n > lim["godLines"] or d > lim["godDefs"]:
                add("god-file", vid, ids, f"{f} has {n} lines and {d} definitions (limits {lim['godLines']} lines, {lim['godDefs']} definitions)",
                    [{"file": f, "lines": f"1-{n}"}], [f"split {f}; its largest classes or feature areas are natural seams"])

    diagnostics = []
    for f in findings:
        fixes = f.pop("_fixes")
        d = {"code": f"diagnose-{f['rule']}", "severity": f["severity"], "where": f"{f['view']}/{','.join(map(str, f['nodes']))}",
             "msg": f["message"], "fix": FIX[f["rule"]], "fixes": [FIX[f["rule"]]] + fixes, "id": f["id"]}
        if f["evidence"]:
            d["evidence"] = f["evidence"][0]
        diagnostics.append(d)
    keep = {k: v for k, v in rules.items()}
    out = {"commit": commit, "rules": keep, "findings": findings}
    if allow:
        out["allow"] = allow
    return out, diagnostics


def main():
    a = sys.argv[1:]
    flags = {x for x in a if x in ("--write", "--check", "--json")}
    rules_file = a[a.index("--rules") + 1] if "--rules" in a and a.index("--rules") + 1 < len(a) else None
    args = [x for i, x in enumerate(a) if x not in flags and x != "--rules" and not (i > 0 and a[i - 1] == "--rules")]
    if len(args) != 2:
        sys.exit(__doc__.strip())
    model_path, repo = args
    try:
        model = json.load(open(model_path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"diagnose: cannot read {model_path}: {e}")
        sys.exit(2)
    rules = None
    if rules_file:
        try:
            rules = json.load(open(rules_file, encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"diagnose: cannot read rules {rules_file}: {e}")
            sys.exit(2)
    diagnosis, diagnostics = compute(model, repo, rules)
    if "--write" in flags:
        model["diagnosis"] = diagnosis
        Path(model_path).write_text(json.dumps(model, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    sev = [f["severity"] for f in diagnosis["findings"]]
    if "--json" in flags:
        print(json.dumps({"diagnosis": diagnosis, "diagnostics": diagnostics}, indent=1, ensure_ascii=False))
    else:
        at = diagnosis["commit"][:10] or "the working tree"
        print(f"diagnosis at {at}: {sev.count('error')} error(s), {sev.count('warning')} warning(s), {sev.count('info')} info")
        for d in diagnostics:
            tag = {"error": "E", "warning": "W"}.get(d["severity"], "I")
            ev = d.get("evidence") or {}
            where = f"  [{ev.get('file')}:{ev.get('lines')}]" if ev.get("file") else ""
            print(f"  {tag} [{d['code']}] {d['where']}: {d['msg']}{where}\n      fix: {d['fix']}")
        if "--write" in flags:
            print(f"wrote diagnosis to {model_path}; rebuild the chart to see it (key G)")
    sys.exit(1 if "--check" in flags and "error" in sev else 0)


if __name__ == "__main__":
    main()
