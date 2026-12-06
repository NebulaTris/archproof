"""List every factual claim a model makes, one per line, for an independent check against the code.

Usage: python3 claims.py <model.json> [--changed <older-model.json>] [--only id,id,...]

Each line is `<id>\t<claim>`: a box and its summary, a connection and its evidence, a flow
step, a function page's summary, steps, calls and callers. Ids are stable across runs, so
--changed lists only claims that are new or reworded since an older copy of the model, and
--only picks claims by id. Hand the output to a fresh reader with references/verify.md.
"""
import json
import sys


def claims(m):
    out = {}
    for vid, v in m.get("views", {}).items():
        if v.get("type") == "map":
            nodes = {n["id"]: n for n in v.get("nodes", [])}
            for n in v.get("nodes", []):
                where = f" [{n['file']}{':' + n['lines'] if n.get('lines') else ''}]" if n.get("file") else ""
                text = f"{n.get('label')} ({n.get('shape')}){where}: {n.get('summary') or n.get('sub') or ''}"
                mem = [x.get("name") for x in n.get("members", [])]
                if mem:
                    text += f" Members: {', '.join(mem)}."
                out[f"node:{vid}/{n['id']}"] = text.strip()
            for i, e in enumerate(v.get("edges", [])):
                a, b = nodes.get(e.get("from"), {}), nodes.get(e.get("to"), {})
                ev = e.get("evidence")
                text = f"{a.get('label', e.get('from'))} -> {b.get('label', e.get('to'))} ({e.get('kind')}): {e.get('label', '')}"
                if e.get("summary"):
                    text += f". {e['summary']}"
                if ev:
                    text += f" Evidence: {ev.get('file')}:{ev.get('lines')} `{ev.get('match')}`"
                out[f"edge:{vid}/{e.get('from')}->{e.get('to')}"] = text
            for f in v.get("flows", []):
                for k, s in enumerate(f.get("steps", [])):
                    e = v.get("edges", [])[s["edge"]] if isinstance(s.get("edge"), int) and s["edge"] < len(v.get("edges", [])) else {}
                    out[f"flow:{vid}/{f.get('id')}/{k}"] = f"Flow '{f.get('name')}' step {k + 1} ({e.get('from')} -> {e.get('to')}): {s.get('note', '')}"
        elif v.get("type") == "detail":
            loc = f"{v.get('file')}:{v.get('lines')}"
            out[f"fn:{vid}"] = f"{v.get('title')} [{loc}] `{v.get('signature', '')}`: {v.get('summary', '')}"
            for k, s in enumerate(v.get("steps", [])):
                out[f"fn:{vid}/step/{k}"] = f"{v.get('title')} step {k + 1}: {s}"
            for r in v.get("calls", []):
                out[f"fn:{vid}/calls/{r.get('label')}"] = f"{v.get('title')} calls {r.get('label')}"
            for r in v.get("calledBy", []):
                out[f"fn:{vid}/calledBy/{r.get('label')}"] = f"{v.get('title')} is called by {r.get('label')}"
    for s in m.get("streams", []):
        out[f"stream:{s.get('id')}"] = f"Stream {s.get('label')} configured at {s.get('file')}:{s.get('lines')} as `{s.get('match')}`: {s.get('summary', '')}"
    return out


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__.strip())
    cur = claims(json.load(open(args[0], encoding="utf-8")))
    pick = cur
    if "--changed" in args:
        old = claims(json.load(open(args[args.index("--changed") + 1], encoding="utf-8")))
        pick = {k: v for k, v in cur.items() if old.get(k) != v}
    if "--only" in args:
        ids = set(args[args.index("--only") + 1].split(","))
        pick = {k: v for k, v in pick.items() if k in ids}
    print(f"# {len(pick)} claims")
    for k, v in pick.items():
        print(f"{k}\t{v}")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:  # output piped into head and closed early
        sys.stderr.close()
