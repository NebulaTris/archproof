"""Check this machine can run Archproof, and where the skill is installed.

Usage: python3 doctor.py

Checks python (3.8+), git, a Chromium-family browser for the layout steps, the optional
diagrams package (provider logos) and Graphviz (rendering the Diagrams export), and that
~/.archproof/maps is writable; lists every agent skills folder that holds a copy of the skill.
Exit code 0 when everything needed is there (a missing browser is only a warning).
"""
import os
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
    try:
        import cloud
        dg = cloud.diagrams_installed()
    except Exception:  # noqa: BLE001
        dg = False
    dot = shutil.which("dot")
    print(f"{'✓' if dg else '·'} diagrams {'installed: cloud boxes show provider logos' if dg else 'not installed (optional): pip install diagrams for provider logos'}")
    print(f"{'✓' if dot else '·'} graphviz {dot or 'not found (optional): needed only to render the Diagrams export'}")
    maps = Path.home() / ".archproof" / "maps"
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
