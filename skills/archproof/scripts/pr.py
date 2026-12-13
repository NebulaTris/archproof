"""Show what a pull request changes in the architecture: one map of both sides, proven by code.

Usage:
  python3 pr.py <repo> --base <sha> [--head <sha>] [--model <mapPath>] [--out <dir>] [--title "..."] [--json]
  python3 pr.py --splice <body.md> <pr-pack.md>      print body.md with its archproof block replaced

Builds the merged superset of the base and head models:
  - the head side is --model (or the saved map at repo_info's mapPath when it is pinned at the
    head commit); otherwise the head is scaffolded
  - the base side is scaffolded from a temporary detached worktree (git worktree add --detach),
    which is always removed afterwards
  - nodes are matched by id, then by file; edges by their matched ends
  - each node and edge gets `change`: added, modified, removed or unchanged. A connection is
    "added" when its evidence text is new in this diff and "removed" when the base's evidence
    text is gone at the head, so the marks are proven by the code too
  - removed boxes and lines stay as ghosts (checked against the base commit)
  - every changed map gets a `pr-<view>` map: the changes plus one hop of unchanged context
  - erd and lifecycle views are marked in place (entities, relations, states, transitions, with
    removed ones as ghosts of the base); pr-pack.md lists them under "Data model and states".
    They are not pr-<view> maps, so pr.counts covers the maps only

Writes to --out (default ./archproof-pr): pr.archproof.json (the merged model, with a top-level
`pr` block), pr.archproof.html (via build.py) and pr-pack.md, whose
<!-- archproof-pr:start --> ... <!-- archproof-pr:end --> block holds the counts, a Mermaid
diagram per changed view and every changed connection with its proof line. Nothing is posted:
see references/pr.md for posting it with gh, the Bitbucket MCP tools or twg.

Exit codes: 0 written and valid, 1 written but the merged model failed validation or the build,
2 bad arguments or a git/scaffold failure (nothing written).
"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from validate import Source  # noqa: E402
import export  # noqa: E402

START, END = "<!-- archproof-pr:start -->", "<!-- archproof-pr:end -->"


def run_git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def resolve(repo, ref):
    return run_git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")


# ---------- scaffolding a commit in a throwaway worktree (also used by drift.py) ----------

@contextlib.contextmanager
def worktree(repo, sha):
    """A detached checkout of sha in a temp folder; yields the mapped folder inside it. Always removed."""
    top = run_git(repo, "rev-parse", "--show-toplevel")
    if top is None:
        raise RuntimeError(f"{repo} is not inside a git repository")
    prefix = run_git(repo, "rev-parse", "--show-prefix") or ""
    tmp = tempfile.mkdtemp(prefix="archproof-wt-")
    path = os.path.join(tmp, Path(top).name)  # same folder name, so the scaffold names things the same
    r = subprocess.run(["git", "-C", top, "worktree", "add", "--detach", "--quiet", path, sha], capture_output=True, text=True)
    if r.returncode:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError(f"git worktree add failed: {r.stderr.strip()}")
    try:
        yield os.path.join(path, prefix)
    finally:
        subprocess.run(["git", "-C", top, "worktree", "remove", "--force", path], capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
        subprocess.run(["git", "-C", top, "worktree", "prune"], capture_output=True)


def scaffold_at(repo, sha):
    """The scaffold's model of repo as committed at sha, re-pointed at repo itself; raises on failure."""
    repo = Path(repo).resolve()
    with worktree(repo, sha) as wt, tempfile.TemporaryDirectory(prefix="archproof-home-") as home:
        out = os.path.join(home, "model.json")
        env = {**os.environ, "ARCHPROOF_HOME": home}  # never touch the user's saved maps
        r = subprocess.run([sys.executable, str(HERE / "scaffold.py"), wt, "--out", out, "--force"],
                           capture_output=True, text=True, env=env)
        if r.returncode or not os.path.exists(out):
            raise RuntimeError(f"scaffold failed at {sha[:10]}: {(r.stdout + r.stderr).strip()[-600:]}")
        m = json.load(open(out, encoding="utf-8"))
    m.setdefault("repo", {}).update(path=str(repo), commit=sha, name=repo.name)
    return m


# ---------- the diff ----------

