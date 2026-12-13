"""Score one frozen eval attempt and print a JSON score card (harness side; never shown to the model).

Usage:
  python3 evals/score.py --task <id> --model <model.json> --repo <dir> [--html <page.html>]
                         [--pack <pr-pack.md>] [--answer <reply.txt>] [--claims-verdict <verdict.tsv>]
                         [--reader pass|fail] [--skip-layout] [--skill <skill dir>]

Tasks: map-notebox, map-javashop, pr-map, drift-notebox (see evals/tasks/).

It runs the harness's own copy of the skill (default: skills/archproof next to evals/, not the copy the
model could reach) against the frozen files:
  validate   validate.py --json on the model
  finalize   finalize.py on the model into a temporary folder (the attempt's own page is left alone)
  coverage   coverage.py --json
  page       the attempt's HTML embeds exactly this model, loads no external script, and its receipt
             (if any) has the right sha256s
  task       a few facts the task must get right (see TASK_CHECKS)
  claims     claims.py's count; with --claims-verdict (lines "<claim id>\\tok|wrong|unsure", written by an
             independent checker) the share judged ok
  reader     --reader pass|fail: did a reader answer the task's question from the page alone

Exit 0 when the attempt clears the floor (validate passed, finalize exit 0 or 2, page matches, every task
check passed), 1 when it does not, 2 for bad arguments.
"""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL_BLOCK = re.compile(r'<script id="model" type="application/json">(.*?)</script>', re.S)
TASKS = ("map-notebox", "map-javashop", "pr-map", "drift-notebox")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(scripts, name, *args):
    r = subprocess.run([sys.executable, str(scripts / name), *map(str, args)], capture_output=True, text=True, timeout=600)
    return r.returncode, r.stdout, r.stderr


def as_json(text):
    try:
        return json.loads(text)
    except ValueError:
        return None


def views_of(m, kind):
    return [(vid, v) for vid, v in m.get("views", {}).items() if v.get("type") == kind]


def files_in(m):
    out = set()
    for v in m.get("views", {}).values():
        for n in v.get("nodes", []):
            if n.get("file"):
                out.add(n["file"])
        if v.get("file"):
            out.add(v["file"])
    return out


def check(name, ok, detail=""):
    return {"name": name, "ok": bool(ok), "detail": detail}


# ---------- task checks: facts the attempt must get right, kept small on purpose ----------

def checks_map_common(m):
    maps = views_of(m, "map")
    levels = {v.get("level") for _, v in maps}
    flows = sum(len(v.get("flows", [])) for _, v in maps if v.get("level") in (1, 2))
    return [
        check("levels 1 and 2 present", {1, 2} <= levels, f"levels {sorted(l for l in levels if l)}"),
        check("at least one flow on level 1-2", flows >= 1, f"{flows} flows"),
        check("tour has 4+ stops", len(m.get("tour", [])) >= 4, f"{len(m.get('tour', []))} stops"),
        check("at least one function page", bool(views_of(m, "detail")), f"{len(views_of(m, 'detail'))} pages"),
    ]


def checks_map_notebox(m, args):
    f = files_in(m)
    return checks_map_common(m) + [
        check("store and search are on the map", any("store.py" in x for x in f) and any("search.py" in x for x in f)),
        check("the web client is on the map", any(x.startswith("web/") for x in f)),
    ]


def checks_map_javashop(m, args):
    erd = [v for _, v in views_of(m, "erd")]
    ents = {(e.get("table") or "").lower() for v in erd for e in v.get("entities", [])} | \
           {(e.get("label") or "").lower() for v in erd for e in v.get("entities", [])}
    life = [v for _, v in views_of(m, "lifecycle")]
    order = next((v for v in life if {"NEW", "PAID", "SHIPPED", "CANCELLED"} <= {s.get("label") for s in v.get("states", [])}), None)
    pairs = {(t.get("from"), t.get("to")) for t in (order or {}).get("transitions", [])}
    ids = {s.get("label"): s.get("id") for s in (order or {}).get("states", [])}
    want = {(ids.get(a), ids.get(b)) for a, b in [("NEW", "PAID"), ("PAID", "SHIPPED"), ("NEW", "CANCELLED"), ("PAID", "CANCELLED")]}
    return checks_map_common(m) + [
        check("an ERD with orders and customers", bool(erd) and ({"orders", "customers"} <= ents or {"order", "customer"} <= ents),
              ", ".join(sorted(x for x in ents if x))),
        check("an OrderStatus lifecycle", order is not None),
        check("the four guarded order transitions", order is not None and want <= pairs, f"{len(pairs)} transitions"),
        check("the Kotlin notify module is on the map", any("/kotlin/" in x and "notify" in x for x in files_in(m))),
    ]


