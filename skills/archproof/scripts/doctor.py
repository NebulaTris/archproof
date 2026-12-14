"""Check this machine can run Archproof, and where the skill is installed.

Usage: python3 doctor.py

Checks python (3.8+), git, a Chromium-family browser for the layout steps, the optional
diagrams package (required; setup.py installs it) and Graphviz (rendering the Diagrams export), git worktree
(pr.py, drift.py --base), the languages the scaffold reads (Python, JavaScript/TypeScript, Go,
Java, Kotlin, Rust; no toolchains needed), that every script is present, and that
$ARCHPROOF_HOME/maps (default ~/.archproof/maps) is writable; lists every agent skills folder
that holds a copy of the skill.
Exit code 0 when everything needed is there (a missing browser is only a warning).
"""
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

HOSTS = [
    ("Claude Code", "~/.claude/skills"), ("Codex", "~/.codex/skills"), ("Pi", "~/.pi/agent/skills"),
    ("OpenCode", "~/.config/opencode/skills"), ("Hermes", "~/.hermes/skills"),
    ("Cursor, Copilot, Droid, Gemini CLI, Amp (shared)", "~/.agents/skills"), ("Cursor", "~/.cursor/skills"),
    ("GitHub Copilot", "~/.copilot/skills"), ("Kiro", "~/.kiro/skills"), ("Qoder", "~/.qoder/skills"),
    ("Windsurf", "~/.codeium/windsurf/skills"),
    ("Claude Code plugin", "~/.claude/plugins/cache/archproof/archproof/1.0.0/skills"),
    ("Codex plugin", "~/.codex/plugins/cache/archproof/archproof/1.0.0/skills"),
]


def main():
    ok = True
    v = sys.version_info
    print(f"{'✓' if v >= (3, 8) else '✗'} python {v.major}.{v.minor}")
    ok &= v >= (3, 8)
    g = shutil.which("git")
    print(f"{'✓' if g else '✗'} git {g or 'not found: install git'}")
    ok &= bool(g)
    try:
        from check_layout import find_browser
        br = find_browser()
    except Exception:  # noqa: BLE001
        br = None
    print(f"{'✓' if br else '!'} browser {br or 'not found: maps still build, layout checks are skipped (set ARCHPROOF_BROWSER)'}")
    import deps
    try:
        import cloud
        dg = cloud.diagrams_installed()
    except Exception:  # noqa: BLE001
        dg = False
    dot = shutil.which("dot")
    print(f"{'✓' if dg else '✗'} diagrams {'installed: cloud boxes show provider logos, the Diagrams export runs' if dg else 'not installed (required): run python3 setup.py once (installs it into ' + deps.PYLIB + ')'}")
    ok &= dg
    print(f"{'✓' if dot else '·'} graphviz {dot or 'not found (optional): needed only to render the Diagrams export'}")
    gv = shutil.which("git") and os.popen("git --version").read().strip()
    m = re.search(r"(\d+)\.(\d+)", gv or "")
    wt = bool(m) and (int(m.group(1)), int(m.group(2))) >= (2, 17)
    print(f"{'✓' if wt else '!'} git worktree {'available: pr.py and drift.py --base can check out a second commit' if wt else 'needs git 2.17+ (pr.py and drift.py --base)'}")
    langs = {".py": "Python", ".js": "JavaScript", ".ts": "TypeScript", ".go": "Go", ".java": "Java", ".kt": "Kotlin", ".rs": "Rust"}
    try:
        from readers import registry
        have = set(registry.READERS)
    except Exception as e:  # noqa: BLE001 - a broken install must show here, not as a scaffold traceback
        print(f"✗ language readers cannot load ({type(e).__name__}: {e}): reinstall the skill; scripts/readers/ must be complete")
        have = set()
        ok = False
    print("✓ scaffold languages: " + ", ".join(n for e, n in langs.items() if e in have)
          + " (read as text: no JDK, Kotlin or Rust toolchain needed)")
    missing = [n for e, n in langs.items() if e not in have]
    if missing:
        print(f"· not scaffolded yet: {', '.join(missing)} (write those parts by hand from references/schema.md)")
    scripts = ["repo_info", "scaffold", "validate", "coverage", "claims", "diagnose", "optimize_layout", "build", "check_layout",
               "finalize", "export", "drift", "pr", "import_diagram", "brand", "cloud"]
    gone = [s for s in scripts if not (HERE / f"{s}.py").is_file()]
    print(f"{'✗' if gone else '✓'} scripts " + (f"missing: {', '.join(gone)}" if gone else "all present: " + ", ".join(scripts)))
    ok &= not gone
    home = os.environ.get("ARCHPROOF_HOME", "").strip()
    print(f"  ARCHPROOF_HOME {'= ' + home if home else 'not set: maps and brands live in ~/.archproof'}")
    maps = (Path(home).expanduser() if home else Path.home() / ".archproof") / "maps"
    try:
        maps.mkdir(parents=True, exist_ok=True)
        t = maps / ".write-test"
        t.write_text("ok")
        t.unlink()
        print(f"✓ writable {maps}")
    except OSError as e:
        print(f"✗ cannot write {maps}: {e}")
        ok = False
    print(f"  skill folder: {HERE.parent}")
    found = [(n, os.path.expanduser(p)) for n, p in HOSTS if Path(os.path.expanduser(p), "archproof", "SKILL.md").is_file()]
    for n, p in found:
        print(f"  installed for {n}: {p}/archproof")
    if not found:
        print("  not installed in any agent's skills folder yet: run install.sh (or copy the folder; see README)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