def changed_files(repo, base, head):
    """{path: 'A'|'M'|'D'} relative to the mapped folder, and {old: new} for renames."""
    out = run_git(repo, "diff", "--name-status", "-M", "--relative", base, head) or ""
    status, renames = {}, {}
    for line in out.splitlines():
        parts = line.split("\t")
        if not parts or not parts[0]:
            continue
        s = parts[0][0]
        if s == "R" and len(parts) == 3:
            renames[parts[1]] = parts[2]
            status[parts[1]], status[parts[2]] = "D", "M"
        elif len(parts) >= 2:
            status[parts[-1]] = "M" if s in "MTC" else s
    return status, renames


def text_has(source, f, text):
    body = source.lines(f) if f else None
    return bool(body) and any(text in l for l in body)


# ---------- merging base and head ----------

def pick_base_view(hv_id, hv, base_views):
    if hv_id in base_views and base_views[hv_id].get("type") == "map":
        return base_views[hv_id]
    files = {n.get("file") for n in hv.get("nodes", []) if n.get("file")}
    best, score = None, 0
    for bv in base_views.values():
        if bv.get("type") != "map" or bv.get("level") != hv.get("level"):
            continue
        s = len(files & {n.get("file") for n in bv.get("nodes", []) if n.get("file")})
        if s > score:
            best, score = bv, s
    return best


def node_change(n, matched, status, renames, base_src, same_origin):
    f = n.get("file")
    if not f:
        return "unchanged" if matched or not same_origin else "added"
    if f.endswith("/"):
        touched = [p for p in status if p.startswith(f)]
        if not touched:
            return "unchanged"
        return "added" if not base_src.is_dir(f) and not matched else "modified"
    s = status.get(f)
    if s == "A" and f not in renames.values():
        return "added" if not matched else "modified"
    return "modified" if s in ("M", "A") else "unchanged"


def merge_view(vid, hv, bv, ctx):
    """Mark change on a copy of the head view; return (marked view, ghost nodes, ghost edges)."""
    status, renames, base_src, head_src, same = ctx["status"], ctx["renames"], ctx["base_src"], ctx["head_src"], ctx["same"]
    hv = json.loads(json.dumps(hv))
    hnodes = {n["id"]: n for n in hv.get("nodes", [])}
    by_file = {}
    for n in hv.get("nodes", []):
        if n.get("file"):
            by_file.setdefault(n["file"], n["id"])
    idmap = {}  # base id -> head id
    bnodes = {n["id"]: n for n in (bv or {}).get("nodes", [])}
    for bid, b in bnodes.items():
        if bid in hnodes:
            idmap[bid] = bid
        elif b.get("file") and (renames.get(b["file"], b["file"]) in by_file):
            idmap[bid] = by_file[renames.get(b["file"], b["file"])]
    matched_head = set(idmap.values())
    for nid, n in hnodes.items():
        n["change"] = node_change(n, nid in matched_head, status, renames, base_src, same and bv is not None)
    base_keys = {}
    for e in (bv or {}).get("edges", []):
        if e.get("from") in idmap and e.get("to") in idmap:
            base_keys.setdefault((idmap[e["from"]], idmap[e["to"]]), e)
    for e in hv.get("edges", []):
        key, ev = (e.get("from"), e.get("to")), e.get("evidence") or {}
        # proven new: the evidence file changed and its text was not in the base version of that file
        new_text = bool(ev.get("file")) and status.get(ev["file"]) in ("A", "M") and not text_has(base_src, ev["file"], ev.get("match", ""))
        if key in base_keys:
            bev = base_keys[key].get("evidence") or {}
            e["change"] = "modified" if new_text and bev.get("match") != ev.get("match") else "unchanged"
        elif new_text or (same and bv is not None):  # two scaffolds: a pair the base did not have is new
            e["change"] = "added"
        else:
            e["change"] = "unchanged"
    # ghosts: base boxes with no head counterpart whose code is gone, and base lines whose proof is gone
    ghosts, ghost_ids = [], {}
    for bid, b in bnodes.items():
        if bid in idmap:
            continue
        f = b.get("file")
        gone = (f and not f.endswith("/") and status.get(f) == "D" and f not in renames) or (f and f.endswith("/") and not head_src.is_dir(f))
        if gone or (same and bv is not None):
            g = json.loads(json.dumps(b))
            g["change"] = "removed"
            g.pop("opens", None)
            g.pop("focus", None)
            for mem in g.get("members", []):
                mem.pop("opens", None)
            gid = bid if bid not in hnodes else f"was-{bid}"
            g["id"] = gid
            ghost_ids[bid] = gid
            ghosts.append(g)
    head_keys = {(e.get("from"), e.get("to")) for e in hv.get("edges", [])}
    gedges = []
    for e in (bv or {}).get("edges", []):
        a = idmap.get(e.get("from"), ghost_ids.get(e.get("from")))
        b = idmap.get(e.get("to"), ghost_ids.get(e.get("to")))
        if a is None or b is None or (a, b) in head_keys:
            continue
        ev = e.get("evidence") or {}
        # proven gone: the base's evidence text is no longer in that file at the head
        gone_text = bool(ev.get("file")) and not text_has(head_src, ev["file"], ev.get("match", ""))
        if gone_text or (same and bv is not None):
            g = json.loads(json.dumps(e))
            g.update({"from": a, "to": b, "change": "removed"})
            g.pop("stream", None)
            gedges.append(g)
    return hv, ghosts, gedges


