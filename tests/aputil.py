"""Shared helpers for the archproof test suite (stdlib only).

Every test works on throwaway git repos built under pytest's tmp_path, so nothing depends on
this repo's own history. Scripts run as subprocesses with the same interpreter as pytest.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "archproof"
SCRIPTS = SKILL / "scripts"
EXAMPLES = ROOT / "examples"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

# A fixed identity and no user/system git config, so commits are the same on every machine
# (no gpg signing, hooks or templates from the developer's ~/.gitconfig).
GIT_ENV = {
    "GIT_AUTHOR_NAME": "Archproof Test",
    "GIT_AUTHOR_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_NAME": "Archproof Test",
    "GIT_COMMITTER_EMAIL": "test@example.invalid",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_TERMINAL_PROMPT": "0",
}
SHA = re.compile(r"^[0-9a-f]{40}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def git(repo, *args, env=None, check=True):
    e = {**os.environ, **GIT_ENV, **(env or {})}
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=e)
    if check and r.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed in {repo}:\n{r.stdout}\n{r.stderr}")
    return r.stdout.strip()


def init_repo(path):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q")
    git(path, "config", "commit.gpgsign", "false")
    git(path, "config", "core.autocrlf", "false")
    return path


def commit(repo, msg, date="2026-01-01T12:00:00+0000", paths=None):
    """Stage everything (or `paths`) and commit with a fixed author and committer date. Returns the full sha."""
    if paths is None:
        git(repo, "add", "-A")
    else:
        git(repo, "add", "-A", "--", *paths)
    git(repo, "commit", "-q", "--allow-empty", "-m", msg, env={"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date})
    return git(repo, "rev-parse", "HEAD")


def copy_example(name, dest):
    """Copy examples/<name> to dest (a new folder), make it a git repo and commit it once."""
    dest = Path(dest)
    shutil.copytree(EXAMPLES / name, dest)
    init_repo(dest)
    commit(dest, f"import {name}")
    return dest


def run(script, *args, cwd=None, env=None, timeout=180, scripts=SCRIPTS):
    """Run skills/archproof/scripts/<script> and return the CompletedProcess (never raises on exit code)."""
    e = {**os.environ, **GIT_ENV, **(env or {})}
    return subprocess.run([sys.executable, str(Path(scripts) / script), *map(str, args)], capture_output=True,
                          text=True, cwd=str(cwd) if cwd else None, env=e, timeout=timeout)


def run_json(script, *args, **kw):
    r = run(script, *args, **kw)
    try:
        return r, json.loads(r.stdout)
    except ValueError:
        raise AssertionError(f"{script} did not print JSON (exit {r.returncode}):\n{r.stdout}\n{r.stderr}")


def scaffold(repo, out, **kw):
    r = run("scaffold.py", repo, "--out", out, "--force", **kw)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(Path(out).read_text(encoding="utf-8"))


# Short fillers for fields with tight text limits, so a filled model passes without text-cut warnings.
SHORT = {"label": "Filled", "sub": "filled", "name": "Filled flow", "title": "Filled title"}


def fill(obj, key=None):
    """Replace every TODO string in a scaffolded model with plain text, as an agent would."""
    if isinstance(obj, dict):
        return {k: fill(v, k) for k, v in obj.items()}
    if isinstance(obj, list):
        return [fill(v, key) for v in obj]
    if isinstance(obj, str) and "TODO" in obj:
        return SHORT.get(key, "Filled in by the test helper from the code.")
    return obj


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
    return Path(path)


def line_range(lines):
    a, _, b = str(lines).partition("-")
    return int(a), int(b or a)


def text_at(repo, file, lines):
    """The text of file's 1-based inclusive `lines` range, read from the working tree."""
    a, b = line_range(lines)
    all_lines = Path(repo, file).read_text(encoding="utf-8").splitlines()
    assert 1 <= a <= b <= len(all_lines), f"{file}:{lines} outside 1-{len(all_lines)}"
    return "\n".join(all_lines[a - 1:b])


def assert_evidence(repo, ev):
    assert ev and ev.get("file") and ev.get("lines") and ev.get("match"), ev
    assert ev["match"] in text_at(repo, ev["file"], ev["lines"]), f"{ev['match']!r} not at {ev['file']}:{ev['lines']}"


def codes(result, bucket="errors"):
    return [d["code"] for d in result.get(bucket, [])]


def validate(model_path, repo):
    r, res = run_json("validate.py", model_path, repo, "--json")
    return r.returncode, res


def find_browser():
    import check_layout  # noqa: E402  (from SCRIPTS on sys.path)
    return check_layout.find_browser()
