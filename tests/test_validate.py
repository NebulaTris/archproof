"""validate.py: a filled model passes, each important error code fires, and --json has a stable shape."""
import copy
import shutil

import pytest

from aputil import EXAMPLES, codes, commit, fill, init_repo, run, scaffold, validate, write_json

NOISE = {"text-cut", "map-crowded"}


@pytest.mark.parametrize("name", ["notebox", "photoshare", "javashop", "rustq"])
def test_filled_model_passes(filled, name):
    repo, path, _ = filled(name)
    rc, res = validate(path, repo)
    assert rc == 0, res["errors"]
    assert res["errors"] == []
    assert set(codes(res, "warnings")) <= NOISE


def test_scaffold_alone_fails_only_on_placeholders(scaffolded):
    repo, path, _ = scaffolded("javashop")
    rc, res = validate(path, repo)
    assert rc == 1 and codes(res) == ["placeholder-text"]


@pytest.fixture
def mutate(filled, tmp_path):
    """mutate(name, fn) -> (exit code, errors) for a copy of the filled model changed by fn(model)."""
    def go(name, fn, repo=None):
        r0, _, m = filled(name)
        m = copy.deepcopy(m)
        fn(m)
        rc, res = validate(write_json(tmp_path / "m.json", m), repo or r0)
        return rc, [d for d in res["errors"]]
    return go


def _first_code(errs):
    return [(e["code"], e["where"]) for e in errs]


def test_edge_unproven(mutate):
    def f(m):
        del m["views"]["comp"]["edges"][0]["evidence"]
    rc, errs = mutate("javashop", f)
    assert rc == 1 and _first_code(errs) == [("edge-unproven", "comp")]


def test_evidence_not_in_range(mutate):
    def f(m):
        m["views"]["comp"]["edges"][0]["evidence"]["match"] = "import nothing.here;"
    rc, errs = mutate("javashop", f)
    assert rc == 1 and [e["code"] for e in errs] == ["evidence-not-in-range"]


def test_placeholder_text(mutate):
    def f(m):
        m["views"]["comp"]["nodes"][0]["summary"] = "TODO: later"
    rc, errs = mutate("notebox", f)
    assert rc == 1 and _first_code(errs) == [("placeholder-text", "model")]
    assert "1 TODO" in errs[0]["msg"]


def test_folder_missing(mutate):
    def f(m):
        next(n for n in m["views"]["comp"]["nodes"] if n.get("file", "").endswith("/"))["file"] = "src/nope/"
    rc, errs = mutate("javashop", f)
    assert rc == 1 and [e["code"] for e in errs] == ["folder-missing"]


@pytest.fixture(scope="module")
def subfolder_repo(tmp_path_factory):
    """A git repo whose mapped folder is app/ (a copy of notebox); other/ exists only at the git root."""
    root = tmp_path_factory.mktemp("mono") / "mono"
    shutil.copytree(EXAMPLES / "notebox", root / "app")
    (root / "other").mkdir()
    (root / "other" / "x.py").write_text("x = 1\n")
    init_repo(root)
    commit(root, "monorepo")
    model = fill(scaffold(root / "app", tmp_path_factory.mktemp("m") / "app.json"))
    return root / "app", model


@pytest.mark.parametrize("folder,ok", [("notebox/", True), ("web/", True), ("nope/", False),
                                       ("other/", False), ("app/notebox/", False)])
def test_folder_missing_in_a_subfolder_repo(subfolder_repo, tmp_path, folder, ok):
    app, model = subfolder_repo
    m = copy.deepcopy(model)
    node = next(n for n in m["views"]["comp"]["nodes"] if n.get("file") == "notebox/store.py")
    node["file"] = folder
    node.pop("lines", None)
    rc, res = validate(write_json(tmp_path / "m.json", m), app)
    if ok:
        assert rc == 0, res["errors"]
    else:
        assert rc == 1 and codes(res) == ["folder-missing"]


def test_erd_relation_unproven(mutate):
    def wrong(m):
        m["views"]["erd"]["relations"][0]["evidence"]["match"] = "@OneToOne"

    def missing(m):
        del m["views"]["erd"]["relations"][0]["evidence"]
    for fn in (wrong, missing):
        rc, errs = mutate("javashop", fn)
        assert rc == 1 and [e["code"] for e in errs] == ["erd-relation-unproven"]


