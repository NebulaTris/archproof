"""pr.py: change marks over three commits, ghosts, no leftover worktree, and --splice."""
import json
import shutil

import pytest

from aputil import EXAMPLES, commit, git, init_repo, run, run_json, validate

START, END = "<!-- archproof-pr:start -->", "<!-- archproof-pr:end -->"

EXPORT_PY = '''from .store import NoteStore
from .models import Note


def export_all():
    store = NoteStore()
    return [Note(**n.__dict__) for n in store.all()]
'''


@pytest.fixture(scope="module")
def pr_run(tmp_path_factory):
    repo = tmp_path_factory.mktemp("pr") / "notebox"
    shutil.copytree(EXAMPLES / "notebox", repo)
    init_repo(repo)
    base = commit(repo, "base", "2026-02-01T09:00:00+0000")
    # 1. add a module
    (repo / "notebox" / "export.py").write_text(EXPORT_PY)
    commit(repo, "Add export", "2026-02-02T09:00:00+0000")
    # 2. change an import
    sync = repo / "notebox" / "sync.py"
    sync.write_text(sync.read_text().replace("from .config import SYNC_URL", 'from .models import Note\n\nSYNC_URL = ""'))
    commit(repo, "Sync no longer reads config", "2026-02-03T09:00:00+0000")
    # 3. delete a file (and the import of it)
    (repo / "notebox" / "worker.py").unlink()
    cli = repo / "notebox" / "cli.py"
    cli.write_text("".join(l for l in cli.read_text().splitlines(True) if "from .worker import" not in l))
    head = commit(repo, "Drop the worker", "2026-02-04T09:00:00+0000")
    out = tmp_path_factory.mktemp("pr-out")
    r, res = run_json("pr.py", repo, "--base", base, "--out", out, "--json")
    return repo, base, head, out, r, res


def _marks(model):
    for vid in model["pr"]["views"]:
        v = model["views"][vid]
        for n in v["nodes"]:
            yield vid, "node", n
        for e in v["edges"]:
            yield vid, "edge", e


def test_exit_and_outputs(pr_run):
    repo, base, head, out, r, res = pr_run
    assert r.returncode == 0, r.stdout + r.stderr
    assert res["base"] == base and res["head"] == head and res["errors"] == []
    for f in ("pr.archproof.json", "pr.archproof.html", "pr-pack.md"):
        assert (out / f).is_file()


def test_counts_and_marks(pr_run):
    repo, base, head, out, _, res = pr_run
    m = json.loads((out / "pr.archproof.json").read_text())
    assert m["pr"]["base"] == base and m["pr"]["head"] == head and m["repo"]["commit"] == head
    assert m["pr"]["title"] == "Drop the worker"
    assert res["counts"] == m["pr"]["counts"] == {"added": 4, "modified": 3, "removed": 6}
    tally = {"added": 0, "modified": 0, "removed": 0}
    for _, _, item in _marks(m):
        assert item.get("change") in {"added", "modified", "removed", "unchanged"}
        if item["change"] in tally:
            tally[item["change"]] += 1
    assert tally == m["pr"]["counts"]
    comp = m["views"]["pr-comp"]
    nodes = {n["id"]: n["change"] for n in comp["nodes"]}
    assert nodes["export"] == "added" and nodes["worker"] == "removed"
    assert nodes["sync"] == "modified" and nodes["cli"] == "modified" and nodes["store"] == "unchanged"
    edges = {(e["from"], e["to"]): e["change"] for e in comp["edges"]}
    assert edges[("export", "store")] == edges[("export", "models")] == edges[("sync", "models")] == "added"
    assert edges[("sync", "config")] == "removed"
    assert {k for k, v in edges.items() if v == "removed"} == {
        ("sync", "config"), ("cli", "worker"), ("worker", "search"), ("worker", "store"), ("worker", "sync")}


def test_ghosts_point_at_the_base(pr_run):
    repo, base, _, out, _, _ = pr_run
    m = json.loads((out / "pr.archproof.json").read_text())
    ghosts = [i for _, _, i in _marks(m) if i["change"] == "removed"]
    assert ghosts
    for g in ghosts:
        ev = g.get("evidence")
        f = ev["file"] if ev else g.get("file")
        if not f:
            continue
        shown = git(repo, "show", f"{base}:{f}")
        if ev:
            a, _, b = ev["lines"].partition("-")
            assert ev["match"] in "\n".join(shown.splitlines()[int(a) - 1:int(b or a)])
    assert not (repo / "notebox" / "worker.py").exists()
    rc, res = validate(out / "pr.archproof.json", repo)
    assert rc == 0, res["errors"]


def test_no_worktree_left_behind(pr_run):
    repo = pr_run[0]
    assert len(git(repo, "worktree", "list").splitlines()) == 1
    assert git(repo, "status", "--porcelain") == ""


def test_pack_block(pr_run):
    out = pr_run[3]
    pack = (out / "pr-pack.md").read_text()
    assert pack.count(START) == 1 and pack.count(END) == 1 and pack.index(START) < pack.index(END)
    block = pack[pack.index(START):pack.index(END)]
    assert "4 added" in block and "3 modified" in block and "6 removed" in block
    assert "```mermaid" in block and "from .models import Note" in block


def test_bad_base_writes_nothing(pr_run, tmp_path):
    repo = pr_run[0]
    r = run("pr.py", repo, "--base", "0" * 40, "--out", tmp_path / "o")
    assert r.returncode == 2
    assert not (tmp_path / "o" / "pr-pack.md").exists()
    assert len(git(repo, "worktree", "list").splitlines()) == 1


def test_splice_replaces_only_the_block_and_is_idempotent(pr_run, tmp_path):
    out = pr_run[3]
    body = tmp_path / "body.md"
    body.write_text(f"## My PR\n\nWhy this change.\n\n{START}\nold stuff\n{END}\n\nFooter line.\n")
    r = run("pr.py", "--splice", body, out / "pr-pack.md")
    assert r.returncode == 0
    once = r.stdout
    assert once.startswith("## My PR\n\nWhy this change.\n\n") and once.endswith("\n\nFooter line.\n")
    assert "old stuff" not in once and once.count(START) == 1 and "4 added" in once
    body.write_text(once)
    twice = run("pr.py", "--splice", body, out / "pr-pack.md").stdout
    assert twice == once


def test_splice_appends_when_there_is_no_block(pr_run, tmp_path):
    out = pr_run[3]
    body = tmp_path / "body.md"
    body.write_text("Just a description.\n")
    once = run("pr.py", "--splice", body, out / "pr-pack.md").stdout
    assert once.startswith("Just a description.\n\n" + START)
    body.write_text(once)
    assert run("pr.py", "--splice", body, out / "pr-pack.md").stdout == once
