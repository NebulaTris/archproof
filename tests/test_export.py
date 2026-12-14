"""export.py: Mermaid (with ERD, state and timeline), Excalidraw, Diagrams code, sequence and the brief."""
import json
import os
import py_compile
import re
import subprocess
import sys
from html.parser import HTMLParser

import pytest

from aputil import fill, run, write_json

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
# SVG and MathML self-closing tags are reported by HTMLParser through handle_startendtag


class Balance(HTMLParser):
    """Checks that every element is closed, in order (no implied end tags)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.errors, self.tags = [], [], set()

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.tags.add(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"</{tag}> closes <{self.stack[-1] if self.stack else 'nothing'}>")
            if tag in self.stack:
                while self.stack.pop() != tag:
                    pass
            return
        self.stack.pop()


def well_formed(html):
    p = Balance()
    p.feed(html)
    p.close()
    return p


@pytest.fixture(scope="module")
def full_model(javashop_history_model, tmp_path_factory):
    """javashop with ERD, two lifecycles and a timeline, every TODO filled."""
    repo, _, model, _ = javashop_history_model
    path = write_json(tmp_path_factory.mktemp("exp") / "javashop.json", fill(model))
    assert {"erd", "timeline"} <= set(model["views"])
    return repo, path, json.loads(path.read_text())


def test_mermaid_every_view_type(full_model, tmp_path):
    _, path, model = full_model
    out = tmp_path / "all.md"
    r = run("export.py", path, "--mermaid", out)
    assert r.returncode == 0, r.stderr
    text = out.read_text()
    blocks = re.findall(r"```mermaid\n(.*?)```", text, re.S)
    firsts = [b.lstrip().split(None, 1)[0] for b in blocks]
    assert firsts.count("erDiagram") == 1
    assert firsts.count("stateDiagram-v2") == sum(1 for v in model["views"].values() if v["type"] == "lifecycle") == 2
    assert firsts.count("timeline") == 1
    assert sum(1 for f in firsts if f in ("flowchart", "graph")) == sum(1 for v in model["views"].values() if v["type"] == "map")
    erd = blocks[firsts.index("erDiagram")]
    assert "orders }o--|| customers" in erd  # n-1 as crow's foot, from the entities' tables
    assert "Long id PK" in erd and "FK" in erd
    st = next(b for b in blocks if b.lstrip().startswith("stateDiagram-v2") and "PAID" in b)
    assert "[*] -->" in st


def test_mermaid_single_view(full_model, tmp_path):
    _, path, _ = full_model
    out = tmp_path / "erd.mmd"
    assert run("export.py", path, "--mermaid", out, "--view", "erd").returncode == 0
    assert out.read_text().lstrip().startswith("erDiagram") and "```" not in out.read_text()


def test_mermaid_without_new_views(filled, tmp_path):
    _, path, _ = filled("notebox")
    out = tmp_path / "nb.md"
    assert run("export.py", path, "--mermaid", out).returncode == 0
    text = out.read_text()
    assert "erDiagram" not in text and "stateDiagram-v2" not in text and "\ntimeline" not in text


def test_excalidraw_is_valid_json(full_model, tmp_path):
    _, path, model = full_model
    out = tmp_path / "x.excalidraw"
    assert run("export.py", path, "--excalidraw", out).returncode == 0
    doc = json.loads(out.read_text())
    assert doc["type"] == "excalidraw" and isinstance(doc["elements"], list) and doc["elements"]
    ids = [e["id"] for e in doc["elements"]]
    assert len(ids) == len(set(ids))
    labels = " ".join(e.get("text", "") for e in doc["elements"])
    root = model["views"][model["root"]]
    assert all(n["label"].split("\n")[0][:6] in labels for n in root["nodes"])
    out2 = tmp_path / "comp.excalidraw"
    assert run("export.py", path, "--excalidraw", out2, "--view", "comp").returncode == 0
    json.loads(out2.read_text())


def test_diagrams_code_compiles(full_model, tmp_path):
    _, path, _ = full_model
    out = tmp_path / "arch_diagrams.py"
    assert run("export.py", path, "--diagrams", out).returncode == 0
    py_compile.compile(str(out), cfile=str(tmp_path / "x.pyc"), doraise=True)
    r = subprocess.run([sys.executable, "-m", "py_compile", str(out)], capture_output=True, text=True,
                       env={**os.environ, "PYTHONPYCACHEPREFIX": str(tmp_path / "pycache")})
    assert r.returncode == 0, r.stderr
    assert "from diagrams" in out.read_text()


def test_sequence_export(filled, tmp_path):
    _, path, model = filled("notebox")
    out = tmp_path / "seq.md"
    assert run("export.py", path, "--sequence", out).returncode == 0
    n_flows = sum(len(v.get("flows", [])) for v in model["views"].values())
    assert out.read_text().count("sequenceDiagram") == n_flows


def test_brief_html(full_model, tmp_path):
    repo, path, model = full_model
    out = tmp_path / "brief.html"
    r = run("export.py", path, "--brief", out, "--repo", repo)
    assert r.returncode == 0, r.stderr
    html = out.read_text()
    assert html.lower().startswith("<!doctype html>")
    assert "<script" not in html.lower()
    p = well_formed(html)
    assert p.errors == [] and p.stack == []
    assert "svg" in p.tags  # charts are inline SVG
    assert model["repo"]["name"] in html
    assert not re.search(r"""<link[^>]+href=["']https?://""", html)  # pastes anywhere: no external CSS or JS


def test_brief_markdown(full_model, tmp_path):
    repo, path, _ = full_model
    out = tmp_path / "brief.md"
    assert run("export.py", path, "--brief", out, "--repo", repo).returncode == 0
    md = out.read_text()
    assert "<script" not in md.lower()
    assert md.count("```") % 2 == 0
    assert "```mermaid\npie" in md or re.search(r"```mermaid\n\s*pie", md)
    assert "sequenceDiagram" in md and "erDiagram" in md
    assert re.search(r"^\|.+\|\s*$", md, re.M)  # at least one table


def test_brief_escapes_model_text(filled, tmp_path):
    repo, _, model = filled("notebox")
    m = json.loads(json.dumps(model))
    m["repo"]["tagline"] = 'Notes <script>alert("x")</script> & more'
    path = write_json(tmp_path / "m.json", m)
    out = tmp_path / "b.html"
    assert run("export.py", path, "--brief", out, "--repo", repo).returncode == 0
    html = out.read_text()
    assert "<script" not in html.lower() and "&lt;script&gt;" in html