def test_erd_fk_unknown(mutate):
    def f(m):
        m["views"]["erd"]["entities"][0]["fields"][1]["fk"] = "ghost"
    rc, errs = mutate("javashop", f)
    assert rc == 1 and "erd-fk-unknown" in [e["code"] for e in errs]


def test_transition_unproven(mutate):
    def f(m):
        m["views"]["life-orderstatus"]["transitions"][0]["evidence"]["match"] = "setStatus(OrderStatus.GONE)"
    rc, errs = mutate("javashop", f)
    assert rc == 1 and [e["code"] for e in errs] == ["transition-unproven"]


def test_state_not_in_range(mutate):
    def f(m):
        m["views"]["life-orderstatus"]["states"][1]["label"] = "REFUNDED"
    rc, errs = mutate("javashop", f)
    assert rc == 1 and "state-not-in-range" in [e["code"] for e in errs]


def _timeline(m, events):
    m["views"]["timeline"] = {"type": "timeline", "level": 2, "title": "How it grew", "parent": "system", "events": events}


def test_timeline_passes_with_real_commits(javashop_history_model, tmp_path):
    repo, _, model, _ = javashop_history_model
    rc, res = validate(write_json(tmp_path / "m.json", fill(model)), repo)
    assert rc == 0, res["errors"]


def test_timeline_commit_unknown(mutate):
    rc, errs = mutate("javashop", lambda m: _timeline(m, [{"commit": "0" * 40, "date": "2026-01-01", "label": "x"}]))
    assert rc == 1 and _first_code(errs) == [("timeline-commit-unknown", "timeline/event/0")]


def test_timeline_date_mismatch(mutate):
    def f(m):
        _timeline(m, [{"commit": m["repo"]["commit"], "date": "1999-01-01", "label": "x"}])
    rc, errs = mutate("javashop", f)
    assert rc == 1 and [e["code"] for e in errs] == ["timeline-date-mismatch"]
    assert any("2026-01-01" in x for x in errs[0]["fixes"] + [errs[0]["msg"]])


def test_timeline_date_format(mutate):
    def f(m):
        _timeline(m, [{"commit": m["repo"]["commit"], "date": "01/01/2026", "label": "x"}])
    rc, errs = mutate("javashop", f)
    assert rc == 1 and "timeline-date-format" in [e["code"] for e in errs]


def test_change_unknown(mutate):
    def f(m):
        m["views"]["comp"]["nodes"][0]["change"] = "renamed"
    rc, errs = mutate("javashop", f)
    assert rc == 1 and [e["code"] for e in errs] == ["change-unknown"]


def test_diagnosis_node_unknown(mutate):
    def f(m):
        m["diagnosis"] = {"commit": m["repo"]["commit"], "rules": {}, "findings": [
            {"id": "cycle-1", "rule": "cycle", "severity": "error", "view": "comp", "nodes": ["ghost"],
             "message": "ghost import cycle", "evidence": []}]}
    rc, errs = mutate("javashop", f)
    assert rc == 1 and _first_code(errs) == [("diagnosis-node-unknown", "diagnosis/cycle-1")]


def test_json_shape(scaffolded, tmp_path):
    repo, _, model = scaffolded("javashop")
    m = fill(model)
    del m["views"]["comp"]["edges"][0]["evidence"]
    m["views"]["erd"]["relations"][0]["evidence"]["match"] = "@OneToOne"
    rc, res = validate(write_json(tmp_path / "m.json", m), repo)
    assert rc == 1
    assert set(res) >= {"errors", "warnings"}
    items = res["errors"] + res["warnings"]
    assert len(res["errors"]) >= 2
    for d in items:
        assert {"code", "where", "msg", "fix", "fixes", "severity"} <= set(d), d
        assert isinstance(d["fixes"], list) and d["fixes"] and d["fixes"][0] == d["fix"]
        assert d["severity"] in {"error", "warning", "info"}
        assert all(isinstance(d[k], str) and d[k] for k in ("code", "where", "msg", "fix"))
    assert {d["severity"] for d in res["errors"]} == {"error"}
    rel = next(d for d in res["errors"] if d["code"] == "erd-relation-unproven")
    assert rel["evidence"]["file"].endswith("Order.java")


def test_human_output_has_fix_lines(scaffolded):
    repo, path, _ = scaffolded("notebox")
    r = run("validate.py", path, repo)
    assert r.returncode == 1
    assert "E [placeholder-text]" in r.stdout and "fix: " in r.stdout
