"""One-time setup: install the `diagrams` package Archproof needs, and say whether Graphviz is there.

Usage: python3 setup.py [--check]

`diagrams` (diagrams.mingrammer.com) gives cloud and database boxes their real provider logos and powers the
Diagrams-as-code export. It goes into $ARCHPROOF_HOME/pylib (default ~/.archproof/pylib), not the system Python,
so it needs no admin rights and never fights a system-managed Python. This is the only Archproof step that uses
the network (PyPI). Graphviz is a system program, needed only to render the Diagrams export to PNG; setup prints
the command for this OS rather than installing it. --check reports without installing.
Exit code 0 when `diagrams` is usable.
"""
import importlib
import os
import platform
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deps  # noqa: E402

GRAPHVIZ = {"Darwin": "brew install graphviz", "Linux": "sudo apt install graphviz  (or dnf / pacman)",
            "Windows": "winget install graphviz"}


def have_diagrams():
    importlib.invalidate_caches()
    deps.activate()
    try:
        importlib.import_module("diagrams")
        return True
    except Exception:
        return False


def install():
    os.makedirs(deps.PYLIB, exist_ok=True)
    cmd = [sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--upgrade",
           "--target", deps.PYLIB, "diagrams"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode and "externally-managed" in (r.stderr + r.stdout):
        # the target is Archproof's own folder, so overriding the system-Python guard changes nothing system-wide
        r = subprocess.run(cmd + ["--break-system-packages"], capture_output=True, text=True)
    if r.returncode:
        sys.stderr.write((r.stderr or r.stdout)[-1500:])
    return r.returncode == 0


def main():
    check = "--check" in sys.argv[1:]
    ok = have_diagrams()
    if not ok and not check:
        print(f"setup: installing diagrams into {deps.PYLIB} ...", flush=True)
        if not install():
            print("✗ diagrams could not be installed. Is pip available (python3 -m ensurepip) and PyPI reachable?")
        ok = have_diagrams()
    print(f"{'✓' if ok else '✗'} diagrams {'ready' if ok else 'missing: run python3 setup.py'}")
    dot = shutil.which("dot")
    print(f"{'✓' if dot else '·'} graphviz {dot if dot else 'not found: only needed to render the Diagrams export to PNG; ' + GRAPHVIZ.get(platform.system(), 'install Graphviz')}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
