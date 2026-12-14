"""Convert a Archproof model into other formats.

Usage:
  python3 export.py <model.json> --mermaid <out.md>              every level as Mermaid blocks in Markdown (maps as
                                         flowcharts, erd views as erDiagram, lifecycle views as stateDiagram-v2,
                                         timeline views as timeline; PR change marks become classes)
  python3 export.py <model.json> --mermaid <out.mmd> --view <id>  one view as a plain Mermaid file
  python3 export.py <model.json> --brief <out.md|out.html> [--repo <dir>]
                                         a one-page architecture brief: what the system is, every level, flows as
                                         sequence diagrams, diagnosis findings, coverage and charts. The HTML is light,
                                         system-font, inline SVG only (no JS), so it pastes into Confluence or a PR;
                                         the Markdown uses Mermaid (pie included) and tables. --repo (default
                                         repo.path) adds coverage, files by language and, without a stored
                                         diagnosis, a fresh one
  python3 export.py <model.json> --excalidraw <out.excalidraw> [--view <id>]   one map (default: the root)
  python3 export.py <model.json> --sequence <out.md>             every flow as a Mermaid sequenceDiagram
  python3 export.py <model.json> --diagrams <out.py> [--view <id>] [--render]
                                         Diagrams (diagrams.mingrammer.com) code, every map or one;
                                         --render runs it (needs setup.py's diagrams and Graphviz)

The chart itself converts too (Download menu, bottom right) and uses its routed layout; this
script places boxes on the model's col/row grid, so it needs no browser.
"""
import json
import re
import sys
import time

# Ember, the default theme: coral on ink
PALETTE = {"flow": "#e8855a", "acc": "#f5c842", "ko": "#e5625e", "t1": "#6fa8dd", "t2": "#7f77dd",
           "t3": "#5dcaa5", "hi": "#bdb8ab", "dim": "#8b877c"}


def mid(s):
    return "n_" + re.sub(r"[^\w]", "_", str(s))


def txt(s):
    return re.sub(r"[\[\]{}()<>|]", " ", str(s or "").replace('"', "'")).strip()


def mermaid_view(m, v):
    def shape(n):
        t = txt(n["label"]) + (f"<br/><small>{txt(n['sub'])}</small>" if n.get("sub") else "")
        return {"store": f'[("{t}")]', "external": f'[/"{t}"/]', "actor": f'(["{t}"])', "hub": f'(("{t}"))'}.get(n.get("shape"), f'["{t}"]')
    marked = any(x.get("change") not in (None, "unchanged") for x in v.get("nodes", []) + v.get("edges", []))
    out = ["flowchart LR"]
    for g in v.get("groups", []):
        out.append(f'  subgraph {mid("g_" + g["id"])}["{txt(g["label"])}"]')
        out += [f"    {mid(n['id'])}{shape(n)}" for n in v.get("nodes", []) if n.get("group") == g["id"]]
        out.append("  end")
    for e in v.get("edges", []):
        lab = f'|"{txt(e["label"])}"|' if e.get("label") else ""
        arrow = "-.->" if e.get("change") == "removed" else "-->"
        out.append(f"  {mid(e['from'])} {arrow}{lab} {mid(e['to'])}")
    colors = {l["kind"]: PALETTE.get(l.get("color"), "#999") for l in m.get("legend", [])}
    for i, e in enumerate(v.get("edges", [])):
        if marked:  # a PR view: colour means change, as in the chart
            c = CHANGE.get(e.get("change") or "unchanged")
            out.append(f"  linkStyle {i} stroke:{c[1]}" + (",stroke-width:2px" if e.get("change") in ("added", "modified") else ""))
        elif e.get("kind") in colors:
            out.append(f"  linkStyle {i} stroke:{colors[e['kind']]}")
    for n in v.get("nodes", []):
        if "ai" in (n.get("tags") or []) and not marked:
            out.append(f"  style {mid(n['id'])} stroke-width:2px,stroke:{PALETTE['t2']}")
    if marked:
        for k, (fill, stroke, ink) in CHANGE.items():
            out.append(f"  classDef {k} fill:{fill},stroke:{stroke},color:{ink}" + (",stroke-dasharray:5 4" if k == "removed" else ""))
        for k in CHANGE:
            ids = [mid(n["id"]) for n in v.get("nodes", []) if (n.get("change") or "unchanged") == k]
            if ids:
                out.append(f"  class {','.join(ids)} {k}")
    return "\n".join(out) + "\n"


# change colours for Mermaid (fill, stroke, text): readable on GitHub and Bitbucket, light or dark
CHANGE = {"added": ("#dafbe1", "#1a7f37", "#0b3d1b"), "modified": ("#fff8c5", "#9a6700", "#3d2c00"),
          "removed": ("#ffebe9", "#cf222e", "#5c0b10"), "unchanged": ("#f6f8fa", "#8c959f", "#24292f")}


def mermaid_id(s):
    return re.sub(r"[^A-Za-z0-9_]", "_", str(s)) or "x"


def mermaid_erd(v):
    """An erd view as a Mermaid erDiagram: entities with their fields, relations by cardinality."""
    card = {"1-1": "||--||", "1-n": "||--o{", "n-1": "}o--||", "n-n": "}o--o{"}
    names = {e["id"]: mermaid_id(e.get("table") or e.get("label") or e["id"]) for e in v.get("entities", [])}
    out = ["erDiagram"]
    for e in v.get("entities", []):
        out.append(f"  {names[e['id']]} {{")
        for f in e.get("fields", []):
            keys = ", ".join(k for k, on in (("PK", f.get("pk")), ("FK", f.get("fk"))) if on)
            out.append(f"    {mermaid_id(f.get('type') or 'any')} {mermaid_id(f.get('name'))}" + (f" {keys}" if keys else ""))
        out.append("  }")
    for r in v.get("relations", []):
        if r.get("from") in names and r.get("to") in names:
            lab = re.sub(r'["\n]', " ", str(r.get("label") or "has")).strip() or "has"
            out.append(f'  {names[r["from"]]} {card.get(r.get("card"), "||--o{")} {names[r["to"]]} : "{lab}"')
    return "\n".join(out) + "\n"


def mermaid_lifecycle(v):
    """A lifecycle view as a Mermaid stateDiagram-v2."""
    q = lambda t: re.sub(r'[:;"\n]', " ", str(t or "")).strip()  # noqa: E731
    sid = {s["id"]: "s_" + mermaid_id(s["id"]) for s in v.get("states", [])}
    out = ["stateDiagram-v2"]
    for s in v.get("states", []):
        out.append(f'  state "{q(s.get("label"))}" as {sid[s["id"]]}')
    for s in v.get("states", []):
        if s.get("initial"):
            out.append(f"  [*] --> {sid[s['id']]}")
    for t in v.get("transitions", []):
        if t.get("from") in sid and t.get("to") in sid:
            out.append(f"  {sid[t['from']]} --> {sid[t['to']]}" + (f" : {q(t['label'])}" if t.get("label") else ""))
    for s in v.get("states", []):
        if s.get("final"):
            out.append(f"  {sid[s['id']]} --> [*]")
    return "\n".join(out) + "\n"


def mermaid_timeline(v):
    """A timeline view as a Mermaid timeline, one section line per date."""
    q = lambda t: re.sub(r"[:;#\n]", " ", str(t or "")).strip()  # noqa: E731
    out = ["timeline", f"  title {q(v.get('title', 'Timeline'))}"]
    by_date = {}
    for e in v.get("events", []):
        by_date.setdefault(str(e.get("date")), []).append(q(e.get("label")) + f" ({str(e.get('commit'))[:7]})")
    for d in sorted(by_date):
        out.append(f"  {d} : " + " : ".join(by_date[d]))
    return "\n".join(out) + "\n"