def checks_pr_map(m, args):
    pr = m.get("pr") or {}
    items = [x for v in m.get("views", {}).values() for x in v.get("nodes", []) + v.get("edges", [])]
    change = {x.get("file"): x.get("change") for x in items if x.get("file")}
    pack = Path(args["pack"]).read_text(encoding="utf-8") if args.get("pack") and Path(args["pack"]).is_file() else ""
    return [
        check("a pr block with counts", isinstance(pr.get("counts"), dict) and all(k in pr["counts"] for k in ("added", "modified", "removed"))),
        check("export.py marked added", change.get("notebox/export.py") == "added"),
        check("worker.py kept as a removed ghost", change.get("notebox/worker.py") == "removed"),
        check("sync.py marked modified", change.get("notebox/sync.py") == "modified"),
        check("pr-pack.md has one marker block", pack.count("<!-- archproof-pr:start -->") == 1 and pack.count("<!-- archproof-pr:end -->") == 1),
    ]


def checks_drift_notebox(m, args):
    text = Path(args["answer"]).read_text(encoding="utf-8") if args.get("answer") and Path(args["answer"]).is_file() else ""
    lines = [l.lower() for l in text.splitlines()]
    hit = lambda a, b: any(a in l and b in l for l in lines)  # noqa: E731
    return [
        check("reply names the reversed search/server arrow", hit("search", "server")),
        check("reply names the unproven app.js -> store arrow", hit("app.js", "store")),
        check("reply lists missing connections", any("missing" in l or "leaves out" in l or "not in the diagram" in l for l in lines)),
    ]


TASK_CHECKS = {"map-notebox": checks_map_notebox, "map-javashop": checks_map_javashop,
               "pr-map": checks_pr_map, "drift-notebox": checks_drift_notebox}


# ---------- gates ----------

def page_checks(html, model_path, model):
    out = {"exists": False}
    p = Path(html)
    if not p.is_file():
        return out
    text = p.read_text(encoding="utf-8", errors="replace")
    out["exists"] = True
    blk = MODEL_BLOCK.search(text)
    embedded = as_json(blk.group(1)) if blk else None
    if isinstance(embedded, dict):
        embedded.pop("iconData", None)
    out["model_matches"] = embedded == model
    out["external_scripts"] = len(re.findall(r"<script\b[^>]*\bsrc\s*=", text, re.I))
    receipt = p.with_name((p.name[:-5] if p.name.lower().endswith(".html") else p.name) + ".receipt.json")
    rec = as_json(receipt.read_text()) if receipt.is_file() else None
    out["receipt_present"] = rec is not None
    if rec:
        out["receipt_matches"] = rec.get("model_sha256") == sha256(model_path) and rec.get("html_sha256") == sha256(p)
        out["receipt_gates"] = rec.get("gates")
    return out


def claims_gate(scripts, model_path, verdict):
    rc, out, _ = run(scripts, "claims.py", model_path)
    ids = [l.split("\t", 1)[0] for l in out.splitlines() if "\t" in l and not l.startswith("#")]
    res = {"count": len(ids), "checked": "not_scored"}
    if verdict:
        marks = {}
        for line in Path(verdict).read_text(encoding="utf-8").splitlines():
            parts = line.strip().split("\t")
            if len(parts) >= 2 and parts[1] in ("ok", "wrong", "unsure"):
                marks[parts[0]] = parts[1]
        judged = [marks.get(i) for i in ids]
        res.update(checked=sum(1 for j in judged if j), ok=judged.count("ok"), wrong=judged.count("wrong"),
                   unsure=judged.count("unsure"), share_ok=round(judged.count("ok") / len(ids), 3) if ids else None)
    return res


