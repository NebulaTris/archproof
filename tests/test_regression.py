"""The scaffold's output for the Python/JS examples must not change with the new readers.

The baseline is the committed scaffold at ARCHPROOF_BASELINE_REF (default: the first of `main`,
`origin/main` and HEAD that exists; on a branch this compares against main, on main against itself). The old scripts predate ARCHPROOF_HOME, so they run from a temporary copy with
HOME pointed at a temporary folder; --out keeps both runs away from any saved map.
"""
import io
import os
import subprocess
import sys
import tarfile

import pytest

from aputil import GIT_ENV, ROOT, scaffold


def _baseline_ref():
    want = os.environ.get("ARCHPROOF_BASELINE_REF")
    cands = [want] if want else ["main", "origin/main", "HEAD"]
    for ref in cands:
        r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--verify", "--quiet", ref + "^{commit}"],
                           capture_output=True, text=True)
        if r.returncode == 0:
            r2 = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{ref}:skills/archproof/scripts/scaffold.py"],
                                capture_output=True)
            if r2.returncode == 0:
                return ref
    return None


@pytest.fixture(scope="module")
def baseline_scripts(tmp_path_factory):
    ref = _baseline_ref()
    if ref is None:
        pytest.skip("no git history for this checkout (or no scaffold.py at the baseline ref): "
                    "set ARCHPROOF_BASELINE_REF to a commit that has skills/archproof/scripts")
    r = subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar", ref, "skills/archproof"],
                       capture_output=True)
    if r.returncode != 0:
        pytest.skip(f"git archive {ref} failed: {r.stderr.decode(errors='replace')}")
    dest = tmp_path_factory.mktemp("baseline")
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tf:
        tf.extractall(dest, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
    home = tmp_path_factory.mktemp("baseline-home")
    return ref, dest / "skills" / "archproof" / "scripts", home


@pytest.mark.parametrize("name", ["notebox", "photoshare"])
def test_scaffold_output_is_byte_identical_to_baseline(name, example_repo, baseline_scripts, tmp_path):
    ref, scripts, home = baseline_scripts
    repo = example_repo(name)
    new = tmp_path / "new.json"
    old = tmp_path / "old.json"
    scaffold(repo, new)
    env = {k: v for k, v in os.environ.items() if k != "ARCHPROOF_HOME"}
    env.update(GIT_ENV, HOME=str(home))
    r = subprocess.run([sys.executable, str(scripts / "scaffold.py"), str(repo), "--out", str(old), "--force"],
                       capture_output=True, text=True, cwd=str(tmp_path), env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert old.read_bytes() == new.read_bytes(), f"scaffold output for {name} differs from the scaffold at {ref}"
