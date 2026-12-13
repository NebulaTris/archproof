"""scaffold.py on the four examples: modules, evidence on every edge, line ranges, ERD, lifecycle, timeline."""
from pathlib import Path

import pytest

from aputil import DATE, SHA, assert_evidence, git, line_range, text_at

# boxes on the level-2 component map (one per module), as the scaffold reports them
MODULES = {"notebox": 10, "photoshare": 11, "javashop": 7, "rustq": 10}
LANGS = {"notebox": {".py", ".js"}, "photoshare": {".py", ".js"}, "javashop": {".java", ".kt"}, "rustq": {".rs"}}


def edges(model):
    for vid, v in model["views"].items():
        for e in v.get("edges", []):
            yield vid, e


@pytest.mark.parametrize("name", sorted(MODULES))
def test_module_count(scaffolded, name):
    _, _, m = scaffolded(name)
    comp = m["views"]["comp"]
    boxes = [n for n in comp["nodes"] if n["shape"] == "box"]
    assert len(boxes) == MODULES[name]
    assert {Path(n["file"].rstrip("/")).suffix for n in boxes if not n["file"].endswith("/")} <= LANGS[name]
    assert m["root"] == "system" and m["views"]["system"]["level"] == 1 and comp["level"] == 2


@pytest.mark.parametrize("name", sorted(MODULES))
def test_every_edge_has_evidence_at_its_line(scaffolded, name):
    repo, _, m = scaffolded(name)
    n = 0
    for vid, e in edges(m):
        if vid == "system":  # the level-1 caller/hub/library edges are not repo-internal
            continue
        assert "evidence" in e, f"{vid}: {e['from']} -> {e['to']} has no evidence"
        assert_evidence(repo, e["evidence"])
        n += 1
    assert n >= 10


@pytest.mark.parametrize("name", sorted(MODULES))
def test_evidence_is_pinned_to_head(scaffolded, name):
    repo, _, m = scaffolded(name)
    assert m["repo"]["commit"] == git(repo, "rev-parse", "HEAD")
    assert SHA.match(m["repo"]["commit"])


def _start_ok(line, label):
    s = line.strip()
    name = label.split(".")[-1].replace("impl ", "").rstrip("()")
    return s.startswith(("@", "#[")) or name in s


def _end_ok(lines, a, b, ext):
    end = lines[b - 1].rstrip()
    if ext == ".py":  # Python: the next line is blank, EOF or dedented to the definition's level
        indent = len(lines[a - 1]) - len(lines[a - 1].lstrip())
        nxt = lines[b] if b < len(lines) else ""
        return not nxt.strip() or len(nxt) - len(nxt.lstrip()) <= indent
    return end.endswith(("}", ";")) or (a == b)


@pytest.mark.parametrize("name", sorted(MODULES))
def test_line_ranges_are_sane(scaffolded, name):
    repo, _, m = scaffolded(name)
    checked = 0
    for vid, v in m["views"].items():
        if v["type"] != "map" or v["level"] != 3:
            continue
        for node in v["nodes"]:
            if not node.get("lines"):
                continue
            a, b = line_range(node["lines"])
            lines = Path(repo, node["file"]).read_text(encoding="utf-8").splitlines()
            assert 1 <= a <= b <= len(lines), (vid, node["id"], node["lines"])
            assert _start_ok(lines[a - 1], node["label"]), f"{vid}/{node['id']} starts at {lines[a - 1]!r}"
            assert _end_ok(lines, a, b, Path(node["file"]).suffix), f"{vid}/{node['id']} ends at {lines[b - 1]!r}"
            checked += 1
    assert checked >= 3


def test_java_annotation_starts_class_range(scaffolded):
    repo, _, m = scaffolded("javashop")
    node = next(n for n in m["views"]["c-order"]["nodes"] if n["label"] == "OrderService")
    a, b = line_range(node["lines"])
    lines = Path(repo, node["file"]).read_text().splitlines()
    assert lines[a - 1].strip() == "@Service"
    assert "class OrderService" in "\n".join(lines[a - 1:a + 3])
    assert lines[b - 1].strip() == "}" and b == len(lines)


def test_rust_derive_spanning_lines_starts_range(scaffolded):
    repo, _, m = scaffolded("rustq")
    node = next(n for n in m["views"]["c-job"]["nodes"] if n["label"] == "JobState")
    text = text_at(repo, node["file"], node["lines"])
    assert text.lstrip().startswith("#[derive(") and "enum JobState" in text and text.rstrip().endswith("}")


# ---------- ERD ----------

def test_javashop_erd_entities_and_relations(scaffolded):
    repo, _, m = scaffolded("javashop")
    erd = m["views"]["erd"]
    assert erd["type"] == "erd" and erd["parent"] in m["views"]
    ents = {e["id"]: e for e in erd["entities"]}
    assert set(ents) == {"order", "orderline", "customer", "notification"}
    assert {e["table"] for e in ents.values()} == {"orders", "order_lines", "customers", "notifications"}
    for e in ents.values():
        text = text_at(repo, e["file"], e["lines"])
        assert e["label"] in text or e["table"] in text
        assert any(f.get("pk") for f in e["fields"]), e["id"]
        for f in e["fields"]:
            assert "fk" not in f or f["fk"] in ents
    assert ents["notification"]["file"].endswith(".kt")  # Kotlin JPA entity
    rels = {(r["from"], r["to"]): r for r in erd["relations"]}
    assert set(rels) == {("order", "customer"), ("orderline", "order"), ("notification", "customer"), ("notification", "order")}
    for r in rels.values():
        assert r["card"] in {"1-1", "1-n", "n-1", "n-n"}
        assert r["card"] == "n-1"
        assert_evidence(repo, r["evidence"])
    assert "@ManyToOne" in rels[("order", "customer")]["evidence"]["match"]
    # the FK the entity doesn't declare comes from the Flyway migration
    mig = rels[("notification", "order")]["evidence"]
    assert mig["file"].startswith("src/main/resources/db/migration/") and "REFERENCES orders" in mig["match"]