def mermaid_any(m, v):
    """Any view that has a Mermaid form (map, erd, lifecycle, timeline); None for detail pages."""
    t = v.get("type")
    if t == "map":
        return mermaid_view(m, v)
    return {"erd": mermaid_erd, "lifecycle": mermaid_lifecycle, "timeline": mermaid_timeline}.get(t, lambda _: None)(v)


def mermaid_all(m):
    out = [f"# {m['repo']['name']} architecture", "", m["repo"].get("tagline", ""), ""]
    views = sorted(((k, v) for k, v in m["views"].items() if v.get("type") in ("map", "erd", "lifecycle", "timeline")),
                   key=lambda kv: kv[1].get("level", 9))
    for _, v in views:
        out += [f"## L{v.get('level')} · {v.get('title')}", "", v.get("subtitle", ""), "", "```mermaid", mermaid_any(m, v).rstrip(), "```", ""]
    return "\n".join(out)


def excalidraw_view(m, v):
    seed = [7]

    def nx():
        seed[0] = seed[0] * 48271 % 2147483647
        return seed[0]

    now = int(time.time() * 1000)

    def base(kind, x, y, w, h, **extra):
        el = {"id": kind[0] + format(nx(), "x"), "type": kind, "x": x, "y": y, "width": w, "height": h, "angle": 0,
              "strokeColor": "#1e1e1e", "backgroundColor": "transparent", "fillStyle": "solid", "strokeWidth": 1,
              "strokeStyle": "solid", "roughness": 1, "opacity": 100, "groupIds": [], "frameId": None, "roundness": None,
              "seed": nx(), "version": 1, "versionNonce": nx(), "isDeleted": False, "boundElements": [], "updated": now,
              "link": None, "locked": False}
        el.update(extra)
        return el

    def text(x, y, w, h, t, size, **extra):
        opts = {"text": t, "originalText": t, "fontSize": size, "fontFamily": 2, "textAlign": "left",
                "verticalAlign": "top", "containerId": None, "lineHeight": 1.25, "autoResize": True}
        opts.update(extra)
        return base("text", x, y, w, h, **opts)

    CW, RH, NW = 300, 190, 200
    fill = {"store": "#e5dbff", "external": "#f1f3f5", "actor": "#fff3bf", "hub": "#c3fae8", "class": "#d3f9d8"}
    els, ids, pos = [], {}, {}
    for n in v.get("nodes", []):
        h = 60 + 22 * len(n.get("members", [])) if n.get("shape") == "class" else (110 if n.get("shape") == "hub" else 64)
        pos[n["id"]] = (60 + n["col"] * CW, 80 + n["row"] * RH, NW if n.get("shape") != "hub" else 110, h)
    for g in v.get("groups", []):
        mem = [pos[n["id"]] for n in v.get("nodes", []) if n.get("group") == g["id"]]
        if not mem:
            continue
        x0, y0 = min(p[0] for p in mem) - 24, min(p[1] for p in mem) - 50
        x1, y1 = max(p[0] + p[2] for p in mem) + 24, max(p[1] + p[3] for p in mem) + 24
        els.append(base("rectangle", x0, y0, x1 - x0, y1 - y0, strokeStyle="dashed", strokeColor="#868e96", roundness={"type": 3}))
        els.append(text(x0 + 12, y0 + 10, len(g["label"]) * 10, 24, g["label"], 18, strokeColor="#495057"))
    for n in v.get("nodes", []):
        x, y, w, h = pos[n["id"]]
        r = base("ellipse" if n.get("shape") == "hub" else "rectangle", x, y, w, h, backgroundColor=fill.get(n.get("shape"), "#e7f5ff"),
                 roundness={"type": 3}, strokeStyle="dashed" if n.get("shape") in ("external", "actor") else "solid")
        label = n["label"] + (f"\n{n['sub']}" if n.get("sub") else "") + ("\n\n" + "\n".join("· " + mm["name"] for mm in n["members"]) if n.get("members") else "")
        t = text(x + 8, y + 8, w - 16, h - 16, label, 16, containerId=r["id"], textAlign="center", verticalAlign="middle")
        r["boundElements"].append({"type": "text", "id": t["id"]})
        ids[n["id"]] = r
        els += [r, t]
    colors = {l["kind"]: PALETTE.get(l.get("color"), "#1e1e1e") for l in m.get("legend", [])}
    for e in v.get("edges", []):
        a, b = pos.get(e["from"]), pos.get(e["to"])
        if not a or not b:
            continue
        sx, sy = a[0] + a[2], a[1] + a[3] / 2
        ex, ey = b[0], b[1] + b[3] / 2
        if b[0] + b[2] <= a[0]:
            sx, ex = a[0], b[0] + b[2]
        elif abs(a[0] - b[0]) < 1:
            sx, sy, ex, ey = a[0] + a[2] / 2, a[1] + a[3], b[0] + b[2] / 2, b[1]
            if b[1] < a[1]:
                sy, ey = a[1], b[1] + b[3]
        pts = [[0, 0], [ex - sx, ey - sy]]
        arrow = base("arrow", sx, sy, abs(ex - sx), abs(ey - sy), points=pts, strokeColor=colors.get(e.get("kind"), "#1e1e1e"),
                     lastCommittedPoint=None, startArrowhead=None, endArrowhead="arrow", elbowed=False,
                     startBinding={"elementId": ids[e["from"]]["id"], "focus": 0, "gap": 4},
                     endBinding={"elementId": ids[e["to"]]["id"], "focus": 0, "gap": 4})
        ids[e["from"]]["boundElements"].append({"type": "arrow", "id": arrow["id"]})
        ids[e["to"]]["boundElements"].append({"type": "arrow", "id": arrow["id"]})
        els.append(arrow)
        if e.get("label"):
            t = text(sx, sy, len(e["label"]) * 8, 20, e["label"], 14, containerId=arrow["id"], textAlign="center",
                     verticalAlign="middle", strokeColor="#495057")
            arrow["boundElements"].append({"type": "text", "id": t["id"]})
            els.append(t)
    return json.dumps({"type": "excalidraw", "version": 2, "source": "archproof", "elements": els,
                       "appState": {"viewBackgroundColor": "#ffffff", "gridSize": None}, "files": {}}, indent=1)


def sequence_flow(v, f):
    """One flow as a Mermaid sequenceDiagram: participants in order of first appearance."""
    labels = {n["id"]: n.get("label", n["id"]) for n in v.get("nodes", [])}
    sid = lambda i: "p_" + re.sub(r"\W", "_", str(i))
    q = lambda t: re.sub(r'[;#"]', " ", str(t))
    parts, msgs = [], []
    for k, st in enumerate(f.get("steps", [])):
        edges = v.get("edges", [])
        if not isinstance(st.get("edge"), int) or st["edge"] >= len(edges):
            continue
        e = edges[st["edge"]]
        for i in (e["from"], e["to"]):
            if i not in parts:
                parts.append(i)
        msgs.append(f"  {sid(e['from'])}->>{sid(e['to'])}: {k + 1}. {q(e.get('label') or st.get('note', ''))}")
    return "\n".join(["sequenceDiagram", f"  title {q(f.get('name', f.get('id', 'flow')))}"]
                     + [f"  participant {sid(i)} as {q(labels.get(i, i))}" for i in parts] + msgs)


def sequence_all(m):
    out = [f"# {m['repo']['name']}: flows as sequence diagrams", ""]
    for v in m["views"].values():
        for f in v.get("flows", []) or []:
            out += [f"## {v.get('title', '')} · {f.get('name', '')}", "", f.get("description", ""), "", "```mermaid", sequence_flow(v, f), "```", ""]
    return "\n".join(out)


# ---------- Diagrams (diagrams.mingrammer.com): architecture as Python code, with provider icons ----------