RECORDS = {"erd": (("entities", lambda x: x.get("id")), ("relations", lambda x: (x.get("from"), x.get("to"), x.get("label")))),
           "lifecycle": (("states", lambda x: x.get("id")), ("transitions", lambda x: (x.get("from"), x.get("to"), x.get("label"))))}
SAME_KEYS = ("table", "fields", "card", "initial", "final")  # what makes a kept record "modified"


def merge_records(hv, bv, ctx):
    """Mark change on a copy of an erd/lifecycle view, ghosts of the base included. Two scaffolds compare
    one to one; a hand-written head map only marks what the diff proves (a changed file, gone text)."""
    status, base_src, head_src = ctx["status"], ctx["base_src"], ctx["head_src"]
    same = ctx["same"] and bv is not None
    hv = json.loads(json.dumps(hv))
    for key, ident in RECORDS[hv["type"]]:
        base = {ident(x): x for x in (bv or {}).get(key, [])}
        head = {ident(x) for x in hv.get(key, [])}
        for x in hv.get(key, []):
            f = (x.get("evidence") or {}).get("file") or x.get("file") or hv.get("file")
            b = base.get(ident(x))
            if b is not None:
                x["change"] = "modified" if any(x.get(k) != b.get(k) for k in SAME_KEYS) else "unchanged"
            else:
                x["change"] = "added" if same or status.get(f) == "A" else "unchanged"
        for k, b in base.items():
            if k in head:
                continue
            ev = b.get("evidence") or {}
            if ev.get("file"):
                gone = not text_has(head_src, ev["file"], ev.get("match", ""))
            elif b.get("file"):
                gone = status.get(b["file"]) == "D"
            else:  # a state: its name is gone from the enum's file
                gone = bool(hv.get("file")) and not text_has(head_src, hv["file"], b.get("label", ""))
            ends = {x.get("id") for k2 in ("entities", "states") for x in hv.get(k2, [])}
            if "from" in b and not (b.get("from") in ends and b.get("to") in ends):
                continue  # a line to a part the head map no longer shows
            if same or gone:
                hv.setdefault(key, []).append(dict(json.loads(json.dumps(b)), change="removed"))
    return hv


def record_lines(v):
    """One pack line per changed record of an erd/lifecycle view."""
    out = []
    names = {x.get("id"): x.get("label", x.get("id")) for k in ("entities", "states") for x in v.get(k, [])}
    for key, _ in RECORDS[v["type"]]:
        for x in v.get(key, []):
            if x.get("change") in (None, "unchanged"):
                continue
            what = f"{names.get(x['from'], x['from'])} → {names.get(x['to'], x['to'])}" if "from" in x else x.get("label", x.get("id"))
            ev = x.get("evidence") or {}
            proof = f" · `{ev.get('file')}:{ev.get('lines')}`" if ev.get("file") else ""
            out.append(f"- {x['change']} {key[:-1]}: {what}{proof}")
    return out


def cells_ok(nodes):
    """The validator's grid rules: one node per cell, no node inside another group's rectangle."""
    cells = set()
    for n in nodes:
        c = (n["col"], n["row"])
        if c in cells:
            return False
        cells.add(c)
    groups = {}
    for n in nodes:
        groups.setdefault(n["group"], []).append(n)
    for g, gn in groups.items():
        c0, c1 = min(n["col"] for n in gn), max(n["col"] for n in gn)
        r0, r1 = min(n["row"] for n in gn), max(n["row"] for n in gn)
        if any(n["group"] != g and c0 <= n["col"] <= c1 and r0 <= n["row"] <= r1 for n in nodes):
            return False
    return True


