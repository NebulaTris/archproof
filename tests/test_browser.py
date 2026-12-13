"""Headless-browser checks: layout check, every diagram type and view type renders without errors, SVG export.

Marked `browser`; skipped (by conftest) when no Chrome/Chromium is found. Run with: pytest -m browser
"""
import json
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from aputil import EXAMPLES, SKILL, fill, find_browser, run, write_json

pytestmark = pytest.mark.browser

# Collects uncaught errors, rejected promises and console.error calls, then writes them into the DOM so
# --dump-dom returns them. Inserted at the top of <head> of a copy of the built page.
PROBE = """<script>(function(){var E=window.__errs=[];
addEventListener('error',function(e){if(e instanceof ErrorEvent)E.push('error: '+e.message+' @'+e.lineno);},true);
addEventListener('unhandledrejection',function(e){E.push('rejection: '+(e.reason&&e.reason.stack||e.reason));});
var ce=console.error;console.error=function(){E.push('console.error: '+[].map.call(arguments,String).join(' '));return ce.apply(console,arguments);};
setTimeout(function(){var p=document.createElement('pre');p.id='__probe';
var ran=false;try{ran=!!JSON.parse(document.getElementById('model').textContent).views;}catch(e){}
ran=ran&&document.querySelectorAll('svg text').length>0;
p.textContent=JSON.stringify({errs:E,hash:location.hash,ran:ran,svg:document.querySelectorAll('svg *').length});
document.body.appendChild(p);},4000);})();</script>"""
PROBE_OUT = re.compile(r'<pre id="__probe">(.*?)</pre>', re.S)


def dtypes():
    tpl = (SKILL / "assets" / "template.html").read_text(encoding="utf-8")
    block = re.search(r"const DTYPES = \[(.*?)\n\];", tpl, re.S).group(1)
    return re.findall(r"^\s*\['([a-z-]+)'", block, re.M)


def probe_page(html, tmp):
    text = Path(html).read_text(encoding="utf-8")
    i = text.index("<head>") + len("<head>")
    out = Path(tmp) / ("probe-" + Path(html).name)
    out.write_text(text[:i] + PROBE + text[i:], encoding="utf-8")
    return out


def open_page(page, fragment):
    browser = find_browser()
    url = Path(page).resolve().as_uri() + "#" + fragment
    with tempfile.TemporaryDirectory(prefix="archproof-test-") as profile:
        r = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                            f"--user-data-dir={profile}", "--window-size=1600,1000", "--virtual-time-budget=10000",
                            "--dump-dom", url], capture_output=True, text=True, timeout=120)
    m = PROBE_OUT.search(r.stdout)
    assert m, f"no probe output for #{fragment} (browser exit {r.returncode}): {r.stderr[-500:]}"
    return json.loads(m.group(1).replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&"))


@pytest.fixture(scope="module")
def pages(tmp_path_factory, javashop_history_model):
    """Built pages: the curated notebox demo (flows, class map) and javashop with ERD, lifecycle, timeline."""
    tmp = tmp_path_factory.mktemp("browser")
    nb = tmp / "notebox.html"
    assert run("build.py", EXAMPLES / "notebox" / "notebox.archproof.json", nb, "--no-validate").returncode == 0
    repo, _, model, _ = javashop_history_model
    js_model = write_json(tmp / "javashop.json", fill(model))
    js = tmp / "javashop.html"
    r = run("build.py", js_model, js, "--repo", repo)
    assert r.returncode == 0, r.stdout + r.stderr
    return {"notebox": nb, "javashop": js, "javashop_model": json.loads(js_model.read_text()), "tmp": tmp}


@pytest.fixture(scope="module")
def renders(pages):
    """Every DTYPE on two notebox maps and every new view type, opened in parallel."""
    tmp = pages["tmp"]
    nb, js = probe_page(pages["notebox"], tmp), probe_page(pages["javashop"], tmp)
    cases = {}
    for t in dtypes():
        for view in ("comp", "classes"):
            cases[(t, view)] = (nb, f"view={view}" + ("" if t == "map" else f"&type={t}"))
    for vid, v in pages["javashop_model"]["views"].items():
        if v["type"] in ("erd", "lifecycle", "timeline"):
            cases[(v["type"], vid)] = (js, f"view={vid}")
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = {k: pool.submit(open_page, *v) for k, v in cases.items()}
        return {k: f.result() for k, f in futs.items()}


def test_dtypes_list_has_the_new_types():
    assert {"map", "sequence", "swimlane", "layers", "matrix", "tree", "icons",
            "workflow", "dataflow", "class", "waterfall"} <= set(dtypes())


@pytest.mark.parametrize("dtype", dtypes())
def test_every_diagram_type_renders_without_errors(renders, dtype):
    for view in ("comp", "classes"):
        res = renders[(dtype, view)]
        assert res["errs"] == [], f"{dtype} on {view}: {res['errs']}"
        assert res["ran"] and res["svg"] > 0
        if dtype != "map":
            assert f"type={dtype}" in res["hash"], res["hash"]


@pytest.mark.parametrize("vtype", ["erd", "lifecycle", "timeline"])
def test_new_view_types_render_without_errors(renders, vtype):
    got = {k: v for k, v in renders.items() if k[0] == vtype}
    assert got, f"no {vtype} view in the javashop model"
    for (_, vid), res in got.items():
        assert res["errs"] == [], f"{vid}: {res['errs']}"
        assert res["ran"] and res["svg"] > 0 and f"view={vid}" in res["hash"]


def test_check_layout_passes_on_notebox(filled, tmp_path):
    repo, path, _ = filled("notebox")
    html = tmp_path / "notebox.html"
    assert run("build.py", path, html, "--repo", repo).returncode == 0
    r = run("check_layout.py", html)
    assert r.returncode == 0, r.stdout + r.stderr
    assert re.match(r"views \d+ errors 0 ", r.stdout)
    r = run("check_layout.py", html, "--json")
    res = json.loads(r.stdout)
    assert {v["view"] for v in res} >= {"system", "comp"}


def test_check_layout_measures_new_views(pages):
    r = run("check_layout.py", pages["javashop"], "--json")
    assert r.returncode in (0, 1), r.stdout + r.stderr
    kinds = {v.get("type", "map") for v in json.loads(r.stdout)}
    assert {"erd", "lifecycle", "timeline"} <= kinds


@pytest.mark.parametrize("view,theme", [("comp", None), ("erd", "daylight"), ("life-orderstatus", None)])
def test_export_svg(pages, tmp_path, view, theme):
    out = tmp_path / f"{view}.svg"
    args = [pages["javashop"], "--export-svg", view, "--out", out] + (["--theme", theme] if theme else [])
    r = run("check_layout.py", *args)
    assert r.returncode == 0, r.stdout + r.stderr
    text = out.read_text()
    assert text.lstrip().startswith("<svg")
    root = ET.fromstring(text)
    assert root.tag.endswith("svg") and len(list(root.iter())) > 5
    assert "<script" not in text.lower()


def test_comment_opener_in_model_text_does_not_break_the_page(tmp_path):
    m = json.loads((EXAMPLES / "notebox" / "notebox.archproof.json").read_text())
    m["views"]["comp"]["nodes"][0]["summary"] = "See <!--<script> in the docs"
    html = tmp_path / "c.html"
    assert run("build.py", write_json(tmp_path / "c.json", m), html, "--no-validate").returncode == 0
    res = open_page(probe_page(html, tmp_path), "view=comp")
    assert res["errs"] == [] and res["ran"], res