# Midnight, the map's default theme; a model's brand (DESIGN.md) replaces it.
DIAGRAM_THEME = {"bg": "#08080e", "ink": "#e8e4d9", "panel": "#0e0e18", "line": "#2b2b3c", "edge": "#e8855a",
                 "muted": "#8b877c", "font": "Georgia", "mono": "JetBrains Mono"}
LANG = {".py": "Python", ".js": "Javascript", ".mjs": "Javascript", ".jsx": "Javascript", ".ts": "Typescript",
        ".tsx": "Typescript", ".go": "Go", ".java": "Java", ".rb": "Ruby", ".rs": "Rust", ".kt": "Kotlin",
        ".swift": "Swift", ".php": "Php", ".cs": "Csharp", ".c": "C", ".cpp": "Cpp", ".scala": "Scala"}


def diagrams_theme(m):
    b = m.get("brand") or {}
    t = dict(DIAGRAM_THEME)
    for k, src in (("bg", "paper"), ("ink", "ink"), ("panel", "surface"), ("line", "line"), ("edge", "accent"),
                   ("muted", "muted"), ("font", "font"), ("mono", "mono")):
        if b.get(src):
            t[k] = b[src]
    dark = luminance(t["bg"]) < 0.4
    t["card"], t["cardink"], t["cardline"] = (t["ink"], t["bg"], t["ink"]) if dark else (t["panel"], t["ink"], t["line"])
    t["label"] = t["muted"] if contrast(t["muted"], t["bg"]) >= 4.5 else t["ink"]
    return t


def luminance(hexcolor):
    h = str(hexcolor).lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return 0.0
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


DIR_LANG = {"java": "Java", "kotlin": "Kotlin", "scala": "Scala", "go": "Go", "rust": "Rust", "python": "Python"}


def folder_lang(n, m):
    """A folder box's language: the most common source extension in the view it opens, else its path."""
    exts = {}
    for c in ((m or {}).get("views", {}).get(n.get("opens") or "", {}) or {}).get("nodes", []):
        e = re.search(r"\.[a-z]+$", str(c.get("file", "")))
        if e and e.group(0) in LANG:
            exts[e.group(0)] = exts.get(e.group(0), 0) + 1
    if exts:
        return LANG[max(sorted(exts), key=exts.get)]
    for seg in reversed(str(n.get("file", "")).lower().split("/")):
        if seg in DIR_LANG:
            return DIR_LANG[seg]
    return None


def diagrams_node(n, m=None):
    """The Diagrams class for a box: its icon, else one picked from its shape and language."""
    if n.get("icon"):
        return n["icon"]
    ext = re.search(r"\.[a-z]+$", str(n.get("file", "")))
    shape = n.get("shape")
    if shape == "actor":
        return "onprem.client.Users"
    if shape == "store":
        return "generic.storage.Storage"
    if shape == "external":
        return "onprem.network.Internet"
    if ext and ext.group(0) in LANG:
        return "programming.language." + LANG[ext.group(0)]
    lang = None if shape == "hub" else folder_lang(n, m)
    if lang:
        return "programming.language." + lang
    return "onprem.compute.Server" if shape == "hub" else "generic.blank.Blank"


def wrap(s, width):
    """Short lines for a card under an icon: break at spaces, at most two lines."""
    lines = [""]
    for w in s.split():
        if lines[-1] and len(lines[-1]) + 1 + len(w) > width:
            lines.append(w)
        else:
            lines[-1] = (lines[-1] + " " + w).strip()
    return [l if len(l) <= width + 4 else l[:width + 3] + "…" for l in lines[:2]]


def pystr(s):
    return json.dumps(str(s or ""), ensure_ascii=False)


def diagrams_code(m, views):
    t = diagrams_theme(m)
    used = sorted({diagrams_node(n, m) for v in views for n in v.get("nodes", [])})
    imports = {}
    for path in used:
        mod, cls = path.rsplit(".", 1)
        imports.setdefault(mod, []).append(cls)
    repo = m.get("repo", {})
    L = [f"# {repo.get('name', 'architecture')}: generated by Archproof" + (f" at commit {str(repo.get('commit'))[:7]}" if repo.get("commit") else "") + ".",
         "# Every arrow between parts of the code is backed by a line of code, noted after it.",
         "# Run: pip install diagrams (it needs Graphviz: brew install graphviz / apt install graphviz), then python3 this_file.py",
         "from diagrams import Cluster, Diagram, Edge"]
    L += [f"from diagrams.{mod} import {', '.join(sorted(set(c)))}" for mod, c in sorted(imports.items())]
    L += ["", f"GRAPH = {{'bgcolor': {pystr(t['bg'])}, 'fontcolor': {pystr(t['ink'])}, 'fontname': {pystr(t['font'])}, 'fontsize': '22', 'pad': '0.6', 'nodesep': '0.7', 'ranksep': '1.1', 'splines': 'spline'}}",
          # Each icon sits on a card: light cards on a dark page (so dark logos stay visible), surface cards on a light one.
          f"NODE = {{'shape': 'box', 'style': 'rounded,filled', 'fillcolor': {pystr(t['card'])}, 'color': {pystr(t['cardline'])}, 'penwidth': '1', 'fontcolor': {pystr(t['cardink'])}, 'fontname': {pystr(t['font'])}, 'fontsize': '11', 'width': '1.7', 'imagepos': 'tc', 'imagescale': 'true'}}",
          f"EDGE = {{'color': {pystr(t['edge'])}, 'fontcolor': {pystr(t['label'])}, 'fontname': {pystr(t['mono'])}, 'fontsize': '10', 'penwidth': '1.4'}}",
          f"LINK = {{'fontcolor': {pystr(t['label'])}, 'fontname': {pystr(t['mono'])}, 'fontsize': '10'}}  # Edge() sets its own label font, so each arrow passes this",
          f"CLUSTER = {{'bgcolor': {pystr(t['panel'])}, 'pencolor': {pystr(t['line'])}, 'fontcolor': {pystr(t['ink'])}, 'fontname': {pystr(t['font'])}, 'fontsize': '13', 'style': 'rounded', 'margin': '18'}}",
          ""]
    for v in views:
        slug = re.sub(r"[^a-z0-9]+", "-", (repo.get("name", "map") + "-" + v.get("title", "")).lower()).strip("-")
        L.append(f"with Diagram({pystr(repo.get('name', '') + ' · ' + v.get('title', ''))}, filename={pystr(slug)}, show=False, direction='LR', graph_attr=GRAPH, node_attr=NODE, edge_attr=EDGE):")
        nodes = v.get("nodes", [])
        groups = v.get("groups", []) or [{"id": None}]
        for g in groups:
            members = [n for n in nodes if n.get("group") == g["id"]] if g["id"] else nodes
            if not members:
                continue
            pad = "    "
            if g["id"]:
                L.append(f"    with Cluster({pystr(g.get('label', g['id']))}, graph_attr=CLUSTER):")
                pad = "        "
            for n in members:
                label = "\n".join(wrap(str(n.get("label", n["id"])), 20) + (wrap(str(n["sub"]), 22) if n.get("sub") else []))
                L.append(f"{pad}{mid(n['id'])} = {diagrams_node(n, m).rsplit('.', 1)[1]}({pystr(label)})")
        for g in [n for n in nodes if n.get("group") not in {x.get("id") for x in v.get("groups", [])}] if v.get("groups") else []:
            L.append(f"    {mid(g['id'])} = {diagrams_node(g, m).rsplit('.', 1)[1]}({pystr(g.get('label', g['id']))})")
        for e in v.get("edges", []):
            ev = e.get("evidence") or {}
            where = f"  # {ev.get('file')}:{ev.get('lines')}" if ev.get("file") else ""
            attrs = [f"label={pystr(e['label'])}"] if e.get("label") else []
            if e.get("kind") == "lib":
                attrs.append(f"color={pystr(t['muted'])}")
            L.append(f"    {mid(e['from'])} >> Edge({', '.join(attrs + ['**LINK'])}) >> {mid(e['to'])}{where}")
        L.append("")
    return "\n".join(L)


