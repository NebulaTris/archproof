"""Rearrange the boxes on each map so fewer lines cross, keeping every group in its place.

Usage: python3 optimize_layout.py <model.json> [--view ID]... [--all] [--write] [--json]

For each map view, a headless Chromium-family browser tries many arrangements of the boxes,
scoring each with the renderer's own layout: line crossings, lines through boxes, overlapping or
stretched groups, and arrows pointing backwards. A group that sits left of or above another stays
left of or above it, so the map keeps reading the way it did. Only col and row change, and a view
changes only when its best arrangement is clearly better than the current one.

Only maps the layout check would flag (heavy crossing, or a line through a box) are searched, so a
refresh leaves clean maps as they are. --view names maps to search anyway; --all searches every map.

Without --write it reports what would change; with --write it updates the model in place.
Exits 0 on success and 2 when no browser could be found (set ARCHPROOF_BROWSER to its path).
"""
import concurrent.futures
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile


HERE = pathlib.Path(__file__).resolve().parent
ITER, SEEDS = 3000, 4
# a new arrangement must cost at least this much less than the current one to replace it
GAIN = 0.9


def load_check_layout():
    spec = importlib.util.spec_from_file_location("check_layout", HERE / "check_layout.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def page(model):
    tpl = (HERE.parent / "assets" / "template.html").read_text()
    opt = (HERE.parent / "assets" / "optimize.js").read_text()
    blob = json.dumps(model, ensure_ascii=False).replace("</", "<\\/")
    return tpl.replace("__MODEL__", blob).replace("</head>", f"<script>\n{opt}</script>\n</head>", 1)


def optimize_view(browser, html, view, force):
    url = html.as_uri() + f"#optimize={view}&iter={ITER}&seeds={SEEDS}&force={int(force)}"
    with tempfile.TemporaryDirectory(prefix="archproof-opt-") as profile:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
               f"--user-data-dir={profile}", "--window-size=1600,1000", "--virtual-time-budget=1000",
               "--dump-dom", url]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        except (OSError, subprocess.TimeoutExpired) as e:
            return view, None, f"browser did not run: {e}"
    m = re.search(r'<script type="application/json" id="archproof-optimize">(.*?)</script>', r.stdout, re.S)
    if not m:
        return view, None, "no result (is the template current?)"
    return view, json.loads(m.group(1)), None


def main():
    args = sys.argv[1:]
    write, as_json, every = "--write" in args, "--json" in args, "--all" in args
    views, rest, i = [], [], 0
    while i < len(args):
        if args[i] == "--view" and i + 1 < len(args):
            views.append(args[i + 1]); i += 2
        elif args[i] in ("--write", "--json", "--all"):
            i += 1
        else:
            rest.append(args[i]); i += 1
    if len(rest) != 1:
        sys.exit(__doc__.strip())
    path = pathlib.Path(rest[0])
    text = path.read_text()
    model = json.loads(text)
    maps = {k: v for k, v in model["views"].items() if v.get("type") == "map" and len(v.get("edges", [])) >= 3}
    for v in views:
        if v not in maps:
            sys.exit(f"optimize: {v!r} is not a map view with at least 3 edges")
    todo = views or list(maps)

    browser = load_check_layout().find_browser()
    if not browser:
        print("layout optimization skipped: no headless Chrome, Chromium, Edge or Brave found; set ARCHPROOF_BROWSER to its path")
        sys.exit(2)

    results = {}
    with tempfile.TemporaryDirectory(prefix="archproof-opt-") as tmp:
        html = pathlib.Path(tmp) / "optimize.html"
        html.write_text(page(model), encoding="utf-8")
        # each browser is several processes; more than a few at once slows every one of them down
        workers = max(1, min(len(todo), 3, os.cpu_count() or 1))
        with concurrent.futures.ThreadPoolExecutor(workers) as pool:
            for view, res, problem in pool.map(lambda v: optimize_view(browser, html, v, every or bool(views)), todo):
                results[view] = res or {"error": problem}

    report = []
    for view in todo:
        r = results[view]
        if "error" in r:
            report.append({"view": view, "changed": False, "error": r["error"]})
            continue
        b, a = r["before"], r["after"]
        changed = a["cost"] < b["cost"] * GAIN and a["through"] <= b["through"]
        report.append({"view": view, "changed": changed, "tangled": r["tangled"], "before": b, "after": a})
        if changed and write:
            for n in maps[view]["nodes"]:
                n["col"], n["row"] = r["pos"][n["id"]]

    if write and any(x["changed"] for x in report):
        indent = len(re.match(r"\{\n( *)", text).group(1)) if re.match(r"\{\n( *)", text) else 1
        fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(model, fh, indent=indent or None, ensure_ascii=False)
                fh.write("\n")
            os.replace(tmp, path)
        except BaseException:
            pathlib.Path(tmp).unlink(missing_ok=True)
            raise


    if as_json:
        print(json.dumps(report, indent=1))
        return
    for x in report:
        if "error" in x:
            print(f"  {x['view']}: skipped, {x['error']}")
            continue
        b, a = x["before"], x["after"]
        if not x["tangled"] and not (every or views):
            print(f"  {x['view']}: crossings {b['crossings']}, clean: kept")
            continue
        verdict = ("rearranged" if write else "would rearrange") if x["changed"] else "kept, no clear gain"
        print(f"  {x['view']}: crossings {b['crossings']} -> {a['crossings']}, empty cells in groups {b['holes']} -> {a['holes']}: {verdict}")
    n = sum(x["changed"] for x in report)
    print(f"{n} of {len(report)} maps {'rearranged' if write else 'would be rearranged; re-run with --write to apply'}")


if __name__ == "__main__":
    main()
