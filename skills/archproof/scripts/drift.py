"""Check an existing architecture diagram against a Archproof model (and so against the code).

Usage: python3 drift.py <model.json> <diagram> [--json]

<diagram> is a Mermaid flowchart (.mmd, .md with ```mermaid blocks), an Excalidraw file
(.excalidraw), a draw.io file (.drawio / .xml, compressed or not, or a .drawio.svg / .drawio.png
with the diagram embedded) or PlantUML (.puml / .plantuml, component, deployment or class style). Boxes are matched to the
model's boxes by label, id or file name; arrows to the model's evidence-backed edges.

Reports:
  matched boxes, and boxes the code map has no counterpart for (stale or renamed?)
  arrows the code proves, arrows it does not (wrong, outdated, or drawn from memory),
  and proven connections between drawn boxes that the diagram leaves out.
Exit code 0 when the diagram fully agrees, 1 when it has drift, 2 when it cannot be read.

Two commits instead of a diagram:
  python3 drift.py <model.json> --base <sha> [--head <sha>] [--repo <dir>] [--check] [--json]
re-scaffolds both commits (each in a temporary detached worktree, always removed) and lists the
proven module-to-module connections that were added or removed, each with its import line. --head
defaults to HEAD, --repo to the model's repo.path. Added connections are checked against the
model's diagnosis.rules (layers and forbid, as in diagnose.py, matched by the model's own groups
and labels for the same file), and import cycles among the modules that the base did not have are
listed as new cycles. Exit 0; with --check, 1 when an added connection crosses the rules or a new
cycle appears; 2 when a commit or the scaffold fails.
"""
import base64
import difflib
import json
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path


def norm(s):
    s = re.split(r"<br\s*/?>|\n", str(s or ""), flags=re.I)[0]
    s = re.sub(r"<[^>]+>", " ", s).lower()
    s = re.sub(r"\.(py|js|ts|tsx|jsx|go|rs|java|rb|kt|cs|php)\b", "", s)
    return re.sub(r"[^a-z0-9]+", "", s)


# ---------- readers: each returns (boxes {id: label}, arrows [(from_id, to_id, label)]) ----------

def label_of(shape):
    inner = re.sub(r"^[\[\(\{>/\\]+|[\]\)\}/\\]+$", "", shape.strip())
    return re.split(r"<br\s*/?>", inner.strip().strip('"\''), flags=re.I)[0].strip('"\' ')


def read_mermaid(text):
    blocks = re.findall(r"```mermaid\s*\n(.*?)```", text, re.S) or [text]
    boxes, arrows = {}, []
    shape = r"(\[\[.*?\]\]|\[\(.*?\)\]|\(\(.*?\)\)|\(\[.*?\]\)|\[/.*?/\]|\[\\.*?\\\]|\[.*?\]|\(.*?\)|\{\{.*?\}\}|\{.*?\}|>.*?\])"
    node = re.compile(r"([A-Za-z_][\w.-]*)\s*" + shape + r"?")
    edge = re.compile(r"(--\s+[^->|]+?\s+-->|-{2,}>|-\.+->|={2,}>|-{2,}|-\.+-|={2,})")
    for bi, block in enumerate(blocks):
        for raw in block.splitlines():
            line = raw.strip().rstrip(";")
            if not line or line.startswith(("%%", "flowchart", "graph", "classDef", "class ", "style ", "linkStyle", "click ", "end", "direction")):
                continue
            if line.startswith("subgraph"):
                continue
            parts = edge.split(line)
            if len(parts) >= 3:
                ids = []
                for k in range(0, len(parts), 2):
                    seg = parts[k].strip()
                    label = ""
                    m = re.match(r"\|([^|]*)\|\s*(.*)", seg)
                    if m:
                        label, seg = m.group(1), m.group(2)
                    nm = node.match(seg)
                    if not nm:
                        ids.append((None, label))
                        continue
                    nid, sh = f"{bi}:{nm.group(1)}", nm.group(2)
                    if sh:
                        boxes[nid] = label_of(sh)
                    else:
                        boxes.setdefault(nid, nid.split(':', 1)[1])
                    ids.append((nid, label))
                for k in range(1, len(ids)):
                    a, b = ids[k - 1][0], ids[k][0]
                    op = parts[2 * k - 1]
                    lab = ids[k][1] or (re.sub(r"^--\s*|\s*-->$", "", op).strip() if re.match(r"--\s*[^->]", op) else "")
                    if a and b:
                        arrows.append((a, b, lab))
            else:
                nm = node.match(line)
                if nm and nm.group(2):
                    boxes[f"{bi}:{nm.group(1)}"] = label_of(nm.group(2))
    return boxes, arrows


