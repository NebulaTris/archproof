"""setup.py and deps.py: `diagrams` lives in Archproof's own folder, every script and the Diagrams render see it,
and the Diagrams export gives folder boxes their language icon."""
import os
import subprocess
import sys

from aputil import SCRIPTS

sys.path.insert(0, str(SCRIPTS))
import export  # noqa: E402


def env_home(tmp_path):
    return {**os.environ, "ARCHPROOF_HOME": str(tmp_path / "home"), "PYTHONPATH": ""}


def test_setup_check_reports_missing_diagrams_without_installing(tmp_path):
    env = env_home(tmp_path)
    probe = subprocess.run([sys.executable, "-c", "import diagrams"], capture_output=True, env=env)
    r = subprocess.run([sys.executable, str(SCRIPTS / "setup.py"), "--check"], capture_output=True, text=True, env=env)
    if probe.returncode == 0:  # diagrams is in this Python's own site-packages
        assert r.returncode == 0 and "✓ diagrams ready" in r.stdout
    else:
        assert r.returncode == 1 and "✗ diagrams" in r.stdout
    assert not (tmp_path / "home" / "pylib").exists(), "--check must not install anything"


def test_deps_puts_pylib_on_the_path_for_scripts_and_subprocesses(tmp_path):
    pylib = tmp_path / "home" / "pylib"
    (pylib / "fakepkg").mkdir(parents=True)
    (pylib / "fakepkg" / "__init__.py").write_text("X = 42\n")
    env = env_home(tmp_path)
    code = ("import sys; sys.path.insert(0, %r); import deps, subprocess; import fakepkg; "
            "r = subprocess.run([sys.executable, '-c', 'import fakepkg; print(fakepkg.X)'], capture_output=True, "
            "text=True, env=deps.child_env()); print(fakepkg.X, r.stdout.strip())") % str(SCRIPTS)
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.split() == ["42", "42"]


def test_doctor_requires_diagrams(tmp_path):
    env = env_home(tmp_path)
    probe = subprocess.run([sys.executable, "-c", "import diagrams"], capture_output=True, env=env)
    r = subprocess.run([sys.executable, str(SCRIPTS / "doctor.py")], capture_output=True, text=True, env=env)
    if probe.returncode:
        assert "✗ diagrams not installed (required): run python3 setup.py" in r.stdout
        assert r.returncode == 1


def test_folder_boxes_get_their_language_icon():
    m = {"views": {
        "c-order": {"nodes": [{"file": "src/main/java/a/OrderService.java"}, {"file": "src/main/java/a/Order.java"},
                              {"file": "src/main/java/a/Notes.kt"}]},
        "c-empty": {"nodes": []}}}
    assert export.diagrams_node({"file": "src/main/java/a/", "opens": "c-order"}, m) == "programming.language.Java"
    assert export.diagrams_node({"file": "src/main/kotlin/a/notify/", "opens": "c-empty"}, m) == "programming.language.Kotlin"
    assert export.diagrams_node({"file": "app/things/"}, m) == "generic.blank.Blank"
    assert export.diagrams_node({"file": "x/", "shape": "hub"}, m) == "onprem.compute.Server"
    assert export.diagrams_node({"file": "svc/Order.java"}) == "programming.language.Java"


def test_default_export_palette_is_ember():
    assert export.DIAGRAM_THEME["bg"] == "#08080e" and export.DIAGRAM_THEME["edge"] == "#e8855a"
    assert export.PALETTE["flow"] == "#e8855a"