# ---------- the one-page brief (Markdown or HTML with inline-SVG charts, no JS) ----------

FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'
MONO = 'ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace'
INK, MUTED, LINE, SOFT = "#1f2328", "#59636e", "#d1d9e0", "#f6f8fa"
LIGHT = {"flow": "#1a7f5a", "acc": "#9a6700", "ko": "#cf222e", "t1": "#0969da", "t2": "#8250df",
         "t3": "#bf3989", "hi": "#57606a", "dim": "#8c959f"}
SERIES = ["#0969da", "#d1612e", "#1a7f5a", "#8250df", "#9a6700", "#bf3989", "#1b7c94", "#57606a"]
LANGS = {".py": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript", ".jsx": "JavaScript",
         ".ts": "TypeScript", ".tsx": "TypeScript", ".go": "Go", ".java": "Java", ".kt": "Kotlin", ".kts": "Kotlin",
         ".rs": "Rust", ".rb": "Ruby", ".php": "PHP", ".cs": "C#", ".scala": "Scala", ".swift": "Swift", ".c": "C",
         ".h": "C", ".cc": "C++", ".cpp": "C++", ".hpp": "C++", ".sql": "SQL", ".sh": "Shell", ".tf": "Terraform",
         ".vue": "Vue", ".svelte": "Svelte", ".proto": "Protobuf", ".graphql": "GraphQL", ".dart": "Dart",
         ".ex": "Elixir", ".exs": "Elixir", ".lua": "Lua", ".clj": "Clojure", ".erl": "Erlang", ".m": "Objective-C"}


def esc(s):
    import html
    return html.escape(str(s if s is not None else ""), quote=True)


def cut(s, n):
    s = str(s or "")
    return s if len(s) <= n else s[:n - 1] + "…"


def brief_data(m, repo):
    """Everything the brief shows, gathered once for both formats."""
    import os
    from collections import Counter
    views = m.get("views", {})
    maps = sorted(((k, v) for k, v in views.items() if v.get("type") == "map"), key=lambda kv: (kv[1].get("level", 9), kv[0]))
    legend = {l["kind"]: l for l in m.get("legend", [])}
    kinds = Counter(e.get("kind") for _, v in maps for e in v.get("edges", []) if e.get("change") != "removed")
    comp = next((v for _, v in maps if v.get("level") == 2), views.get(m.get("root")) or {})
    gl = {g["id"]: g.get("label", g["id"]) for g in comp.get("groups", [])}
    groups = Counter(gl.get(n.get("group"), n.get("group")) for n in comp.get("nodes", []) if n.get("change") != "removed")
    diag = m.get("diagnosis")
    cov, langs = None, Counter()
    repo = repo if repo and os.path.isdir(repo) else None
    if repo:
        import coverage
        src = coverage.files(repo)
        refs = coverage.referenced(m)
        covered = {f for f in src if f in refs or any(f.startswith(r + "/") for r in refs)}
        total = sum(src.values()) or 1
        missing = {}
        for f, n in src.items():
            if f not in covered:
                d = os.path.dirname(f) or "."
                missing[d] = missing.get(d, 0) + n
        cov = {"files": len(src), "covered": len(covered), "pct": round(100 * sum(src[f] for f in covered) / total, 1),
               "gaps": sorted(missing.items(), key=lambda x: -x[1])[:6]}
        for f in src:
            langs[LANGS.get(os.path.splitext(f)[1], "Other")] += 1
        if diag is None:
            import diagnose
            diag, _ = diagnose.compute(m, repo)
    else:
        for _, v in maps:
            for n in v.get("nodes", []):
                if n.get("file") and not str(n["file"]).endswith("/"):
                    langs[LANGS.get(os.path.splitext(n["file"])[1], "Other")] += 1
    root = views.get(m.get("root")) or {}
    flows = [(v, f) for vid, v in maps if not vid.startswith("pr-") for f in v.get("flows", []) or []]
    return {"repo": m.get("repo", {}), "root": root, "maps": maps, "views": views, "legend": legend,
            "kinds": [(legend.get(k, {}).get("label", k), n, LIGHT.get(legend.get(k, {}).get("color"), SERIES[i % len(SERIES)]))
                      for i, (k, n) in enumerate(kinds.most_common())],
            "groups": groups.most_common(), "langs": langs.most_common(8), "diag": diag, "cov": cov, "flows": flows,
            "boxes": sum(len(v.get("nodes", [])) for _, v in maps),
            "proven": sum(1 for _, v in maps for e in v.get("edges", []) if e.get("evidence"))}


def brief_md(m, repo):
    d = brief_data(m, repo)
    r = d["repo"]
    L = [f"# {r.get('name', 'Architecture')}: architecture brief", ""]
    if r.get("tagline"):
        L += [f"> {r['tagline']}", ""]
    L += [f"_Mapped by Archproof at `{str(r.get('commit', ''))[:7] or 'working tree'}` · {len(d['views'])} views · "
          f"{d['boxes']} boxes · {d['proven']} connections proven by a line of code._", ""]
    L += ["## What it is", ""]
    for n in d["root"].get("nodes", []):
        if n.get("summary"):
            L.append(f"- **{n.get('label')}**: {n['summary']}" + (f" _{n['why']}_" if n.get("why") else ""))
    L.append("")
    L += ["## Levels", ""]
    for vid, v in sorted(((k, v) for k, v in d["views"].items() if v.get("type") in ("map", "erd", "lifecycle", "timeline")),
                         key=lambda kv: (kv[1].get("level", 9), kv[0])):
        L += [f"### L{v.get('level')} · {v.get('title')}", ""] + ([v["subtitle"], ""] if v.get("subtitle") else [])
        L += ["```mermaid", mermaid_any(m, v).rstrip(), "```", ""]
    if d["flows"]:
        L += ["## Flows", ""]
        for v, f in d["flows"]:
            L += [f"### {f.get('name', f.get('id'))}", ""] + ([f["description"], ""] if f.get("description") else [])
            L += ["```mermaid", sequence_flow(v, f), "```", ""]
    L += ["## Diagnosis", ""]
    findings = (d["diag"] or {}).get("findings", [])
    if not d["diag"]:
        L += ["Not run (pass the repo, or run diagnose.py --write).", ""]
    elif not findings:
        L += ["No cycles, hubs, god files, layer breaks or orphans in the proven connections.", ""]
    else:
        L += ["| severity | rule | view | finding |", "|---|---|---|---|"]
        L += [f"| {f['severity']} | {f['rule']} | {f.get('view', '')} | {str(f['message']).replace('|', '/')} |" for f in findings]
        L.append("")
    L += ["## Coverage", ""]
    if d["cov"]:
        c = d["cov"]
        L += [f"{c['covered']} of {c['files']} source files are on the map, {c['pct']}% of source lines.", ""]
        if c["gaps"]:
            L += ["| largest unmapped folder | lines |", "|---|---:|"] + [f"| `{g}/` | {n} |" for g, n in c["gaps"]] + [""]
    else:
        L += ["Not measured (pass the repo with --repo).", ""]
    L += ["## Charts", ""]
    if d["kinds"]:
        L += ["```mermaid", "pie showData title Connections by kind"] + [f'  "{k}" : {n}' for k, n, _ in d["kinds"]] + ["```", ""]
    if d["groups"]:
        L += ["| group | boxes |", "|---|---:|"] + [f"| {g} | {n} |" for g, n in d["groups"]] + [""]
    if d["langs"]:
        L += ["| language | files |", "|---|---:|"] + [f"| {g} | {n} |" for g, n in d["langs"]] + [""]
    return "\n".join(L)


