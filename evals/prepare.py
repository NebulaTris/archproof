"""Set up a clean workspace for the small-model floor evals (harness side; never shown to the model).

Usage: python3 evals/prepare.py <workdir> [--force]

Creates, under <workdir>:
  skill/archproof/       the packaged skill only (a copy of skills/archproof), what users install
  repos/notebox/         examples/notebox as a fresh one-commit git repo, without the shipped map and page
  repos/javashop/        examples/javashop the same way
  repos/notebox-pr/      notebox plus three commits (add a module, change an import, delete a file)
  home/                  ARCHPROOF_HOME for the run (maps are saved here)
  prompts/<task>.md      each task prompt with its paths filled in, ready for the runner to send
  run.json               paths, commits and the skill's sha256, for the results row

Point the agent at <workdir> (or at repos/<name> with skill/ installed) and send one prompt.
Nothing from evals/ is copied into <workdir>.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GIT_ENV = {**os.environ, "GIT_AUTHOR_NAME": "Eval", "GIT_AUTHOR_EMAIL": "eval@example.invalid",
           "GIT_COMMITTER_NAME": "Eval", "GIT_COMMITTER_EMAIL": "eval@example.invalid",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
# answer keys and build output that must not reach the model
HIDE = shutil.ignore_patterns("*.archproof.json", "*.archproof.html", "*.receipt.json", "__pycache__")


def git(repo, *args, date=None):
    env = dict(GIT_ENV)
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=env)
    if r.returncode != 0:
        sys.exit(f"prepare: git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def fresh_repo(src, dest, msg):
    shutil.copytree(src, dest, ignore=HIDE)
    git(dest, "init", "-q")
    git(dest, "config", "commit.gpgsign", "false")
    git(dest, "add", "-A")
    git(dest, "commit", "-q", "-m", msg, date="2026-03-01T09:00:00+0000")
    return git(dest, "rev-parse", "HEAD")


def pr_repo(dest):
    base = fresh_repo(ROOT / "examples" / "notebox", dest, "notebox")
    (dest / "notebox" / "export.py").write_text(
        "from .store import NoteStore\nfrom .models import Note\n\n\n"
        "def export_all():\n    store = NoteStore()\n    return [Note(**n.__dict__) for n in store.all()]\n")
    git(dest, "add", "-A")
    git(dest, "commit", "-q", "-m", "Add JSON export", date="2026-03-02T09:00:00+0000")
    sync = dest / "notebox" / "sync.py"
    sync.write_text(sync.read_text().replace("from .config import SYNC_URL", 'from .models import Note\n\nSYNC_URL = ""'))
    git(dest, "commit", "-q", "-am", "Sync no longer reads config", date="2026-03-03T09:00:00+0000")
    (dest / "notebox" / "worker.py").unlink()
    cli = dest / "notebox" / "cli.py"
    cli.write_text("".join(l for l in cli.read_text().splitlines(True) if "from .worker import" not in l))
    git(dest, "add", "-A")
    git(dest, "commit", "-q", "-m", "Drop the background worker", date="2026-03-04T09:00:00+0000")
    return base, git(dest, "rev-parse", "HEAD")


def tree_sha256(folder):
    h = hashlib.sha256()
    for p in sorted(folder.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            h.update(p.relative_to(folder).as_posix().encode() + b"\0" + p.read_bytes())
    return h.hexdigest()


def main():
    args = [a for a in sys.argv[1:] if a != "--force"]
    if len(args) != 1:
        sys.exit(__doc__.strip())
    work = Path(args[0]).resolve()
    if work.exists() and any(work.iterdir()):
        if "--force" not in sys.argv:
            sys.exit(f"prepare: {work} is not empty (pass --force to replace it)")
        shutil.rmtree(work)
    (work / "repos").mkdir(parents=True)
    (work / "home").mkdir()
    skill = work / "skill" / "archproof"
    shutil.copytree(ROOT / "skills" / "archproof", skill, ignore=shutil.ignore_patterns("__pycache__"))
    commits = {
        "notebox": fresh_repo(ROOT / "examples" / "notebox", work / "repos" / "notebox", "notebox"),
        "javashop": fresh_repo(ROOT / "examples" / "javashop", work / "repos" / "javashop", "javashop"),
    }
    base, head = pr_repo(work / "repos" / "notebox-pr")
    values = {
        "SKILL_DIR": str(skill), "ARCHPROOF_HOME": str(work / "home"),
        "NOTEBOX": str(work / "repos" / "notebox"), "JAVASHOP": str(work / "repos" / "javashop"),
        "PR_REPO": str(work / "repos" / "notebox-pr"), "PR_BASE": base, "PR_HEAD": head,
        "PR_OUT": str(work / "out" / "pr"),
    }
    (work / "prompts").mkdir()
    for task in sorted((HERE / "tasks").glob("*.md")):
        text = task.read_text(encoding="utf-8")
        for k, v in values.items():
            text = text.replace("{" + k + "}", v)
        (work / "prompts" / task.name).write_text(text, encoding="utf-8")
    src = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    run = {"workdir": str(work), "source_commit": src.stdout.strip() or "unknown",
           "skill_sha256": tree_sha256(skill), "repos": commits, "pr": {"base": base, "head": head}, "paths": values}
    (work / "run.json").write_text(json.dumps(run, indent=1) + "\n")
    print(json.dumps(run, indent=1))


if __name__ == "__main__":
    main()
