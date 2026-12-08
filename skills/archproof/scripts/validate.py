"""Check a archproof model against the schema and against the code it describes.

Usage: python3 validate.py <model.json> <repo-dir> [--json]

When repo.commit is set, files are read as committed at that commit, so the
result does not depend on uncommitted edits and is the same on any machine.
Without it, the working tree is read and a warning says so.

Each problem has a stable code, where it is, what is wrong and how to fix it.
Exits 1 when there are errors; warnings mark maps likely to render poorly.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cloud  # noqa: E402

DIAGRAMS = cloud.diagrams_installed()


PALETTE = {"flow", "acc", "ko", "t1", "t2", "t3", "hi", "dim"}
SHAPES = {"hub", "box", "actor", "store", "external", "class"}
LINES = re.compile(r"^\d+(-\d+)?$")
IDENT = re.compile(r"[A-Za-z_$][\w$]*")
# ids end up in the chart's HTML and its URL, so they are plain slugs
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$")


def git(repo, *args, text=True):
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=text)
    except FileNotFoundError:
        return None
    return r.stdout if r.returncode == 0 else None


class Source:
    """Reads repo files either as committed at a pinned commit or from disk."""

    def __init__(self, repo, commit):
        self.repo, self.commit, self.cache = Path(repo), commit, {}
        self.prefix = (git(repo, "rev-parse", "--show-prefix") or "").strip() if commit else ""

    def is_dir(self, path):
        """True when path (ending in /) is a folder at this commit (or on disk)."""
        p = path.rstrip("/")
        if self.commit:
            out = git(self.repo, "ls-tree", "-d", "--name-only", self.commit, f"{self.prefix}{p}")
            return bool(out and out.strip())
        return (self.repo / p).is_dir()

    def lines(self, path):
        """The file's lines, or None when it is not a file at this commit (or on disk)."""
        if path not in self.cache:
            if self.commit:
                raw = git(self.repo, "show", f"{self.commit}:{self.prefix}{path}", text=False)
                text = raw.decode("utf-8", "replace") if raw is not None else None
            else:
                p = self.repo / path
                text = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else None
            self.cache[path] = text.splitlines() if text is not None else None
        return self.cache[path]


def ident_of(name):
    """The identifier a member names: `get() / post()` -> get, `save()` -> save."""
    head = str(name).split("(")[0] if "(" in str(name) else ""
    ids = IDENT.findall(head)
    return ids[-1] if ids else None


def function_of(title):
    """The function a detail title names: `Foo.bar()` -> bar, `useScan().run` -> run; None for prose titles."""
    t = re.sub(r"\(.*?\)", "()", str(title)).rstrip("() ")
    if "(" not in str(title) and "." not in t:
        return None
    ids = IDENT.findall(t)
    return ids[-1] if ids else None


def word_in(lines, word):
    rx = re.compile(r"(?<![\w$])" + re.escape(word) + r"(?![\w$])")
    return [i + 1 for i, l in enumerate(lines) if rx.search(l)]