def svg_bars(rows, unit=""):
    """Horizontal bar chart: [(label, value, colour)]."""
    if not rows:
        return ""
    w, lw, rh = 560, 170, 26
    top = max(v for _, v, _ in rows) or 1
    h = rh * len(rows) + 8
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" style="max-width:100%;font-family:{esc(FONT)}">']
    for i, (lab, val, col) in enumerate(rows):
        y = 4 + i * rh
        bw = max(2, (w - lw - 60) * val / top)
        out.append(f'<text x="{lw - 10}" y="{y + 16}" text-anchor="end" font-size="13" fill="{INK}">{esc(cut(lab, 24))}</text>'
                   f'<rect x="{lw}" y="{y + 3}" width="{bw:.1f}" height="18" rx="3" fill="{col}"/>'
                   f'<text x="{lw + bw + 8:.1f}" y="{y + 16}" font-size="12" fill="{MUTED}">{val}{unit}</text>')
    return "\n".join(out) + "</svg>"


def svg_donut(rows, title):
    """Donut chart with a legend: [(label, value, colour)]."""
    import math
    if not rows:
        return ""
    total = sum(v for _, v, _ in rows) or 1
    r, sw, cx, cy = 62, 24, 90, 90
    circ = 2 * math.pi * r
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="460" height="{max(180, 26 * len(rows) + 20)}" viewBox="0 0 460 {max(180, 26 * len(rows) + 20)}" role="img" style="max-width:100%;font-family:{esc(FONT)}">',
           f'<title>{esc(title)}</title><circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{SOFT}" stroke-width="{sw}"/>']
    off = 0.0
    for lab, val, col in rows:
        seg = circ * val / total
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="{sw}" '
                   f'stroke-dasharray="{max(seg - 1.5, 0.5):.2f} {circ:.2f}" stroke-dashoffset="{-off:.2f}" transform="rotate(-90 {cx} {cy})"/>')
        off += seg
    out.append(f'<text x="{cx}" y="{cy + 2}" text-anchor="middle" font-size="24" font-weight="600" fill="{INK}">{total}</text>'
               f'<text x="{cx}" y="{cy + 20}" text-anchor="middle" font-size="11" fill="{MUTED}">connections</text>')
    for i, (lab, val, col) in enumerate(rows):
        y = 22 + i * 26
        out.append(f'<rect x="200" y="{y - 11}" width="12" height="12" rx="2" fill="{col}"/>'
                   f'<text x="220" y="{y}" font-size="13" fill="{INK}">{esc(cut(lab, 26))}</text>'
                   f'<text x="440" y="{y}" text-anchor="end" font-size="12" fill="{MUTED}">{val} · {round(100 * val / total)}%</text>')
    return "\n".join(out) + "</svg>"


def clip(cx, cy, w, h, tx, ty, pad=3):
    dx, dy = tx - cx, ty - cy
    if not dx and not dy:
        return cx, cy
    s = min((w / 2 + pad) / abs(dx) if dx else 1e9, (h / 2 + pad) / abs(dy) if dy else 1e9)
    return cx + dx * s, cy + dy * s


def arrow_defs(ids):
    return "<defs>" + "".join(f'<marker id="ah-{i}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                              f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>' for i, c in ids) + "</defs>"


def svg_map(m, v, uid):
    """A map view drawn from its grid: groups, boxes by shape, arrows coloured by kind (or by change)."""
    nodes = [n for n in v.get("nodes", []) if "col" in n and "row" in n]
    if not nodes:
        return ""
    cols = {c: i for i, c in enumerate(sorted({n["col"] for n in nodes}))}
    rows = {r: i for i, r in enumerate(sorted({n["row"] for n in nodes}))}
    CW, RH, BW, BH, X0, Y0 = 168, 92, 136, 50, 22, 38
    pos = {n["id"]: (X0 + cols[n["col"]] * CW + BW / 2, Y0 + rows[n["row"]] * RH + BH / 2) for n in nodes}
    W, H = X0 * 2 + len(cols) * CW - (CW - BW), Y0 + len(rows) * RH + 6
    legend = {l["kind"]: LIGHT.get(l.get("color"), MUTED) for l in m.get("legend", [])}
    marked = any(x.get("change") not in (None, "unchanged") for x in v.get("nodes", []) + v.get("edges", []))
    chg = {"added": "#1a7f37", "modified": "#9a6700", "removed": "#cf222e", "unchanged": "#8c959f"}

    def ecol(e):
        return chg.get(e.get("change") or "unchanged") if marked else legend.get(e.get("kind"), MUTED)
    cset = sorted({ecol(e) for e in v.get("edges", [])})
    cid = {c: f"{uid}-{k}" for k, c in enumerate(cset)}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" style="max-width:100%;height:auto;font-family:{esc(FONT)}">',
           f"<title>{esc(v.get('title'))}</title>", arrow_defs([(cid[c], c) for c in cset])]
    gc = {}
    for i, g in enumerate(v.get("groups", [])):
        gn = [n for n in nodes if n.get("group") == g["id"]]
        if not gn:
            continue
        col = LIGHT.get(g.get("color"), SERIES[i % len(SERIES)])
        gc[g["id"]] = col
        x0 = min(pos[n["id"]][0] for n in gn) - BW / 2 - 10
        x1 = max(pos[n["id"]][0] for n in gn) + BW / 2 + 10
        y0 = min(pos[n["id"]][1] for n in gn) - BH / 2 - 24
        y1 = max(pos[n["id"]][1] for n in gn) + BH / 2 + 10
        out.append(f'<rect x="{x0:.0f}" y="{y0:.0f}" width="{x1 - x0:.0f}" height="{y1 - y0:.0f}" rx="10" fill="{col}" fill-opacity="0.05" stroke="{col}" stroke-opacity="0.35"/>'
                   f'<text x="{x0 + 10:.0f}" y="{y0 + 15:.0f}" font-size="11" font-weight="600" letter-spacing="0.04em" fill="{col}">{esc(cut(g.get("label", "").upper(), 26))}</text>')
    for e in v.get("edges", []):
        if e.get("from") not in pos or e.get("to") not in pos or e["from"] == e["to"]:
            continue
        (ax, ay), (bx, by) = pos[e["from"]], pos[e["to"]]
        sx, sy = clip(ax, ay, BW, BH, bx, by)
        tx, ty = clip(bx, by, BW, BH, ax, ay)
        c = ecol(e)
        dash = ' stroke-dasharray="5 4" stroke-opacity="0.55"' if e.get("change") == "removed" else (' stroke-dasharray="2 3"' if not e.get("evidence") else "")
        tip = esc(f"{e.get('label', '')} " + (f"[{e['evidence'].get('file')}:{e['evidence'].get('lines')}]" if e.get("evidence") else "")).strip()
        out.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="{c}" stroke-width="1.6"{dash} marker-end="url(#ah-{cid[c]})"><title>{tip}</title></line>')
    for n in nodes:
        x, y = pos[n["id"]]
        col = chg.get(n.get("change") or "unchanged") if marked else gc.get(n.get("group"), MUTED)
        shape = n.get("shape")
        dash = ' stroke-dasharray="5 3"' if shape in ("external", "actor") or n.get("change") == "removed" else ""
        op = ' opacity="0.55"' if n.get("change") == "removed" else ""
        rx = {"hub": 25, "actor": 25, "store": 14}.get(shape, 7)
        fill = "#ffffff" if not marked else {"added": "#dafbe1", "modified": "#fff8c5", "removed": "#ffebe9"}.get(n.get("change"), "#ffffff")
        sw = 2.2 if n.get("focus") or shape == "hub" else 1.3
        out.append(f'<g{op}><rect x="{x - BW / 2:.0f}" y="{y - BH / 2:.0f}" width="{BW}" height="{BH}" rx="{rx}" fill="{fill}" stroke="{col}" stroke-width="{sw}"{dash}/>')
        if shape == "store":
            out.append(f'<path d="M{x - BW / 2 + 6:.0f},{y - BH / 2 + 8:.0f} Q{x:.0f},{y - BH / 2 + 15:.0f} {x + BW / 2 - 6:.0f},{y - BH / 2 + 8:.0f}" fill="none" stroke="{col}" stroke-opacity="0.5"/>')
        sub = n.get("sub")
        out.append(f'<text x="{x:.0f}" y="{y + (-3 if sub else 4):.0f}" text-anchor="middle" font-size="12.5" font-weight="600" fill="{INK}">{esc(cut(n.get("label"), 19))}</text>')
        if sub:
            out.append(f'<text x="{x:.0f}" y="{y + 13:.0f}" text-anchor="middle" font-size="10" fill="{MUTED}" font-family="{esc(MONO)}">{esc(cut(sub, 22))}</text>')
        out.append(f"<title>{esc(n.get('summary') or n.get('label'))}</title></g>")
    return "\n".join(out) + "</svg>"


