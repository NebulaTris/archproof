"""Measure a built chart for layout problems a reader would see.

Usage: python3 check_layout.py <chart.html> [--json]
       python3 check_layout.py <chart.html> --export-svg <viewId> [--theme <theme>] --out <file.svg>

Opens the chart in a headless Chromium-family browser with #check, which makes
the renderer draw every map, ERD, lifecycle and timeline view and report lines
through boxes, overlapping swimlanes or boxes, lines across group titles, lines
on top of each other, crossings, hidden or overlapping labels and overflowing
hub subtitles.

--export-svg writes a clean standalone SVG of one view (no hover, trace, flow
or minimap) in the given theme (default: nebulatris; e.g. daylight for light).

Exits 0 when there are no layout errors (or the SVG was written), 1 when there
are layout errors, 2 when no browser could be found (set ARCHPROOF_BROWSER to
its path), and 3 when the page gave no results (a renderer bug).
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse


CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]
NO_BROWSER, NO_RESULTS = 2, 3


def find_browser():
    for c in [os.environ.get("ARCHPROOF_BROWSER")] + CANDIDATES:
        if not c:
            continue
        p = c if os.path.isabs(c) else shutil.which(c)
        if p and os.path.exists(p):
            return p
    return None


def dump(chart, fragment, script_id):
    """Opens chart#fragment headless and returns the JSON the page wrote into <script id=script_id>.
    Returns (data, None) or (None, (exit_code, problem))."""
    browser = find_browser()
    if not browser:
        return None, (NO_BROWSER, "no headless Chrome, Chromium, Edge or Brave found; set ARCHPROOF_BROWSER to its path")
    url = pathlib.Path(chart).resolve().as_uri() + "#" + fragment
    with tempfile.TemporaryDirectory(prefix="archproof-check-") as profile:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
               f"--user-data-dir={profile}", "--window-size=1600,1000", "--virtual-time-budget=30000",
               "--dump-dom", url]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as e:
            return None, (NO_BROWSER, f"browser did not run: {e}")
        if r.returncode != 0 and not r.stdout.strip():
            return None, (NO_BROWSER, f"browser did not run (exit {r.returncode}): {r.stderr.strip()[-300:]}")
    m = re.search(r'<script type="application/json" id="%s">(.*?)</script>' % re.escape(script_id), r.stdout, re.S)
    if not m:
        return None, (NO_RESULTS, "the chart produced no results (is it built with the current template?)")
    return json.loads(m.group(1)), None


def run(chart):
    """Kept for optimize_layout.py: (results, None) or (None, problem text)."""
    data, problem = dump(chart, "check", "archproof-check")
    return data, problem[1] if problem else None


def export_svg(chart, view, theme, out):
    frag = "export=" + urllib.parse.quote(view, safe="") + ("&theme=" + urllib.parse.quote(theme, safe="") if theme else "")
    data, problem = dump(chart, frag, "archproof-export")
    if problem:
        print("svg export skipped:", problem[1])
        sys.exit(problem[0])
    if data.get("error") or not data.get("svg"):
        print("svg export failed:", data.get("error") or f"view {view} drew nothing (is it a map, erd, lifecycle or timeline view?)")
        sys.exit(NO_RESULTS)
    pathlib.Path(out).write_text(data["svg"], encoding="utf-8")
    print(out, len(data["svg"]), "bytes")


def opt(args, name):
    if name not in args:
        return None
    i = args.index(name)
    if i + 1 >= len(args):
        sys.exit(__doc__.strip())
    val = args[i + 1]
    del args[i:i + 2]
    return val


def main():
    args = [a for a in sys.argv[1:] if a != "--json"]
    if any(a in ("-h", "--help") for a in args):
        print(__doc__.strip())
        return
    view, theme, out = opt(args, "--export-svg"), opt(args, "--theme"), opt(args, "--out")
    if len(args) != 1:
        sys.exit(__doc__.strip())
    if view is not None:
        if not out:
            sys.exit(__doc__.strip())
        export_svg(args[0], view, theme or "nebulatris", out)
        return
    results, problem = dump(args[0], "check", "archproof-check")
    if problem:
        print("layout check skipped:", problem[1])
        sys.exit(problem[0])
    if "--json" in sys.argv:
        print(json.dumps(results, indent=1))
    errors = sum(1 for v in results for i in v["issues"] if i["sev"] == "error")
    warnings = sum(1 for v in results for i in v["issues"] if i["sev"] != "error")
    if "--json" not in sys.argv:
        print(f"views {len(results)} errors {errors} warnings {warnings}")
        for v in results:
            if not v["issues"]:
                continue
            kind = v.get("type", "map")
            print(f"  {v['view']} [{kind}] ({v['nodes']} nodes, {v['edges']} edges, {v['crossings']} crossings)")
            for i in v["issues"]:
                tag = "E" if i["sev"] == "error" else "W"
                print(f"    {tag} [{i['code']}] {i['where']}: {i['msg']}\n        fix: {i['fix']}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