def place(nodes, ghost, groups):
    """Put a ghost near where it was, in its old group when that keeps the grid valid, else in 'removed'."""
    want = (ghost.get("col", 0), ghost.get("row", 0))
    cand = sorted(((c, r) for c in range(9) for r in range(6)), key=lambda p: (abs(p[0] - want[0]) + abs(p[1] - want[1]), p))
    for gid in ([ghost.get("group")] if ghost.get("group") in groups else []) + ["removed"]:
        for c, r in cand:
            trial = dict(ghost, col=c, row=r, group=gid)
            if cells_ok(nodes + [trial]):
                return trial
    return dict(ghost, col=9 + len(nodes), row=0, group="removed")


def pr_view(vid, hv, ghosts, gedges, bv, base, head):
    """The changes in one map plus one hop of unchanged context; None when nothing changed."""
    nodes = hv.get("nodes", [])
    edges = hv.get("edges", []) + gedges
    changed = {n["id"] for n in nodes if n.get("change") not in (None, "unchanged")} | {g["id"] for g in ghosts}
    keep_edges = [e for e in edges if e.get("change") not in (None, "unchanged") or e.get("from") in changed or e.get("to") in changed]
    if not changed and not any(e.get("change") not in (None, "unchanged") for e in edges):
        return None
    keep = changed | {x for e in keep_edges for x in (e["from"], e["to"])}
    out_nodes = [json.loads(json.dumps(n)) for n in nodes if n["id"] in keep]
    groups = {g["id"]: g for g in hv.get("groups", [])}
    base_groups = {g["id"]: g for g in (bv or {}).get("groups", [])}
    for g in ghosts:
        if g["id"] in keep:
            if g.get("group") not in groups and g.get("group") in base_groups:
                groups[g["group"]] = base_groups[g["group"]]
            out_nodes.append(place(out_nodes, g, {k for k in groups}))
    used = {n["group"] for n in out_nodes}
    out_groups = [json.loads(json.dumps(g)) for gid, g in groups.items() if gid in used]
    if "removed" in used and "removed" not in groups:
        out_groups.append({"id": "removed", "label": "Removed", "sub": f"gone at {head[:7]}", "color": "ko"})
    ids = {n["id"] for n in out_nodes}
    out_edges = [json.loads(json.dumps(e)) for e in keep_edges if e["from"] in ids and e["to"] in ids]
    labels = {n["id"]: n.get("label", n["id"]) for n in out_nodes}
    steps = [{"edge": i, "note": f"{e['change']}: {labels[e['from']]} → {labels[e['to']]}"[:120]}
             for i, e in enumerate(out_edges) if e.get("change") not in (None, "unchanged")][:12]
    if not steps:
        steps = [{"edge": i, "note": f"{labels[e['from']]} → {labels[e['to']]}"} for i, e in enumerate(out_edges)][:3]
    for n in out_nodes:
        if n.get("opens") and n["opens"] == vid:
            n.pop("opens")
    return {"type": "map", "level": hv.get("level", 2), "title": f"Changes · {hv.get('title', vid)}"[:80],
            "subtitle": f"{base[:7]} → {head[:7]}: what this change adds, changes and removes, with one hop of context",
            "parent": vid, "groups": out_groups, "nodes": out_nodes, "edges": out_edges,
            "flows": [{"id": "changes", "name": "What changed", "description": "each changed connection in turn", "steps": steps}]}


TODO_REQUIRED = {"label": "User", "name": "Main path", "title": "Overview", "text": "Generated from the code at this commit.",
                 "note": "this hop"}


def untodo(x):
    """Scaffold placeholders become neutral text (required fields) or are dropped (optional ones),
    so a scaffold-only PR map still validates. Returns (copy, how many were replaced)."""
    n = [0]

    def walk(v):
        if isinstance(v, dict):
            out = {}
            for k, val in v.items():
                if isinstance(val, str) and "TODO" in val:
                    n[0] += 1
                    if k in TODO_REQUIRED:
                        out[k] = TODO_REQUIRED[k]
                    continue
                out[k] = walk(val)
            return out
        if isinstance(v, list):
            return [walk(i) for i in v]
        return v
    return walk(x), n[0]