def read_excalidraw(text):
    d = json.loads(text)
    els = [e for e in d.get("elements", []) if not e.get("isDeleted")]
    texts = {}
    for e in els:
        if e.get("type") == "text" and e.get("containerId"):
            texts[e["containerId"]] = e.get("text", "")
    boxes, arrows = {}, []
    for e in els:
        if e.get("type") in ("rectangle", "ellipse", "diamond") and e["id"] in texts:
            boxes[e["id"]] = texts[e["id"]]
    for e in els:
        if e.get("type") in ("arrow", "line"):
            s = (e.get("startBinding") or {}).get("elementId")
            t = (e.get("endBinding") or {}).get("elementId")
            if s in boxes and t in boxes:
                arrows.append((s, t, texts.get(e["id"], "")))
    return boxes, arrows


def read_drawio(text):
    root = ET.fromstring(text)
    diagrams = root.findall(".//diagram")
    models = []
    for dg in diagrams:
        inner = list(dg)
        if inner:
            models.append(inner[0])
        elif (dg.text or "").strip():
            raw = base64.b64decode(dg.text.strip())
            xml = urllib.parse.unquote(zlib.decompress(raw, -15).decode("utf-8"))
            models.append(ET.fromstring(xml))
    if not diagrams:
        models = [root]
    boxes, arrows = {}, []
    for mdl in models:
        cells = mdl.findall(".//mxCell")
        for c in cells:
            if c.get("vertex") == "1" and (c.get("value") or "").strip():
                boxes[c.get("id")] = c.get("value")
        for c in cells:
            if c.get("edge") == "1" and c.get("source") in boxes and c.get("target") in boxes:
                arrows.append((c.get("source"), c.get("target"), re.sub(r"<[^>]+>", "", c.get("value") or "")))
    return boxes, arrows


PUML_DECL = re.compile(r'^\s*(?:component|node|database|actor|participant|rectangle|class|interface|queue|cloud|frame|storage|artifact|boundary|control|entity|collections|usecase|file|folder|agent|card|hexagon|person|system|container|component_ext|container_db)\s+(?:"([^"]+)"|\[([^\]]+)\]|([\w.$:/-]+))(?:\s+as\s+([\w.$-]+))?', re.I)
PUML_ARROW = re.compile(r'^\s*(\[[^\]]+\]|"[^"]+"|[\w.$:/-]+)\s*(<?[-.=]+(?:\[[^\]]*\]|left|right|up|down)?[-.=]*>?)\s*(\[[^\]]+\]|"[^"]+"|[\w.$:/-]+)\s*(?::\s*(.*))?$')


def read_plantuml(text):
    boxes, arrows, alias = {}, [], {}
    for line in text.splitlines():
        line = line.split("'", 1)[0] if not line.strip().startswith("'") else ""
        if not line.strip() or line.strip().startswith(("@", "skinparam", "!", "title", "note", "end", "}", "left to right", "top to bottom")):
            continue
        bd = re.match(r'^\s*\[([^\]]+)\](?:\s+as\s+([\w.$-]+))?\s*$', line)
        if bd:
            boxes[bd.group(2) or bd.group(1)] = bd.group(1)
            alias[bd.group(1)] = bd.group(2) or bd.group(1)
            continue
        d = PUML_DECL.match(line)
        if d:
            label = d.group(1) or d.group(2) or d.group(3)
            bid = d.group(4) or label
            boxes[bid] = label
            alias[label] = bid
            continue
        a = PUML_ARROW.match(line)
        if a and (">" in a.group(2) or "<" in a.group(2)):
            def ident(t):
                t = t.strip()
                lab = t.strip('[]"')
                bid = alias.get(lab, lab) if (t.startswith("[") or t.startswith('"')) else t
                boxes.setdefault(bid, lab)
                return bid
            x, y = ident(a.group(1)), ident(a.group(3))
            if a.group(2).startswith("<") and not a.group(2).endswith(">"):
                x, y = y, x
            arrows.append((x, y, (a.group(4) or "").strip()))
    return boxes, arrows


