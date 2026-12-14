"""Build a starting model straight from the code, so the agent writes words, not structure.

Usage: python3 scaffold.py <folder> [--out <model.json>] [--force]

Reads the source files (git ls-files, code only), works out modules, the import graph between
them and the libraries they use, and the classes and functions with exact line ranges
(Python via ast; JavaScript/TypeScript, Go, Java, Kotlin and Rust via their import and
declaration syntax, see readers/ and references/languages.md). It writes a valid model with:

  - a level 1 system map (a caller, the repo as a hub, its main libraries)
  - a level 2 component map: one box per module, an edge per real import, each with evidence
  - level 3 class maps for the largest modules, members with real names
  - an `erd` view from JPA/Hibernate, SQLAlchemy, Django, Diesel, Prisma or SQL migrations,
    `lifecycle` views for *Status/*State/*Phase/*Stage enums with their guarded transitions,
    and a `timeline` view of the commits that added or most changed the mapped files (entities.py)
  - placeholders ("TODO: ...") for every summary, flow note and tour stop

Then the agent replaces every TODO with what the code does, adds flows and function pages,
and runs validate.py, which flags any TODO left. Nothing here is guessed: every edge points at
the import line that makes it true. Defaults to repo_info.py's mapPath; refuses to overwrite an
existing model without --force.
"""
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cloud  # noqa: E402  (services, infrastructure and their icons)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from coverage import files as source_files  # noqa: E402
import entities  # noqa: E402
from readers import registry as readers  # noqa: E402
from readers import jvm  # noqa: E402
from readers.common import mask, word_line  # noqa: E402
from readers.python import STDLIB, py_module_name  # noqa: E402,F401  (kept importable from here)


def _isfile(p):
    """is_file() that treats an unreadable path (permissions, sandbox, broken link) as absent instead of crashing."""
    try:
        return p.is_file()
    except OSError:
        return False

READERS = readers.READERS
NEW_LANGS = (".java", ".kt", ".rs", ".go")
MAX_MODULE_EDGES = 30  # past 40 module-to-module imports, keep the 30 strongest
MAX_LIB_EDGES_PER_LIB = 3  # on crowded maps, each library keeps its 3 heaviest users


def slug(s):
    s = re.sub(r"[^A-Za-z0-9_.:-]+", "-", s).strip("-").lower()
    return s if s and s[0].isalnum() else "n" + s


