#!/usr/bin/env python3
"""Start from a team's existing diagram: keep its boxes and names, keep only the arrows the code proves.

Usage: python3 import_diagram.py <repo-dir> <diagram> [--title "Our architecture"] [--view imported]

<diagram>: Mermaid (.mmd / Markdown), Excalidraw, draw.io (.drawio / .xml / .drawio.svg / .drawio.png)
or PlantUML (.puml). The repo's model must exist (run scaffold.py first, or map the repo).

Adds one map view to the model, a child of the system view, drawn in the diagram's own words:
  - each diagram box becomes a box; matched boxes take the code map's file, lines, drill-down and
    group; boxes with no counterpart in the code go in a "Not found in the code" group, tagged
  - each arrow the code proves is kept, with its evidence
  - an arrow drawn the wrong way round is kept the way the code goes, and its label says so
  - an arrow the code does not prove is left out and listed
  - proven connections between drawn boxes that the diagram missed are added
Then run validate.py, optimize_layout.py and build.py as usual. Prints what changed.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import drift  # noqa: E402


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__.strip())
    repo, diagram = a[0], a[1]
    title = a[a.index("--title") + 1] if "--title" in a else None
    vid = a[a.index("--view") + 1] if "--view" in a else "imported"
    info = json.loads(subprocess.check_output([sys.executable, str(HERE / "repo_info.py"), repo]))
    if not os.path.exists(info["mapPath"]):
        sys.exit(f"import: no model at {info['mapPath']} yet; run scaffold.py {repo} first, then import")
    m = json.load(open(info["mapPath"], encoding="utf-8"))
    kind, (boxes, arrows) = drift.read_diagram(diagram)
    nodes, edges = drift.model_index(m)
    views = m["views"]
    full = {(vid2, n["id"]): n for vid2, v in views.items() if v.get("type") == "map" for n in v.get("nodes", [])}
    edge_of = {}
    for vid2, v in views.items():
        if v.get("type") != "map":
            continue
        for e in v.get("edges", []):
            if e.get("evidence"):
                edge_of.setdefault((full[(vid2, e["from"])].get("label"), full[(vid2, e["to"])].get("label")), e)

    out_nodes, groups, ids, by_label = [], {}, {}, {}
    unmatched = []
    for k, (bid, raw) in enumerate(boxes.items()):
        parts = [x.strip() for x in re.split(r"\n|<br\s*/?>", str(raw), flags=re.I) if x.strip()] or [str(raw)]
        label, extra = parts[0], " · ".join(parts[1:])
        cands = drift.match_box(label, nodes)
        nid = "d" + str(k)
        ids[bid] = nid
        if cands:
            src = full[cands[0]]
            sv = views[cands[0][0]]
            g = next((x for x in sv.get("groups", []) if x["id"] == src.get("group")), None)
            gid = (g or {}).get("id", "code")
            groups.setdefault(gid, dict(g) if g else {"id": "code", "label": "In the code", "color": "flow"})
            n = {k2: v2 for k2, v2 in src.items() if k2 in ("shape", "file", "lines", "opens", "summary", "why", "tags", "sub", "col", "row", "focus")}
            n.update({"id": nid, "label": label, "group": gid})
            if label != src.get("label"):
                n["sub"] = f"= {src.get('label')}"
            elif extra:
                n["sub"] = extra
            by_label[nid] = src.get("label")
        else:
            groups.setdefault("missing", {"id": "missing", "label": "Not found in the code", "sub": "stale, renamed, or not code", "color": "ko"})
            n = {"id": nid, "label": label, "shape": "box", "group": "missing", "tags": ["unverified"],
                 "summary": "This box is in the diagram, but nothing in the code matches it. It may be stale, renamed, or not part of this repo."}
            unmatched.append(label)
        out_nodes.append(n)
    # simple layout: keep matched columns, put unmatched boxes in a column of their own
    used = {}
    maxc = max([n.get("col", 0) for n in out_nodes if "col" in n] or [0])
    for n in out_nodes:
        c = n.get("col", maxc + 1 if n["group"] == "missing" else 0)
        r = n.get("row", 0)
        while (c, r) in used:
            r += 1
        used[(c, r)] = 1
        n["col"], n["row"] = min(c, 6), min(r, 7)

    out_edges, kept, flipped, dropped, seen = [], 0, 0, [], set()
    for x, y, lab in arrows:
        nx, ny = ids.get(x), ids.get(y)
        if not nx or not ny or nx not in by_label or ny not in by_label:
            dropped.append(f"{boxes.get(x, x)} → {boxes.get(y, y)}: an end is not in the code")
            continue
        fwd, back = edge_of.get((by_label[nx], by_label[ny])), edge_of.get((by_label[ny], by_label[nx]))
        if fwd and (nx, ny) not in seen:
            out_edges.append({"from": nx, "to": ny, "label": lab or fwd.get("label", ""), "kind": fwd.get("kind", "run"), "evidence": fwd["evidence"]})
            seen.add((nx, ny)); kept += 1
        elif back and (ny, nx) not in seen:
            out_edges.append({"from": ny, "to": nx, "label": (back.get("label") or lab or "") + " (was backwards)", "kind": back.get("kind", "run"), "evidence": back["evidence"]})
            seen.add((ny, nx)); flipped += 1
        elif not fwd and not back:
            dropped.append(f"{boxes[x]} → {boxes[y]}{' (' + lab + ')' if lab else ''}: the code does not prove it")
    added = 0
    drawn = [n["id"] for n in out_nodes if n["id"] in by_label]
    for p in drawn:
        for q in drawn:
            e = edge_of.get((by_label[p], by_label[q]))
            if p != q and e and (p, q) not in seen:
                out_edges.append({"from": p, "to": q, "label": (e.get("label") or "") + " (not in diagram)", "kind": e.get("kind", "run"), "evidence": e["evidence"]})
                seen.add((p, q)); added += 1
    name = Path(diagram).name
    label_of = {n["id"]: n["label"] for n in out_nodes}
    flows = [{"id": "walk", "name": "Walk the diagram", "description": "each arrow, with the line of code that proves it",
              "steps": [{"edge": i, "note": f"{label_of[e['from']]} → {label_of[e['to']]}: {e['label']}".rstrip(": ")} for i, e in enumerate(out_edges[:12])]}] if out_edges else []
    views[vid] = {"type": "map", "level": 2 if flows else 3, "flows": flows, "title": title or f"{name}, checked against the code",
                  "subtitle": f"your {kind} diagram's boxes; only the arrows the code proves", "parent": m.get("root", "system"),
                  "groups": list(groups.values()), "nodes": out_nodes, "edges": out_edges}
    json.dump(m, open(info["mapPath"], "w", encoding="utf-8"), indent=1)
    print(f"import: {kind} {name} → view '{vid}' in {info['mapPath']}")
    print(f"  {len(boxes) - len(unmatched)}/{len(boxes)} boxes matched the code; {kept} arrows proven, {flipped} turned the right way round, {added} proven connections added, {len(dropped)} left out")
    for u in unmatched:
        print(f"  ? not in the code: {u}")
    for d in dropped:
        print(f"  ✗ left out: {d}")
    print("next: validate.py, optimize_layout.py --view " + vid + " --write, build.py")


if __name__ == "__main__":
    main()
