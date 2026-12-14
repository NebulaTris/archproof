"""Show which parts of the repo a model covers and which it leaves out.

Usage: python3 coverage.py <model.json> <folder> [--json]

Lists the repo's source files (git ls-files, code only), counts their lines, and marks a
file covered when any node, detail view, stream or edge evidence points at it, or at a folder
containing it (a node whose file is a folder covers that folder; ERD entities, relation and
transition evidence and lifecycle files count too; PR ghosts do not). Prints coverage by line count
and the largest uncovered folders and files, so you can see whether something big is missing before
building. --json adds "diagnostics": advisory {code, severity, where, msg, fix, fixes, evidence}
objects (coverage-folder-unmapped, coverage-low). Exit code is always 0: this is a report, not a check.
"""
import json
import pathlib
import subprocess
import sys
from collections import defaultdict


def _isfile(p):
    """is_file() that treats an unreadable path (permissions, sandbox, broken link) as absent instead of crashing."""
    try:
        return p.is_file()
    except OSError:
        return False

CODE = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java", ".kt", ".kts", ".scala", ".go", ".rs",
        ".rb", ".php", ".cs", ".fs", ".swift", ".m", ".mm", ".c", ".cc", ".cpp", ".h", ".hpp", ".ex", ".exs",
        ".erl", ".clj", ".dart", ".lua", ".sql", ".vue", ".svelte", ".sh", ".tf", ".proto", ".graphql"}
SKIP_PARTS = {"test", "tests", "__tests__", "spec", "specs", "testdata", "fixtures", "examples", "example",
              "docs", "vendor", "third_party", "node_modules", "dist", "build", "generated", "migrations"}
# Below a JVM source root the folders are package names (com/example/build/...), not repo layout,
# so only test folders are skipped there.
JVM_ROOTS = {"java", "kotlin", "scala", "groovy"}
JVM_SKIP = {"test", "tests", "testdata", "fixtures"}


def skipped_dir(parts):
    for k, part in enumerate(parts):
        low = part.lower()
        if part.startswith("."):
            return True
        if low in JVM_ROOTS and k > 0 and parts[k - 1].lower() in {"main", "test", "src"} | JVM_ROOTS:
            return low in JVM_SKIP or any(p.lower() in JVM_SKIP for p in parts[k + 1:]) or parts[k - 1].lower() == "test"
        if low in SKIP_PARTS:
            return True
    return False


def files(repo):
    r = subprocess.run(["git", "-C", str(repo), "ls-files"], capture_output=True, text=True)
    paths = r.stdout.splitlines() if r.returncode == 0 else [
        str(p.relative_to(repo)) for p in pathlib.Path(repo).rglob("*") if _isfile(p)]
    out = {}
    for p in paths:
        pp = pathlib.PurePosixPath(p)
        if pp.suffix not in CODE or skipped_dir(pp.parts[:-1]):
            continue
        if ".test." in pp.name or ".spec." in pp.name or pp.name.startswith("test_") or pp.name.endswith("_test.go"):
            continue
        try:
            with open(pathlib.Path(repo) / p, "rb") as fh:
                out[p] = sum(1 for _ in fh)
        except OSError:
            pass
    return out


def referenced(model):
    refs = set()
    for s in model.get("streams", []):
        refs.add(s.get("file", ""))
    for v in model.get("views", {}).values():
        refs.add(v.get("file", ""))
        for n in v.get("nodes", []) + v.get("entities", []):
            if n.get("change") != "removed":  # a PR ghost is not in the code any more
                refs.add(n.get("file", ""))
        for e in v.get("edges", []) + v.get("relations", []) + v.get("transitions", []):
            if e.get("change") != "removed":
                refs.add((e.get("evidence") or {}).get("file", ""))
    return {r.rstrip("/") for r in refs if isinstance(r, str) and r}


def diagnostics(report, threshold=300):
    """Coverage as structured, advisory diagnostics (finalize.py collects them)."""
    out = []
    for d, n in report["uncovered_dirs"]:
        if n >= threshold:
            out.append({"code": "coverage-folder-unmapped", "severity": "warning", "where": d + "/",
                        "msg": f"{n} source lines in {d}/ are on no box", "fix": f"add a box for {d}/ if a newcomer needs it, or leave it off on purpose",
                        "fixes": [f"add a box for {d}/ if a newcomer needs it, or leave it off on purpose", f"point an existing box's file at {d}/"],
                        "evidence": {"file": d + "/", "lines": str(n)}})
    if report["covered_lines_pct"] < 50:
        out.append({"code": "coverage-low", "severity": "warning", "where": "model",
                    "msg": f"only {report['covered_lines_pct']}% of source lines are on the map",
                    "fix": "map the largest uncovered folders listed by coverage.py", "fixes": ["map the largest uncovered folders listed by coverage.py"]})
    return out


def main():
    args = [a for a in sys.argv[1:] if a != "--json"]
    if len(args) != 2:
        sys.exit(__doc__.strip())
    model = json.load(open(args[0], encoding="utf-8"))
    src, refs = files(args[1]), referenced(model)
    covered = {f for f in src if f in refs or any(f.startswith(r + "/") for r in refs)}
    total = sum(src.values()) or 1
    done = sum(src[f] for f in covered)
    missing = {f: n for f, n in src.items() if f not in covered}
    by_dir = defaultdict(int)
    for f, n in missing.items():
        by_dir[str(pathlib.PurePosixPath(f).parent)] += n
    report = {
        "source_files": len(src), "covered_files": len(covered),
        "covered_lines_pct": round(100 * done / total, 1),
        "uncovered_dirs": sorted(by_dir.items(), key=lambda x: -x[1])[:10],
        "uncovered_files": sorted(missing.items(), key=lambda x: -x[1])[:15],
    }
    report["diagnostics"] = diagnostics(report)
    if "--json" in sys.argv:
        print(json.dumps(report, indent=1))
        return
    print(f"covered {report['covered_files']}/{report['source_files']} source files, "
          f"{report['covered_lines_pct']}% of source lines")
    if missing:
        print("largest uncovered folders (lines):")
        for d, n in report["uncovered_dirs"]:
            print(f"  {n:>7}  {d}/")
        print("largest uncovered files (lines):")
        for f, n in report["uncovered_files"]:
            print(f"  {n:>7}  {f}")
        print("hint: anything large here that a newcomer would ask about belongs on the map; "
              "small helpers and dead code can stay off")


if __name__ == "__main__":
    main()
