"""Run every gate on a map in order and write a receipt: the one command before handing a chart over.

Usage: python3 finalize.py <model.json> <repo-dir> <out.html> [--json] [--skip-layout] [--claims <verdicts.jsonl>]

Gates, in order:
  validate   validate.py; errors stop here (nothing is built)
  coverage   coverage.py; advisory, never fails
  diagnose   diagnose.py; advisory (the findings go in the receipt; --write them yourself to show them)
  build      build.py; fails if the page cannot be written
  layout     check_layout.py; fails on layout errors, skipped when no browser is found (or --skip-layout)

Writes <out minus .html>.receipt.json:
  {"tool": "archproof", "version": "2.0.0", "repo", "repo_path", "commit", "model", "html",
   "model_sha256", "html_sha256", "generated",
   "gates": {"validate", "coverage", "diagnose", "build", "layout"},
   "claims": "not_run", "visual_review": "not_requested", "errors": n, "warnings": n, "diagnostics": [...]}
repo_path, model and html are relative to the receipt's folder (absolute only when no relative path
exists, e.g. another drive). With --claims (the verdict file from references/verify.md), "claims" is
"checked" and "claim_counts" holds {confirmed, wrong, not_found, gaps}; the counts never fail a gate.
Each diagnostic is {code, severity, where, msg, fix, fixes, evidence?, gate}. Gate values: passed,
failed, advisory, not_run, and for layout skipped:no-browser or skipped:requested.

Exit codes: 0 every gate passed, 1 a gate failed (the receipt lists why), 2 passed but the layout
was not checked (no browser, or --skip-layout).
"""
import datetime
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = "2.0.0"
MISSING_FIX = "check the path; the model lives in $ARCHPROOF_HOME/maps (default ~/.archproof/maps), and repo_info.py <repo> prints its mapPath"


