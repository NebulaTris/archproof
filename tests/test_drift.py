"""drift.py: a team diagram against the map, and proven connections between two commits."""
import copy
import json
import shutil

import pytest

from aputil import EXAMPLES, commit, git, init_repo, run, run_json, scaffold, write_json

# the hand-written notebox map that ships with the example (the README's drift output comes from it)
NOTEBOX_MODEL = EXAMPLES / "notebox" / "notebox.archproof.json"


def test_mermaid_drift_matches_readme(example_repo):
    repo = example_repo("notebox")
    r = run("drift.py", NOTEBOX_MODEL, repo / "docs" / "architecture.mmd")
    assert r.returncode == 1  # the diagram is out of date on purpose
    out = r.stdout.splitlines()
    assert out[0] == "mermaid diagram: 7/7 boxes match the code map, 3/5 arrows are proven by code"
    assert "  ✗ search.py → server.py: drawn the wrong way round: the code goes server.py → search.py" in out
    assert "  ✗ app.js → store.py: no such connection in the code map" in out
    missing = [l for l in out if l.startswith("  + missing from the diagram:")]
    # the two lines the README shows; the README's prose count ("7 real connections missing") is not pinned
    # here because a reversed arrow's true direction is not listed again as missing
    assert "  + missing from the diagram: web/app.js → server.py (proven in code)" in missing
    assert "  + missing from the diagram: sync.py → store.py (proven in code)" in missing
    assert "  + missing from the diagram: server.py → search.py (proven in code)" not in missing
    assert len(missing) >= 5


def test_mermaid_drift_json(example_repo):
    repo = example_repo("notebox")
    r, res = run_json("drift.py", NOTEBOX_MODEL, repo / "docs" / "architecture.mmd", "--json")
    assert r.returncode == 1
    assert res["format"] == "mermaid" and res["boxes"] == res["boxes_matched"] == 7 and res["arrows"] == 5
    assert len(res["arrows_confirmed"]) == 3 and len(res["arrows_unproven"]) == 2
    assert res["boxes_unmatched"] == [] and res["arrows_unmatched"] == []
    missing = {(x["from"], x["to"]) for x in res["missing_from_diagram"]}
    assert {("web/app.js", "server.py"), ("sync.py", "store.py")} <= missing
    reversed_pairs = {(x["to"], x["from"]) for x in res["arrows_unproven"] if "wrong way" in x["why"]}
    assert not missing & reversed_pairs


def test_plantuml_drift(example_repo):
    repo = example_repo("notebox")
    r = run("drift.py", NOTEBOX_MODEL, repo / "docs" / "system.puml")
    assert r.returncode == 1
    out = r.stdout.splitlines()
    assert out[0] == "plantuml diagram: 5/5 boxes match the code map, 2/4 arrows are proven by code"
    assert any(l.startswith("  ✗ search.py → server.py") and "wrong way round" in l for l in out)
    assert "  ✗ server.py → notes.db: no such connection in the code map" in out


def test_diagram_that_agrees_exits_0(example_repo, tmp_path):
    repo = example_repo("notebox")
    mmd = tmp_path / "ok.mmd"
    mmd.write_text("flowchart LR\n  cli[cli.py] --> store[store.py]\n  server[server.py] --> search[search.py]\n")
    r, res = run_json("drift.py", NOTEBOX_MODEL, mmd, "--json")
    assert res["arrows_unproven"] == [] and len(res["arrows_confirmed"]) == 2
    assert r.returncode in (0, 1)  # 1 only for proven connections the small diagram leaves out
    if not res["missing_from_diagram"]:
        assert r.returncode == 0


def test_missing_diagram_exits_2(tmp_path):
    assert run("drift.py", NOTEBOX_MODEL, tmp_path / "nope.mmd").returncode == 2


@pytest.mark.parametrize("text", ["nothing to see here\n", "flowchart LR\n"])
def test_diagram_without_boxes_exits_2(tmp_path, text):
    bad = tmp_path / "x.mmd"
    bad.write_text(text)
    assert run("drift.py", NOTEBOX_MODEL, bad).returncode == 2


# ---------- two commits ----------

@pytest.fixture(scope="module")
def two_commits(tmp_path_factory):
    repo = tmp_path_factory.mktemp("drift") / "notebox"
    shutil.copytree(EXAMPLES / "notebox", repo)
    init_repo(repo)
    base = commit(repo, "base")
    (repo / "notebox" / "export.py").write_text("from .store import NoteStore\n\n\ndef export():\n    return NoteStore()\n")
    sync = repo / "notebox" / "sync.py"
    sync.write_text(sync.read_text().replace("from .config import SYNC_URL", 'SYNC_URL = ""'))
    head = commit(repo, "export, and sync without config", "2026-01-02T12:00:00+0000")
    model = scaffold(repo, tmp_path_factory.mktemp("m") / "head.json")
    return repo, base, head, model


def test_two_sha_mode(two_commits, tmp_path):
    repo, base, head, model = two_commits
    path = write_json(tmp_path / "m.json", model)
    before = path.read_bytes()
    r, res = run_json("drift.py", path, "--base", base, "--repo", repo, "--json")
    assert path.read_bytes() == before  # the model is only read
    assert r.returncode == 0
    assert res["base"] == base and res["head"] == head
    added = {(a["from"], a["to"]) for a in res["added"]}
    removed = {(a["from"], a["to"]) for a in res["removed"]}
    assert added == {("export.py", "store.py")} and removed == {("sync.py", "config.py")}
    ev = res["added"][0]["evidence"]
    assert ev["commit"] == head and ev["match"] == "from .store import NoteStore"
    assert len(git(repo, "worktree", "list").splitlines()) == 1
    text = run("drift.py", path, "--base", base, "--repo", repo).stdout
    assert "1 added, 1 removed" in text and "+ export.py → store.py" in text and "- sync.py → config.py" in text


def test_two_sha_check(two_commits, tmp_path):
    repo, base, _, model = two_commits
    free = write_json(tmp_path / "free.json", model)
    assert run("drift.py", free, "--base", base, "--repo", repo, "--check").returncode == 0
    ruled = copy.deepcopy(model)
    ruled["diagnosis"] = {"rules": {"forbid": [["export*", "store*"]]}, "findings": []}
    p = write_json(tmp_path / "ruled.json", ruled)
    r, res = run_json("drift.py", p, "--base", base, "--repo", repo, "--check", "--json")
    assert r.returncode == 1 and res["added"][0]["breaks"]
    assert "forbidden" in json.dumps(res["added"][0]["breaks"])
    # without --check, crossing the rules is reported but does not fail
    assert run("drift.py", p, "--base", base, "--repo", repo).returncode == 0


def test_two_sha_bad_commit_exits_2(two_commits, tmp_path):
    repo, _, _, model = two_commits
    p = write_json(tmp_path / "m.json", model)
    assert run("drift.py", p, "--base", "f" * 40, "--repo", repo).returncode == 2
    assert len(git(repo, "worktree", "list").splitlines()) == 1
