"""build.py: the model is embedded safely, the page is self-contained, and JetBrains Mono is embedded."""
import copy
import json
import re

import pytest

from aputil import SKILL, run, write_json

MODEL_BLOCK = re.compile(r'<script id="model" type="application/json">(.*?)</script>', re.S)
NASTY = 'Ends </script><script>alert("x")</script> and </SCRIPT > here'


def build(model, tmp_path, name="page", *extra):
    path = write_json(tmp_path / f"{name}.json", model)
    html = tmp_path / f"{name}.html"
    r = run("build.py", path, html, *extra)
    return r, html


@pytest.fixture(scope="module")
def page(filled, tmp_path_factory):
    repo, path, model = filled("notebox")
    html = tmp_path_factory.mktemp("page") / "notebox.html"
    r = run("build.py", path, html, "--repo", repo)
    assert r.returncode == 0, r.stdout + r.stderr
    return html.read_text(encoding="utf-8"), model


def test_model_round_trips(page):
    text, model = page
    m = MODEL_BLOCK.search(text)
    assert m, "no model block"
    embedded = json.loads(m.group(1))
    embedded.pop("iconData", None)
    assert embedded == model
    assert "__MODEL__" not in text


def test_script_close_in_text_is_escaped(filled, tmp_path):
    repo, _, model = filled("notebox")
    m = copy.deepcopy(model)
    m["views"]["comp"]["nodes"][0]["summary"] = NASTY
    m["repo"]["tagline"] = "</script>"
    r, html = build(m, tmp_path, "nasty", "--repo", repo)
    assert r.returncode == 0, r.stdout + r.stderr
    text = html.read_text()
    block = MODEL_BLOCK.search(text).group(1)
    assert "</" not in block and "alert" in block
    assert json.loads(block)["views"]["comp"]["nodes"][0]["summary"] == NASTY
    # the model block is followed directly by the renderer script, not by injected markup
    assert text.count('<script>alert("x")</script>') == 0


def test_html_comment_opener_in_text_is_escaped(filled, tmp_path):
    repo, _, model = filled("notebox")
    m = copy.deepcopy(model)
    m["views"]["comp"]["nodes"][0]["summary"] = "See <!--<script> in the docs"
    r, html = build(m, tmp_path, "comment", "--repo", repo)
    assert r.returncode == 0
    block = MODEL_BLOCK.search(html.read_text()).group(1)
    assert "<!--" not in block


def test_title_is_escaped(filled, tmp_path):
    repo, _, model = filled("notebox")
    m = copy.deepcopy(model)
    m["repo"]["name"] = "a<b>&c"
    r, html = build(m, tmp_path, "title", "--no-validate")
    assert r.returncode == 0
    assert "<title>a&lt;b&gt;&amp;c · Archproof</title>" in html.read_text()


def test_page_is_self_contained(page):
    text, _ = page
    srcs = re.findall(r"<script\b[^>]*\bsrc\s*=", text, re.I)
    assert srcs == [], "the page loads an external script"
    links = re.findall(r"<link\b[^>]*>", text, re.I)
    for link in links:
        href = re.search(r'href="([^"]+)"', link)
        if href and href.group(1).startswith(("http:", "https:", "//")):
            assert re.match(r"https://fonts\.(googleapis|gstatic)\.com(/|$)", href.group(1)), link
    css_urls = re.findall(r"url\(\s*['\"]?(https?:[^)'\"]+)", text)
    assert all(re.match(r"https://fonts\.(googleapis|gstatic)\.com/", u) for u in css_urls), css_urls
    assert not re.search(r"""\bimport\s*\(\s*['"]https?:""", text)
    assert not re.search(r"""fetch\(\s*['"]https?:""", text)


def test_jetbrains_mono_is_embedded(page):
    text, _ = page
    faces = re.findall(r"@font-face\s*\{[^}]*\}", text)
    jb = [f for f in faces if "JetBrains Mono" in f]
    assert jb, "no JetBrains Mono @font-face"
    assert all("url(data:font/woff2;base64," in f for f in jb)
    assert (SKILL / "assets" / "fonts" / "OFL-JetBrainsMono.txt").is_file()


def test_invalid_model_is_not_built(filled, tmp_path):
    repo, _, model = filled("notebox")
    m = copy.deepcopy(model)
    del m["views"]["comp"]["edges"][0]["evidence"]
    html = tmp_path / "bad.html"
    html.write_text("old")
    r = run("build.py", write_json(tmp_path / "bad.json", m), html, "--repo", repo)
    assert r.returncode != 0 and html.read_text() == "old"
    assert "edge-unproven" in r.stdout


def test_build_no_validate_for_demo_models(tmp_path):
    from aputil import EXAMPLES
    html = tmp_path / "demo.html"
    r = run("build.py", EXAMPLES / "notebox" / "notebox.archproof.json", html, "--no-validate")
    assert r.returncode == 0 and html.stat().st_size > 50_000