def fit(s, n=19, file=False):
    """s in at most n chars without cutting mid-word: a file label drops its extension first
    (ShopApplication.java -> ShopApplication), anything else is cut at a word boundary with an ellipsis."""
    if len(s) <= n:
        return s
    tail = "/" if s.endswith("/") else ""
    core = s[:-1] if tail else s
    stem, dot, ext = core.rpartition(".")
    if file and dot and stem and ext.isalnum() and len(ext) <= 5:
        core = stem
        if len(core + tail) <= n:
            return core + tail
    cut = core[:n - 1 - len(tail)]
    bounds = [i for i in range(1, len(cut)) if not cut[i].isalnum() or cut[i].isupper() and cut[i - 1].islower()]
    k = max((i for i in bounds if i >= len(cut) // 2), default=len(cut))
    return cut[:k].rstrip("._-/") + "…" + tail


def resolver(repo, files, text=None, all_files=None):
    """resolve(src, target) -> ("file", path) | ("lib", name) | (None, None), for every language."""
    repo = Path(repo)
    if text is None:
        text = {f: Path(repo, f).read_text(encoding="utf-8", errors="replace").splitlines() for f in files}
    return readers.resolver(files, text, all_files if all_files is not None else list_all(repo), lambda f: Path(repo, f).read_text(encoding="utf-8", errors="replace"))


def list_all(repo):
    """Every tracked file (git ls-files), or every file when the folder is not in git."""
    r = subprocess.run(["git", "-C", str(repo), "ls-files"], capture_output=True, text=True)
    if r.returncode == 0:
        return r.stdout.splitlines()
    return [p.relative_to(repo).as_posix() for p in Path(repo).rglob("*") if _isfile(p) and ".git" not in p.parts]


# ---------- modules: group files into 6-14 boxes ----------

def modules_of(files):
    if len(files) <= 14:
        return {f: f for f in files}
    def key(f, depth):
        p = PurePosixPath(f).parts
        p = p[1:] if p and p[0] in ("src", "lib", "app", "pkg", "internal") and len(p) > 2 else p
        return "/".join(p[:depth]) + ("/" if len(p) > depth else "") if len(p) > 1 else p[0]
    for depth in (1, 2, 3):
        groups = {f: key(f, depth) for f in files}
        n = len(set(groups.values()))
        if n >= 6 or depth == 3:  # going deeper only splits further, so stop at the first depth with enough boxes
            if n > 14:  # keep the 13 biggest, fold the rest into "other"
                big = {g for g, _ in Counter(groups.values()).most_common(13)}
                groups = {f: (g if g in big else "other/") for f, g in groups.items()}
            return groups
    return groups


def logical_paths(files, text, all_files, resolve):
    """Paths to group by. Java/Kotlin files sit under src/main/<lang>/<package path>, so they are grouped
    by package below the common base package (prefixed by the Maven/Gradle module when there are
    several); Rust files by crate, then their path under src/. Everything else keeps its path."""
    out = {f: f for f in files}
    jv = [f for f in files if f.endswith((".java", ".kt"))]
    if jv:
        builds = sorted({str(PurePosixPath(b).parent) for b in all_files if PurePosixPath(b).name in ("pom.xml", "build.gradle", "build.gradle.kts")},
                        key=len, reverse=True)
        pkg = {}
        for f in jv:
            m = next((jvm.PACKAGE.match(l) for l in text[f][:60] if jvm.PACKAGE.match(l)), None)
            pkg[f] = m.group(1).split(".") if m else None
        known = [p for p in pkg.values() if p]
        base = []
        if known:
            base = known[0]
            for p in known[1:]:
                k = 0
                while k < min(len(base), len(p)) and base[k] == p[k]:
                    k += 1
                base = base[:k]
        build_of = {f: next((b for b in builds if b != "." and f.startswith(b + "/")), "") for f in jv}
        multi = len({b for b in build_of.values()}) > 1
        for f in jv:
            if pkg[f] is None:
                continue
            parts = pkg[f][len(base):] + [PurePosixPath(f).name]
            if multi:
                parts = [PurePosixPath(build_of[f]).name or "root"] + parts
            out[f] = "/".join(parts)
    rs = [f for f in files if f.endswith(".rs")]
    if rs and resolve.rust is not None:
        cs = resolve.rust.crates
        multi = len(cs) > 1
        for f in rs:
            for d, name in cs:
                if d == "" or f.startswith(d + "/"):
                    rel = f[len(d) + 1:] if d else f
                    if rel.startswith("src/"):
                        rel = rel[4:]
                        out[f] = (PurePosixPath(d).name + "/" + rel) if multi and d else rel
                    break
    if len(set(out.values())) < len(out):  # two files with one logical path: keep the real paths
        return {f: f for f in files}
    return out


def module_folder(members, sizes):
    """The repo folder (ending in /) or file a module box points at."""
    if len(members) == 1:
        return members[0]
    dirs = [str(PurePosixPath(f).parent) for f in members]
    common = os.path.commonpath(dirs) if dirs else ""
    if common in ("", ".") or common.split("/")[-1] in ("src", "main", "java", "kotlin"):
        weight = Counter()
        for f in members:
            weight[str(PurePosixPath(f).parent)] += sizes.get(f, 0)
        common = weight.most_common(1)[0][0]
    return common + "/"


# ---------- services the JVM and Rust code talks to (cloud.py covers Python, JS and Go) ----------

def _aws(name):
    name = name.lower()
    for k in (name, name.replace("v2", "")):
        if k in cloud.AWS:
            return cloud.AWS[k]
    flat = {k.replace("-", ""): v for k, v in cloud.AWS.items()}
    return flat.get(name.replace("-", ""))


SERVICE_PREFIXES = [
    ("org.springframework.kafka", "onprem.queue.Kafka", "Kafka"), ("org.apache.kafka", "onprem.queue.Kafka", "Kafka"),
    ("org.springframework.data.redis", "onprem.inmemory.Redis", "Redis"), ("redis.clients.jedis", "onprem.inmemory.Redis", "Redis"),
    ("io.lettuce", "onprem.inmemory.Redis", "Redis"), ("org.redisson", "onprem.inmemory.Redis", "Redis"),
    ("org.postgresql", "onprem.database.Postgresql", "PostgreSQL"), ("com.mysql", "onprem.database.Mysql", "MySQL"),
    ("org.springframework.data.mongodb", "onprem.database.Mongodb", "MongoDB"), ("com.mongodb", "onprem.database.Mongodb", "MongoDB"),
    ("org.springframework.amqp", "onprem.queue.Rabbitmq", "RabbitMQ"), ("com.rabbitmq", "onprem.queue.Rabbitmq", "RabbitMQ"),
    ("org.elasticsearch", "elastic.elasticsearch.Elasticsearch", "Elasticsearch"),
    ("co.elastic.clients", "elastic.elasticsearch.Elasticsearch", "Elasticsearch"),
    ("com.google.cloud.storage", "gcp.storage.GCS", "Cloud Storage"), ("com.google.cloud.pubsub", "gcp.analytics.Pubsub", "Pub/Sub"),
    ("com.google.cloud.spring.pubsub", "gcp.analytics.Pubsub", "Pub/Sub"), ("com.google.cloud.bigquery", "gcp.analytics.Bigquery", "BigQuery"),
    ("com.google.cloud.firestore", "gcp.database.Firestore", "Firestore"),
    ("com.azure.storage.blob", "azure.storage.BlobStorage", "Blob Storage"),
    ("com.azure.messaging.servicebus", "azure.integration.ServiceBus", "Service Bus"), ("com.azure.cosmos", "azure.database.CosmosDb", "Cosmos DB"),
    # Rust crates (paths as written in `use`)
    ("rdkafka", "onprem.queue.Kafka", "Kafka"), ("redis", "onprem.inmemory.Redis", "Redis"), ("deadpool_redis", "onprem.inmemory.Redis", "Redis"),
    ("fred", "onprem.inmemory.Redis", "Redis"), ("tokio_postgres", "onprem.database.Postgresql", "PostgreSQL"),
    ("deadpool_postgres", "onprem.database.Postgresql", "PostgreSQL"), ("sqlx::postgres", "onprem.database.Postgresql", "PostgreSQL"),
    ("sqlx::PgPool", "onprem.database.Postgresql", "PostgreSQL"), ("sqlx::mysql", "onprem.database.Mysql", "MySQL"),
    ("sqlx::MySqlPool", "onprem.database.Mysql", "MySQL"), ("mysql_async", "onprem.database.Mysql", "MySQL"),
    ("mongodb", "onprem.database.Mongodb", "MongoDB"), ("lapin", "onprem.queue.Rabbitmq", "RabbitMQ"),
    ("elasticsearch", "elastic.elasticsearch.Elasticsearch", "Elasticsearch"),
]


def detect_jvm_rust(files, imports, resolve):
    """Same shape as cloud.detect_code, from Java/Kotlin/Rust imports."""
    found = {}

    def add(icon, label, f, line, src, lib):
        k = cloud.key_of(icon, "")
        s = found.setdefault(k, {"icon": icon, "label": label, "uses": {}, "packages": set()})
        s["uses"].setdefault(f, {"file": f, "lines": str(line), "match": src[:120]})
        if lib:
            s["packages"].add(lib)

    for f in files:
        ext = PurePosixPath(f).suffix
        if ext not in (".java", ".kt", ".rs"):
            continue
        sep = "::" if ext == ".rs" else "."
        for target, line, src in imports[f]:
            kind, lib = resolve(f, target)
            if kind == "file":
                continue
            parts = target.split(sep)
            hit = None
            if ext == ".rs" and parts[0].startswith("aws_sdk_"):
                hit = _aws(parts[0][8:])
            elif target.startswith("software.amazon.awssdk.services.") and len(parts) > 4:
                hit = _aws(parts[4])
            elif target.startswith("com.amazonaws.services.") and len(parts) > 3:
                hit = _aws({"dynamodbv2": "dynamodb", "simpleemail": "ses"}.get(parts[3], parts[3]))
            elif target.startswith("io.awspring.cloud.") and len(parts) > 3:
                hit = _aws(parts[3])
            if hit is None:
                for pre, icon, label in SERVICE_PREFIXES:
                    if target == pre or target.startswith(pre + sep):
                        hit = (icon, label)
                        break
            if hit:
                add(hit[0], hit[1], f, line, src, lib if kind == "lib" else None)
    return found


def lib_label(l):
    """Short display name for a JVM library group: org.springframework.kafka -> spring.kafka."""
    parts = l.split(".")
    if len(parts) > 1 and "/" not in l and parts[0] in jvm.TLDS:
        parts = parts[1:]
        parts = ["spring" if p == "springframework" else p for p in parts]
        return ".".join(parts)
    return l


# ---------- level 3 edges between classes (Java, Kotlin, Rust, Go) ----------

def class_edges(nodes, text, limit=12):
    """A class/function node uses another when its lines name it (outside comments and strings)."""
    out = []
    masked_cache = {}
    for a in nodes:
        fa = a["file"]
        ext = PurePosixPath(fa).suffix
        if ext not in NEW_LANGS:
            continue
        if fa not in masked_cache:
            lang = {".java": "java", ".kt": "kotlin", ".rs": "rust", ".go": "go"}[ext]
            masked_cache[fa] = mask(text[fa], lang)
        lo, hi = (int(x) for x in a["lines"].split("-"))
        for b in nodes:
            if b is a or b["file"] == fa and b["lines"] == a["lines"]:
                continue
            name = b["label"].split(".")[-1]
            if not re.match(r"^[A-Za-z_]\w*$", name) or b["shape"] != "class":  # impl blocks are reached through their type
                continue
            ln = word_line(masked_cache[fa], lo, hi, name)
            if ln and ln != lo:
                out.append({"from": a["id"], "to": b["id"], "label": "uses", "kind": "use",
                            "evidence": {"file": fa, "lines": str(ln), "match": text[fa][ln - 1].strip()[:120]}})
                if len(out) >= limit:
                    return out
    return out


# ---------- timeline from git ----------

def timeline(repo, files, mod, ids, lo=6, hi=12, why=None):
    """Commits that first added or most changed the mapped files, oldest first. None when git fails or
    fewer than 3 commits touch the files; pass a dict as `why` to learn which ({"commits": n})."""
    fileset = set(files)
    r = subprocess.run(["git", "-C", str(repo), "log", "--no-merges", "--relative", "--format=@@%H%x09%ad%x09%s",
                        "--date=short", "--numstat", "--", "."], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    commits, cur = [], None
    for line in r.stdout.splitlines():
        if line.startswith("@@"):
            sha, date, subject = (line[2:].split("\t", 2) + ["", ""])[:3]
            cur = {"sha": sha, "date": date, "subject": subject.strip(), "files": {}}
            commits.append(cur)
        elif cur is not None and line.strip():
            p = line.split("\t")
            if len(p) == 3 and p[2] in fileset:
                n = (int(p[0]) if p[0].isdigit() else 0) + (int(p[1]) if p[1].isdigit() else 0)
                cur["files"][p[2]] = n
    commits = [c for c in reversed(commits) if c["files"]]  # oldest first
    if len(commits) < 3:
        if why is not None:
            why["commits"] = len(commits)
        return None
    first = {}
    for c in commits:
        for f in c["files"]:
            first.setdefault(f, c["sha"])
    adds = Counter(first.values())
    ranked = sorted(commits, key=lambda c: (-adds[c["sha"]], -sum(c["files"].values()), c["date"]))
    chosen = {c["sha"] for c in ranked[:hi]}
    if len(chosen) < lo:
        chosen = {c["sha"] for c in commits[:lo]}
    events = []
    for c in commits:
        if c["sha"] not in chosen:
            continue
        top = max(c["files"].items(), key=lambda kv: (kv[1], kv[0]))[0]
        ev = {"commit": c["sha"], "date": c["date"], "label": c["subject"][:80] or c["sha"][:10]}
        if top in mod and mod[top] in ids:
            ev["node"] = "comp:" + ids[mod[top]]
        events.append(ev)
    events.sort(key=lambda e: e["date"])
    return {"type": "timeline", "level": 2, "title": "How it grew", "subtitle": f"{len(events)} commits that added or most changed the mapped files",
            "parent": "system", "events": events}


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__.strip())
    t0 = time.time()
    repo = Path(args[0]).resolve()
    info = json.loads(subprocess.check_output([sys.executable, str(HERE / "repo_info.py"), str(repo)]))
    out = Path(args[args.index("--out") + 1]) if "--out" in args else Path(info["mapPath"])
    if out.exists() and "--force" not in args:
        sys.exit(f"scaffold: {out} exists; update it instead, or pass --force to start over")

    sizes = source_files(repo)
    files = sorted(f for f in sizes if PurePosixPath(f).suffix in READERS)
    if not files:
        sys.exit("scaffold: no Python, JavaScript/TypeScript, Go, Java, Kotlin or Rust source found; "
                 "write the model by hand from references/schema.md (references/languages.md says how)")
    all_files = list_all(repo)

    def read_text(f):
        return Path(repo, f).read_text(encoding="utf-8", errors="replace")

    text = {f: read_text(f).splitlines() for f in files}
    resolve = readers.resolver(files, text, all_files, read_text)
    imports, defs, entry_points = {}, {}, {}
    for f in files:
        ext = PurePosixPath(f).suffix
        imports[f], defs[f] = READERS[ext](repo, f, text[f])
        if ext in readers.ENTRIES:
            entry_points[f] = readers.ENTRIES[ext](f, text[f])

    logical = logical_paths(files, text, all_files, resolve)
    by_logical = modules_of([logical[f] for f in files])
    mod = {f: by_logical[logical[f]] for f in files}
    mods = sorted(set(mod.values()))
    members_of = {}
    for f in files:
        members_of.setdefault(mod[f], []).append(f)
    msize = Counter()
    for f in files:
        msize[mod[f]] += sizes.get(f, 0)
    # module -> module edges with the first import line as evidence; libraries by usage
    medges, mcount, libuse, libev = {}, Counter(), Counter(), {}
    for f in files:
        for target, line, src in imports[f]:
            kind, hit = resolve(f, target)
            if kind == "file" and hit in mod and mod[hit] != mod[f]:
                medges.setdefault((mod[f], mod[hit]), {"file": f, "lines": str(line), "match": src[:120]})
                mcount[(mod[f], mod[hit])] += 1
            elif kind == "lib":
                libuse[(mod[f], hit)] += 1
                libev.setdefault((mod[f], hit), {"file": f, "lines": str(line), "match": src[:120]})
    # Java/Kotlin classes in one package use each other without imports: when a package spans two boxes
    if resolve.jvm is not None:
        for (a, b), (line, src) in sorted(jvm.same_package_refs(files, text, resolve.jvm.pkgs).items()):
            if a in mod and b in mod and mod[a] != mod[b]:
                medges.setdefault((mod[a], mod[b]), {"file": a, "lines": str(line), "match": src[:120]})
    # cloud services the code talks to (boto3.client("s3"), import redis, ...) and what Terraform /
    # docker-compose declare; a service replaces the generic library box it came from
    services = cloud.detect_code(files, text)
    for k, sv in detect_jvm_rust(files, imports, resolve).items():
        if k in services:
            for f, ev in sv["uses"].items():
                services[k]["uses"].setdefault(f, ev)
            services[k]["packages"] |= sv["packages"]
        else:
            services[k] = sv
    infra = cloud.detect_infra(repo, lambda rel: False)
    covered = set().union(*(s["packages"] for s in services.values())) if services else set()
    libs = [l for l, _ in Counter(l for (_, l) in libuse.elements() if l not in covered).most_common(5)]
    deployed = {}  # code file -> the infra declaration that runs it (a Lambda handler, say)
    for k, s in list(services.items()):
        for eq in cloud.EQUIVALENT.get(k, ()):
            decl = next((r for r in infra if r["key"] == eq), None)
            if decl:  # Redis in the code, ElastiCache in Terraform: one box, the cloud icon, proven twice
                s.update(icon=decl["icon"], label=decl["label"], decl=decl)
                infra = [r for r in infra if r is not decl]
        same = [r for r in infra if r["key"] == k]  # e.g. a redis image in docker-compose for local runs
        if same and not s.get("decl"):
            s["decl"] = next((r for r in same if r["file"].endswith(".tf")), same[0])
        infra = [r for r in infra if r not in same]
    for r in list(infra):
        code_file = cloud.handler_file(repo, r, set(files))
        if code_file:
            deployed[code_file] = r
            infra.remove(r)

    # layout: modules nobody imports, or that hold routes, listeners, jobs or main(), are entry points (left);
    # the rest by dependency depth
    imported = {b for (_, b) in medges}
    has_entry = {mod[f] for f, eps in entry_points.items() if eps}
    if len(has_entry) * 2 > len(mods):  # every package has a controller: entry points don't single anything out
        has_entry = set()
    entry = [m for m in mods if m not in imported or m in has_entry] or mods[:1]
    depth = {m: 0 for m in entry}
    for _ in range(len(mods)):
        for (a, b) in medges:
            if a in depth and depth.get(b, -1) < depth[a] + 1 and depth[a] < 4 and b not in entry:
                depth[b] = depth[a] + 1
    for m in mods:
        depth.setdefault(m, 1)
    # three column bands: entry points (cols 0-1), the rest (cols 2-4), libraries (col 6). A band that
    # needs more than its columns (11 entry modules = 3 columns) pushes the next band right, so no two
    # boxes share a cell and no group's rectangle swallows another's box.
    ent = [m for m in mods if depth[m] == 0]
    core = sorted((m for m in mods if depth[m] > 0), key=lambda m: (depth[m], m))
    pos = {}
    for i, m in enumerate(ent):
        pos[m] = (i // 5, i % 5)
    core_col = max(2, -(-len(ent) // 5))
    for i, m in enumerate(core):
        pos[m] = (core_col + i // 5, i % 5)
    lib_col = max(6, core_col + -(-len(core) // 5) + 1)
    ids = {m: slug(m.rstrip("/").split("/")[-1].rsplit(".", 1)[0] or m) for m in mods}
    seen = Counter()
    for m in mods:  # unique ids
        seen[ids[m]] += 1
        if seen[ids[m]] > 1:
            ids[m] = f"{ids[m]}-{seen[ids[m]]}"

    last = Counter(m.rstrip("/").split("/")[-1] for m in mods)

    def label(m):
        s = m.rstrip("/")
        parts = s.split("/")
        if last[parts[-1]] > 1 and len(parts) > 1 and any(logical[f] != f for f in members_of[m]):
            s = "/".join(parts[-2:])  # two crates' main.rs, two Maven modules' service/: keep the parent to tell them apart
        else:
            s = parts[-1]
        s += "/" if m.endswith("/") else ""
        return fit(s, file=True)

    def node_file(m):
        if m == "other/":
            return None
        mem = members_of[m]
        # grouped by real path: the module key is the folder or file, unless modules_of dropped a
        # leading src/ lib/ app/ ... from it (src/app/x.ts -> "app/"), in which case it is not a real path
        if all(logical[f] == f and (f == m or f.startswith(m)) for f in mem):
            return m
        return module_folder(mem, sizes)

    comp_nodes, comp_edges = [], []
    for m in mods:
        g = "entry" if m in ent else "core"
        summary = f"TODO: what {m} does, in 1-2 sentences."
        eps = [e for f in members_of[m] for e in entry_points.get(f, [])]
        if eps:
            names = list(dict.fromkeys(lbl for _, lbl, _ in eps))
            summary += f" Entry points: {', '.join(names[:4])}" + (f" and {len(names) - 4} more." if len(names) > 4 else ".")
        node = {"id": ids[m], "label": label(m), "sub": f"{msize[m]} lines", "shape": "box", "group": g,
                "col": pos[m][0], "row": pos[m][1], "summary": summary}
        nf = node_file(m)
        if nf:
            node["file"] = nf
        runs = next((deployed[f] for f in files if mod[f] == m and f in deployed), None)
        if runs:
            node["icon"], node["sub"] = runs["icon"], f"runs as {runs['label']}"
        comp_nodes.append(node)
    svc_ids = {}
    # the most-used services first; up to 10 fit beside the modules (columns 5 and 6)
    ranked = sorted(services.items(), key=lambda kv: (-len(kv[1]["uses"]), kv[0]))
    services = dict(ranked)
    room = 10 if len(services) > 5 else 5
    if len(services) > room:
        print("scaffold: more services than fit on one map; add these by hand or split the map: " +
              ", ".join(sv["label"] for _, sv in ranked[room:]))
    if len(services) > 5:
        libs = []  # column 6 holds services instead of libraries
    for i, (k, sv) in enumerate(list(services.items())[:room]):
        svc_ids[k] = "svc-" + k
        node = {"id": "svc-" + k, "label": fit(sv["label"]), "sub": cloud.provider(sv["icon"]) or "service", "shape": "store" if any(
            w in sv["icon"] for w in (".database.", ".storage.", ".inmemory.")) else "external", "group": "cloud", "col": lib_col - 1 + i // 5, "row": i % 5,
            "icon": sv["icon"], "summary": f"TODO: what {sv['label']} holds or does for this repo."}
        if sv.get("decl"):
            node["file"], node["lines"] = sv["decl"]["file"], sv["decl"]["lines"]
        comp_nodes.append(node)
    for i, l in enumerate(libs):
        comp_nodes.append({"id": "lib-" + slug(l), "label": fit(lib_label(l)), "sub": "library", "shape": "external", "group": "libs",
                           "col": lib_col, "row": i, "summary": f"TODO: what {l} is used for here."})
    # big repos: every module imports every other one somewhere; keep the strongest links so the map stays readable
    keep_m = set(medges)
    if len(medges) > MAX_MODULE_EDGES + 10:
        keep_m = {k for k, _ in sorted(mcount.items(), key=lambda kv: (-kv[1], kv[0]))[:MAX_MODULE_EDGES]}
        print(f"scaffold: kept the {MAX_MODULE_EDGES} strongest of {len(medges)} module-to-module imports (by import count); add others by hand if they matter")
    keep_l = {k for k in libev if k[1] in libs}
    if len(keep_l) > MAX_LIB_EDGES_PER_LIB * max(1, len(libs)) and len(keep_m) + len(keep_l) > 60:
        keep_l = {k for l in libs for k in sorted((k for k in libev if k[1] == l), key=lambda k: (-libuse[k], k))[:MAX_LIB_EDGES_PER_LIB]}
    for (a, b), ev in sorted(medges.items()):
        if (a, b) in keep_m:
            comp_edges.append({"from": ids[a], "to": ids[b], "label": "imports", "kind": "use", "evidence": ev})
    for (m, l), ev in sorted(libev.items()):
        if (m, l) in keep_l:
            comp_edges.append({"from": ids[m], "to": "lib-" + slug(l), "label": "uses", "kind": "lib", "evidence": ev})
    for k, sv in services.items():
        if k not in svc_ids:
            continue
        per_mod = {}
        for f, ev in sorted(sv["uses"].items()):
            per_mod.setdefault(mod[f], ev)
        for m, ev in sorted(per_mod.items()):
            comp_edges.append({"from": ids[m], "to": svc_ids[k], "label": "TODO: what it does with " + sv["label"][:20], "kind": "lib", "evidence": ev})
    groups = [{"id": "entry", "label": "Entry points", "sub": "routes, listeners, main, or nothing imports them" if has_entry else "nothing in the repo imports these", "color": "flow"}]
    if core:
        groups.append({"id": "core", "label": "Modules", "sub": "imported by the entry points", "color": "t1"})
    if svc_ids:
        groups.append({"id": "cloud", "label": "Cloud & services", "sub": "what the code talks to", "color": "t2"})
    if libs:
        groups.append({"id": "libs", "label": "Libraries", "sub": "outside the repo", "color": "hi"})
    first_flow = {"id": "main", "name": "TODO: the main path", "description": "TODO: one line",
                  "steps": [{"edge": 0, "note": "TODO: what happens at this hop."}]} if comp_edges else None
    comp = {"type": "map", "level": 2, "title": f"Inside {info['name']}", "subtitle": "TODO: one line", "parent": "system",
            "groups": groups, "nodes": comp_nodes, "edges": comp_edges, "flows": [first_flow] if first_flow else []}

    # level 3: classes and functions of the three biggest modules with definitions
    views, opens = {}, {}
    for m in [m for m, _ in msize.most_common() if any(defs[f] for f in files if mod[f] == m)][:3]:
        items = [(f, d) for f in files if mod[f] == m for d in defs[f]]
        items = sorted(items, key=lambda fd: -(fd[1][3] - fd[1][2]))[:6]
        vid = "c-" + ids[m]
        nodes = []
        for k, (f, (kind, name, a, b, members)) in enumerate(items):
            n = {"id": slug(name) + f"-{k}", "label": name[:24], "shape": "class" if kind == "class" else "box", "group": "g",
                 "col": (k % 3) * 2, "row": k // 3, "file": f, "lines": f"{a}-{b}", "summary": f"TODO: what {name} does."}
            if kind == "class":
                biggest = sorted(members, key=lambda x: -(x[2] - x[1]))[:5]
                n["members"] = [{"name": f"{mn}()"[:27]} for mn, _, _ in sorted(biggest, key=lambda x: x[1])] or [{"name": name}]
            else:
                n["sub"] = f"{PurePosixPath(f).name}:{a}"
            nodes.append(n)
        views[vid] = {"type": "map", "level": 3, "title": label(m), "subtitle": "TODO: one line", "parent": "comp",
                      "groups": [{"id": "g", "label": label(m), "sub": "largest definitions", "color": "t3"}], "nodes": nodes,
                      "edges": class_edges(nodes, text)}
        opens[ids[m]] = vid

    # data model, state machines and history
    module_ids = {m: ids[m] for m in mods}
    erds = entities.erd_views(files, text, all_files, read_text, module_of=lambda f: mod.get(f, ""), module_label=lambda m: label(m).rstrip("/") if m else "")
    for vid, v, m in erds:
        views[vid] = v
        if m and m in module_ids and module_ids[m] not in opens:
            opens[module_ids[m]] = vid
    lifes = entities.lifecycle_views(files, text)
    for vid, v in lifes:
        views[vid] = v
    tl_why = {}
    tl = timeline(repo, files, mod, ids, why=tl_why)
    if tl:
        views["timeline"] = tl
    for n in comp_nodes:
        if n["id"] in opens:
            n["opens"] = opens[n["id"]]

    outside_nodes, outside_edges = [], []
    for k, sv in list(services.items())[:5]:
        n = {"id": "x-" + k, "label": fit(sv["label"]), "sub": cloud.provider(sv["icon"]) or "service", "shape": "external", "group": "outside",
             "col": 4, "row": len(outside_nodes), "icon": sv["icon"], "summary": f"TODO: what {sv['label']} does for this repo."}
        if sv.get("decl"):
            n["file"], n["lines"] = sv["decl"]["file"], sv["decl"]["lines"]
        outside_nodes.append(n)
        outside_edges.append({"from": "repo", "to": "x-" + k, "label": "TODO", "kind": "lib", "evidence": next(iter(sorted(sv["uses"].items())))[1]})
    for l in libs[:max(0, 5 - len(outside_nodes))]:
        outside_nodes.append({"id": "x-" + slug(l), "label": fit(lib_label(l)), "shape": "external", "group": "outside", "col": 4, "row": len(outside_nodes),
                              "summary": f"TODO: what {l} is used for."})
        outside_edges.append({"from": "repo", "to": "x-" + slug(l), "label": "uses", "kind": "lib",
                              "evidence": next(ev for (mm, ll), ev in libev.items() if ll == l)})
    # the same service declared in two files (compose.yml and compose.override.yml): keep the first
    _seen_infra = set()
    infra = [r for r in infra if not (slug(r["key"] + "-" + r["name"]) in _seen_infra or _seen_infra.add(slug(r["key"] + "-" + r["name"])))]
    system = {"type": "map", "level": 1, "title": info["name"], "subtitle": "TODO: what this repo is, in one line", "parent": None,
              "groups": [{"id": "people", "label": "Users", "sub": "TODO", "color": "acc"},
                         {"id": "repo", "label": "The repo", "sub": f"{len(files)} source files", "color": "flow"}] +
                        ([{"id": "outside", "label": "Outside", "sub": "services and libraries", "color": "hi"}] if (libs or services) else []) +
                        ([{"id": "infra", "label": "Infrastructure", "sub": "declared, not called from code", "color": "t2"}] if infra else []),
              "nodes": [{"id": "user", "label": "TODO: who uses it", "shape": "actor", "group": "people", "col": 0, "row": 1},
                        {"id": "repo", "label": info["name"][:19], "sub": "TODO", "shape": "hub", "group": "repo", "col": 2, "row": 1, "opens": "comp",
                         "summary": "TODO: what the repo does."}] + outside_nodes +
                       [{"id": "i-" + slug(r["key"] + "-" + r["name"]), "label": r["label"][:19], "sub": r["name"][:28], "shape": "external",
                         "group": "infra", "col": 6, "row": i, "icon": r["icon"], "file": r["file"], "lines": r["lines"],
                         "summary": f"TODO: what {r['label']} '{r['name']}' is for."} for i, r in enumerate(infra[:5])],
              "edges": [{"from": "user", "to": "repo", "label": "TODO: how they use it", "kind": "use"}] + outside_edges,
              "flows": [{"id": "use", "name": "TODO: the main use", "description": "TODO", "steps": [{"edge": 0, "note": "TODO"}]}]}
    model = {
        "repo": {"name": info["name"], "tagline": "TODO: one line", "path": info["path"], "commit": info["commit"],
                 "sourceBase": info["sourceBase"], "sourceStyle": info["sourceStyle"]},
        "legend": [{"kind": "use", "label": "imports / calls", "color": "flow"}, {"kind": "lib", "label": "uses a library", "color": "t1"}],
        "root": "system",
        "tour": [{"view": "system", "title": "TODO: start here", "text": "TODO: what the repo is and who it's for.", "node": "repo"},
                 {"view": "comp", "title": "TODO: the main parts", "text": "TODO: how the modules fit together."}],
        "views": {"system": system, "comp": comp, **views},
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(model, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    todo = json.dumps(model).count("TODO")
    langs = Counter(readers.LANG[PurePosixPath(f).suffix] for f in files)
    n_class_maps = sum(1 for v in views.values() if v["type"] == "map")
    print(f"scaffold: wrote {out}")
    print(f"  {len(files)} source files ({', '.join(f'{n} {k}' for k, n in langs.most_common())}) → {len(mods)} modules, {len(comp_edges)} evidence-backed edges, {len(libs)} libraries, {len(services)} cloud services, {len(infra)} other declared resources, {n_class_maps} class maps")
    extra = []
    if erds:
        extra.append(f"{len(erds)} ERD view{'s' if len(erds) > 1 else ''} ({sum(len(v['entities']) for _, v, _ in erds)} entities, {sum(len(v['relations']) for _, v, _ in erds)} relations)")
    if lifes:
        extra.append(f"{len(lifes)} lifecycle view{'s' if len(lifes) > 1 else ''} ({', '.join(v['title'] + ': ' + str(len(v['transitions'])) + ' transitions' for _, v in lifes)})")
    if tl:
        extra.append(f"a timeline of {len(tl['events'])} commits")
    if extra:
        print("  " + "; ".join(extra))
    if "commits" in tl_why:
        print(f"  timeline skipped: {tl_why['commits']} commit{' touches' if tl_why['commits'] == 1 else 's touch'} this folder (needs 3)")
    if (services or infra or deployed) and not cloud.diagrams_installed():
        print("  cloud services found; optional: `pip install diagrams` lets build.py draw their real logos")
    print(f"  {todo} TODO placeholders to replace with what the code does; then run validate.py  ({time.time() - t0:.1f}s)")


if __name__ == "__main__":
    main()
