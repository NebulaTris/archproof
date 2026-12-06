"""Render a archproof model into a single self-contained HTML file.

Usage: python3 build.py <model.json> <out.html> [--repo <dir>] [--no-validate]

The model is validated first (against --repo, or repo.path from the model) and
nothing is written if it has errors, so a broken model never replaces a good
chart. The file is written beside its target and then swapped into place.
--no-validate is for models with no repo behind them, such as demos.
"""
import html
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent


def fail(error_type, message):
    sys.exit(message)


def main():
    args = sys.argv[1:]
    skip = "--no-validate" in args
    args = [a for a in args if a != "--no-validate"]
    repo = None
    if "--repo" in args:
        i = args.index("--repo")
        if i + 1 >= len(args):
            sys.exit(__doc__.strip())
        repo = args[i + 1]
        del args[i:i + 2]
    if len(args) != 2:
        sys.exit(__doc__.strip())
    model_path, out = pathlib.Path(args[0]), pathlib.Path(args[1])
    try:
        model = json.loads(model_path.read_text())
    except (OSError, ValueError) as e:
        fail("model_unreadable", f"build: cannot read {model_path}: {e}")

    repo = repo or model.get("repo", {}).get("path")
    if not skip:
        if not repo or not pathlib.Path(repo).is_dir():
            fail("no_repo", "build: no repo to validate against; pass --repo <dir>, or --no-validate for a model with no repo")
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "validate.py"), str(model_path), repo],
                           capture_output=True, text=True, env={**os.environ, "ARCHPROOF_BUILD": "1"})
        if r.returncode != 0:
            sys.stdout.write(r.stdout)
            fail("validation", f"build: not written; fix the errors above first ({out} is unchanged)")

    tpl = (HERE.parent / "assets" / "template.html").read_text()
    # "</" inside the JSON would close the <script> block early.
    blob = json.dumps(model, ensure_ascii=False).replace("</", "<\\/")
    title = html.escape(model["repo"]["name"]) + " · Archproof"
    page = tpl.replace("__MODEL__", blob).replace("<title>Archproof</title>", f"<title>{title}</title>")

    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{out.name}.", dir=out.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(page)
        os.chmod(tmp, 0o644)
        os.replace(tmp, out)
    except BaseException:
        pathlib.Path(tmp).unlink(missing_ok=True)
        raise
    size = out.stat().st_size
    print(out, size, "bytes")


if __name__ == "__main__":
    main()