def drawio_embedded(path):
    """The diagram XML inside a .drawio.svg (content attribute) or .drawio.png (text chunk)."""
    raw = Path(path).read_bytes()
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        i = 8
        while i < len(raw):
            n = int.from_bytes(raw[i:i + 4], "big")
            kind, data = raw[i + 4:i + 8], raw[i + 8:i + 8 + n]
            if kind == b"tEXt" and data.startswith(b"mxfile\x00"):
                return urllib.parse.unquote(data[7:].decode("latin-1"))
            if kind == b"zTXt" and data.startswith(b"mxfile\x00"):
                return urllib.parse.unquote(zlib.decompress(data[8:]).decode("latin-1"))
            if kind == b"iTXt" and data.startswith(b"mxfile\x00"):
                return urllib.parse.unquote(data.split(b"\x00", 4)[-1].decode("utf-8"))
            i += 12 + n
        raise ValueError("no draw.io diagram embedded in this PNG (export it with 'Include a copy of my diagram')")
    text = raw.decode("utf-8", errors="replace")
    m = re.search(r'content="([^"]+)"', text)
    if not m:
        raise ValueError("no draw.io diagram embedded in this SVG")
    import html
    return html.unescape(m.group(1))


def read_diagram(path):
    low = path.lower()
    if low.endswith((".drawio.png", ".drawio.svg")) or low.endswith(".png"):
        return "draw.io", read_drawio(drawio_embedded(path))
    text = Path(path).read_text(encoding="utf-8")
    if low.endswith((".puml", ".plantuml", ".pu", ".iuml", ".wsd")) or "@startuml" in text:
        return "plantuml", read_plantuml(text)
    if text.lstrip().startswith("<svg") and "mxfile" in text:
        return "draw.io", read_drawio(drawio_embedded(path))
    if low.endswith(".excalidraw") or text.lstrip().startswith("{"):
        return "excalidraw", read_excalidraw(text)
    if low.endswith((".drawio", ".xml")) or text.lstrip().startswith("<"):
        return "draw.io", read_drawio(text)
    return "mermaid", read_mermaid(text)


# ---------- matching ----------

def model_index(m):
    nodes, edges = {}, set()
    for vid, v in m.get("views", {}).items():
        if v.get("type") != "map":
            continue
        for n in v.get("nodes", []):
            key = (vid, n["id"])
            keys = {norm(n.get("label")), norm(n["id"])}
            if n.get("file"):
                keys.add(norm(Path(n["file"].rstrip("/")).name))
            nodes[key] = {"label": n.get("label"), "keys": {k for k in keys if k}, "level": v.get("level", 9)}
        for e in v.get("edges", []):
            edges.add(((vid, e["from"]), (vid, e["to"]), bool(e.get("evidence")), e.get("label", "")))
    return nodes, edges


def match_box(label, nodes):
    """All model boxes a diagram box could be, best first (a name can exist at several levels)."""
    k = norm(label)
    if not k:
        return []
    exact = [key for key, n in nodes.items() if k in n["keys"]]
    if exact:
        return sorted(exact, key=lambda key: nodes[key]["level"])
    best, score = None, 0.0
    for key, n in nodes.items():
        for nk in n["keys"]:
            r = difflib.SequenceMatcher(None, k, nk).ratio()
            if r > score:
                best, score = key, r
    if score >= 0.82:
        return [best]
    # a diagram often names part of a box ("train.bin" for "train.bin / val.bin")
    part = [key for key, n in nodes.items() if len(k) >= 5 and any(nk.startswith(k) or k.startswith(nk) and len(nk) >= 5 for nk in n["keys"])]
    return sorted(part, key=lambda key: nodes[key]["level"])


# ---------- drift between two commits ----------

def connections(m):
    """Proven module-to-module connections in a scaffold: {(from file/label, to file/label): (from node, to node, edge)}."""
    out = {}
    for vid, v in m.get("views", {}).items():
        if v.get("type") != "map" or v.get("level") != 2:
            continue
        nodes = {n["id"]: n for n in v.get("nodes", [])}
        for e in v.get("edges", []):
            a, b = nodes.get(e.get("from")), nodes.get(e.get("to"))
            if not a or not b or not e.get("evidence") or not all(x.get("shape") in ("box", "class", "hub") for x in (a, b)):
                continue
            out.setdefault((a.get("file") or a.get("label"), b.get("file") or b.get("label")), (a, b, e))
    return out


def cycles(conns, sccs):
    """Strongly connected sets of 2+ modules over the connections: [(frozenset of keys, [(a, b, e) inside it])]."""
    adj, info = {}, {}
    for (ka, kb), t in conns.items():
        if ka != kb:
            adj.setdefault(ka, []).append(kb)
            info[(ka, kb)] = t
    keys = sorted({k for pair in conns for k in pair if pair[0] != pair[1]}, key=str)
    out = []
    for comp in sccs(keys, adj):
        if len(comp) > 1:
            members = frozenset(comp)
            out.append((members, [info[p] for p in sorted(info, key=str) if p[0] in members and p[1] in members]))
    return out