def svg_sequence(v, f, uid):
    """A flow as a sequence diagram: participants, lifelines, numbered messages."""
    labels = {n["id"]: n.get("label", n["id"]) for n in v.get("nodes", [])}
    edges = v.get("edges", [])
    msgs, parts = [], []
    for k, st in enumerate(f.get("steps", [])):
        if not isinstance(st.get("edge"), int) or not 0 <= st["edge"] < len(edges):
            continue
        e = edges[st["edge"]]
        for i in (e["from"], e["to"]):
            if i not in parts:
                parts.append(i)
        msgs.append((e["from"], e["to"], f"{k + 1}. {st.get('note') or e.get('label', '')}"))
    if not msgs:
        return ""
    PW, X0, top, RH = 170, 20, 46, 40
    W, H = X0 * 2 + PW * len(parts), top + RH * len(msgs) + 30
    px = {p: X0 + PW * i + PW / 2 for i, p in enumerate(parts)}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" style="max-width:100%;height:auto;font-family:{esc(FONT)}">',
           f"<title>{esc(f.get('name'))}</title>", arrow_defs([(uid, LIGHT['t1'])])]
    for p in parts:
        x = px[p]
        out.append(f'<line x1="{x}" y1="{top}" x2="{x}" y2="{H - 8}" stroke="{LINE}" stroke-dasharray="4 4"/>'
                   f'<rect x="{x - PW / 2 + 10}" y="6" width="{PW - 20}" height="32" rx="6" fill="{SOFT}" stroke="{LINE}"/>'
                   f'<text x="{x}" y="27" text-anchor="middle" font-size="12.5" font-weight="600" fill="{INK}">{esc(cut(labels.get(p, p), 20))}</text>')
    for k, (a, b, lab) in enumerate(msgs):
        y = top + 24 + k * RH
        x1, x2 = px[a], px[b]
        if a == b:
            out.append(f'<path d="M{x1},{y - 6} h28 v12 h-26" fill="none" stroke="{LIGHT["t1"]}" stroke-width="1.5" marker-end="url(#ah-{uid})"/>')
        else:
            out.append(f'<line x1="{x1}" y1="{y}" x2="{x2 + (-4 if x2 > x1 else 4)}" y2="{y}" stroke="{LIGHT["t1"]}" stroke-width="1.5" marker-end="url(#ah-{uid})"/>')
        out.append(f'<text x="{(x1 + x2) / 2 if a != b else x1 + 34}" y="{y - 6}" text-anchor="{"middle" if a != b else "start"}" font-size="11.5" fill="{INK}">{esc(cut(lab, 2 + int(abs(x2 - x1) / 6.4) if a != b else 40))}</text>')
    return "\n".join(out) + "</svg>"


def svg_erd(v, uid):
    ents = v.get("entities", [])
    if not ents:
        return ""
    BW, FH, HH, GX, GY, per = 210, 18, 28, 60, 40, 3
    hts = [HH + FH * len(e.get("fields", [])) + 8 for e in ents]
    rowh = [max(hts[i:i + per]) for i in range(0, len(ents), per)]
    pos = {}
    for i, e in enumerate(ents):
        r, c = divmod(i, per)
        pos[e["id"]] = (20 + c * (BW + GX), 20 + sum(rowh[:r]) + r * GY, BW, hts[i])
    W = 40 + min(len(ents), per) * (BW + GX) - GX
    H = 40 + sum(rowh) + GY * (len(rowh) - 1)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" style="max-width:100%;height:auto;font-family:{esc(FONT)}">',
           f"<title>{esc(v.get('title'))}</title>"]
    for r in v.get("relations", []):
        if r.get("from") not in pos or r.get("to") not in pos:
            continue
        a, b = pos[r["from"]], pos[r["to"]]
        ac, bc = (a[0] + a[2] / 2, a[1] + a[3] / 2), (b[0] + b[2] / 2, b[1] + b[3] / 2)
        s = clip(*ac, a[2], a[3], *bc, pad=0)
        t = clip(*bc, b[2], b[3], *ac, pad=0)
        fa, _, fb = str(r.get("card", "")).partition("-")
        out.append(f'<line x1="{s[0]:.0f}" y1="{s[1]:.0f}" x2="{t[0]:.0f}" y2="{t[1]:.0f}" stroke="{LIGHT["t2"]}" stroke-width="1.5"/>'
                   f'<text x="{s[0] + (t[0] - s[0]) * 0.12:.0f}" y="{s[1] + (t[1] - s[1]) * 0.12 - 4:.0f}" font-size="11" font-weight="600" fill="{LIGHT["t2"]}">{esc(fa)}</text>'
                   f'<text x="{t[0] - (t[0] - s[0]) * 0.12:.0f}" y="{t[1] - (t[1] - s[1]) * 0.12 - 4:.0f}" font-size="11" font-weight="600" fill="{LIGHT["t2"]}">{esc(fb)}</text>'
                   + (f'<text x="{(s[0] + t[0]) / 2:.0f}" y="{(s[1] + t[1]) / 2 - 5:.0f}" text-anchor="middle" font-size="10.5" fill="{MUTED}">{esc(cut(r.get("label"), 24))}</text>' if r.get("label") else ""))
    for e in ents:
        x, y, w, h = pos[e["id"]]
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#ffffff" stroke="{LIGHT["t2"]}" stroke-width="1.3"/>'
                   f'<path d="M{x},{y + HH} h{w}" stroke="{LINE}"/><rect x="{x + 1}" y="{y + 1}" width="{w - 2}" height="{HH - 1}" rx="5" fill="{LIGHT["t2"]}" fill-opacity="0.08"/>'
                   f'<text x="{x + 10}" y="{y + 19}" font-size="13" font-weight="600" fill="{INK}">{esc(cut(e.get("label"), 20))}</text>'
                   + (f'<text x="{x + w - 10}" y="{y + 19}" text-anchor="end" font-size="10" fill="{MUTED}" font-family="{esc(MONO)}">{esc(cut(e["table"], 14))}</text>' if e.get("table") else ""))
        for k, fd in enumerate(e.get("fields", [])):
            fy = y + HH + 15 + k * FH
            key = "PK" if fd.get("pk") else ("FK" if fd.get("fk") else "")
            out.append(f'<text x="{x + 10}" y="{fy}" font-size="11" fill="{INK}" font-family="{esc(MONO)}">'
                       f'{"<tspan font-weight=" + chr(34) + "700" + chr(34) + ">" if key == "PK" else ""}{esc(cut(fd.get("name"), 18))}{"</tspan>" if key == "PK" else ""}</text>'
                       f'<text x="{x + w - 10}" y="{fy}" text-anchor="end" font-size="10.5" fill="{MUTED}" font-family="{esc(MONO)}">{esc(cut(fd.get("type", ""), 12))}{" " + key if key else ""}</text>')
    return "\n".join(out) + "</svg>"


