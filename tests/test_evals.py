"""The eval harness: prepare.py builds a clean workspace and score.py prints a score card."""
import json
import os
import subprocess
import sys

import pytest

from aputil import GIT_ENV, ROOT, fill, git, run, scaffold, write_json

EVALS = ROOT / "evals"


def harness(script, *args):
    r = subprocess.run([sys.executable, str(EVALS / script), *map(str, args)], capture_output=True, text=True,
                       env={**os.environ, **GIT_ENV}, timeout=600)
    return r


@pytest.fixture(scope="module")
def work(tmp_path_factory):
    w = tmp_path_factory.mktemp("evals") / "work"
    r = harness("prepare.py", w)
    assert r.returncode == 0, r.stdout + r.stderr
    return w, json.loads((w / "run.json").read_text())


def test_prepare_layout(work):
    w, info = work
    assert (w / "skill" / "archproof" / "SKILL.md").is_file()
    assert not (w / "skill" / "archproof" / "evals").exists() and not (w / "evals").exists()
    assert sorted(p.name for p in (w / "prompts").glob("*.md")) == sorted(p.name for p in (EVALS / "tasks").glob("*.md"))
    for p in (w / "prompts").glob("*.md"):
        text = p.read_text()
        assert "{" not in text and str(w) in text, p.name
    # answer keys stay out of the model's reach
    assert not list((w / "repos").rglob("*.archproof.json")) and not list((w / "repos").rglob("*.archproof.html"))
    pr = w / "repos" / "notebox-pr"
    assert git(pr, "rev-list", "--count", "HEAD") == "4"
    assert git(pr, "rev-parse", "HEAD") == info["pr"]["head"]
    assert len(info["skill_sha256"]) == 64


def score(*args):
    r = harness("score.py", *args)
    assert r.returncode in (0, 1), r.stdout + r.stderr
    return r.returncode, json.loads(r.stdout)


def test_score_a_bare_scaffold_misses_the_floor(work, tmp_path):
    w, _ = work
    repo = w / "repos" / "notebox"
    model = write_json(tmp_path / "nb.json", fill(scaffold(repo, tmp_path / "raw.json")))
    html = tmp_path / "nb.html"
    assert run("finalize.py", model, repo, html, "--skip-layout").returncode == 2
    rc, card = score("--task", "map-notebox", "--model", model, "--repo", repo, "--html", html, "--skip-layout")
    assert rc == 1 and card["floor"] is False
    assert card["validate"]["status"] == "passed" and card["finalize"]["exit"] == 2
    assert card["page"]["model_matches"] and card["page"]["receipt_matches"]
    failed = {c["name"] for c in card["task_checks"]["checks"] if not c["ok"]}
    assert "tour has 4+ stops" in failed  # the scaffold writes a 2-stop starter tour
    assert card["rubric"]["claims"] is None and card["reader"] == "not_scored"


def test_score_detects_a_page_built_from_another_model(work, tmp_path):
    w, _ = work
    repo = w / "repos" / "notebox"
    model = fill(scaffold(repo, tmp_path / "raw.json"))
    a = write_json(tmp_path / "a.json", model)
    html = tmp_path / "a.html"
    assert run("build.py", a, html, "--repo", repo).returncode == 0
    model["repo"]["tagline"] = "edited after the build"
    b = write_json(tmp_path / "b.json", model)
    _, card = score("--task", "map-notebox", "--model", b, "--repo", repo, "--html", html, "--skip-layout")
    assert card["page"]["model_matches"] is False and card["floor"] is False


def test_score_pr_map_and_claims_verdict(work, tmp_path):
    w, info = work
    repo = w / "repos" / "notebox-pr"
    out = tmp_path / "pr"
    r = run("pr.py", repo, "--base", info["pr"]["base"], "--out", out)
    assert r.returncode == 0, r.stdout + r.stderr
    claims = run("claims.py", out / "pr.archproof.json").stdout
    ids = [l.split("\t")[0] for l in claims.splitlines() if "\t" in l and not l.startswith("#")]
    verdict = tmp_path / "verdict.tsv"
    verdict.write_text("".join(f"{i}\t{'wrong' if k == 0 else 'ok'}\n" for k, i in enumerate(ids)))
    _, card = score("--task", "pr-map", "--model", out / "pr.archproof.json", "--repo", repo,
                    "--html", out / "pr.archproof.html", "--pack", out / "pr-pack.md",
                    "--claims-verdict", verdict, "--skip-layout")
    assert card["task_checks"]["passed"] == card["task_checks"]["total"], card["task_checks"]
    assert card["claims"]["wrong"] == 1 and card["claims"]["ok"] == len(ids) - 1


def test_score_drift_answer(work, tmp_path):
    w, _ = work
    repo = w / "repos" / "notebox"
    model = write_json(tmp_path / "nb.json", fill(scaffold(repo, tmp_path / "raw.json")))
    answer = tmp_path / "reply.txt"
    answer.write_text(run("drift.py", model, repo / "docs" / "architecture.mmd").stdout)
    _, card = score("--task", "drift-notebox", "--model", model, "--repo", repo, "--answer", answer, "--skip-layout")
    assert card["task_checks"]["passed"] == card["task_checks"]["total"], card["task_checks"]
    assert card["page"] == {"exists": None}
    answer.write_text("The diagram looks fine to me.\n")
    rc, card = score("--task", "drift-notebox", "--model", model, "--repo", repo, "--answer", answer, "--skip-layout")
    assert rc == 1 and card["task_checks"]["passed"] == 0


def test_score_bad_args():
    assert harness("score.py", "--task", "nope").returncode == 2
