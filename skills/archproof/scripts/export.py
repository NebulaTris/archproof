"""Convert a Archproof model into other formats.

Usage:
  python3 export.py <model.json> --mermaid <out.md>              every map level, as Mermaid blocks in Markdown
  python3 export.py <model.json> --mermaid <out.mmd> --view <id>  one map as a plain Mermaid file
  python3 export.py <model.json> --excalidraw <out.excalidraw> [--view <id>]   one map (default: the root)
  python3 export.py <model.json> --sequence <out.md>             every flow as a Mermaid sequenceDiagram
  python3 export.py <model.json> --diagrams <out.py> [--view <id>] [--render]
                                         Diagrams (diagrams.mingrammer.com) code, every map or one;
                                         --render runs it (needs `pip install diagrams` and Graphviz)

The chart itself converts too (Download menu, bottom right) and uses its routed layout; this
script places boxes on the model's col/row grid, so it needs no browser.
"""
import json
import re
import sys
import time

PALETTE = {"flow": "#26CD94", "acc": "#F5C542", "ko": "#FF7F7C", "t1": "#5CC8FF", "t2": "#C08CFF",
           "t3": "#FF9EDB", "hi": "#A9BCCB", "dim": "#7FA196"}


def mid(s):
    return "n_" + re.sub(r"[^\w]", "_", str(s))


def txt(s):
    return re.sub(r"[\[\]{}()<>|]", " ", str(s or "").replace('"', "'")).strip()


def mermaid_view(m, v):
    def shape(n):
        t = txt(n["label"]) + (f"<br/><small>{txt(n['sub'])}</small>" if n.get("sub") else "")
        return {"store": f'[("{t}")]', "external": f'[/"{t}"/]', "actor": f'(["{t}"])', "hub": f'(("{t}"))'}.get(n.get("shape"), f'["{t}"]')
    out = ["flowchart LR"]
    for g in v.get("groups", []):
        out.append(f'  subgraph {mid("g_" + g["id"])}["{txt(g["label"])}"]')
        out += [f"    {mid(n['id'])}{shape(n)}" for n in v.get("nodes", []) if n.get("group") == g["id"]]
        out.append("  end")
    for e in v.get("edges", []):
        lab = f'|"{txt(e["label"])}"|' if e.get("label") else ""
        out.append(f"  {mid(e['from'])} -->{lab} {mid(e['to'])}")
    colors = {l["kind"]: PALETTE.get(l.get("color"), "#999") for l in m.get("legend", [])}
    for i, e in enumerate(v.get("edges", [])):
        if e.get("kind") in colors:
            out.append(f"  linkStyle {i} stroke:{colors[e['kind']]}")
    for n in v.get("nodes", []):
        if "ai" in (n.get("tags") or []):
            out.append(f"  style {mid(n['id'])} stroke-width:2px,stroke:{PALETTE['t2']}")
    return "\n".join(out) + "\n"


def mermaid_all(m):
    out = [f"# {m['repo']['name']} architecture", "", m["repo"].get("tagline", ""), ""]
    maps = sorted(((k, v) for k, v in m["views"].items() if v.get("type") == "map"), key=lambda kv: kv[1].get("level", 9))
    for _, v in maps:
        out += [f"## L{v.get('level')} · {v.get('title')}", "", v.get("subtitle", ""), "", "```mermaid", mermaid_view(m, v).rstrip(), "```", ""]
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
DIAGRAM_THEME = {"bg": "#061F2C", "ink": "#D6E7DF", "panel": "#082636", "line": "#21485A", "edge": "#26CD94",
                 "muted": "#7FA196", "font": "Inter", "mono": "JetBrains Mono"}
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


def diagrams_node(n):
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
    used = sorted({diagrams_node(n) for v in views for n in v.get("nodes", [])})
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
                L.append(f"{pad}{mid(n['id'])} = {diagrams_node(n).rsplit('.', 1)[1]}({pystr(label)})")
        for g in [n for n in nodes if n.get("group") not in {x.get("id") for x in v.get("groups", [])}] if v.get("groups") else []:
            L.append(f"    {mid(g['id'])} = {diagrams_node(g).rsplit('.', 1)[1]}({pystr(g.get('label', g['id']))})")
        for e in v.get("edges", []):
            ev = e.get("evidence") or {}
            where = f"  # {ev.get('file')}:{ev.get('lines')}" if ev.get("file") else ""
            attrs = [f"label={pystr(e['label'])}"] if e.get("label") else []
            if e.get("kind") == "lib":
                attrs.append(f"color={pystr(t['muted'])}")
            L.append(f"    {mid(e['from'])} >> Edge({', '.join(attrs + ['**LINK'])}) >> {mid(e['to'])}{where}")
        L.append("")
    return "\n".join(L)


def main():
    a = sys.argv[1:]
    if not a or not ("--mermaid" in a or "--excalidraw" in a or "--sequence" in a or "--diagrams" in a):
        sys.exit(__doc__.strip())
    m = json.load(open(a[0], encoding="utf-8"))
    view = a[a.index("--view") + 1] if "--view" in a else None
    if view and (view not in m["views"] or m["views"][view].get("type") != "map"):
        sys.exit(f"export: {view!r} is not a map view")
    if "--mermaid" in a:
        out = a[a.index("--mermaid") + 1]
        open(out, "w", encoding="utf-8").write(mermaid_view(m, m["views"][view]) if view else mermaid_all(m))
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
            r = subprocess.run([sys.executable, os.path.abspath(out)], cwd=d, capture_output=True, text=True)
            if r.returncode:
                sys.exit("export: rendering failed (is `diagrams` installed, and Graphviz's `dot` on PATH?)\n" + r.stderr[-800:])
            print("rendered", len(maps), "PNG(s) in", d)
    if "--excalidraw" in a:
        out = a[a.index("--excalidraw") + 1]
        open(out, "w", encoding="utf-8").write(excalidraw_view(m, m["views"][view or m["root"]]))
        print(out)


if __name__ == "__main__":
    main()