def svg_lifecycle(v, uid):
    sts = v.get("states", [])
    if not sts:
        return ""
    SW, SH, GX, per = 130, 40, 60, 5
    pos = {}
    for i, s in enumerate(sts):
        r, c = divmod(i, per)
        pos[s["id"]] = (40 + c * (SW + GX) + SW / 2, 60 + r * 130 + SH / 2)
    W = 80 + min(len(sts), per) * (SW + GX) - GX
    H = 60 + ((len(sts) - 1) // per + 1) * 130
    col = LIGHT["flow"]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" style="max-width:100%;height:auto;font-family:{esc(FONT)}">',
           f"<title>{esc(v.get('title'))}</title>", arrow_defs([(uid, col)])]
    for t in v.get("transitions", []):
        if t.get("from") not in pos or t.get("to") not in pos:
            continue
        (ax, ay), (bx, by) = pos[t["from"]], pos[t["to"]]
        back = bx < ax or (bx == ax and by < ay)
        bend = 46 if back else -40
        mx, my = (ax + bx) / 2, (ay + by) / 2 + bend
        sx, sy = clip(ax, ay, SW, SH, mx, my, pad=2)
        ex, ey = clip(bx, by, SW, SH, mx, my, pad=4)
        out.append(f'<path d="M{sx:.0f},{sy:.0f} Q{mx:.0f},{my:.0f} {ex:.0f},{ey:.0f}" fill="none" stroke="{col}" stroke-width="1.5" marker-end="url(#ah-{uid})"/>'
                   + (f'<text x="{mx:.0f}" y="{(my + (ay + by) / 2) / 2 + (16 if back else -8):.0f}" text-anchor="middle" font-size="11" fill="{INK}" font-family="{esc(MONO)}">{esc(cut(t.get("label"), 22))}</text>' if t.get("label") else ""))
    for s in sts:
        x, y = pos[s["id"]]
        out.append(f'<rect x="{x - SW / 2:.0f}" y="{y - SH / 2:.0f}" width="{SW}" height="{SH}" rx="20" fill="#ffffff" stroke="{col}" stroke-width="{2.4 if s.get("final") else 1.4}"/>'
                   f'<text x="{x:.0f}" y="{y + 4:.0f}" text-anchor="middle" font-size="12" font-weight="600" fill="{INK}" font-family="{esc(MONO)}">{esc(cut(s.get("label"), 16))}</text>')
        if s.get("initial"):
            out.append(f'<circle cx="{x - SW / 2 - 18:.0f}" cy="{y:.0f}" r="6" fill="{INK}"/><line x1="{x - SW / 2 - 12:.0f}" y1="{y:.0f}" x2="{x - SW / 2 - 3:.0f}" y2="{y:.0f}" stroke="{INK}" stroke-width="1.5"/>')
    return "\n".join(out) + "</svg>"


def svg_timeline(v, uid):
    evs = v.get("events", [])
    if not evs:
        return ""
    step = 150
    W, H, y = 60 + step * (len(evs) - 1) + 120, 150, 58
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" style="max-width:100%;height:auto;font-family:{esc(FONT)}">',
           f"<title>{esc(v.get('title'))}</title>", f'<line x1="30" y1="{y}" x2="{W - 30}" y2="{y}" stroke="{LINE}" stroke-width="2"/>']
    for i, e in enumerate(evs):
        x = 90 + i * step
        words, lines = str(e.get("label", "")).split(), [""]
        for w in words:
            if len(lines[-1]) + len(w) + 1 > 20 and lines[-1]:
                lines.append(w)
            else:
                lines[-1] = (lines[-1] + " " + w).strip()
        out.append(f'<circle cx="{x}" cy="{y}" r="7" fill="#ffffff" stroke="{LIGHT["t1"]}" stroke-width="2.5"/>'
                   f'<text x="{x}" y="{y - 18}" text-anchor="middle" font-size="11.5" font-weight="600" fill="{INK}">{esc(e.get("date"))}</text>'
                   f'<text x="{x}" y="{y - 32}" text-anchor="middle" font-size="10" fill="{MUTED}" font-family="{esc(MONO)}">{esc(str(e.get("commit"))[:7])}</text>')
        for k, ln in enumerate(lines[:3]):
            out.append(f'<text x="{x}" y="{y + 26 + k * 15}" text-anchor="middle" font-size="12" fill="{INK}">{esc(ln)}</text>')
    return "\n".join(out) + "</svg>"


