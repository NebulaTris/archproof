"""Check a archproof model against the schema and against the code it describes.

Usage: python3 validate.py <model.json> <repo-dir> [--json]

When repo.commit is set, files are read as committed at that commit, so the
result does not depend on uncommitted edits and is the same on any machine.
Without it, the working tree is read and a warning says so.

Each problem has a stable code, where it is, what is wrong and how to fix it. With --json every
problem is an object {"code", "severity", "where", "msg", "fix", "fixes": [...], "evidence": {...}}:
`fix` is the main repair, `fixes` lists it first and adds concrete alternatives (such as the line
where a name or match really is), and `evidence` (when present) names the file, lines and text
that were checked.

Checks map and detail views, and the erd, lifecycle and timeline views; the optional top-level
`diagnosis` (diagnose.py) and `pr` (pr.py) blocks; and `change` marks on nodes and edges. Items
marked `change: "removed"` are checked against pr.base, since they no longer exist at the head.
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
VIEW_TYPES = ("map", "detail", "erd", "lifecycle", "timeline")
CARDS = {"1-1", "1-n", "n-1", "n-n"}
CHANGES = {"added", "modified", "removed", "unchanged"}
RULES = {"cycle", "hub", "god-file", "layer", "orphan"}
SEVERITIES = {"error", "warning", "info"}
SHA = re.compile(r"^[0-9a-f]{7,64}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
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
            # ls-tree resolves paths relative to the working directory (the mapped subfolder), so no prefix here;
            # --full-tree would need it. git show (in lines()) is commit-rooted and does need the prefix.
            out = git(self.repo, "ls-tree", "-d", "--name-only", self.commit, p)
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

    def diag(severity, code, where, msg, fix, fixes=None, evidence=None):
        d = {"code": code, "severity": severity, "where": where, "msg": msg, "fix": fix,
             "fixes": [fix] + [f for f in (fixes or []) if f != fix]}
        if evidence:
            d["evidence"] = evidence
        return d

    def E(code, where, msg, fix, fixes=None, evidence=None):
        errs.append(diag("error", code, where, msg, fix, fixes, evidence))

    def W(code, where, msg, fix, fixes=None, evidence=None):
        warn.append(diag("warning", code, where, msg, fix, fixes, evidence))

    try:
        m = json.load(open(model_path, encoding="utf-8"))
    except OSError as e:
        E("model-missing", "model", f"cannot open the model: {e}", "check the path; the model lives in $ARCHPROOF_HOME/maps (default ~/.archproof/maps), and repo_info.py <repo> prints its mapPath")
        return report(errs, warn, info, {}, as_json)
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

    # pr (pr.py): removed items are ghosts of the base commit, so their files are read there
    pr = m.get("pr")
    base_src = None
    if pr is not None:
        if not need(pr, ["base", "head"], "pr"):
            pr = None
        else:
            for k in ("base", "head"):
                sha = str(pr.get(k) or "")
                if git(repo, "cat-file", "-e", f"{sha}^{{commit}}") is None:
                    E("pr-commit-unknown", f"pr.{k}", f"{sha[:12]!r} is not a commit in {repo}",
                      "fetch the PR's commits, or re-run pr.py with --base/--head shas from this checkout")
                elif k == "base":
                    base_src = Source(repo, sha)
            head = (git(repo, "rev-parse", str(pr["head"])) or "").strip()
            if commit and head and head != commit:
                W("pr-head-mismatch", "pr.head", f"pr.head is {head[:10]} but repo.commit is {commit[:10]}",
                  "set repo.commit to the PR's head commit (pr.py does), so added items are checked where they exist")

    def removed(x):
        return isinstance(x, dict) and x.get("change") == "removed"

    def source_for(x):
        """Removed (ghost) items are read at pr.base; everything else at repo.commit."""
        return base_src if removed(x) and base_src is not None else src

    def check_file(where, f, lines, name=None, member_names=(), source=None):
        s = source or src
        at = f"at {s.commit[:10]}" if s.commit else "on disk"
        if str(f).endswith("/"):
            if not s.is_dir(f):
                E("folder-missing", where, f"{f} is not a folder {at}", "use a folder path relative to the mapped folder, ending in /",
                  evidence={"file": f})
            elif lines:
                E("lines-format", where, "a folder cannot have lines", "drop lines, or point file at one file")
            return
        body = s.lines(f)
        if body is None:
            E("file-missing", where, f"{f} is not a file {at}", "use a path relative to the mapped folder that exists " + at,
              evidence={"file": f})
            return
        if s is src and f in dirty and f not in warned_dirty:
            warned_dirty.add(f)
            W("file-uncommitted", where, f"{f} has uncommitted changes; ranges are checked against the commit",
              "commit the change or map from the committed version")
        if not lines:
            return
        if not LINES.match(str(lines)):
            E("lines-format", where, f"lines must look like 42 or 42-88, got {lines!r}", "write lines as start-end, 1-based and inclusive",
              evidence={"file": f, "lines": str(lines)})
            return
        a, _, b = str(lines).partition("-")
        a, b = int(a), int(b or a)
        n = len(body)
        if not 1 <= a <= b <= n:
            E("lines-out-of-range", where, f"lines {lines} but {f} has {n} lines {at}", "re-read the file and use the real range",
              [f"end the range at line {n}, the file's last line"] if 1 <= a <= n else None, evidence={"file": f, "lines": str(lines)})
            return
        span = body[a - 1:b]
        if name and not word_in(span, name):
            hits = [i for i in word_in(body, name) if not a <= i <= b]
            hint = f"; {name} appears at line {', '.join(map(str, hits[:3]))}" if hits else f"; {name} does not appear in {f}"
            E("name-not-in-range", where, f"{name} is not inside lines {lines}{hint}",
              f"re-read {f} and set lines to where {name} is defined, decorators included",
              [f"start lines at {h} (where {name} appears) and end them where its body ends" for h in hits[:3]],
              evidence={"file": f, "lines": str(lines), "match": name})
        for mn in member_names:
            if not word_in(span, mn):
                W("member-not-in-range", where, f"member {mn} is not inside lines {lines} of {f}",
                  "widen the class range, fix the member name, or drop lines if the members are not contiguous",
                  evidence={"file": f, "lines": str(lines), "match": mn})

    def span_of(f, lines, source=None):
        body = (source or src).lines(f)
        if body is None or not lines or not LINES.match(str(lines)):
            return None
        a, _, b = str(lines).partition("-")
        a, b = int(a), int(b or a)
        return body[a - 1:b] if 1 <= a <= b <= len(body) else None

    def located(f, text, source=None):
        """Lines of f that hold text exactly, as repair hints."""
        body = (source or src).lines(f) or []
        return [i + 1 for i, l in enumerate(body) if text and text in l]

    def check_proof(where, ev, code="evidence-not-in-range", source=None, need_match=True):
        """Evidence {file, lines, match}: the file exists, the lines fit, and match is inside them."""
        keys = ["file", "lines", "match"] if need_match else ["file", "lines"]
        if not need(ev, keys, where + ".evidence"):
            return
        check_file(where + ".evidence", ev["file"], ev["lines"], source=source)
        if not ev.get("match"):
            return
        span = span_of(ev["file"], ev["lines"], source)
        if span is not None and not any(str(ev["match"]) in l for l in span):
            hits = located(ev["file"], str(ev["match"]), source)
            E(code, where + ".evidence", f"{ev['match']!r} is not inside lines {ev['lines']} of {ev['file']}",
              "set match to text copied from the line that makes the call, import or query, and lines to where it sits",
              [f"set lines to {h} (the text is there)" for h in hits[:3]] or [f"the text is nowhere in {ev['file']}: copy it again from the code"],
              evidence={"file": ev["file"], "lines": str(ev["lines"]), "match": ev["match"]})

    def check_evidence(where, ev, source=None):
        """An edge's evidence names the file and lines where the call, import or query happens."""
        check_proof(where, ev, source=source)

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
        for x in v.get("entities", []):
            id_ok(f"{vid}/entity", x)
        for x in v.get("states", []):
            id_ok(f"{vid}/state", x)
    for s in m.get("streams", []):
        id_ok("stream", s)
    for l in legend:
        id_ok("legend", {"id": l["kind"]})
    for l in legend:
        if l.get("color") not in PALETTE:
            E("color-unknown", f"legend/{l.get('kind')}", f"color {l.get('color')!r} is not a palette name", "use one of " + ", ".join(sorted(PALETTE)))
    if m["root"] not in views:
        E("view-missing", "root", f"{m['root']!r} is not a view", "set root to the level 1 view id")

    change_counts, changed_anywhere = {}, []

    def check_change(where, x):
        """`change` marks (pr.py): one of CHANGES, counted per view for pr.counts."""
        if not isinstance(x, dict) or "change" not in x:
            return
        c = x["change"]
        if c not in CHANGES:
            E("change-unknown", where, f"change {c!r} is not one of {', '.join(sorted(CHANGES))}", "use added, modified, removed or unchanged")
            return
        changed_anywhere.append(where)
        vid_ = where.split("/", 1)[0]
        change_counts.setdefault(vid_, {}).setdefault(c, 0)
        change_counts[vid_][c] += 1

    def check_erd(vid, v):
        """Entities sit where their class or table is declared; every relation is proven by a line."""
        if not need(v, ["level", "title", "entities"], vid):
            return
        ents = {}
        for en in v["entities"]:
            if not need(en, ["id", "label"], f"{vid}/entity"):
                continue
            where = f"{vid}/entity/{en['id']}"
            if en["id"] in ents:
                E("entity-duplicate", where, "entity id used twice in this view", "give each entity a unique id")
            ents[en["id"]] = en
            check_change(where, en)
            if not en.get("file"):
                W("erd-entity-unlocated", where, "no file: the entity is not tied to the code",
                  "add file and lines of the class, model or CREATE TABLE that declares it")
                continue
            check_file(where, en["file"], en.get("lines"), source=source_for(en))
            s = source_for(en)
            span = span_of(en["file"], en["lines"], s) if en.get("lines") else s.lines(en["file"])
            names = [x for x in (en.get("label"), en.get("table")) if x]
            if span is not None and not any(word_in(span, x) for x in names):
                hits = sorted({h for x in names for h in word_in(s.lines(en["file"]) or [], x)})
                E("erd-entity-not-in-range", where, f"neither label {en.get('label')!r} nor table {en.get('table')!r} is inside lines {en.get('lines')} of {en['file']}",
                  "set lines to the class, model or CREATE TABLE that declares the entity, or fix label/table to the name written there",
                  [f"start lines at {h} (the name is there)" for h in hits[:3]],
                  evidence={"file": en["file"], "lines": str(en.get("lines") or ""), "match": " | ".join(names)})
            for fd in en.get("fields", []):
                need(fd, ["name"], f"{where}/field")
        for eid, en in ents.items():
            for fd in en.get("fields", []):
                if isinstance(fd, dict) and fd.get("fk") and fd["fk"] not in ents:
                    E("erd-fk-unknown", f"{vid}/entity/{eid}/{fd.get('name')}", f"fk {fd['fk']!r} is not an entity in this view",
                      "set fk to the id of the entity it references, or add that entity", [f"use one of: {', '.join(sorted(ents))}"])
        for i, r in enumerate(v.get("relations", [])):
            where = f"{vid}/relation/{i}"
            if not need(r, ["from", "to", "card"], where):
                continue
            check_change(where, r)
            if r["from"] not in ents or r["to"] not in ents:
                E("erd-relation-dangling", where, f"{r['from']}->{r['to']} points at a missing entity", "use entity ids from this view")
            if r["card"] not in CARDS:
                E("erd-card", where, f"card {r['card']!r}", "use one of " + ", ".join(sorted(CARDS)) + " (from side first: n-1 = many from, one to)")
            ev = r.get("evidence")
            if ev is None:
                E("erd-relation-unproven", where, f"{r['from']}->{r['to']} has no evidence",
                  "add evidence {file, lines, match}: the @ManyToOne / ForeignKey / REFERENCES line that makes it true, or drop the relation")
            else:
                check_proof(where, ev, code="erd-relation-unproven", source=source_for(r))

    def check_lifecycle(vid, v):
        """Every state is named in the enum's lines; every transition is proven by the line that makes it."""
        if not need(v, ["level", "title", "file", "lines", "states"], vid):
            return
        check_file(vid, v["file"], v["lines"])
        span = span_of(v["file"], v["lines"])
        states = {}
        for st in v["states"]:
            if not need(st, ["id", "label"], f"{vid}/state"):
                continue
            where = f"{vid}/state/{st['id']}"
            if st["id"] in states:
                E("state-duplicate", where, "state id used twice in this view", "give each state a unique id")
            states[st["id"]] = st
            check_change(where, st)
            if span is not None and not removed(st) and not word_in(span, st["label"]):
                E("state-not-in-range", where, f"{st['label']!r} is not inside lines {v['lines']} of {v['file']}",
                  "set label to the enum constant exactly as written, or widen the view's lines to the whole enum",
                  [f"the name is at line {h}" for h in word_in(src.lines(v["file"]) or [], st["label"])[:3]],
                  evidence={"file": v["file"], "lines": str(v["lines"]), "match": st["label"]})
        if states and not any(s.get("initial") for s in states.values()):
            W("lifecycle-no-initial", vid, "no state is marked initial", "mark the state new objects start in with \"initial\": true")
        for i, t in enumerate(v.get("transitions", [])):
            where = f"{vid}/transition/{i}"
            if not need(t, ["from", "to"], where):
                continue
            check_change(where, t)
            if t["from"] not in states or t["to"] not in states:
                E("transition-dangling", where, f"{t['from']}->{t['to']} points at a missing state", "use state ids from this view")
            ev = t.get("evidence")
            if ev is None:
                E("transition-unproven", where, f"{t['from']}->{t['to']} has no evidence",
                  "add evidence {file, lines, match}: the assignment or call that moves the object into the new state, or drop it")
            else:
                check_proof(where, ev, code="transition-unproven", source=source_for(t))

    def node_ref(ref):
        """`viewId:nodeId` (either may itself contain ':'): True when it names a box, entity or state."""
        parts = str(ref).split(":")
        for k in range(1, len(parts)):
            tv = views.get(":".join(parts[:k]))
            if isinstance(tv, dict) and ":".join(parts[k:]) in {x.get("id") for key in ("nodes", "entities", "states") for x in tv.get(key, [])}:
                return True
        return False

    def check_timeline(vid, v):
        """Each event is a real commit, an ancestor of the mapped commit, with its author date."""
        if not need(v, ["level", "title", "events"], vid):
            return
        tip = commit or (git(repo, "rev-parse", "HEAD") or "").strip()
        dates = []
        for k, ev in enumerate(v["events"]):
            where = f"{vid}/event/{k}"
            if not need(ev, ["commit", "date", "label"], where):
                continue
            sha = str(ev["commit"]).strip().lower()
            if not SHA.match(sha):
                E("timeline-commit-format", where, f"commit {ev['commit']!r} is not a sha", "use the full sha from git log --format=%H")
                continue
            if git(repo, "cat-file", "-e", f"{sha}^{{commit}}") is None:
                E("timeline-commit-unknown", where, f"{sha[:12]} is not a commit in {repo}", "pick commits from git log of this checkout")
                continue
            full = (git(repo, "rev-parse", sha) or "").strip()
            if len(sha) < 40:
                W("timeline-commit-short", where, f"commit {sha} is abbreviated", f"use the full sha {full}", [f"set commit to {full}"])
            if tip and git(repo, "merge-base", "--is-ancestor", full, tip) is None:
                E("timeline-commit-not-ancestor", where, f"{sha[:10]} is not an ancestor of the mapped commit {tip[:10]}",
                  "use commits from the mapped commit's own history (git log <repo.commit>)")
            actual = (git(repo, "show", "-s", "--format=%ad", "--date=short", full) or "").strip()
            if not DATE.match(str(ev["date"])):
                E("timeline-date-format", where, f"date {ev['date']!r} is not YYYY-MM-DD", f"set date to {actual}", [f"set date to {actual}"])
            elif actual and ev["date"] != actual:
                E("timeline-date-mismatch", where, f"date {ev['date']} but {sha[:10]} was authored {actual}",
                  f"set date to {actual} (git show -s --format=%ad --date=short)", [f"set date to {actual}"],
                  evidence={"commit": full, "date": actual})
            if ev.get("node") and not node_ref(ev["node"]):
                E("timeline-node-unknown", where, f"node {ev['node']!r} is not viewId:nodeId of an existing box", "use viewId:nodeId, e.g. comp:search, or drop node")
            dates.append(str(ev["date"]))
        if dates != sorted(dates):
            W("timeline-order", vid, "events are not in date order", "list events oldest first")

    def check_diagnosis(d):
        """The diagnosis block (diagnose.py): known rules and severities, real boxes, evidence that holds."""
        if d is None:
            return
        if not isinstance(d, dict) or not isinstance(d.get("findings", []), list):
            E("diagnosis-format", "diagnosis", "diagnosis must be an object with a findings list", "re-run diagnose.py --write")
            return
        rules = d.get("rules", {})
        if not isinstance(rules, dict):
            E("diagnosis-format", "diagnosis.rules", "rules must be an object", "e.g. {\"layers\": [[\"api\", \"service\", \"store\"]], \"forbid\": [[\"api\", \"store\"]]}")
        else:
            lay = rules.get("layers", [])
            if not (isinstance(lay, list) and all(isinstance(x, list) and all(isinstance(y, str) for y in x) for x in lay)):
                E("diagnosis-format", "diagnosis.rules.layers", "layers must be a list of ordered lists of group ids or label globs",
                  "e.g. [[\"controller\", \"service\", \"repository\"]]: each may depend only on those after it")
            fb = rules.get("forbid", [])
            if not (isinstance(fb, list) and all(isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) for y in x) for x in fb)):
                E("diagnosis-format", "diagnosis.rules.forbid", "forbid must be a list of [from, to] pairs", "e.g. [[\"controller\", \"repository\"]]")
            for k in ("godLines", "godDefs", "hubMin"):
                if k in rules and not (isinstance(rules[k], (int, float)) and rules[k] > 0):
                    E("diagnosis-format", f"diagnosis.rules.{k}", f"{k} must be a positive number", f"drop {k} to use the default")
        allow = d.get("allow", [])
        if not (isinstance(allow, list) and all(isinstance(x, str) or isinstance(x, dict) and isinstance(x.get("where"), str)
                                                and isinstance(x.get("code", ""), str) for x in allow)):
            E("diagnosis-format", "diagnosis.allow", "allow must be a list of finding `where` strings or {code, where} objects",
              "e.g. [\"c-order/order,orderline\"] or [{\"code\": \"diagnose-cycle\", \"where\": \"comp/a,b\"}]")
        if d.get("commit") and commit and d["commit"] != commit:
            W("diagnosis-stale", "diagnosis.commit", f"diagnosis was made at {str(d['commit'])[:10]}, the map is at {commit[:10]}",
              "re-run diagnose.py <mapPath> <repo> --write")
        seen = set()
        for k, f in enumerate(d.get("findings", [])):
            where = f"diagnosis/{f.get('id', k) if isinstance(f, dict) else k}"
            if not need(f, ["id", "rule", "severity", "message"], where):
                continue
            if f["id"] in seen:
                E("diagnosis-duplicate", where, "finding id used twice", "give each finding a unique id")
            seen.add(f["id"])
            if f["rule"] not in RULES:
                E("diagnosis-rule-unknown", where, f"rule {f['rule']!r}", "use one of " + ", ".join(sorted(RULES)))
            if f["severity"] not in SEVERITIES:
                E("diagnosis-severity", where, f"severity {f['severity']!r}", "use error, warning or info")
            fv = views.get(f.get("view")) if f.get("view") is not None else None
            if f.get("view") is not None and not isinstance(fv, dict):
                E("view-missing", where + ".view", f"{f['view']!r} is not a view", "point view at the map the finding is about")
            elif isinstance(fv, dict):
                ids = {x.get("id") for key in ("nodes", "entities", "states") for x in fv.get(key, [])}
                bad = [n for n in f.get("nodes", []) if n not in ids]
                if bad:
                    E("diagnosis-node-unknown", where, f"{', '.join(map(str, bad))} not in view {f['view']}", "use node ids from that view, or re-run diagnose.py --write")
            for j, ev in enumerate(f.get("evidence", [])):
                check_proof(f"{where}/evidence/{j}", ev, need_match=False)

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
                check_change(where, n)
                if n.get("file"):
                    members = [ident_of(mm.get("name", "")) for mm in n.get("members", [])] if n["shape"] == "class" else []
                    check_file(where, n["file"], n.get("lines"), member_names=[x for x in members if x], source=source_for(n))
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
                check_change(where, e)
                ev = e.get("evidence")
                if ev is not None:
                    check_evidence(where, ev, source=source_for(e))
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
        elif v.get("type") == "erd":
            check_erd(vid, v)
        elif v.get("type") == "lifecycle":
            check_lifecycle(vid, v)
        elif v.get("type") == "timeline":
            check_timeline(vid, v)
        else:
            E("view-type", vid, "type must be " + ", ".join(VIEW_TYPES[:-1]) + " or " + VIEW_TYPES[-1], "set type")

    for sid in streams:
        if sid not in used_streams:
            W("stream-unused", f"stream/{sid}", "no edge is tagged with this stream", "tag its edges or remove the stream")
        elif len(stream_kinds.get(sid, set())) > 1:
            W("stream-kinds", f"stream/{sid}", f"its edges use kinds {', '.join(sorted(map(str, stream_kinds[sid])))}", "give a stream's edges one kind, so it keeps one colour")

    check_diagnosis(m.get("diagnosis"))
    if pr is not None:
        pviews = pr.get("views") or [k for k, v in views.items() if v.get("type") == "map"]
        for pv in pviews:
            if pv not in views:
                E("view-missing", "pr.views", f"{pv!r} is not a view", "list the PR views pr.py wrote, or drop pr.views")
        counts = pr.get("counts")
        if counts is not None:
            want = {c: sum(change_counts.get(pv, {}).get(c, 0) for pv in pviews) for c in ("added", "modified", "removed")}
            if not isinstance(counts, dict) or any(not isinstance(counts.get(c, 0), int) for c in want):
                E("pr-format", "pr.counts", "counts must be {\"added\": n, \"modified\": n, \"removed\": n}", "write whole numbers, or re-run pr.py")
            elif {c: counts.get(c, 0) for c in want} != want:
                W("pr-counts-mismatch", "pr.counts", f"counts say {counts} but the PR views mark {want}",
                  "set counts to the number of nodes and edges marked with each change in pr.views", [f"set counts to {json.dumps(want)}"])
    elif changed_anywhere:
        W("change-without-pr", changed_anywhere[0], f"{len(changed_anywhere)} item(s) carry change marks but the model has no pr block",
          "add pr {base, head} (pr.py writes it), or drop the change marks")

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
        if t.get("node") and t["node"] not in {n.get("id") for key in ("nodes", "entities", "states") for n in tv.get(key, [])}:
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
