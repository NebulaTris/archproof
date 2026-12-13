"""diagnose.py: cycle, hub, god-file, layer/forbid and orphan findings; --check; --write output validates."""
import copy
import json

import pytest

from aputil import assert_evidence, commit, fill, init_repo, run, run_json, scaffold, validate, write_json

RULES = {"layers": [["core.py", "d*.py"]], "forbid": [["a.py", "b.py"]]}


@pytest.fixture(scope="module")
def smelly(tmp_path_factory):
    """a -> b -> c -> a cycle, core.py imported by five modules, a 900-line big.py and a lonely.py."""
    repo = tmp_path_factory.mktemp("smelly") / "smelly"
    files = {
        "pkg/a.py": "from .b import x\n",
        "pkg/b.py": "from .c import y\nx = 1\n",
        "pkg/c.py": "from .a import *\ny = 2\n",
        "pkg/core.py": "z = 3\n",
        "pkg/lonely.py": "q = 1\n",
        "pkg/big.py": "".join(f"v{i} = {i}\n" for i in range(900)),
    }
    for i in range(1, 6):
        files[f"pkg/d{i}.py"] = "from .core import z\n" + ("from .big import v0\n" if i == 1 else "")
    for rel, text in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    init_repo(repo)
    commit(repo, "smells")
    path = tmp_path_factory.mktemp("m") / "smelly.json"
    model = fill(scaffold(repo, path))
    write_json(path, model)
    return repo, path, model


def diagnose(path, repo, *extra, rules=None, tmp=None):
    args = [path, repo, "--json", *extra]
    if rules is not None:
        args += ["--rules", write_json(tmp / "rules.json", rules)]
    r, res = run_json("diagnose.py", *args)
    return r, res


def by_rule(res):
    out = {}
    for f in res["diagnosis"]["findings"]:
        out.setdefault(f["rule"], []).append(f)
    return out


def test_findings(smelly, tmp_path):
    repo, path, _ = smelly
    r, res = diagnose(path, repo, rules=RULES, tmp=tmp_path)
    assert r.returncode == 0
    f = by_rule(res)
    assert set(f) == {"cycle", "hub", "god-file", "layer", "orphan"}
    (cycle,) = f["cycle"]
    assert cycle["severity"] == "error" and sorted(cycle["nodes"]) == ["a", "b", "c"] and cycle["view"] == "comp"
    (hub,) = f["hub"]
    assert hub["severity"] == "warning" and hub["nodes"] == ["core"] and "fan-in 5" in hub["message"]
    (god,) = f["god-file"]
    assert god["nodes"] == ["big"] and "900 lines" in god["message"]
    assert all("match" not in ev for ev in god["evidence"])
    layer = {tuple(x["nodes"]) for x in f["layer"]}
    assert layer == {("a", "b")} | {(f"d{i}", "core") for i in range(1, 6)}
    assert any("forbidden" in x["message"] for x in f["layer"])
    assert [x["nodes"] for x in f["orphan"]] == [["lonely"]] and f["orphan"][0]["severity"] == "info"
    for x in res["diagnosis"]["findings"]:
        for ev in x["evidence"]:
            if "match" in ev:
                assert_evidence(repo, ev)


def test_diagnostics_shape(smelly, tmp_path):
    repo, path, _ = smelly
    _, res = diagnose(path, repo, rules=RULES, tmp=tmp_path)
    assert res["diagnostics"]
    for d in res["diagnostics"]:
        assert {"code", "severity", "where", "msg", "fix", "fixes"} <= set(d)
        assert d["code"].startswith("diagnose-")


def test_thresholds_from_rules(smelly, tmp_path):
    repo, path, _ = smelly
    _, res = diagnose(path, repo, rules={"godLines": 1000, "hubMin": 6}, tmp=tmp_path)
    assert {"god-file", "hub"}.isdisjoint(by_rule(res))


def test_unproven_edges_do_not_count(smelly, tmp_path):
    repo, _, model = smelly
    m = copy.deepcopy(model)
    for e in m["views"]["comp"]["edges"]:
        if (e["from"], e["to"]) == ("c", "a"):
            del e["evidence"]
    _, res = diagnose(write_json(tmp_path / "m.json", m), repo)
    assert "cycle" not in by_rule(res)


def test_check_exit_codes(smelly, filled, tmp_path):
    repo, path, _ = smelly
    assert run("diagnose.py", path, repo).returncode == 0
    assert run("diagnose.py", path, repo, "--check").returncode == 1  # the cycle is an error
    nrepo, npath, _ = filled("notebox")
    assert run("diagnose.py", npath, nrepo, "--check").returncode == 0  # only orphans (info)
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert run("diagnose.py", bad, repo).returncode == 2


def test_write_output_validates(smelly, tmp_path):
    repo, path, model = smelly
    m = write_json(tmp_path / "m.json", model)
    r = run("diagnose.py", m, repo, "--write", "--rules", write_json(tmp_path / "rules.json", RULES))
    assert r.returncode == 0, r.stdout + r.stderr
    written = json.loads(m.read_text())
    d = written["diagnosis"]
    assert d["commit"] == written["repo"]["commit"] and d["rules"]["layers"] == RULES["layers"]
    assert len({f["id"] for f in d["findings"]}) == len(d["findings"])
    rc, res = validate(m, repo)
    assert rc == 0, res["errors"]
    assert not [w for w in res["warnings"] if w["code"].startswith("diagnosis-")]


def test_javashop_events_order_cycle(filled):
    repo, path, _ = filled("javashop")
    _, res = diagnose(path, repo)
    cycles = by_rule(res).get("cycle", [])
    assert any(sorted(c["nodes"]) == ["events", "order"] for c in cycles)