def parse_args(argv):
    want = {"--task", "--model", "--repo", "--html", "--pack", "--answer", "--claims-verdict", "--reader", "--skill"}
    args, i = {"skip_layout": "--skip-layout" in argv}, 0
    argv = [a for a in argv if a != "--skip-layout"]
    while i < len(argv):
        if argv[i] in want and i + 1 < len(argv):
            args[argv[i][2:].replace("-", "_")] = argv[i + 1]
            i += 2
        else:
            sys.exit(__doc__.strip())
    if args.get("task") not in TASKS or not args.get("model") or not args.get("repo"):
        print(__doc__.strip(), file=sys.stderr)
        sys.exit(2)
    if args.get("reader") not in (None, "pass", "fail"):
        sys.exit("score: --reader is pass or fail")
    return args


def main():
    args = parse_args(sys.argv[1:])
    skill = Path(args.get("skill") or HERE.parent / "skills" / "archproof")
    scripts = skill / "scripts"
    model_path, repo = Path(args["model"]), Path(args["repo"])
    model = as_json(model_path.read_text(encoding="utf-8")) if model_path.is_file() else None
    card = {"schema": 1, "task": args["task"], "model": str(model_path), "repo": str(repo),
            "skill": str(skill), "model_sha256": sha256(model_path) if model_path.is_file() else None}
    if not isinstance(model, dict):
        card.update(floor=False, reason="no readable model")
        print(json.dumps(card, indent=1))
        sys.exit(1)

    rc, out, _ = run(scripts, "validate.py", model_path, repo, "--json")
    v = as_json(out) or {}
    card["validate"] = {"status": "passed" if rc == 0 else "failed", "errors": len(v.get("errors", [])),
                        "warnings": len(v.get("warnings", [])), "codes": sorted({d["code"] for d in v.get("errors", [])})}

    with tempfile.TemporaryDirectory(prefix="archproof-score-") as tmp:
        fargs = [model_path, repo, Path(tmp) / "score.html", "--json"] + (["--skip-layout"] if args["skip_layout"] else [])
        rc, out, _ = run(scripts, "finalize.py", *fargs)
        rec = as_json(out) or {}
        card["finalize"] = {"exit": rc, "status": {0: "passed", 2: "passed, layout not checked"}.get(rc, "failed"),
                            "gates": rec.get("gates"), "warnings": rec.get("warnings")}

    rc, out, _ = run(scripts, "coverage.py", model_path, repo, "--json")
    c = as_json(out) or {}
    card["coverage"] = {"files": f"{c.get('covered_files')}/{c.get('source_files')}", "lines_pct": c.get("covered_lines_pct")}

    card["page"] = page_checks(args["html"], model_path, model) if args.get("html") else {"exists": None}
    tc = TASK_CHECKS[args["task"]](model, args)
    card["task_checks"] = {"passed": sum(1 for x in tc if x["ok"]), "total": len(tc), "checks": tc}
    card["claims"] = claims_gate(scripts, model_path, args.get("claims_verdict"))
    card["reader"] = args.get("reader") or "not_scored"
    card["content"] = {
        "todo_left": json.dumps(model).count("TODO"),
        "views": {t: len(views_of(model, t)) for t in ("map", "detail", "erd", "lifecycle", "timeline") if views_of(model, t)},
        "flows": sum(len(v.get("flows", [])) for v in model.get("views", {}).values()),
        "tour": len(model.get("tour", [])),
    }

    page_ok = card["page"].get("exists") is None or (card["page"].get("exists") and card["page"].get("model_matches")
                                                      and not card["page"].get("external_scripts"))
    card["floor"] = bool(card["validate"]["status"] == "passed" and card["finalize"]["exit"] in (0, 2) and page_ok
                         and card["task_checks"]["passed"] == card["task_checks"]["total"])
    card["rubric"] = {
        "validate": 1 if card["validate"]["status"] == "passed" else 0,
        "finalize": 1 if card["finalize"]["exit"] in (0, 2) else 0,
        "claims": card["claims"].get("share_ok"),
        "reader": {"pass": 1, "fail": 0}.get(card["reader"]),
        "task": round(card["task_checks"]["passed"] / card["task_checks"]["total"], 3),
    }
    print(json.dumps(card, indent=1, ensure_ascii=False))
    sys.exit(0 if card["floor"] else 1)


if __name__ == "__main__":
    main()
