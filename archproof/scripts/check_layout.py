"""Measure a built chart for layout problems a reader would see.

Usage: python3 check_layout.py <chart.html> [--json]

Opens the chart in a headless Chromium-family browser with #check, which makes
the renderer draw every map and report lines through boxes, overlapping
swimlanes, lines across group titles, lines on top of each other, crossings,
hidden labels, labels that overlap on hover and overflowing hub subtitles.

Exits 0 when there are no layout errors, 1 when there are, and 2 when no
browser could be found (set ARCHPROOF_BROWSER to its path).
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile


CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]


def find_browser():
    for c in [os.environ.get("ARCHPROOF_BROWSER")] + CANDIDATES:
        if not c:
            continue
        p = c if os.path.isabs(c) else shutil.which(c)
        if p and os.path.exists(p):
            return p
    return None


def run(chart):
    browser = find_browser()
    if not browser:
        return None, "no headless Chrome, Chromium, Edge or Brave found; set ARCHPROOF_BROWSER to its path"
    url = pathlib.Path(chart).resolve().as_uri() + "#check"
    with tempfile.TemporaryDirectory(prefix="archproof-check-") as profile:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
               f"--user-data-dir={profile}", "--window-size=1600,1000", "--virtual-time-budget=30000",
               "--dump-dom", url]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as e:
            return None, f"browser did not run: {e}"
    m = re.search(r'<script type="application/json" id="archproof-check">(.*?)</script>', r.stdout, re.S)
    if not m:
        return None, "the chart produced no check results (is it built with the current template?)"
    return json.loads(m.group(1)), None


def main():
    args = [a for a in sys.argv[1:] if a != "--json"]
    if len(args) != 1:
        sys.exit(__doc__.strip())
    results, problem = run(args[0])
    if problem:
        print("layout check skipped:", problem)
        sys.exit(2)
    if "--json" in sys.argv:
        print(json.dumps(results, indent=1))
    errors = sum(1 for v in results for i in v["issues"] if i["sev"] == "error")
    warnings = sum(1 for v in results for i in v["issues"] if i["sev"] != "error")
    if "--json" not in sys.argv:
        print(f"maps {len(results)} errors {errors} warnings {warnings}")
        for v in results:
            if not v["issues"]:
                continue
            print(f"  {v['view']} ({v['nodes']} nodes, {v['edges']} edges, {v['crossings']} crossings)")
            for i in v["issues"]:
                tag = "E" if i["sev"] == "error" else "W"
                print(f"    {tag} [{i['code']}] {i['where']}: {i['msg']}\n        fix: {i['fix']}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