def test_rustq_erd_from_sqlx_migration(scaffolded):
    repo, _, m = scaffolded("rustq")
    erd = m["views"]["erd"]
    assert {e["id"] for e in erd["entities"]} == {"queues", "jobs", "job_attempts"}
    rels = {(r["from"], r["to"]): r for r in erd["relations"]}
    assert set(rels) == {("jobs", "queues"), ("job_attempts", "jobs")}
    for r in rels.values():
        assert r["card"] == "n-1" and "REFERENCES" in r["evidence"]["match"]
        assert_evidence(repo, r["evidence"])


# ---------- lifecycle ----------

def _lifecycle(m, title):
    return next(v for v in m["views"].values() if v["type"] == "lifecycle" and v["title"] == title)


def _check_lifecycle(repo, v):
    enum_text = text_at(repo, v["file"], v["lines"])
    ids = {s["id"] for s in v["states"]}
    for s in v["states"]:
        assert s["label"] in enum_text
    assert sum(1 for s in v["states"] if s.get("initial")) == 1
    for t in v["transitions"]:
        assert t["from"] in ids and t["to"] in ids and t["from"] != t["to"]
        assert_evidence(repo, t["evidence"])
    return {(t["from"], t["to"]) for t in v["transitions"]}


def test_javashop_order_status_lifecycle(scaffolded):
    repo, _, m = scaffolded("javashop")
    v = _lifecycle(m, "OrderStatus")
    assert [s["label"] for s in v["states"]] == ["NEW", "PAID", "SHIPPED", "CANCELLED"]
    assert next(s for s in v["states"] if s.get("initial"))["id"] == "new"
    pairs = _check_lifecycle(repo, v)
    # the guarded setStatus(...) calls in OrderService, and nothing else
    assert pairs == {("new", "paid"), ("paid", "shipped"), ("new", "cancelled"), ("paid", "cancelled")}
    assert all("setStatus(OrderStatus." in t["evidence"]["match"] for t in v["transitions"])


def test_javashop_kotlin_delivery_state_lifecycle(scaffolded):
    repo, _, m = scaffolded("javashop")
    v = _lifecycle(m, "DeliveryState")
    assert v["file"].endswith(".kt")
    pairs = _check_lifecycle(repo, v)
    assert ("queued", "sent") in pairs and ("queued", "skipped") in pairs
    assert not any(t == "queued" for _, t in pairs)  # nothing moves back to the initial state


def test_rustq_job_state_lifecycle_guarded_only(scaffolded):
    repo, _, m = scaffolded("rustq")
    v = _lifecycle(m, "JobState")
    pairs = _check_lifecycle(repo, v)
    assert pairs == {("queued", "running"), ("running", "done"), ("running", "queued"), ("running", "dead"),
                     ("queued", "cancelled"), ("dead", "queued")}
    # the constructor's `state: JobState::Queued` and the #[cfg(test)] asserts are not transitions
    lines = {t["evidence"]["lines"] for t in v["transitions"]}
    job_rs = Path(repo, v["transitions"][0]["evidence"]["file"]).read_text().splitlines()
    ctor = next(i for i, l in enumerate(job_rs, 1) if "state: JobState::Queued" in l)
    assert str(ctor) not in lines
    assert all(int(l) < next(i for i, s in enumerate(job_rs, 1) if "#[cfg(test)]" in s) for l in lines)


# ---------- timeline ----------

def test_no_timeline_for_a_single_commit(scaffolded):
    _, _, m = scaffolded("javashop")
    assert "timeline" not in m["views"]


def test_timeline_events(javashop_history_model):
    repo, _, m, commits = javashop_history_model
    tl = m["views"]["timeline"]
    assert tl["type"] == "timeline" and tl["parent"] in m["views"]
    known = {sha: (date, msg) for sha, date, msg in commits}
    # fewer than 6 commits touch mapped source files, so every one of them is kept; the last step
    # adds only SQL migrations, which are not mapped files
    assert [e["commit"] for e in tl["events"]] == [sha for sha, _, _ in commits[:4]]
    for ev in tl["events"]:
        assert SHA.match(ev["commit"]), ev["commit"]
        assert DATE.match(ev["date"]), ev["date"]
        assert ev["commit"] in known and known[ev["commit"]][0] == ev["date"]
        assert ev["label"] == known[ev["commit"]][1]
        assert git(repo, "show", "-s", "--format=%ad", "--date=short", ev["commit"]) == ev["date"]
        if "node" in ev:
            view, _, node = ev["node"].partition(":")
            assert node in {n["id"] for n in m["views"][view]["nodes"]}
    assert [e["date"] for e in tl["events"]] == sorted(e["date"] for e in tl["events"])