def two_commits(args, flags):
    """drift.py <mapPath> --base <sha> [--head <sha>] [--repo <dir>] [--check] [--json]"""
    import pr  # worktree + scaffold helpers
    import diagnose

    def opt(name):
        return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else None
    pos = [x for i, x in enumerate(args) if not x.startswith("--") and not (i > 0 and args[i - 1] in ("--base", "--head", "--repo"))]
    if len(pos) != 1:
        sys.exit(__doc__.strip())
    try:
        m = json.load(open(pos[0], encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"drift: cannot read {pos[0]}: {e}")
        sys.exit(2)
    repo = opt("--repo") or m.get("repo", {}).get("path") or "."
    base, head = pr.resolve(repo, opt("--base")), pr.resolve(repo, opt("--head") or "HEAD")
    if not base or not head:
        print(f"drift: {opt('--base') if not base else opt('--head')} is not a commit in {repo}")
        sys.exit(2)
    try:
        cb, ch = connections(pr.scaffold_at(repo, base)), connections(pr.scaffold_at(repo, head))
    except RuntimeError as e:
        print(f"drift: {e}")
        sys.exit(2)
    rules = (m.get("diagnosis") or {}).get("rules") or {}
    # match scaffold boxes to the map's own boxes by file, so the rules see the map's groups and labels
    own = {}
    for v in m.get("views", {}).values():
        if v.get("type") == "map":
            groups = {g["id"]: g for g in v.get("groups", [])}
            for n in v.get("nodes", []):
                if n.get("file"):
                    own.setdefault(n["file"], (n, groups))

    def breaks(a, b):
        na, ga = own.get(a.get("file"), (a, {}))
        nb, gb = own.get(b.get("file"), (b, {}))
        match = lambda n, p: diagnose.matcher({"groups": list(ga.values()) + list(gb.values())})(n, p) or diagnose.matcher({})(n, p)  # noqa: E731
        return diagnose.layer_breaks(rules, na, nb, match) if rules else []

    def row(k, t, side):
        a, b, e = t
        ev = e.get("evidence", {})
        return {"from": a.get("label"), "to": b.get("label"), "fromFile": a.get("file"), "toFile": b.get("file"),
                "evidence": {"commit": side, **{x: ev[x] for x in ("file", "lines", "match") if x in ev}},
                "breaks": breaks(a, b) if side == head else []}
    added = [row(k, ch[k], head) for k in ch if k not in cb]
    removed = [row(k, cb[k], base) for k in cb if k not in ch]
    crossing = [x for x in added if x["breaks"]]
    old = {c for c, _ in cycles(cb, diagnose.sccs)}
    new_cycles = [{"parts": sorted({str(n.get("label")) for t in inner for n in t[:2]}),
                   "links": [row(None, t, head) for t in inner]} for c, inner in cycles(ch, diagnose.sccs) if c not in old]
    for c in new_cycles:
        for x in c["links"]:
            x.pop("breaks", None)
    report = {"base": base, "head": head, "added": added, "removed": removed, "unchanged": len(set(cb) & set(ch)),
              "rules": rules, "crossing": len(crossing), "new_cycles": new_cycles}
    if "--json" in flags:
        print(json.dumps(report, indent=1, ensure_ascii=False))
    else:
        print(f"connections {base[:10]} → {head[:10]}: {len(added)} added, {len(removed)} removed, {report['unchanged']} unchanged"
              + (f"; {len(crossing)} added cross diagnosis.rules" if rules else " (no diagnosis.rules to check against)"))
        for x in added:
            ev = x["evidence"]
            print(f"  + {x['from']} → {x['to']}  [{ev.get('file')}:{ev.get('lines')}] {ev.get('match', '')}")
            for why in x["breaks"]:
                print(f"      ✗ {why}")
        for x in removed:
            ev = x["evidence"]
            print(f"  - {x['from']} → {x['to']}  [was {ev.get('file')}:{ev.get('lines')} at {base[:7]}]")
        for c in new_cycles:
            print(f"  ✗ new cycle: {', '.join(map(str, c['parts']))}")
            for x in c["links"]:
                ev = x["evidence"]
                print(f"      {x['from']} → {x['to']}  [{ev.get('file')}:{ev.get('lines')}] {ev.get('match', '')}")
    sys.exit(1 if "--check" in flags and (crossing or new_cycles) else 0)


def main():
    if "--base" in sys.argv[1:]:
        flags = {a for a in sys.argv[1:] if a in ("--json", "--check")}
        return two_commits([a for a in sys.argv[1:] if a not in flags], flags)
    args = [a for a in sys.argv[1:] if a != "--json"]
    if len(args) != 2:
        sys.exit(__doc__.strip())
    m = json.load(open(args[0], encoding="utf-8"))
    try:
        kind, (boxes, arrows) = read_diagram(args[1])
    except Exception as e:  # noqa: BLE001 - report any unreadable diagram plainly
        print(f"drift: cannot read {args[1]}: {e}")
        sys.exit(2)
    if not boxes:
        print(f"drift: no boxes found in {args[1]}: is it a {kind} diagram with at least one box?")
        sys.exit(2)
    nodes, edges = model_index(m)
    mapping = {bid: match_box(lab, nodes) for bid, lab in boxes.items()}
    lab_of = lambda key: nodes[key]["label"] if key else "?"  # noqa: E731
    # edges keyed by node label so the same part in different views counts once
    proven = {}
    for a, b, has_ev, lab in edges:
        proven.setdefault((nodes[a]["label"], nodes[b]["label"]), []).append(has_ev)
    confirmed, unproven, unknown, flipped = [], [], [], set()
    drawn = set()
    chosen = {bid: c[0] for bid, c in mapping.items() if c}
    for a, b, lab in arrows:
        ca, cb = mapping.get(a) or [], mapping.get(b) or []
        if not ca or not cb:
            unknown.append((boxes.get(a, a), boxes.get(b, b), lab))
            continue
        # prefer the reading of an ambiguous name that the code proves, then the reversed one
        pairs = [(x, y) for x in ca for y in cb]
        ka, kb = next(((x, y) for x, y in pairs if (lab_of(x), lab_of(y)) in proven), None) or \
            next(((x, y) for x, y in pairs if (lab_of(y), lab_of(x)) in proven), pairs[0])
        chosen[a], chosen[b] = ka, kb
        pair = (lab_of(ka), lab_of(kb))
        drawn.add(pair)
        if pair in proven:
            confirmed.append((boxes[a], boxes[b], lab, any(proven[pair])))
        elif (pair[1], pair[0]) in proven:
            unproven.append((boxes[a], boxes[b], lab, "drawn the wrong way round: the code goes " + f"{pair[1]} → {pair[0]}"))
            flipped.add((pair[1], pair[0]))
        else:
            unproven.append((boxes[a], boxes[b], lab, "no such connection in the code map"))
    drawn_labels = {lab_of(k) for k in chosen.values()}
    # a reversed arrow is already reported as "the wrong way round", so its code direction is not "missing" too
    missing = sorted({p for p, ev in proven.items() if p[0] in drawn_labels and p[1] in drawn_labels and p not in drawn
                      and p not in flipped and any(ev)})
    unmatched = sorted(lab for bid, lab in boxes.items() if not mapping[bid])
    report = {
        "diagram": args[1], "format": kind,
        "boxes": len(boxes), "boxes_matched": len(boxes) - len(unmatched), "boxes_unmatched": unmatched,
        "arrows": len(arrows), "arrows_confirmed": [{"from": a, "to": b, "label": l, "evidence": ev} for a, b, l, ev in confirmed],
        "arrows_unproven": [{"from": a, "to": b, "label": l, "why": w} for a, b, l, w in unproven],
        "arrows_unmatched": [{"from": a, "to": b, "label": l} for a, b, l in unknown],
        "missing_from_diagram": [{"from": a, "to": b} for a, b in missing],
    }
    if "--json" in sys.argv:
        print(json.dumps(report, indent=1, ensure_ascii=False))
    else:
        print(f"{kind} diagram: {report['boxes_matched']}/{len(boxes)} boxes match the code map, "
              f"{len(confirmed)}/{len(arrows)} arrows are proven by code")
        for lab in unmatched:
            print(f"  ? box not in the code map: {lab!r} (stale, renamed, or not code?)")
        for a, b, l, w in unproven:
            print(f"  ✗ {a} → {b}{' (' + l + ')' if l else ''}: {w}")
        for a, b, l in unknown:
            print(f"  ? {a} → {b}: one end is not in the code map")
        for a, b in missing:
            print(f"  + missing from the diagram: {a} → {b} (proven in code)")
        if not (unmatched or unproven or unknown or missing):
            print("  ✓ the diagram agrees with the code")
    sys.exit(0 if not (unmatched or unproven or unknown or missing) else 1)


if __name__ == "__main__":
    main()
