"""coverage.py: which files count as source, and that unreadable files are skipped, not crashed on."""
import json
import os
import sys

import pytest

from aputil import commit, init_repo, run, run_json, scaffold

import coverage  # noqa: E402  (skills/archproof/scripts, put on sys.path by aputil)

FILES = {
    # JVM package folders named like repo-layout folders are still source
    "src/main/java/com/example/build/A.java": "package com.example.build;\n\nimport com.example.docs.D;\n\npublic class A {\n    D d;\n}\n",
    "src/main/java/com/example/docs/D.java": "package com.example.docs;\n\npublic class D {\n}\n",
    "src/main/kotlin/com/example/examples/K.kt": "package com.example.examples\n\nclass K\n",
    "pkg/ok.py": "import os\n",
    # skipped: tests, top-level examples/, docs/, build output, test file names
    "src/test/java/com/example/build/ATest.java": "class ATest {}\n",
    "src/main/java/com/example/test/Helper.java": "class Helper {}\n",
    "tests/test_x.py": "x = 1\n",
    "pkg/test_y.py": "y = 1\n",
    "web/app.test.js": "1\n",
    "examples/demo/e.py": "e = 1\n",
    "docs/conf.py": "c = 1\n",
    "build/gen.py": "g = 1\n",
}


@pytest.fixture(scope="module")
def cov_repo(tmp_path_factory):
    repo = tmp_path_factory.mktemp("cov") / "cov"
    for rel, text in FILES.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    init_repo(repo)
    commit(repo, "files")
    return repo


def test_counted_and_skipped(cov_repo):
    got = coverage.files(cov_repo)
    assert set(got) == {"src/main/java/com/example/build/A.java", "src/main/java/com/example/docs/D.java",
                        "src/main/kotlin/com/example/examples/K.kt", "pkg/ok.py"}
    assert got["src/main/java/com/example/build/A.java"] == 7


@pytest.mark.parametrize("path,skipped", [
    ("src/main/java/com/example/build", False),
    ("src/main/java/com/acme/docs/v1", False),
    ("src/main/kotlin/org/example", False),
    ("src/test/java/com/example", True),
    ("src/main/java/com/example/fixtures", True),
    ("examples/app", True),
    ("tests/unit", True),
    ("node_modules/x", True),
    (".github/workflows", True),
    ("app/src", False),
])
def test_skipped_dir(path, skipped):
    assert coverage.skipped_dir(tuple(path.split("/"))) is skipped


def test_report_json(cov_repo, tmp_path):
    model = scaffold(cov_repo, tmp_path / "m.json")
    r, res = run_json("coverage.py", tmp_path / "m.json", cov_repo, "--json")
    assert r.returncode == 0
    assert res["source_files"] == 4 and res["covered_files"] == 4 and res["covered_lines_pct"] == 100.0
    assert isinstance(res["diagnostics"], list)
    assert model["views"]["comp"]["nodes"]


def test_low_coverage_is_advisory(cov_repo, tmp_path):
    model = scaffold(cov_repo, tmp_path / "m.json")
    model["views"] = {k: v for k, v in model["views"].items() if k == "system"}
    (tmp_path / "m.json").write_text(json.dumps(model))
    r, res = run_json("coverage.py", tmp_path / "m.json", cov_repo, "--json")
    assert r.returncode == 0  # a report, never a failure
    assert res["covered_files"] < res["source_files"]
    for d in res["diagnostics"]:
        assert {"code", "severity", "where", "msg", "fix", "fixes"} <= set(d)
        assert d["code"].startswith("coverage-")


def _broken_repo(tmp_path):
    repo = init_repo(tmp_path / "broken")
    (repo / "pkg").mkdir()
    (repo / "pkg" / "ok.py").write_text("from .other import x\n")
    (repo / "pkg" / "other.py").write_text("x = 1\n")
    (repo / "pkg" / "secret.py").write_text("s = 1\n")
    os.symlink("does-not-exist.py", repo / "pkg" / "dangling.py")
    commit(repo, "broken files")
    return repo


def test_dangling_symlink_is_skipped(tmp_path):
    repo = _broken_repo(tmp_path)
    assert set(coverage.files(repo)) == {"pkg/ok.py", "pkg/other.py", "pkg/secret.py"}
    r = run("scaffold.py", repo, "--out", tmp_path / "m.json", "--force")
    assert r.returncode == 0, r.stdout + r.stderr
    r = run("coverage.py", tmp_path / "m.json", repo, "--json")
    assert r.returncode == 0 and "Traceback" not in r.stderr


@pytest.mark.skipif(sys.platform == "win32" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                    reason="chmod 000 does not stop root (or Windows) from reading a file")
def test_unreadable_file_is_skipped(tmp_path):
    repo = _broken_repo(tmp_path)
    secret = repo / "pkg" / "secret.py"
    secret.chmod(0)
    try:
        try:
            secret.read_text()
            pytest.skip("this OS lets us read a chmod 000 file")
        except OSError:
            pass
        assert set(coverage.files(repo)) == {"pkg/ok.py", "pkg/other.py"}
        r = run("scaffold.py", repo, "--out", tmp_path / "m.json", "--force")
        assert r.returncode == 0 and "Traceback" not in r.stderr, r.stdout + r.stderr
        r = run("coverage.py", tmp_path / "m.json", repo, "--json")
        assert r.returncode == 0 and "Traceback" not in r.stderr
    finally:
        secret.chmod(0o644)