def merge(head_m, base_m, repo, base, head, same, title=None):
    status, renames = changed_files(repo, base, head)
    ctx = {"status": status, "renames": renames, "base_src": Source(repo, base), "head_src": Source(repo, head), "same": same}
    m = json.loads(json.dumps(head_m))
    m["repo"]["commit"] = head
    base_views = (base_m or {}).get("views", {})
    pviews, counts, changed_edges = [], {"added": 0, "modified": 0, "removed": 0}, []
    for vid, hv in list(m["views"].items()):
        if hv.get("type") in RECORDS:
            bv = base_views.get(vid) if (base_views.get(vid) or {}).get("type") == hv["type"] else None
            m["views"][vid] = merge_records(hv, bv, ctx)
            continue
        if hv.get("type") != "map" or vid.startswith("pr-"):
            continue
        bv = pick_base_view(vid, hv, base_views)
        marked, ghosts, gedges = merge_view(vid, hv, bv, ctx)
        m["views"][vid] = marked
        pv = pr_view(vid, marked, ghosts, gedges, bv, base, head)
        if pv is None:
            continue
        pid = f"pr-{vid}"
        m["views"][pid] = pv
        pviews.append(pid)
        for x in pv["nodes"] + pv["edges"]:
            if x.get("change") in counts:
                counts[x["change"]] += 1
        labels = {n["id"]: n.get("label", n["id"]) for n in pv["nodes"]}
        for e in pv["edges"]:
            if e.get("change") not in (None, "unchanged"):
                changed_edges.append((pid, e, labels))
    subject = title or run_git(repo, "log", "-1", "--format=%s", head) or "this change"
    m["pr"] = {"base": base, "head": head, "title": subject, "views": pviews, "counts": counts}
    if pviews:
        first = pviews[0]
        m["tour"] = [{"view": first, "title": "What this change does",
                      "text": f"{counts['added']} added, {counts['modified']} modified, {counts['removed']} removed. "
                              "Press C to colour boxes and lines by change; removed ones show as dashed ghosts.",
                      "flow": "changes"}] + [t for t in m.get("tour", []) if t.get("view") in m["views"]]
    m, replaced = untodo(m)
    if replaced:
        print(f"pr: {replaced} TODO placeholder(s) left neutral in the PR copy (write them in the map itself to keep them)", file=sys.stderr)
    return m, changed_edges, status


# ---------- the pack ----------

def pack(m, changed_edges, status, html_name):
    p = m["pr"]
    c = p["counts"]
    files = sorted(status)
    L = [START, f"### Architecture changes · {p['title']}", "",
         f"`{p['base'][:7]}` → `{p['head'][:7]}` · **{c['added']} added** · **{c['modified']} modified** · **{c['removed']} removed** "
         f"(boxes and connections on the map) · {len(files)} file(s) changed", ""]
    if not p["views"]:
        L += ["No mapped box or connection changes: the diff stays inside existing parts.", ""]
    for pid in p["views"]:
        v = m["views"][pid]
        L += [f"#### {v['title']}", "", "```mermaid", export.mermaid_view(m, v).rstrip(), "```", ""]
    records = [(v.get("title", vid), record_lines(v)) for vid, v in m["views"].items() if v.get("type") in RECORDS]
    records = [(t, lines) for t, lines in records if lines]
    if records:
        L += ["**Data model and states**", ""]
        for t, lines in records:
            L += [f"*{t}*", *lines[:20], ""]
    if changed_edges:
        L += ["**Changed connections** (each proven by the line shown; removed ones at the base commit)", "",
              "| change | connection | proof |", "|---|---|---|"]
        for pid, e, labels in changed_edges:
            ev = e.get("evidence") or {}
            match = str(ev.get("match", "")).replace("|", "\\|").replace("`", "'")
            proof = f"`{ev.get('file')}:{ev.get('lines')}` `{match}`" if ev else "no code line (outside the repo)"
            L.append(f"| {e['change']} | {labels[e['from']]} → {labels[e['to']]} | {proof} |")
        L.append("")
    L += [f"<sub>Generated by archproof at `{p['head'][:7]}`; every box, line and proof was checked against the code. "
          f"Interactive map: `{html_name}` (press C for change colours).</sub>", END]
    return "\n".join(L) + "\n"


def splice(body, block):
    """body with its archproof block replaced by block (or block appended when it has none)."""
    block = block.strip()
    s, e = body.find(START), body.find(END)
    if s != -1 and e != -1 and e > s:
        return body[:s] + block + body[e + len(END):]
    return body.rstrip() + ("\n\n" if body.strip() else "") + block + "\n"


