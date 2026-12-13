"""finalize.py: gates in order, the receipt, and exit codes 0/1/2."""
import copy
import hashlib
import json
import sys

import pytest

from aputil import run, write_json

FIELDS = {"tool", "version", "repo", "repo_path", "commit", "model", "html", "model_sha256", "html_sha256",
          "generated", "gates", "claims", "visual_review", "errors", "warnings", "diagnostics"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def receipt_of(html):
    return json.loads(html.with_name(html.name[:-5] + ".receipt.json").read_text())


def _check_receipt(rec, model_path, html, repo, model):
    assert FIELDS <= set(rec)
    assert rec["tool"] == "archproof" and rec["version"] == "2.0.0"
    assert rec["repo"] == model["repo"]["name"] and rec["commit"] == model["repo"]["commit"]
    assert rec["model_sha256"] == sha(model_path) and rec["html_sha256"] == sha(html)
    assert rec["claims"] == "not_run" and rec["visual_review"] == "not_requested"
    assert rec["gates"]["validate"] == "passed" and rec["gates"]["build"] == "passed"
    assert rec["gates"]["coverage"] == "advisory" and rec["gates"]["diagnose"] == "advisory"
    assert rec["warnings"] == sum(1 for d in rec["diagnostics"] if d["severity"] == "warning")
    for d in rec["diagnostics"]:
        assert {"code", "severity", "where", "msg", "fix", "fixes", "gate"} <= set(d)


def test_finalize_ok_or_no_browser(filled, tmp_path):
    repo, model_path, model = filled("notebox")
    html = tmp_path / "out" / "notebox.html"
    r = run("finalize.py", model_path, repo, html)
    assert r.returncode in (0, 2), r.stdout + r.stderr
    rec = receipt_of(html)
    _check_receipt(rec, model_path, html, repo, model)
    if r.returncode == 2:
        assert rec["gates"]["layout"] == "skipped:no-browser"
    else:
        assert rec["gates"]["layout"] == "passed"


def test_finalize_skip_layout_json(filled, tmp_path):
    repo, model_path, model = filled("javashop")
    html = tmp_path / "javashop.html"
    r = run("finalize.py", model_path, repo, html, "--skip-layout", "--json")
    assert r.returncode == 2, r.stdout + r.stderr
    rec = json.loads(r.stdout)
    assert rec == receipt_of(html)
    _check_receipt(rec, model_path, html, repo, model)
    assert rec["gates"]["layout"] == "skipped:requested"
    assert {d["gate"] for d in rec["diagnostics"]} <= {"validate", "coverage", "diagnose"}
    # the events <-> order cycle is reported, but only as an advisory warning
    cyc = [d for d in rec["diagnostics"] if d["code"] == "diagnose-cycle"]
    assert cyc and all(d["severity"] == "warning" for d in cyc)


def _crashing_browser(tmp_path):
    """A 'browser' that dies at once with no output, like Chrome inside a macOS agent sandbox (exit 133)."""
    fake = tmp_path / "fake-chrome"
    fake.write_text("#!/bin/sh\necho 'crashed before start' >&2\nexit 133\n")
    fake.chmod(0o755)
    return fake


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell script as the fake browser")
def test_browser_that_cannot_start_counts_as_no_browser(filled, tmp_path):
    repo, model_path, _ = filled("notebox")
    html = tmp_path / "notebox.html"
    env = {"ARCHPROOF_BROWSER": str(_crashing_browser(tmp_path))}
    r = run("finalize.py", model_path, repo, html, env=env)
    assert r.returncode == 2, r.stdout
    assert receipt_of(html)["gates"]["layout"] == "skipped:no-browser"


@pytest.mark.skipif(sys.platform == "win32", reason="uses a shell script as the fake browser")
def test_check_layout_with_a_crashing_browser_does_not_pass(filled, tmp_path):
    repo, model_path, _ = filled("notebox")
    html = tmp_path / "notebox.html"
    assert run("build.py", model_path, html, "--repo", repo).returncode == 0
    r = run("check_layout.py", html, env={"ARCHPROOF_BROWSER": str(_crashing_browser(tmp_path))})
    assert r.returncode in (2, 3) and "skipped" in r.stdout


def test_bad_model_builds_nothing(filled, tmp_path):
    repo, _, model = filled("notebox")
    m = copy.deepcopy(model)
    del m["views"]["comp"]["edges"][0]["evidence"]
    path = write_json(tmp_path / "bad.json", m)
    html = tmp_path / "bad.html"
    r = run("finalize.py", path, repo, html)
    assert r.returncode == 1
    assert not html.exists()
    rec = receipt_of(html)
    assert rec["gates"]["validate"] == "failed"
    assert all(rec["gates"][g] == "not_run" for g in ("coverage", "diagnose", "build", "layout"))
    assert rec["html_sha256"] is None and rec["errors"] >= 1
    assert any(d["code"] == "edge-unproven" and d["gate"] == "validate" for d in rec["diagnostics"])
    assert "E [edge-unproven]" in r.stdout


def test_unreadable_model(tmp_path, example_repo):
    bad = tmp_path / "m.json"
    bad.write_text("{oops")
    html = tmp_path / "x.html"
    r = run("finalize.py", bad, example_repo("notebox"), html)
    assert r.returncode == 1 and not html.exists()
    assert receipt_of(html)["diagnostics"][0]["code"] == "model-json"


def test_existing_page_is_not_replaced_by_a_failed_build(filled, tmp_path):
    repo, _, model = filled("notebox")
    html = tmp_path / "keep.html"
    html.write_text("previous good page")
    m = copy.deepcopy(model)
    m["views"]["comp"]["nodes"][0]["summary"] = "TODO"
    r = run("finalize.py", write_json(tmp_path / "m.json", m), repo, html)
    assert r.returncode == 1 and html.read_text() == "previous good page"