def brief_html(m, repo):
    d = brief_data(m, repo)
    r = d["repo"]
    sec = f'style="margin:36px 0 10px;font-size:20px;font-weight:650;color:{INK};border-bottom:1px solid {LINE};padding-bottom:6px"'
    sub = f'style="margin:22px 0 6px;font-size:16px;font-weight:600;color:{INK}"'
    p = f'style="margin:6px 0 10px;color:{MUTED};font-size:14px;line-height:1.55"'
    th = f'style="text-align:left;padding:7px 10px;border-bottom:1px solid {LINE};font-size:12px;color:{MUTED};font-weight:600;text-transform:uppercase;letter-spacing:.04em"'
    td = f'style="padding:7px 10px;border-bottom:1px solid {SOFT};font-size:14px;color:{INK};vertical-align:top"'
    fig = f'style="margin:10px 0 18px;padding:14px;border:1px solid {LINE};border-radius:10px;background:#ffffff;overflow-x:auto"'
    pill = {"error": "#cf222e", "warning": "#9a6700", "info": "#0969da"}

    def table(head, rows, right=()):
        h = "".join(f'<th {th}>{esc(x)}</th>' for x in head)
        b = "".join("<tr>" + "".join(f'<td {td if i not in right else td[:-1] + ";text-align:right"+chr(34)}>{x}</td>' for i, x in enumerate(row)) + "</tr>" for row in rows)
        return f'<table style="border-collapse:collapse;width:100%;margin:8px 0 16px">{"<thead><tr>" + h + "</tr></thead>"}<tbody>{b}</tbody></table>'
    commit = str(r.get("commit", ""))[:7] or "working tree"
    stats = [("views", len(d["views"])), ("boxes", d["boxes"]), ("proven connections", d["proven"])]
    if d["cov"]:
        stats.append(("of source lines mapped", f"{d['cov']['pct']}%"))
    findings = (d["diag"] or {}).get("findings", [])
    stats.append(("findings", len(findings)) if d["diag"] else ("findings", "–"))
    H = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<title>{esc(r.get("name"))} · architecture brief</title>'
         f'<style>body{{margin:0;background:#ffffff;color:{INK};font-family:{FONT};-webkit-font-smoothing:antialiased}}'
         f'code{{font-family:{MONO};font-size:.9em;background:{SOFT};padding:1px 5px;border-radius:4px}}'
         f'details summary{{cursor:pointer;color:{MUTED};font-size:13px}}@media print{{.fig{{break-inside:avoid}}}}</style></head>'
         f'<body><main style="max-width:980px;margin:0 auto;padding:40px 28px 60px;font-family:{FONT};color:{INK}">',
         f'<div style="font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:{MUTED};font-weight:600">Architecture brief</div>',
         f'<h1 style="margin:6px 0 4px;font-size:32px;font-weight:700;letter-spacing:-.01em;color:{INK}">{esc(r.get("name"))}</h1>']
    if r.get("tagline"):
        H.append(f'<p style="margin:0 0 18px;font-size:17px;color:{MUTED}">{esc(r["tagline"])}</p>')
    H.append('<div style="display:flex;flex-wrap:wrap;gap:10px;margin:14px 0 6px">' + "".join(
        f'<div style="flex:1 1 140px;border:1px solid {LINE};border-radius:10px;padding:12px 14px;background:{SOFT}">'
        f'<div style="font-size:22px;font-weight:700;color:{INK}">{esc(v)}</div><div style="font-size:12px;color:{MUTED}">{esc(k)}</div></div>'
        for k, v in stats) + "</div>")
    H.append(f'<p {p}>Mapped by Archproof at commit <code>{esc(commit)}</code>. Every box, line range and connection below was checked against the code at that commit.</p>')
    H.append(f"<h2 {sec}>What it is</h2>")
    items = [n for n in d["root"].get("nodes", []) if n.get("summary")]
    H.append(table(["part", "what it does"], [[f"<strong>{esc(n.get('label'))}</strong>", esc(n["summary"]) + (f'<div style="color:{MUTED};font-size:13px;margin-top:3px">{esc(n["why"])}</div>' if n.get("why") else "")] for n in items]) if items else f"<p {p}>No summaries yet.</p>")
    H.append(f"<h2 {sec}>Levels</h2>")
    k = 0
    for vid, v in sorted(((a, b) for a, b in d["views"].items() if b.get("type") in ("map", "erd", "lifecycle", "timeline")),
                         key=lambda kv: (kv[1].get("level", 9), kv[0])):
        k += 1
        uid = f"v{k}"
        svg = {"map": lambda: svg_map(m, v, uid), "erd": lambda: svg_erd(v, uid), "lifecycle": lambda: svg_lifecycle(v, uid),
               "timeline": lambda: svg_timeline(v, uid)}[v["type"]]()
        H.append(f'<h3 {sub}>L{esc(v.get("level"))} · {esc(v.get("title"))} <span style="font-weight:400;color:{MUTED};font-size:13px">{esc(v["type"])}</span></h3>')
        if v.get("subtitle"):
            H.append(f"<p {p}>{esc(v['subtitle'])}</p>")
        H.append(f'<div class="fig" {fig}>{svg}</div>')
        H.append(f'<details><summary>Mermaid source</summary><pre style="font-family:{MONO};font-size:12px;background:{SOFT};padding:10px;border-radius:8px;overflow-x:auto">{esc(mermaid_any(m, v))}</pre></details>')
    if d["flows"]:
        H.append(f"<h2 {sec}>Flows</h2>")
        for i, (v, f) in enumerate(d["flows"]):
            H.append(f'<h3 {sub}>{esc(f.get("name", f.get("id")))}</h3>' + (f"<p {p}>{esc(f['description'])}</p>" if f.get("description") else ""))
            H.append(f'<div class="fig" {fig}>{svg_sequence(v, f, f"s{i}")}</div>')
    H.append(f"<h2 {sec}>Diagnosis</h2>")
    if not d["diag"]:
        H.append(f"<p {p}>Not run: pass the repo, or run diagnose.py --write first.</p>")
    elif not findings:
        H.append(f"<p {p}>No cycles, hubs, god files, layer breaks or orphans among the proven connections.</p>")
    else:
        rows = []
        for f in findings:
            ev = (f.get("evidence") or [{}])[0]
            rows.append([f'<span style="display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;font-weight:600;color:#ffffff;background:{pill.get(f["severity"], MUTED)}">{esc(f["severity"])}</span>',
                         esc(f["rule"]), esc(f.get("view", "")), esc(f["message"]) + (f'<div style="font-size:12px;color:{MUTED};margin-top:3px"><code>{esc(ev.get("file"))}:{esc(ev.get("lines"))}</code></div>' if ev.get("file") else "")])
        H.append(table(["severity", "rule", "view", "finding"], rows))
    H.append(f"<h2 {sec}>Coverage</h2>")
    if d["cov"]:
        c = d["cov"]
        H.append(f"<p {p}>{c['covered']} of {c['files']} source files are on the map, covering {c['pct']}% of source lines.</p>")
        if c["gaps"]:
            H.append(table(["largest unmapped folder", "lines"], [[f"<code>{esc(g)}/</code>", str(n)] for g, n in c["gaps"]], right=(1,)))
    else:
        H.append(f"<p {p}>Not measured: pass the repo with --repo.</p>")
    H.append(f"<h2 {sec}>Charts</h2>")
    if d["groups"]:
        H.append(f'<h3 {sub}>Boxes per group</h3><div class="fig" {fig}>{svg_bars([(g, n, SERIES[i % len(SERIES)]) for i, (g, n) in enumerate(d["groups"])])}</div>')
    if d["kinds"]:
        H.append(f'<h3 {sub}>Connections by kind</h3><div class="fig" {fig}>{svg_donut(d["kinds"], "Connections by kind")}</div>')
    if d["langs"]:
        H.append(f'<h3 {sub}>Files by language</h3><div class="fig" {fig}>{svg_bars([(g, n, SERIES[i % len(SERIES)]) for i, (g, n) in enumerate(d["langs"])], " files")}</div>')
    H.append(f'<p style="margin-top:40px;font-size:12px;color:{MUTED}">Generated by Archproof from the model of {esc(r.get("name"))} at <code>{esc(commit)}</code>. Charts are inline SVG: no scripts, no network.</p></main></body></html>')
    return "\n".join(H) + "\n"


def main():
    a = sys.argv[1:]
    if not a or not ("--mermaid" in a or "--excalidraw" in a or "--sequence" in a or "--diagrams" in a or "--brief" in a):
        sys.exit(__doc__.strip())
    m = json.load(open(a[0], encoding="utf-8"))
    view = a[a.index("--view") + 1] if "--view" in a else None
    if view and view not in m["views"]:
        sys.exit(f"export: {view!r} is not a view")
    vtype = m["views"][view].get("type") if view else None
    if view and ("--excalidraw" in a or "--diagrams" in a) and vtype != "map":
        sys.exit(f"export: {view!r} is not a map view")
    if view and "--mermaid" in a and vtype not in ("map", "erd", "lifecycle", "timeline"):
        sys.exit(f"export: {view!r} has no Mermaid form (map, erd, lifecycle and timeline views do)")
    if "--brief" in a:
        out = a[a.index("--brief") + 1]
        import os
        path = m.get("repo", {}).get("path") or ""
        repo = a[a.index("--repo") + 1] if "--repo" in a else (path if os.path.isabs(path) else None)  # "." means nothing here
        open(out, "w", encoding="utf-8").write(brief_html(m, repo) if out.lower().endswith((".html", ".htm")) else brief_md(m, repo))
        print(out)
    if "--mermaid" in a:
        out = a[a.index("--mermaid") + 1]
        open(out, "w", encoding="utf-8").write(mermaid_any(m, m["views"][view]) if view else mermaid_all(m))
        print(out)
    if "--sequence" in a:
        out = a[a.index("--sequence") + 1]
        open(out, "w", encoding="utf-8").write(sequence_all(m))
        print(out)
    if "--diagrams" in a:
        out = a[a.index("--diagrams") + 1]
        maps = [m["views"][view]] if view else [v for _, v in sorted(m["views"].items(), key=lambda kv: kv[1].get("level", 9)) if v.get("type") == "map"]
        open(out, "w", encoding="utf-8").write(diagrams_code(m, maps))
        print(out)
        if "--render" in a:
            import os
            import subprocess
            d = os.path.dirname(os.path.abspath(out))
            import deps
            r = subprocess.run([sys.executable, os.path.abspath(out)], cwd=d, capture_output=True, text=True, env=deps.child_env())
            if r.returncode:
                last = (r.stderr.strip().splitlines() or ["no output"])[-1]
                sys.exit(f"export: rendering failed: {last}\n  fix: run python3 setup.py (installs diagrams and says how to get Graphviz's `dot`)")
            print("rendered", len(maps), "PNG(s) in", d)
    if "--excalidraw" in a:
        out = a[a.index("--excalidraw") + 1]
        open(out, "w", encoding="utf-8").write(excalidraw_view(m, m["views"][view or m["root"]]))
        print(out)


if __name__ == "__main__":
    main()
