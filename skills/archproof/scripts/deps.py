"""Where Archproof keeps its own Python packages, so `diagrams` works without touching the system Python.

setup.py installs `diagrams` into $ARCHPROOF_HOME/pylib (default ~/.archproof/pylib). Importing this module puts
that folder on sys.path, and child() gives a subprocess the same view, so every script finds the package there
or in the normal site-packages, whichever has it.
"""
import os
import sys

PYLIB = os.path.join(os.path.expanduser(os.environ.get("ARCHPROOF_HOME", "").strip() or "~/.archproof"), "pylib")


def activate():
    if os.path.isdir(PYLIB) and PYLIB not in sys.path:
        sys.path.append(PYLIB)


def child_env():
    """Environment for a Python subprocess that must see the same packages (the Diagrams render)."""
    env = dict(os.environ)
    if os.path.isdir(PYLIB):
        env["PYTHONPATH"] = os.pathsep.join(p for p in (env.get("PYTHONPATH", ""), PYLIB) if p)
    return env


activate()