def main():
    a = sys.argv[1:]
    if "--splice" in a:
        i = a.index("--splice")
        if len(a) < i + 3:
            sys.exit(__doc__.strip())
        body = open(a[i + 1], encoding="utf-8").read() if os.path.exists(a[i + 1]) else ""
        text = open(a[i + 2], encoding="utf-8").read()
        s, e = text.find(START), text.find(END)
        sys.stdout.write(splice(body, text[s:e + len(END)] if s != -1 and e != -1 else text))
        return

    def opt(name):
        return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else None
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and not (i > 0 and a[i - 1] in ("--base", "--head", "--model", "--out", "--title"))]
    if len(pos) != 1 or not opt("--base"):
        sys.exit(__doc__.strip())
    repo = str(Path(pos[0]).resolve())
    as_json = "--json" in a

    def die(msg):
        print(f"pr: {msg}", file=sys.stderr)
        sys.exit(2)
    base = resolve(repo, opt("--base"))
    if not base:
        die(f"--base {opt('--base')} is not a commit in {repo}")
    model_path = opt("--model")
    head_m, same = None, False
    if model_path:
        try:
            head_m = json.load(open(model_path, encoding="utf-8"))
        except (OSError, ValueError) as e:
            die(f"cannot read --model {model_path}: {e}")
    head = resolve(repo, opt("--head") or (head_m or {}).get("repo", {}).get("commit") or "HEAD")
    if not head:
        die(f"--head {opt('--head')} is not a commit in {repo}")
    if head_m is not None and head_m.get("repo", {}).get("commit") not in (None, "", head):
        die(f"--model is pinned at {head_m['repo']['commit'][:10]}, not the head {head[:10]}; update the map first, or pass --head {head_m['repo']['commit'][:10]}")
    if head_m is None:
        info = json.loads(subprocess.check_output([sys.executable, str(HERE / "repo_info.py"), repo]))
        if info.get("mapExists") and info.get("mappedCommit") == head:
            head_m = json.load(open(info["mapPath"], encoding="utf-8"))
            model_path = info["mapPath"]
    try:
        if head_m is None:
            head_m, same = scaffold_at(repo, head), True
        base_m = scaffold_at(repo, base)
    except RuntimeError as e:
        die(str(e))
    head_m.setdefault("repo", {})["path"] = repo
    m, changed_edges, status = merge(head_m, base_m, repo, base, head, same, opt("--title"))

    out = Path(opt("--out") or "archproof-pr").resolve()
    out.mkdir(parents=True, exist_ok=True)
    mp, hp, pp = out / "pr.archproof.json", out / "pr.archproof.html", out / "pr-pack.md"
    mp.write_text(json.dumps(m, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    pp.write_text(pack(m, changed_edges, status, hp.name), encoding="utf-8")
    val = subprocess.run([sys.executable, str(HERE / "validate.py"), str(mp), repo, "--json"], capture_output=True, text=True)
    try:
        vres = json.loads(val.stdout)
    except ValueError:
        vres = {"errors": [{"code": "validate-crashed", "msg": val.stderr[-400:]}], "warnings": []}
    built = None
    if val.returncode == 0:
        b = subprocess.run([sys.executable, str(HERE / "build.py"), str(mp), str(hp), "--repo", repo], capture_output=True, text=True)
        built = b.returncode == 0
        if not built:
            vres.setdefault("errors", []).append({"code": "build-failed", "msg": (b.stdout + b.stderr)[-400:]})
    ok = val.returncode == 0 and built
    summary = {"base": base, "head": head, "title": m["pr"]["title"], "counts": m["pr"]["counts"], "views": m["pr"]["views"],
               "headModel": model_path or "scaffolded", "model": str(mp), "pack": str(pp), "html": str(hp) if built else None,
               "errors": vres.get("errors", []), "warnings": len(vres.get("warnings", []))}
    if as_json:
        print(json.dumps(summary, indent=1, ensure_ascii=False))
    else:
        c = m["pr"]["counts"]
        print(f"pr {base[:10]} → {head[:10]}: {c['added']} added, {c['modified']} modified, {c['removed']} removed "
              f"in {len(m['pr']['views'])} view(s) ({'head map ' + model_path if model_path else 'head scaffolded'})")
        print(f"  model {mp}\n  pack  {pp}")
        print(f"  html  {hp}" if built else "  html  not built: the merged model has errors")
        for x in vres.get("errors", [])[:12]:
            print(f"  E [{x.get('code')}] {x.get('where', '')}: {x.get('msg')}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