def sha256(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def rel(path, base):
    """path relative to the folder `base`, so the receipt holds no machine paths; absolute when impossible."""
    p = Path(path).resolve()
    try:
        return Path(os.path.relpath(p, Path(base).resolve())).as_posix()
    except ValueError:  # another drive on Windows
        return str(p)


def claim_counts(path):
    """{confirmed, wrong, not_found, gaps} from a verify.md verdict file (JSON Lines); None if unreadable."""
    counts = {"confirmed": 0, "wrong": 0, "not_found": 0, "gaps": 0}
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if not isinstance(o, dict):
            continue
        if isinstance(o.get("gaps"), list):
            counts["gaps"] += len(o["gaps"])
        elif o.get("verdict") in counts:
            counts[o["verdict"]] += 1
    return counts


def run(script, *args):
    r = subprocess.run([sys.executable, str(HERE / script), *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def parse(out):
    try:
        return json.loads(out)
    except ValueError:
        return None


def tag(items, gate, severity=None):
    out = []
    for d in items or []:
        if not isinstance(d, dict):
            continue
        d = dict(d)
        d.setdefault("severity", severity or "warning")
        d.setdefault("fixes", [d["fix"]] if d.get("fix") else [])
        d["gate"] = gate
        out.append(d)
    return out


def layout_diagnostics(res):
    """check_layout --json is a list of {view, issues: [{sev, code, where, msg, fix}]} or carries a diagnostics list."""
    if isinstance(res, dict):
        return tag(res.get("diagnostics") or (res.get("errors", []) + res.get("warnings", [])), "layout")
    out = []
    for v in res if isinstance(res, list) else []:
        for i in v.get("issues", []) if isinstance(v, dict) else []:
            d = {k: i[k] for k in ("code", "where", "msg", "fix", "fixes", "evidence") if k in i}
            d["severity"] = "error" if i.get("sev") == "error" else i.get("severity", "warning")
            d.setdefault("where", v.get("view"))
            out.append(d)
    return tag(out, "layout")


def main():
    a = sys.argv[1:]
    claims_file = None
    if "--claims" in a:
        i = a.index("--claims")
        if i + 1 >= len(a):
            sys.exit(__doc__.strip())
        claims_file = a[i + 1]
        a = a[:i] + a[i + 2:]
    flags = {x for x in a if x in ("--json", "--skip-layout")}
    args = [x for x in a if x not in flags]
    if len(args) != 3:
        sys.exit(__doc__.strip())
    model_path, repo, html = args
    html_p = Path(html)
    receipt_p = html_p.with_name((html_p.name[:-5] if html_p.name.lower().endswith(".html") else html_p.name) + ".receipt.json")
    try:
        model = json.load(open(model_path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        model = {}
        load_error = str(e)
        load_code = "model-missing" if isinstance(e, OSError) else "model-json"
    else:
        load_error = None
    r = model.get("repo", {}) if isinstance(model, dict) else {}
    gates = {"validate": "not_run", "coverage": "not_run", "diagnose": "not_run", "build": "not_run", "layout": "not_run"}
    diags, notes = [], []
    counts = claim_counts(claims_file) if claims_file else None
    if claims_file and counts is None:
        diags.append({"code": "claims-unreadable", "severity": "warning", "where": str(claims_file), "msg": "cannot read the verdict file",
                      "fix": "check the path to the verdicts.jsonl written by the claim check", "fixes": [], "gate": "claims"})
    elif counts:
        notes.append("claims: " + ", ".join(f"{v} {k}" for k, v in counts.items()))

    def finish(code):
        base = receipt_p.parent
        rec = {"tool": "archproof", "version": VERSION, "repo": r.get("name"), "repo_path": rel(repo, base),
               "commit": r.get("commit"), "model": rel(model_path, base), "html": rel(html_p, base),
               "model_sha256": sha256(model_path), "html_sha256": sha256(html_p) if gates["build"] == "passed" else None,
               "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "gates": gates, "claims": "checked" if counts else "not_run", **({"claim_counts": counts} if counts else {}), "visual_review": "not_requested",
               "errors": sum(1 for d in diags if d.get("severity") == "error"),
               "warnings": sum(1 for d in diags if d.get("severity") == "warning"), "diagnostics": diags}
        receipt_p.parent.mkdir(parents=True, exist_ok=True)
        receipt_p.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        if "--json" in flags:
            print(json.dumps(rec, indent=1, ensure_ascii=False))
        else:
            for g, s in gates.items():
                mark = {"passed": "✓", "failed": "✗", "advisory": "·", "not_run": " "}.get(s, "!")
                print(f"{mark} {g:<9} {s}")
            for n in notes:
                print(f"  {n}")
            for d in diags:
                if d.get("severity") == "error":
                    print(f"  E [{d.get('code')}] {d.get('where')}: {d.get('msg')}\n      fix: {d.get('fix')}")
            print(f"receipt {receipt_p} ({rec['errors']} errors, {rec['warnings']} warnings)")
        sys.exit(code)

    if load_error:
        gates["validate"] = "failed"
        fix = MISSING_FIX if load_code == "model-missing" else "fix the JSON syntax at the reported position"
        diags.append({"code": load_code, "severity": "error", "where": "model", "msg": f"cannot read the model: {load_error}",
                      "fix": fix, "fixes": [fix], "gate": "validate"})
        finish(1)

    rc, out, err = run("validate.py", model_path, repo, "--json")
    res = parse(out)
    if res is None:
        gates["validate"] = "failed"
        diags.append({"code": "validate-crashed", "severity": "error", "where": "validate.py", "msg": (err or out)[-400:],
                      "fix": "run validate.py directly to see the problem", "fixes": [], "gate": "validate"})
        finish(1)
    diags += tag(res.get("errors"), "validate", "error") + tag(res.get("warnings"), "validate", "warning")
    if rc != 0:
        gates["validate"] = "failed"
        finish(1)
    gates["validate"] = "passed"

    rc, out, err = run("coverage.py", model_path, repo, "--json")
    res = parse(out)
    gates["coverage"] = "advisory" if res is not None else "failed"
    if res is not None:
        notes.append(f"coverage: {res.get('covered_files')}/{res.get('source_files')} files, {res.get('covered_lines_pct')}% of lines")
        diags += tag(res.get("diagnostics"), "coverage")

    rc, out, err = run("diagnose.py", model_path, repo, "--json")
    res = parse(out)
    gates["diagnose"] = "advisory" if res is not None else "failed"
    if res is not None:
        f = res.get("diagnosis", {}).get("findings", [])
        notes.append(f"diagnose: {len(f)} finding(s)" + ("" if model.get("diagnosis") else " (not stored; diagnose.py --write shows them in the chart)"))
        # findings are advisory here: an error-severity finding is reported as a warning of this gate
        diags += [dict(d, severity="warning" if d.get("severity") == "error" else d.get("severity")) for d in tag(res.get("diagnostics"), "diagnose")]

    rc, out, err = run("build.py", model_path, html, "--repo", repo)
    if rc != 0:
        gates["build"] = "failed"
        diags.append({"code": "build-failed", "severity": "error", "where": str(html), "msg": (out + err).strip()[-400:],
                      "fix": "run build.py directly and fix what it reports", "fixes": [], "gate": "build"})
        finish(1)
    gates["build"] = "passed"
    notes += [l for l in out.splitlines() if l.startswith("build:")]

    if "--skip-layout" in flags:
        gates["layout"] = "skipped:requested"
        finish(2)
    rc, out, err = run("check_layout.py", html, "--json")
    if rc == 2:
        gates["layout"] = "skipped:no-browser"
        notes.append("layout: " + (out.strip() or "no browser").splitlines()[-1])
        finish(2)
    res = parse(out)
    diags += layout_diagnostics(res)
    gates["layout"] = "passed" if rc == 0 else "failed"
    finish(0 if rc == 0 else 1)


if __name__ == "__main__":
    main()
