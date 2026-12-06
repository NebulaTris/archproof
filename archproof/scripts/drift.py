"""Check an existing architecture diagram against a Archproof model (and so against the code).

Usage: python3 drift.py <model.json> <diagram> [--json]

<diagram> is a Mermaid flowchart (.mmd, .md with ```mermaid blocks), an Excalidraw file
(.excalidraw) or a draw.io file (.drawio / .xml, compressed or not). Boxes are matched to the
model's boxes by label, id or file name; arrows to the model's evidence-backed edges.

Reports:
  matched boxes, and boxes the code map has no counterpart for (stale or renamed?)
  arrows the code proves, arrows it does not (wrong, outdated, or drawn from memory),
  and proven connections between drawn boxes that the diagram leaves out.
Exit code 0 when the diagram fully agrees, 1 when it has drift, 2 when it cannot be read.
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


def read_diagram(path):
    text = Path(path).read_text(encoding="utf-8")
    low = path.lower()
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


def main():
    args = [a for a in sys.argv[1:] if a != "--json"]
    if len(args) != 2:
        sys.exit(__doc__.strip())
    m = json.load(open(args[0], encoding="utf-8"))
    try:
        kind, (boxes, arrows) = read_diagram(args[1])
    except Exception as e:  # noqa: BLE001 - report any unreadable diagram plainly
        print(f"drift: cannot read {args[1]}: {e}")
        sys.exit(2)
    nodes, edges = model_index(m)
    mapping = {bid: match_box(lab, nodes) for bid, lab in boxes.items()}
    lab_of = lambda key: nodes[key]["label"] if key else "?"  # noqa: E731
    # edges keyed by node label so the same part in different views counts once
    proven = {}
    for a, b, has_ev, lab in edges:
        proven.setdefault((nodes[a]["label"], nodes[b]["label"]), []).append(has_ev)
    confirmed, unproven, unknown = [], [], []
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
        else:
            unproven.append((boxes[a], boxes[b], lab, "no such connection in the code map"))
    drawn_labels = {lab_of(k) for k in chosen.values()}
    missing = sorted({p for p, ev in proven.items() if p[0] in drawn_labels and p[1] in drawn_labels and p not in drawn and any(ev)})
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