def main():
    args = [a for a in sys.argv[1:] if a != "--json"]
    as_json = "--json" in sys.argv
    if len(args) != 2:
        sys.exit(__doc__.strip())
    model_path, repo = args
    errs, warn, info = [], [], []

    def E(code, where, msg, fix):
        errs.append({"code": code, "where": where, "msg": msg, "fix": fix})

    def W(code, where, msg, fix):
        warn.append({"code": code, "where": where, "msg": msg, "fix": fix})

    try:
        m = json.load(open(model_path, encoding="utf-8"))
    except ValueError as e:
        E("model-json", "model", f"not valid JSON: {e}", "fix the JSON syntax at the reported position")
        return report(errs, warn, info, {}, as_json)

    def need(obj, keys, where):
        if not isinstance(obj, dict):
            E("field-missing", where, f"expected an object, got {obj!r}", "write it as an object with the fields listed in references/schema.md")
            return False
        missing = [k for k in keys if k not in obj]
        if missing:
            E("field-missing", where, f"missing {', '.join(missing)}", "add the fields listed in references/schema.md")
        return not missing

    if not need(m, ["repo", "legend", "root", "views"], "model"):
        return report(errs, warn, info, {}, as_json)
    need(m["repo"], ["name"], "repo")

    commit = (m["repo"].get("commit") or "").strip()
    if commit:
        if git(repo, "cat-file", "-e", f"{commit}^{{commit}}") is None:
            E("commit-unknown", "repo.commit", f"{commit[:12]} is not a commit in {repo}",
              "pass the checkout the map was made from, fetch that commit, or set repo.commit from repo_info.py")
            commit = ""
        else:
            head = (git(repo, "rev-parse", "HEAD") or "").strip()
            info.append(f"checked against commit {commit[:10]}" + ("" if head == commit else f" (HEAD is {head[:10]}; run /archproof to update the map)"))
    else:
        W("commit-unpinned", "repo.commit", "empty, so the working tree was checked instead of a commit",
          "copy commit from repo_info.py so checks are reproducible and updates can diff from it")
    src = Source(repo, commit)
    dirty = set()
    if commit and commit == (git(repo, "rev-parse", "HEAD") or "").strip():
        prefix = src.prefix
        for line in (git(repo, "status", "--porcelain") or "").splitlines():
            p = line[3:].split(" -> ")[-1]
            if p.startswith(prefix):
                dirty.add(p[len(prefix):])
    warned_dirty = set()

    def check_file(where, f, lines, name=None, member_names=()):
        at = f"at {commit[:10]}" if commit else "on disk"
        if str(f).endswith("/"):
            if not src.is_dir(f):
                E("folder-missing", where, f"{f} is not a folder {at}", "use a folder path relative to the mapped folder, ending in /")
            elif lines:
                E("lines-format", where, "a folder cannot have lines", "drop lines, or point file at one file")
            return
        body = src.lines(f)
        if body is None:
            E("file-missing", where, f"{f} is not a file {at}", "use a path relative to the mapped folder that exists " + at)
            return
        if f in dirty and f not in warned_dirty:
            warned_dirty.add(f)
            W("file-uncommitted", where, f"{f} has uncommitted changes; ranges are checked against the commit",
              "commit the change or map from the committed version")
        if not lines:
            return
        if not LINES.match(str(lines)):
            E("lines-format", where, f"lines must look like 42 or 42-88, got {lines!r}", "write lines as start-end, 1-based and inclusive")
            return
        a, _, b = str(lines).partition("-")
        a, b = int(a), int(b or a)
        n = len(body)
        if not 1 <= a <= b <= n:
            E("lines-out-of-range", where, f"lines {lines} but {f} has {n} lines {at}", "re-read the file and use the real range")
            return
        span = body[a - 1:b]
        if name and not word_in(span, name):
            hits = [i for i in word_in(body, name) if not a <= i <= b]
            hint = f"; {name} appears at line {', '.join(map(str, hits[:3]))}" if hits else f"; {name} does not appear in {f}"
            E("name-not-in-range", where, f"{name} is not inside lines {lines}{hint}",
              f"re-read {f} and set lines to where {name} is defined, decorators included")
        for mn in member_names:
            if not word_in(span, mn):
                W("member-not-in-range", where, f"member {mn} is not inside lines {lines} of {f}",
                  "widen the class range, fix the member name, or drop lines if the members are not contiguous")

    def span_of(f, lines):
        body = src.lines(f)
        if body is None or not lines or not LINES.match(str(lines)):
            return None
        a, _, b = str(lines).partition("-")
        a, b = int(a), int(b or a)
        return body[a - 1:b] if 1 <= a <= b <= len(body) else None

    def check_evidence(where, ev):
        """An edge's evidence names the file and lines where the call, import or query happens."""
        if not need(ev, ["file", "lines", "match"], where + ".evidence"):
            return
        check_file(where + ".evidence", ev["file"], ev["lines"])
        span = span_of(ev["file"], ev["lines"])
        if span is not None and not any(ev["match"] in l for l in span):
            E("evidence-not-in-range", where + ".evidence", f"{ev['match']!r} is not inside lines {ev['lines']} of {ev['file']}",
              "set match to text copied from the line that makes the call, import or query, and lines to where it sits")

    unproven = {}
    views = m["views"]
    legend = [l for l in m["legend"] if need(l, ["kind", "label", "color"], "legend")]
    kinds = {l["kind"] for l in legend}

    def id_ok(where, x):
        x = x.get("id") if isinstance(x, dict) else None
        if x is not None and not (isinstance(x, str) and ID.match(x)):
            E("id-format", where, f"id {x!r} is not a plain slug", "use only letters, digits and _ . : -, starting with a letter or digit")
    for vid, v in views.items():
        id_ok(f"view/{vid}", {"id": vid})
        for g in v.get("groups", []):
            id_ok(f"{vid}/group", g)
        for n in v.get("nodes", []):
            id_ok(f"{vid}/node", n)
        for f in v.get("flows", []):
            id_ok(f"{vid}/flow", f)
    for s in m.get("streams", []):
        id_ok("stream", s)
    for l in legend:
        id_ok("legend", {"id": l["kind"]})
    for l in legend:
        if l.get("color") not in PALETTE:
            E("color-unknown", f"legend/{l.get('kind')}", f"color {l.get('color')!r} is not a palette name", "use one of " + ", ".join(sorted(PALETTE)))
    if m["root"] not in views:
        E("view-missing", "root", f"{m['root']!r} is not a view", "set root to the level 1 view id")

    # streams: named channels through a shared box, each tied to where its name is configured
    streams, stream_kinds, used_streams = {}, {}, set()
    for i, s in enumerate(m.get("streams", [])):
        where = f"stream/{s.get('id', i)}"
        if not need(s, ["id", "label", "file", "lines", "match"], where):
            continue
        if s["id"] in streams:
            E("stream-duplicate", where, "stream id used twice", "give each stream a unique id")
        streams[s["id"]] = s
        body = src.lines(s["file"])
        at = f"at {commit[:10]}" if commit else "on disk"
        if body is None:
            E("file-missing", where, f"{s['file']} is not a file {at}", "point file at the config or code that names the channel")
        elif not LINES.match(str(s["lines"])):
            E("lines-format", where, f"lines must look like 42 or 42-88, got {s['lines']!r}", "write lines as start-end, 1-based and inclusive")
        else:
            a, _, b = str(s["lines"]).partition("-")
            a, b = int(a), int(b or a)
            if not 1 <= a <= b <= len(body):
                E("lines-out-of-range", where, f"lines {s['lines']} but {s['file']} has {len(body)} lines {at}", "re-read the file and use the real range")
            elif not word_in(body[a - 1:b], s["match"]):
                E("stream-not-in-range", where, f"{s['match']!r} is not inside lines {s['lines']} of {s['file']}",
                  "set match to the topic, subscription or event name exactly as written there, and lines to where it is configured")

    levels, linked = {}, set()
    for vid, v in views.items():
        levels[v.get("level")] = levels.get(v.get("level"), 0) + 1
        if v.get("parent") is not None and v["parent"] not in views:
            E("view-missing", f"{vid}.parent", f"{v['parent']!r} is not a view", "point parent at an existing view or null for the root")
        if v.get("type") == "map":
            if not need(v, ["level", "title", "groups", "nodes", "edges"], vid):
                continue
            groups = [g for g in v["groups"] if need(g, ["id", "label"], f"{vid}/group")]
            gids = {g["id"] for g in groups}
            for g in groups:
                if g.get("color") not in PALETTE:
                    E("color-unknown", f"{vid}/group/{g['id']}", f"color {g.get('color')!r} is not a palette name", "use one of " + ", ".join(sorted(PALETTE)))
            nids, cells = {}, {}
            for n in v["nodes"]:
                if not need(n, ["id", "label", "shape", "group", "col", "row"], f"{vid}/node"):
                    continue
                nid, where = n["id"], f"{vid}/{n['id']}"
                if nid in nids:
                    E("node-duplicate", where, "node id used twice in this view", "give each node a unique id")
                nids[nid] = n
                if n["group"] not in gids:
                    E("group-missing", where, f"group {n['group']!r} is not defined", "add the group or move the node to an existing one")
                if n["shape"] not in SHAPES:
                    E("shape-unknown", where, f"shape {n['shape']!r}", "use one of " + ", ".join(sorted(SHAPES)))
                if "icon" in n:
                    ic = str(n["icon"])
                    if not re.match(r"^[a-z0-9]+\.[a-z0-9]+\.[A-Za-z0-9_]+$", ic):
                        E("icon-format", where, f"icon {ic!r} is not a Diagrams node name", "use provider.type.Class, e.g. aws.storage.S3 (see references/cloud.md)")
                    elif DIAGRAMS and cloud.icon_class(ic) is None:
                        W("icon-unknown", where, f"the Diagrams library has no node {ic!r}", "pick the nearest one from diagrams.mingrammer.com/docs/nodes")
                c = (n["col"], n["row"])
                if c in cells:
                    E("cell-shared", where, f"shares cell {c} with {cells[c]}", "move one of them to an empty cell")
                cells[c] = nid
                if n["col"] > 6 or n["row"] > 4:
                    W("grid-outside", where, f"cell {c} is outside the 7x5 grid", "keep col 0-6 and row 0-4, or split the map")
                if n.get("opens") and n["opens"] not in views:
                    E("view-missing", f"{where}.opens", f"{n['opens']!r} is not a view", "add the view or remove opens")
                for mem in n.get("members", []):
                    if mem.get("opens"):
                        linked.add(mem["opens"])
                        if mem["opens"] not in views:
                            E("view-missing", f"{where}/{mem.get('name')}.opens", f"{mem['opens']!r} is not a view", "add the view or remove opens")
                if n.get("file"):
                    members = [ident_of(mm.get("name", "")) for mm in n.get("members", [])] if n["shape"] == "class" else []
                    check_file(where, n["file"], n.get("lines"), member_names=[x for x in members if x])
                if n["shape"] == "class":
                    limits = {"label": 24}
                    for mem in n.get("members", []):
                        if len(mem.get("name", "")) > 27:
                            W("text-cut", where, f"member {mem['name']!r} is cut at 27 chars", "shorten the member name; the full name can go in its summary")
                elif n["shape"] == "hub":
                    limits = {"sub": 14}
                else:
                    limits = {"label": 19, "sub": 46}
                for k, lim in limits.items():
                    if len(n.get(k, "")) > lim:
                        W("text-cut", where, f"{k} {n[k]!r} is cut at {lim} chars", f"shorten {k} to {lim} characters or fewer" + (" (subtitles wrap onto two lines)" if k == "sub" and lim > 24 else ""))
            for g in groups:
                gn = [n for n in v["nodes"] if n.get("group") == g["id"] and "col" in n]
                if not gn:
                    E("group-empty", f"{vid}/group/{g['id']}", "no nodes", "remove the group or put nodes in it")
                    continue
                c0, c1 = min(n["col"] for n in gn), max(n["col"] for n in gn)
                r0, r1 = min(n["row"] for n in gn), max(n["row"] for n in gn)
                for n in v["nodes"]:
                    if n.get("group") != g["id"] and "col" in n and c0 <= n["col"] <= c1 and r0 <= n["row"] <= r1:
                        E("group-intrudes", f"{vid}/{n['id']}", f"sits inside group {g['id']}'s rectangle (cols {c0}-{c1}, rows {r0}-{r1})",
                          f"move {n['id']} outside that rectangle or into group {g['id']}")
            for i, e in enumerate(v["edges"]):
                where = f"{vid}/edge/{i}"
                if e.get("from") not in nids or e.get("to") not in nids:
                    E("edge-dangling", where, f"{e.get('from')}->{e.get('to')} points at a missing node", "use node ids from this view")
                if e.get("kind") not in kinds:
                    E("kind-unknown", where, f"kind {e.get('kind')!r} is not in the legend", "add it to legend or use an existing kind")
                if len(e.get("label", "")) > 40:
                    W("text-long", where, f"label {e['label']!r} is long; it will wrap into a tall block", "shorten the edge label to 40 characters or fewer")
                ev = e.get("evidence")
                if ev is not None:
                    check_evidence(where, ev)
                elif e.get("from") in nids and e.get("to") in nids and v.get("level", 1) >= 2 \
                        and all(nids[x].get("shape") in ("box", "class", "hub") for x in (e["from"], e["to"])):
                    unproven.setdefault(vid, []).append(i)
                if "stream" in e:
                    if e["stream"] not in streams:
                        E("stream-unknown", where, f"stream {e['stream']!r} is not declared", "declare it in the model's streams, with the file and lines that name it")
                    else:
                        used_streams.add(e["stream"])
                        stream_kinds.setdefault(e["stream"], set()).add(e.get("kind"))
            # a store or external box that several lines enter and leave by the same kind may be a broker:
            # without streams, tracing through it reaches every output from every input
            for nid, n in nids.items():
                if n.get("shape") not in ("store", "external"):
                    continue
                ins = [e for e in v["edges"] if e.get("to") == nid]
                outs = [e for e in v["edges"] if e.get("from") == nid]
                shared = {e.get("kind") for e in ins} & {e.get("kind") for e in outs}
                for k in shared:
                    ki, ko = [e for e in ins if e.get("kind") == k], [e for e in outs if e.get("kind") == k]
                    if len(ki) >= 2 and len(ko) >= 2 and any("stream" not in e for e in ki + ko):
                        W("stream-candidate", f"{vid}/{nid}", f"{len(ki)} {k} lines enter and {len(ko)} leave; tracing assumes every input reaches every output",
                          "if each input only reaches some outputs (topics, subscriptions, queues), declare a stream per channel and tag its lines; otherwise leave it")
            for f in v.get("flows", []):
                for s in f.get("steps", []):
                    if not isinstance(s.get("edge"), int) or not 0 <= s["edge"] < len(v["edges"]):
                        E("flow-edge", f"{vid}/flow/{f.get('id')}", f"step edge {s.get('edge')!r} is not an edge index", "use 0-based indices into this view's edges")
            nf = len(v.get("flows", []))
            if v["level"] <= 2 and not 1 <= nf <= 3:
                E("flow-count", vid, f"level {v['level']} map has {nf} flows", "give level 1 and 2 maps 1-3 real end-to-end flows")
            nfocus = [n["id"] for n in v["nodes"] if n.get("focus")]
            if len(nfocus) > 2:
                W("focus-too-many", vid, f"{len(nfocus)} focal boxes ({', '.join(nfocus)})", "mark at most 2 boxes per map as focus; more than that and nothing stands out")
            if len(v["nodes"]) > 22:
                W("map-crowded", vid, f"{len(v['nodes'])} nodes", "aim for 22 or fewer; split the map or merge minor nodes")
            if len(v["edges"]) > 25:
                W("map-crowded", vid, f"{len(v['edges'])} edges", "aim for 25 or fewer; drop weak edges")
        elif v.get("type") == "detail":
            if not need(v, ["level", "title", "parent", "file", "lines", "summary"], vid):
                continue
            check_file(vid, v["file"], v["lines"], name=function_of(v["title"]))
            for ref in v.get("calledBy", []) + v.get("calls", []):
                if not need(ref, ["label"], f"{vid}/calls"):
                    continue
                if ref.get("opens") and ref["opens"] not in views:
                    E("view-missing", f"{vid}/{ref.get('label')}.opens", f"{ref['opens']!r} is not a view", "add the view or remove opens")
            body = span_of(v["file"], v["lines"])
            if body is not None:
                for ref in v.get("calls", []):
                    if ref.get("match"):
                        if not any(ref["match"] in l for l in body):
                            W("call-not-in-body", f"{vid}/calls/{ref.get('label')}", f"{ref['match']!r} is not inside lines {v['lines']} of {v['file']}",
                              "copy match from the line that makes the call")
                        continue
                    fn = function_of(ref.get("label", ""))
                    if fn and not word_in(body, fn):
                        W("call-not-in-body", f"{vid}/calls/{ref.get('label')}", f"{fn} is not called inside lines {v['lines']} of {v['file']}",
                          "list only what this function really calls; re-read its body")
            me = function_of(v["title"])
            for ref in v.get("calledBy", []):
                cv = views.get(ref.get("opens") or "")
                if me and isinstance(cv, dict) and cv.get("type") == "detail":
                    cb = span_of(cv.get("file", ""), cv.get("lines"))
                    if cb is not None and not (any(ref['match'] in l for l in cb) if ref.get('match') else word_in(cb, me)):
                        W("caller-does-not-call", f"{vid}/calledBy/{ref.get('label')}", f"{ref.get('opens')} never mentions {me}",
                          "remove this caller or fix the link; a caller must call the function in its own body")
        else:
            E("view-type", vid, "type must be map or detail", "set type")

    for sid in streams:
        if sid not in used_streams:
            W("stream-unused", f"stream/{sid}", "no edge is tagged with this stream", "tag its edges or remove the stream")
        elif len(stream_kinds.get(sid, set())) > 1:
            W("stream-kinds", f"stream/{sid}", f"its edges use kinds {', '.join(sorted(map(str, stream_kinds[sid])))}", "give a stream's edges one kind, so it keeps one colour")

    b = m.get("brand")
    if b is not None:
        if not isinstance(b, dict) or not all(isinstance(b.get(k), str) and re.match(r"^#[0-9a-fA-F]{6}$", b.get(k, "")) for k in ("paper", "ink", "accent")):
            E("brand-format", "brand", "brand needs paper, ink and accent as #rrggbb", "e.g. {\"name\": \"Acme\", \"paper\": \"#ffffff\", \"ink\": \"#111827\", \"accent\": \"#e4572e\", \"font\": \"Inter\"}")
        elif isinstance(b, dict):
            for k in ("surface", "muted", "line"):
                if k in b and not re.match(r"^#[0-9a-fA-F]{6}$", str(b[k])):
                    W("brand-format", f"brand/{k}", f"{k} {b[k]!r} is not #rrggbb, so it is ignored", "use a #rrggbb colour or drop it")
            if "fontUrl" in b and not re.match(r"^https://fonts\.(googleapis\.com|bunny\.net)/", str(b["fontUrl"])):
                W("brand-format", "brand/fontUrl", "fontUrl is only loaded from fonts.googleapis.com or fonts.bunny.net", "use one of those, or drop it and rely on installed fonts")
    for k, t in enumerate(m.get("tour", [])):
        where = f"tour/{k}"
        if not need(t, ["view", "title", "text"], where):
            continue
        tv = views.get(t["view"])
        if not isinstance(tv, dict):
            E("view-missing", where, f"{t['view']!r} is not a view", "point the stop at an existing view")
            continue
        if t.get("node") and t["node"] not in {n.get("id") for n in tv.get("nodes", [])}:
            E("tour-node", where, f"{t['node']!r} is not a box in {t['view']}", "use a node id from that view")
        if t.get("flow") and t["flow"] not in {f.get("id") for f in tv.get("flows", [])}:
            E("tour-flow", where, f"{t['flow']!r} is not a flow in {t['view']}", "use a flow id from that view")
        if len(t.get("text", "")) > 320:
            W("text-long", where, "tour text is long", "keep each stop to 1-3 short sentences")
    todo = json.dumps(m).count("TODO")
    if todo:
        E("placeholder-text", "model", f"{todo} TODO placeholder(s) left", "replace every TODO with what the code does (search the model for TODO)")
    if not m.get("tour"):
        W("tour-missing", "model", "no guided tour", "add a tour of 4-8 stops: the system, the main parts, one flow, one key function")
    for vid, idx in unproven.items():
        E("edge-unproven", vid, f"{len(idx)} edge(s) between parts of the repo have no evidence: {', '.join(map(str, idx[:8]))}" + (" ..." if len(idx) > 8 else ""),
          "add evidence {file, lines, match} pointing at the import, call or query that makes each edge true, or drop edges you cannot prove")
    for vid, v in views.items():
        if v.get("type") == "detail" and vid not in linked:
            W("detail-unlinked", vid, "no member opens this detail", "link it from a class member's opens")
    report(errs, warn, info, levels, as_json)


def report(errs, warn, info, levels, as_json):
    if as_json:
        print(json.dumps({"errors": errs, "warnings": warn, "info": info}, indent=1))
    else:
        print("levels", dict(sorted((k, v) for k, v in levels.items() if k is not None)))
        for i in info:
            print(i)
        print("errors", len(errs), "warnings", len(warn))
        for tag, items in (("E", errs), ("W", warn)):
            for x in items:
                print(f"  {tag} [{x['code']}] {x['where']}: {x['msg']}\n      fix: {x['fix']}")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
