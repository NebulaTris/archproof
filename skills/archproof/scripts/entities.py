"""Data models and state machines straight from the code, for the scaffold's `erd` and `lifecycle` views.

Usage: python3 entities.py <repo>      (prints what it finds as JSON; scaffold.py calls it as a library)

ERD sources, in order of preference (an ORM wins over migrations when both describe the data):
  - JPA / Hibernate in Java and Kotlin: @Entity, @Table, @Column, @Id, @ManyToOne, @OneToMany,
    @OneToOne, @ManyToMany, @JoinColumn
  - SQLAlchemy (declarative: __tablename__, Column/mapped_column, ForeignKey, relationship) and Django models
  - Diesel `table!` / `joinable!` and Prisma `model` blocks
  - SQL migrations (CREATE TABLE, REFERENCES, ALTER TABLE ... ADD ... FOREIGN KEY, DROP TABLE) under
    Flyway db/migration*, db.migration, migrations/ (sqlx, Diesel) and Alembic versions (op.create_table)
When an ORM entity and a migration describe the same table, foreign keys and NOT NULL from the
migration are merged into the entity's fields, and foreign keys the ORM doesn't declare become
relations proven by the migration line.

Every relation carries evidence {file, lines, match} where match is text copied from that line.

Lifecycles: enums whose name ends in Status/State/Phase/Stage (Java/Kotlin enum, Rust enum, Python
Enum, TypeScript enum or string union). Transitions come only from methods where both ends are
visible: an assignment (setStatus(X.B), status = X.B, .copy(status = X.B), self.state = X.B,
Rust X::B) preceded in the same method by a guard on the same enum (== / != ... throw, `!= A && != B` ... throw, require/check,
when/switch/match branch), or a Rust match arm `X::A => X::B`. Nothing is inferred.
"""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
from readers import jvm, rust  # noqa: E402
from readers.common import depths, mask  # noqa: E402


def _isfile(p):
    """is_file() that treats an unreadable path (permissions, sandbox, broken link) as absent instead of crashing."""
    try:
        return p.is_file()
    except OSError:
        return False

REL = {"ManyToOne": "n-1", "OneToMany": "1-n", "OneToOne": "1-1", "ManyToMany": "n-n"}
MAX_ENTITIES = 18


def slug(s):
    s = re.sub(r"[^A-Za-z0-9_.:-]+", "-", s).strip("-").lower()
    return s if s and s[0].isalnum() else "n" + s


def snake(name):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name).lower()


def _arg(args, key):
    m = re.search(r"\b" + key + r"\s*=\s*\"([^\"]*)\"", args)
    return m.group(1) if m else None


def _first_string(args):
    m = re.match(r'\s*"([^"]*)"', args)
    return m.group(1) if m else None


def _ev(file, line, text):
    return {"file": file, "lines": str(line), "match": text.strip()[:160]}


# ---------- JPA (Java + Kotlin) ----------

def _generic_target(t):
    m = re.search(r"<\s*(?:[\w.]+\s*,\s*)?([\w.]+)\s*\??\s*>", t)
    return (m.group(1) if m else t).rstrip("?").split(".")[-1]


def jpa(files, text):
    ents, rels = {}, []
    for f in files:
        if not f.endswith((".java", ".kt")):
            continue
        body = "\n".join(text[f])
        if "@Entity" not in body:
            continue
        lang = "kotlin" if f.endswith(".kt") else "java"
        info = jvm.parse(text[f], lang)
        for ty in info["types"]:
            names = {a[1] for a in ty["anns"]}
            if "Entity" not in names:
                continue
            table = next((_arg(a[2], "name") or _first_string(a[2]) for a in ty["anns"] if a[1] == "Table"), None)
            e = {"id": slug(ty["name"]), "label": ty["name"], "file": f, "lines": f"{ty['start']}-{ty['end']}", "fields": [],
                 "_key": (table or snake(ty["name"])).lower(), "_cols": {}}
            if table:
                e["table"] = table
            for fl in ty["fields"]:
                an = {a[1]: a for a in fl["anns"]}
                if "Transient" in an:
                    continue
                kind = next((k for k in REL if k in an), None)
                if kind:
                    target = _generic_target(fl["type"]) if kind in ("OneToMany", "ManyToMany") else fl["type"].rstrip("?").split(".")[-1]
                    tgt_m = re.search(r"targetEntity\s*=\s*([\w.]+)(?:\.class|::class)", an[kind][2])
                    if tgt_m:
                        target = tgt_m.group(1).split(".")[-1]
                    a_line = an[kind][0]
                    rels.append({"_from": ty["name"], "_to": target, "card": REL[kind], "label": fl["name"],
                                 "_mapped": bool(re.search(r"\bmappedBy\b", an[kind][2])),
                                 "evidence": _ev(f, a_line, text[f][a_line - 1])})
                    if kind in ("OneToMany", "ManyToMany"):
                        continue
                    jc = an.get("JoinColumn")
                    col = (_arg(jc[2], "name") if jc else None) or snake(fl["name"]) + "_id"
                    field = {"name": fl["name"], "type": target, "_fk": target}
                    if jc and re.search(r"nullable\s*=\s*false", jc[2]) or re.search(r"optional\s*=\s*false", an[kind][2]):
                        field["nullable"] = False
                    e["fields"].append(field)
                    e["_cols"][col.lower()] = field
                    continue
                if "OneToMany" in an or "Embedded" in an and "EmbeddedId" not in an:
                    continue
                field = {"name": fl["name"], "type": fl["type"].replace("?", "")}
                if "Id" in an or "EmbeddedId" in an:
                    field["pk"] = True
                c = an.get("Column")
                if c and re.search(r"nullable\s*=\s*false", c[2]):
                    field["nullable"] = False
                col = (_arg(c[2], "name") if c else None) or snake(fl["name"])
                e["fields"].append(field)
                e["_cols"][col.lower()] = field
            ents[ty["name"]] = e
    return ents, rels


# ---------- SQLAlchemy and Django ----------

def _call_name(node):
    if isinstance(node, ast.Call):
        f = node.func
        return f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
    return ""


def _const(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def python_models(files, text):
    ents, rels, kind = {}, [], None
    for f in files:
        if not f.endswith(".py"):
            continue
        src = "\n".join(text[f])
        if "__tablename__" not in src and "models.Model" not in src and "Model)" not in src:
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            bases = [ast.unparse(b) if hasattr(ast, "unparse") else "" for b in node.bases]
            table, django = None, any(b.endswith("models.Model") or b == "Model" and "django" in src for b in bases)
            for st in node.body:
                if isinstance(st, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__tablename__" for t in st.targets):
                    table = _const(st.value)
                if django and isinstance(st, ast.ClassDef) and st.name == "Meta":
                    for m in st.body:
                        if isinstance(m, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "db_table" for t in m.targets):
                            table = _const(m.value)
            if not table and not django:
                continue
            kind = kind or ("Django models" if django else "SQLAlchemy models")
            start = node.decorator_list[0].lineno if node.decorator_list else node.lineno
            e = {"id": slug(node.name), "label": node.name, "file": f, "lines": f"{start}-{node.end_lineno}", "fields": [],
                 "_key": (table or node.name).lower(), "_cols": {}}
            if table:
                e["table"] = table
            for st in node.body:
                tgt, val = None, None
                if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
                    tgt, val = st.targets[0].id, st.value
                elif isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name) and st.value is not None:
                    tgt, val = st.target.id, st.value
                if not tgt or not isinstance(val, ast.Call):
                    continue
                cn = _call_name(val)
                line = text[f][val.lineno - 1]
                if django:
                    if cn in ("ForeignKey", "OneToOneField", "ManyToManyField") and val.args:
                        target = (_const(val.args[0]) or ast.unparse(val.args[0])).split(".")[-1]
                        card = {"ForeignKey": "n-1", "OneToOneField": "1-1", "ManyToManyField": "n-n"}[cn]
                        rels.append({"_from": node.name, "_to": target, "card": card, "label": tgt, "_mapped": False,
                                     "evidence": _ev(f, val.lineno, line)})
                        if cn != "ManyToManyField":
                            e["fields"].append({"name": tgt + "_id", "type": "ForeignKey", "_fk": target})
                    elif cn.endswith("Field"):
                        fd = {"name": tgt, "type": cn}
                        if any(k.arg == "primary_key" and getattr(k.value, "value", False) is True for k in val.keywords):
                            fd["pk"] = True
                        e["fields"].append(fd)
                    continue
                if cn in ("Column", "mapped_column"):
                    fd = {"name": tgt, "type": next((ast.unparse(a) for a in val.args if not isinstance(a, ast.Call) or _call_name(a) != "ForeignKey"), "")}
                    for k in val.keywords:
                        if k.arg == "primary_key" and getattr(k.value, "value", False) is True:
                            fd["pk"] = True
                        if k.arg == "nullable" and getattr(k.value, "value", True) is False:
                            fd["nullable"] = False
                    for a in val.args:
                        if _call_name(a) == "ForeignKey" and a.args and _const(a.args[0]):
                            ref_table = _const(a.args[0]).split(".")[0]
                            fd["_fk_table"] = ref_table
                            rels.append({"_from": node.name, "_to_table": ref_table, "card": "n-1", "label": tgt, "_mapped": False,
                                         "evidence": _ev(f, a.lineno, text[f][a.lineno - 1])})
                    e["fields"].append(fd)
                    e["_cols"][tgt.lower()] = fd
                elif cn == "relationship" and val.args and _const(val.args[0]):
                    target = _const(val.args[0])
                    uselist = next((k.value for k in val.keywords if k.arg == "uselist"), None)
                    card = "1-1" if getattr(uselist, "value", None) is False else "1-n"
                    rels.append({"_from": node.name, "_to": target, "card": card, "label": tgt, "_mapped": True,
                                 "evidence": _ev(f, val.lineno, line)})
            ents[node.name] = e
    return ents, rels, kind or "Python models"


# ---------- Diesel and Prisma ----------

DIESEL_TABLE = re.compile(r"^\s*(?:diesel::)?table!\s*\{")
DIESEL_JOIN = re.compile(r"^\s*(?:diesel::)?joinable!\s*\(\s*(\w+)\s*->\s*(\w+)\s*\(\s*(\w+)\s*\)")


def diesel(files, text):
    ents, rels = {}, []
    for f in files:
        if not f.endswith(".rs") or "table!" not in "\n".join(text[f]):
            continue
        lines = text[f]
        masked = mask(lines, "rust")
        i = 0
        while i < len(lines):
            if DIESEL_TABLE.match(masked[i]):
                end = _close(masked, i)
                cur = None
                for k in range(i + 1, end):
                    s = masked[k]
                    m = re.match(r"^\s*(?:[\w.]+\.)?(\w+)\s*(?:\(([^)]*)\))?\s*\{", s)
                    if m and cur is None:
                        pks = {p.strip() for p in (m.group(2) or "").split(",")}
                        cur = {"id": slug(m.group(1)), "label": m.group(1), "table": m.group(1), "file": f,
                               "lines": f"{k + 1}-{_close(masked, k)}", "fields": [], "_key": m.group(1).lower(), "_cols": {}}
                        ents[m.group(1)] = cur
                        continue
                    m = re.match(r"^\s*(\w+)\s*->\s*([\w<>]+)", s)
                    if m and cur is not None:
                        fd = {"name": m.group(1), "type": m.group(2)}
                        if m.group(1) in pks:
                            fd["pk"] = True
                        if not m.group(2).startswith("Nullable"):
                            fd["nullable"] = False
                        cur["fields"].append(fd)
                        cur["_cols"][m.group(1).lower()] = fd
                i = end
                continue
            m = DIESEL_JOIN.match(masked[i])
            if m:
                rels.append({"_from": m.group(1), "_to": m.group(2), "_from_table": m.group(1), "_to_table": m.group(2), "card": "n-1",
                             "label": m.group(3), "_col": m.group(3), "_mapped": False, "evidence": _ev(f, i + 1, lines[i])})
            i += 1
    for r in rels:
        e = ents.get(r["_from_table"])
        if e and r["_col"].lower() in e["_cols"]:
            e["_cols"][r["_col"].lower()]["_fk"] = r["_to"]  # Diesel entities are labelled by table name
    return ents, rels


def _close(masked, i):
    depth = 0
    for k in range(i, len(masked)):
        for ch in masked[k]:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return k + 1
    return len(masked)


def prisma(all_files, read_text):
    ents, rels = {}, []
    for f in all_files:
        if not f.endswith(".prisma"):
            continue
        lines = read_text(f).splitlines()
        cur = None
        for i, l in enumerate(lines, 1):
            s = l.split("//")[0]
            m = re.match(r"^\s*model\s+(\w+)\s*\{", s)
            if m:
                end = next((k for k in range(i, len(lines) + 1) if lines[k - 1].strip().startswith("}")), len(lines))
                cur = {"id": slug(m.group(1)), "label": m.group(1), "file": f, "lines": f"{i}-{end}", "fields": [],
                       "_key": m.group(1).lower(), "_cols": {}}
                ents[m.group(1)] = cur
                continue
            if cur is None:
                continue
            if s.strip().startswith("}"):
                cur = None
                continue
            m = re.match(r"^\s*(\w+)\s+(\w+)(\[\])?(\?)?(.*)$", s)
            if not m or m.group(1).startswith("@@"):
                continue
            name, typ, many, opt, rest = m.groups()
            if "@relation" in rest and "fields:" in rest:
                rels.append({"_from": cur["label"], "_to": typ, "card": "n-1", "label": name, "_mapped": False,
                             "evidence": _ev(f, i, l)})
                continue
            if typ[0].isupper() and typ not in ("String", "Int", "BigInt", "Float", "Decimal", "Boolean", "DateTime", "Json", "Bytes"):
                if many:
                    rels.append({"_from": cur["label"], "_to": typ, "card": "1-n", "label": name, "_mapped": True,
                                 "evidence": _ev(f, i, l)})
                continue
            fd = {"name": name, "type": typ + ("[]" if many else "")}
            if "@id" in rest:
                fd["pk"] = True
            if not opt:
                fd["nullable"] = False
            cur["fields"].append(fd)
            cur["_cols"][name.lower()] = fd
    for r in rels:  # authorId Int + author User @relation(fields: [authorId]) -> authorId is the fk
        m = re.search(r"fields:\s*\[\s*(\w+)", r["evidence"]["match"])
        if m and r["_from"] in ents and m.group(1).lower() in ents[r["_from"]]["_cols"]:
            ents[r["_from"]]["_cols"][m.group(1).lower()]["_fk"] = r["_to"]
    return ents, rels


# ---------- SQL migrations ----------

MIGRATION_DIR = re.compile(r"(?:^|/)(?:db[/.]migration\w*|migrations?|alembic/versions|flyway)(?:/|$)", re.I)


def migration_files(all_files):
    sql = [f for f in all_files if f.lower().endswith(".sql") and MIGRATION_DIR.search(str(PurePosixPath(f).parent) + "/")
           and not re.search(r"(?:^|/)(?:test|tests|src/test)/", f)
           and not re.search(r"(?:^|/)U\d[^/]*__|down\.sql$", f)]

    def order(f):
        m = re.match(r"[VR]?(\d+(?:[._]\d+)*)__", PurePosixPath(f).name)
        ver = tuple(int(x) for x in re.split(r"[._]", m.group(1))) if m else ()
        return (str(PurePosixPath(f).parent), ver, PurePosixPath(f).name)

    return sorted(sql, key=order)


def _sql_mask(lines):
    out, block = [], False
    for l in lines:
        buf, i, q = list(l), 0, None
        while i < len(l):
            c = l[i]
            if block:
                if l.startswith("*/", i):
                    buf[i] = buf[i + 1] = " "
                    block = False
                    i += 2
                    continue
                buf[i] = " "
            elif q:
                if c == q:
                    q = None
                else:
                    buf[i] = " "
            elif l.startswith("--", i):
                for k in range(i, len(l)):
                    buf[k] = " "
                break
            elif l.startswith("/*", i):
                block = True
                buf[i] = buf[i + 1] = " "
                i += 2
                continue
            elif c == "'":
                q = c
            i += 1
        out.append("".join(buf))
    return out


def _statements(masked):
    """[(start_line, end_line, text)] split on ';' outside strings/comments (masked already); 1-based lines.
    `$$ ... $$` bodies (functions, DO blocks) are kept whole."""
    out, cur, start, dollar = [], [], None, False
    for i, s in enumerate(masked, 1):
        k = 0
        while k < len(s):
            if s.startswith("$$", k):
                dollar = not dollar
                cur.append((i, "$$"))
                k += 2
                continue
            ch = s[k]
            if start is None and ch.strip():
                start = i
            if ch == ";" and not dollar:
                out.append((start or i, i, cur))
                cur, start = [], None
            else:
                cur.append((i, ch))
            k += 1
        cur.append((i, "\n"))
    if any(ch.strip() for _, ch in cur):
        out.append((start or len(masked), len(masked), cur))
    return out


IDQ = r"[\"`\[]?([\w$]+)[\"`\]]?"
QNAME = r"(?:[\"`\[]?[\w$]+[\"`\]]?\.)?" + IDQ
CREATE = re.compile(r"^\s*CREATE\s+(?:(?:GLOBAL\s+|LOCAL\s+)?(?:TEMP|TEMPORARY|UNLOGGED)\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?" + QNAME + r"\s*\(", re.I)
ALTER = re.compile(r"^\s*ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?" + QNAME + r"\s+(.*)$", re.I | re.S)
DROP = re.compile(r"^\s*DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?(.*)$", re.I | re.S)
REFS = re.compile(r"\bREFERENCES\s+" + QNAME, re.I)
NOT_COLUMN = {"constraint", "primary", "foreign", "unique", "check", "index", "key", "exclude", "like", "period"}


def _split_top(chars):
    """Split [(line, ch)] at top-level commas -> [(first_line, text)]."""
    parts, cur, depth = [], [], 0
    for ln, ch in chars:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = []
        else:
            cur.append((ln, ch))
    parts.append(cur)
    out = []
    for p in parts:
        txt = "".join(c for _, c in p)
        first = next((ln for ln, c in p if c.strip()), None)
        if first is not None:
            out.append((first, txt, p))
    return out


def _ref_line(part, lines):
    """1-based line of REFERENCES inside a part, from its chars."""
    txt = "".join(c for _, c in part)
    m = re.search(r"\bREFERENCES\b", txt, re.I)
    if not m:
        return None
    return part[m.start()][0]


def migrations(all_files, read_text):
    ents, rels = {}, []
    for f in migration_files(all_files):
        try:
            lines = read_text(f).splitlines()
        except OSError:
            continue
        masked = _sql_mask(lines)
        for a, b, chars in _statements(masked):
            txt = "".join(c for _, c in chars)
            m = CREATE.match(txt)
            if m:
                table = m.group(1)
                inner_start = m.end()
                depth, close = 1, len(chars)
                for k in range(inner_start, len(chars)):
                    ch = chars[k][1]
                    depth += ch == "("
                    depth -= ch == ")"
                    if depth == 0:
                        close = k
                        break
                e = {"id": slug(table), "label": table, "table": table, "file": f,
                     "lines": f"{chars[m.start(1)][0]}-{chars[close][0] if close < len(chars) else b}", "fields": [],
                     "_key": table.lower(), "_cols": {}}
                ents[table.lower()] = e
                for first, ptxt, part in _split_top(chars[inner_start:close]):
                    _sql_part(e, ptxt, part, lines, f, rels)
                continue
            m = ALTER.match(txt)
            if m and m.group(1).lower() in ents:
                e = ents[m.group(1).lower()]
                off = m.start(2)
                rest = chars[off:]
                for first, ptxt, part in _split_top(rest):
                    am = re.match(r"\s*ADD\s+(?:COLUMN\s+)?(?:IF\s+NOT\s+EXISTS\s+)?", ptxt, re.I)
                    if am:
                        _sql_part(e, ptxt[am.end():], part[am.end():], lines, f, rels)
                        continue
                    dm = re.match(r"\s*DROP\s+(?:COLUMN\s+)?(?:IF\s+EXISTS\s+)?" + IDQ, ptxt, re.I)
                    if dm and dm.group(1).lower() not in ("constraint",):
                        e["fields"] = [x for x in e["fields"] if x["name"].lower() != dm.group(1).lower()]
                        e["_cols"].pop(dm.group(1).lower(), None)
                    rm = re.match(r"\s*RENAME\s+TO\s+" + IDQ, ptxt, re.I)
                    if rm:
                        ents.pop(e["_key"], None)
                        e["label"] = e["table"] = rm.group(1)
                        e["_key"] = rm.group(1).lower()
                        ents[e["_key"]] = e
                        for r in rels:
                            for k in ("_from_table", "_to_table"):
                                if r[k].lower() == m.group(1).lower():
                                    r[k] = rm.group(1)
                continue
            m = DROP.match(txt)
            if m:
                for name in re.findall(QNAME, m.group(1).split("CASCADE")[0].split("cascade")[0]):
                    ents.pop(name.lower(), None)
                    rels[:] = [r for r in rels if name.lower() not in (r["_from_table"].lower(), r["_to_table"].lower())]
    return {e["label"]: e for e in ents.values()}, rels


def _sql_part(e, ptxt, part, lines, f, rels):
    s = ptxt.strip()
    if not s:
        return
    word = re.match(IDQ, s)
    head = word.group(1).lower() if word else ""
    if head in NOT_COLUMN:
        pk = re.search(r"PRIMARY\s+KEY\s*\(([^)]*)\)", s, re.I)
        if pk:
            for c in pk.group(1).split(","):
                fd = e["_cols"].get(c.strip().strip('"`').lower())
                if fd:
                    fd["pk"] = True
        fk = re.search(r"FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+" + QNAME, s, re.I)
        if fk:
            col = fk.group(1).split(",")[0].strip().strip('"`')
            _sql_rel(e, col, fk.group(2), part, lines, f, rels)
        return
    if not word:
        return
    name = word.group(1)
    typ = re.match(IDQ + r"\s+([\w ]+?(?:\([^)]*\))?)(?=\s+(?:NOT|NULL|PRIMARY|REFERENCES|DEFAULT|UNIQUE|CHECK|CONSTRAINT|GENERATED|COLLATE)\b|\s*$)", s, re.I)
    fd = {"name": name, "type": (typ.group(2).strip() if typ else s.split()[1] if len(s.split()) > 1 else "")}
    if re.search(r"\bPRIMARY\s+KEY\b", s, re.I):
        fd["pk"] = True
    if re.search(r"\bNOT\s+NULL\b", s, re.I):
        fd["nullable"] = False
    e["fields"].append(fd)
    e["_cols"][name.lower()] = fd
    ref = REFS.search(s)
    if ref:
        _sql_rel(e, name, ref.group(1), part, lines, f, rels)


def _sql_rel(e, col, target, part, lines, f, rels):
    ln = _ref_line(part, lines)
    if not ln:
        return
    fd = e["_cols"].get(col.lower())
    if fd is not None:
        fd["_fk_table"] = target
    rels.append({"_from_table": e["label"], "_to_table": target, "card": "n-1", "label": col, "_col": col, "_mapped": False,
                 "evidence": _ev(f, ln, lines[ln - 1])})


def alembic(all_files, read_text):
    """op.create_table('name', sa.Column('id', ..., primary_key=True), sa.ForeignKeyConstraint / sa.ForeignKey('t.id'))"""
    ents, rels = {}, []
    for f in sorted(f for f in all_files if f.endswith(".py") and re.search(r"(?:^|/)(?:alembic|migrations)/versions/", f)):
        try:
            src = read_text(f)
            tree = ast.parse(src)
        except (OSError, SyntaxError):
            continue
        lines = src.splitlines()
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and _call_name(node) == "create_table" and node.args and _const(node.args[0])):
                continue
            table = _const(node.args[0])
            e = {"id": slug(table), "label": table, "table": table, "file": f, "lines": f"{node.lineno}-{node.end_lineno}",
                 "fields": [], "_key": table.lower(), "_cols": {}}
            for a in node.args[1:]:
                if _call_name(a) == "Column" and a.args and _const(a.args[0]):
                    col = _const(a.args[0])
                    fd = {"name": col, "type": ast.unparse(a.args[1]) if len(a.args) > 1 and hasattr(ast, "unparse") else ""}
                    for k in a.keywords:
                        if k.arg == "primary_key" and getattr(k.value, "value", False) is True:
                            fd["pk"] = True
                        if k.arg == "nullable" and getattr(k.value, "value", True) is False:
                            fd["nullable"] = False
                    for sub in a.args[1:]:
                        if _call_name(sub) == "ForeignKey" and sub.args and _const(sub.args[0]):
                            tgt = _const(sub.args[0]).split(".")[0]
                            fd["_fk_table"] = tgt
                            rels.append({"_from_table": table, "_to_table": tgt, "card": "n-1", "label": col, "_col": col,
                                         "_mapped": False, "evidence": _ev(f, sub.lineno, lines[sub.lineno - 1])})
                    e["fields"].append(fd)
                    e["_cols"][col.lower()] = fd
                elif _call_name(a) == "ForeignKeyConstraint" and len(a.args) >= 2:
                    cols = [_const(x) for x in getattr(a.args[0], "elts", [])]
                    refs = [_const(x) for x in getattr(a.args[1], "elts", [])]
                    if cols and refs and cols[0] and refs[0]:
                        tgt = refs[0].split(".")[0]
                        if cols[0].lower() in e["_cols"]:
                            e["_cols"][cols[0].lower()]["_fk_table"] = tgt
                        rels.append({"_from_table": table, "_to_table": tgt, "card": "n-1", "label": cols[0], "_col": cols[0],
                                     "_mapped": False, "evidence": _ev(f, a.lineno, lines[a.lineno - 1])})
            ents[table] = e
    return ents, rels


# ---------- putting it together ----------

def collect(files, text, all_files, read_text):
    """All entities and relations, ORM first. Returns (source label, {id: entity}, [relation])."""
    orm, orm_rels, source = {}, [], None
    for name, (ents, rels) in (("JPA entities", jpa(files, text)), ("Diesel schema", diesel(files, text)),
                               ("Prisma schema", prisma(all_files, read_text))):
        if ents:
            orm.update(ents)
            orm_rels += rels
            source = source or name
    pe, pr, pk = python_models(files, text)
    if pe:
        orm.update(pe)
        orm_rels += pr
        source = source or pk
    mig, mig_rels = migrations(all_files, read_text)
    ae, ar = alembic(all_files, read_text)
    if ae and not mig:
        mig, mig_rels = ae, ar
    if not orm and not mig:
        return None, {}, []
    if not orm:
        return "SQL migrations" if not ae or mig is not ae else "Alembic migrations", *_finish(mig, mig_rels)
    by_table = {e["_key"]: e for e in orm.values()}
    if mig:  # merge: foreign keys and NOT NULL from the migrations, onto the same columns
        mt = {e["_key"]: e for e in mig.values()}
        have = {(r.get("_from"), r.get("_to")) for r in orm_rels} | {(r.get("_to"), r.get("_from")) for r in orm_rels}
        for key, e in by_table.items():
            me = mt.get(key)
            if not me:
                continue
            for col, mfd in me["_cols"].items():
                fd = e["_cols"].get(col)
                if fd is None:
                    continue
                if mfd.get("nullable") is False and "nullable" not in fd and not fd.get("pk"):
                    fd["nullable"] = False
                if mfd.get("_fk_table") and not fd.get("_fk") and not fd.get("_fk_table"):
                    fd["_fk_table"] = mfd["_fk_table"]
        for r in mig_rels:
            a, b = by_table.get(r["_from_table"].lower()), by_table.get(r["_to_table"].lower())
            if a and b and (a["label"], b["label"]) not in have:
                orm_rels.append({**r, "_from": a["label"], "_to": b["label"]})
                have |= {(a["label"], b["label"]), (b["label"], a["label"])}
    return source, *_finish(orm, orm_rels)


def _finish(ents, rels):
    """Resolve relation ends and fks to entity ids; drop the inverse side of bidirectional relations."""
    by_label = {e["label"]: e for e in ents.values()}
    by_table = {e["_key"]: e for e in ents.values()}

    def find(label=None, table=None):
        if label and label in by_label:
            return by_label[label]
        if table:
            return by_table.get(table.lower())
        return None

    out = []
    for r in rels:
        a = find(r.get("_from"), r.get("_from_table"))
        b = find(r.get("_to"), r.get("_to_table"))
        if not a or not b:
            continue
        out.append({"from": a["id"], "to": b["id"], "card": r["card"], "label": r["label"], "evidence": r["evidence"],
                    "_mapped": r.get("_mapped", False)})
    owning = {frozenset((r["from"], r["to"])) for r in out if not r["_mapped"]}
    final, seen = [], set()
    for r in out:
        if r["_mapped"] and frozenset((r["from"], r["to"])) in owning:
            continue  # a foreign key (ManyToOne, ForeignKey, @relation(fields)) between the same pair already proves it
        key = (r["from"], r["to"], r["card"], r["label"])
        if key in seen:
            continue
        seen.add(key)
        final.append({k: v for k, v in r.items() if not k.startswith("_")})
    for e in ents.values():
        for fd in e["fields"]:
            tgt = find(fd.pop("_fk", None), fd.pop("_fk_table", None))
            if tgt:
                fd["fk"] = tgt["id"]
    clean = {}
    for e in ents.values():
        clean[e["id"]] = {k: v for k, v in e.items() if not k.startswith("_")}
    return clean, final


def erd_views(files, text, all_files, read_text, module_of=lambda f: "", module_label=lambda m: m, max_views=6):
    """[(view_id, view, module)] for the scaffold: one view when the data model is small, else one per
    module that owns entities (with the entities they relate to), at most MAX_ENTITIES each."""
    source, ents, rels = collect(files, text, all_files, read_text)
    if not ents:
        return []
    deg = {}
    for r in rels:
        deg[r["from"]] = deg.get(r["from"], 0) + 1
        deg[r["to"]] = deg.get(r["to"], 0) + 1
    if len(ents) <= MAX_ENTITIES:
        buckets = [("", list(ents))]
    else:
        by_mod = {}
        for eid, e in ents.items():
            by_mod.setdefault(module_of(e["file"]), []).append(eid)
        buckets = sorted(by_mod.items(), key=lambda kv: (-len(kv[1]), str(kv[0])))
        buckets = [b for b in buckets if len(b[1]) >= 2][:max_views]
    views = []
    for mod, members in buckets:
        chosen = sorted(members, key=lambda i: (-deg.get(i, 0), i))[:MAX_ENTITIES]
        near = [r["to"] if r["from"] in chosen else r["from"] for r in rels if (r["from"] in chosen) != (r["to"] in chosen)]
        for x in sorted(set(near), key=lambda i: (-deg.get(i, 0), i)):
            if len(chosen) >= MAX_ENTITIES:
                break
            chosen.append(x)
        keep = set(chosen)
        es = []
        for i in chosen:
            e = json.loads(json.dumps(ents[i]))
            for fd in e["fields"]:
                if fd.get("fk") and fd["fk"] not in keep:
                    fd.pop("fk")
            es.append(e)
        rs = [r for r in rels if r["from"] in keep and r["to"] in keep]
        vid = "erd" if not mod else "erd-" + slug(module_label(mod))
        title = "Data model" if not mod else f"Data: {module_label(mod)}"
        views.append((vid, {"type": "erd", "level": 3, "title": title[:40], "subtitle": f"{source}: {len(es)} entities, {len(rs)} relations",
                            "parent": "comp", "entities": es, "relations": rs}, mod))
    return views


# ---------- lifecycles ----------

SUFFIX = re.compile(r"(?:Status|State|Phase|Stage)$")


def _enums(files, text):
    """[(name, file, start, end, [(state, line)], lang)] for enums named *Status/*State/*Phase/*Stage."""
    out = []
    for f in files:
        ext = PurePosixPath(f).suffix
        lines = text[f]
        if ext in (".java", ".kt"):
            if not re.search(r"\benum\b", "\n".join(lines)):
                continue
            info = jvm.parse(lines, "kotlin" if ext == ".kt" else "java")
            for ty in info["types"]:
                if ty["kind"] == "enum" and SUFFIX.search(ty["name"]):
                    out.append((ty["name"], f, ty["start"], ty["end"], jvm.enum_constants(lines, info["masked"], ty), "jvm"))
        elif ext == ".rs":
            if "enum" not in "\n".join(lines):
                continue
            info = rust.parse(lines)
            dep = depths(info["masked"])
            for it in info["items"]:
                if it["kind"] == "enum" and SUFFIX.search(it["name"]):
                    bd = dep[it["line"] - 1][0]
                    states = []
                    for k in range(it["line"], it["end"]):
                        if dep[k][0] == bd + 1 and dep[k][1] == 0:
                            m = re.match(r"^\s*(?:#\[[^\]]*\]\s*)*([A-Z]\w*)\b", info["masked"][k])
                            if m:
                                states.append((m.group(1), k + 1))
                    out.append((it["name"], f, it["start"], it["end"], states, "rust"))
        elif ext == ".py":
            if "Enum" not in "\n".join(lines):
                continue
            try:
                tree = ast.parse("\n".join(lines))
            except SyntaxError:
                continue
            for node in tree.body:
                if isinstance(node, ast.ClassDef) and SUFFIX.search(node.name) and any("Enum" in ast.unparse(b) for b in node.bases):
                    states = [(t.id, st.lineno) for st in node.body if isinstance(st, ast.Assign)
                              for t in st.targets if isinstance(t, ast.Name) and not t.id.startswith("_")]
                    start = node.decorator_list[0].lineno if node.decorator_list else node.lineno
                    out.append((node.name, f, start, node.end_lineno, states, "py"))
        elif ext in (".ts", ".tsx"):
            for i, l in enumerate(lines, 1):
                m = re.match(r"^\s*(?:export\s+)?(?:const\s+)?enum\s+(\w+)\s*\{", l)
                if m and SUFFIX.search(m.group(1)):
                    end = next((k for k in range(i, len(lines) + 1) if "}" in lines[k - 1]), i)
                    body = lines[i - 1:end]
                    states = []
                    for k, bl in enumerate(body, i):
                        seg = bl.split("{", 1)[1] if k == i and "{" in bl else bl
                        for sm in re.finditer(r"(?:^|,)\s*([A-Za-z_]\w*)\s*(?:=|,|$|\})", seg.split("}")[0]):
                            states.append((sm.group(1), k))
                    out.append((m.group(1), f, i, end, states, "ts"))
                m = re.match(r"^\s*(?:export\s+)?type\s+(\w+)\s*=\s*((?:\s*\|?\s*['\"][^'\"]+['\"])+)\s*;?\s*$", l)
                if m and SUFFIX.search(m.group(1)):
                    states = [(s, i) for s in re.findall(r"['\"]([^'\"]+)['\"]", m.group(2))]
                    out.append((m.group(1), f, i, i, states, "ts"))
    return [e for e in out if len(e[4]) >= 2]


def _methods(f, lines, lang):
    """[(name, start, end)] of functions/methods in a file, for scoping guards and assignments."""
    if lang == "jvm":
        info = jvm.parse(lines, "kotlin" if f.endswith(".kt") else "java")
        return [m for t in info["types"] for m in t["methods"]] + list(info["funcs"])
    if lang == "rust":
        info = rust.parse(lines)
        return [m for it in info["items"] for m in it["members"]] + [(it["name"], it["start"], it["end"]) for it in info["items"] if it["kind"] == "fn"]
    if lang == "py":
        try:
            tree = ast.parse("\n".join(lines))
        except SyntaxError:
            return []
        return [(n.name, n.lineno, n.end_lineno) for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    return []


def lifecycle_views(files, text, limit=3):
    """[(view_id, view)] for up to `limit` status/state enums, most transitions first."""
    enums = _enums(files, text)
    if not enums:
        return []
    found = []
    by_lang = {}
    for f in files:
        ext = PurePosixPath(f).suffix
        lang = {".java": "jvm", ".kt": "jvm", ".rs": "rust", ".py": "py"}.get(ext)
        if lang:
            by_lang.setdefault(lang, []).append(f)
    method_cache = {}
    for name, ef, a, b, states, lang in enums:
        names = [s for s, _ in states]
        trans = []
        sep = "::" if lang == "rust" else "."
        ref = re.escape(name) + re.escape(sep) + r"(" + "|".join(re.escape(s) for s in names) + r")\b"
        selfref = r"(?:" + re.escape(name) + (r"|Self" if lang == "rust" else "") + r")" + re.escape(sep) + r"(" + "|".join(re.escape(s) for s in names) + r")\b"
        if lang == "jvm":
            assign = re.compile(r"(?:\bset\w*\(\s*(?:[\w.]+\.)?|\b\w+\s*=\s*(?:[\w.]+\.)?)" + ref + r"|\.copy\([^)]*\b\w+\s*=\s*(?:[\w.]+\.)?" + ref)
        elif lang == "rust":
            assign = re.compile(r"(?:\b[\w.]+\s*=\s*|\b\w+\s*:\s*)" + selfref)
        elif lang == "py":
            assign = re.compile(r"\b[\w.]+\s*=\s*" + ref)
        else:
            assign = None
        arm = re.compile(selfref + r"[^=]*=>\s*(?:Ok\(\s*|Some\(\s*)?" + selfref) if lang == "rust" else None
        if assign is not None:
            for f in by_lang.get(lang, []):
                lines = text[f]
                if name not in "\n".join(lines) and not (lang == "rust" and f == ef):
                    continue
                if f not in method_cache:
                    method_cache[f] = _methods(f, lines, lang)
                if lang == "py":
                    masked = [re.sub(r"#.*", "", l) for l in lines]
                    dep = [len(l) - len(l.lstrip()) if l.strip() else None for l in masked]
                else:
                    masked = mask(lines, "rust" if lang == "rust" else "kotlin" if f.endswith(".kt") else "java")
                    dep = [d for d, _ in depths(masked)]
                for mname, ma, mb in method_cache[f]:
                    for k in range(ma, mb + 1):
                        s = masked[k - 1]
                        if arm:
                            am = arm.search(s)
                            if am and am.group(1) != am.group(2):
                                trans.append((am.group(1), am.group(2), mname, f, k, _match_text(lines[k - 1], am.start(), am.end())))
                                continue
                        m = assign.search(s)
                        if not m:
                            continue
                        to = next(g for g in m.groups() if g)
                        for fr in _guard(masked, dep, ma, k, m.start(), name, sep, names, lang):
                            if fr != to:
                                trans.append((fr, to, mname, f, k, _match_text(lines[k - 1], m.start(), m.end())))
        found.append((name, ef, a, b, states, trans))
    found.sort(key=lambda x: (-len(x[5]), -len(x[4]), x[0]))
    views = []
    for name, ef, a, b, states, trans in found[:limit]:
        seen, ts = set(), []
        for fr, to, mname, f, k, mt in trans:
            key = (fr, to, mname)
            if key in seen:
                continue
            seen.add(key)
            ts.append({"from": slug(fr), "to": slug(to), "label": f"{mname}()"[:40], "evidence": {"file": f, "lines": str(k), "match": mt}})
        outgoing = {t["from"] for t in ts}
        incoming = {t["to"] for t in ts}
        sts = []
        for s, _ in states:
            st = {"id": slug(s), "label": s}
            sts.append(st)
        init = _initial(name, states, files, text, method_cache)
        for st in sts:
            if st["label"] == init:
                st["initial"] = True
            if len(ts) >= 2 and st["id"] in incoming and st["id"] not in outgoing:
                st["final"] = True
        views.append(("life-" + slug(name), {"type": "lifecycle", "level": 3, "title": name[:40],
                                             "subtitle": f"{len(sts)} states, {len(ts)} guarded transitions",
                                             "parent": "comp", "file": ef, "lines": f"{a}-{b}", "states": sts, "transitions": ts}))
    return views


def _match_text(line, s, e):
    t = line[s:e].strip()
    if t and line[e:e + 1] == ")" and t.count("(") > t.count(")"):
        t += ")"
    return t if t and t in line else line.strip()


def _uniq(xs):
    return list(dict.fromkeys(xs))


def _guard(masked, dep, ma, k, col, name, sep, names, lang):
    """From-states for an assignment at line k (column col): the nearest guard above it in the same
    method whose scope still holds at line k. Guards: a `case`/`when`/`match` branch, an `==` test that
    opens the block the assignment sits in, or an early exit (`!= X ... throw/return`, require/check)."""
    alts = "|".join(re.escape(s) for s in names)
    q = r"(?:" + re.escape(name) + (r"|Self" if lang == "rust" else "") + r")" + re.escape(sep) + r"(" + alts + r")\b"
    arrow = "=>" if lang == "rust" else "->"

    def d(t):
        return dep[t - 1] if dep[t - 1] is not None else 10 ** 6

    def holds(j, strict):
        """No line between j and k leaves the scope line j is in (strict: k is inside a block opened at j)."""
        base = d(j)
        for t in range(j + 1, k + 1):
            if dep[t - 1] is None:
                continue
            if d(t) < base or (strict and d(t) <= base):
                return False
        return True

    for j in range(k, ma - 1, -1):
        s = masked[j - 1][:col] if j == k else masked[j - 1]
        if not s.strip():
            continue
        # a branch: `case A, B ->` / `case A:` / `X.A, X.B ->` / `X::A | X::B =>` / python `case X.A:`
        cm = re.match(r"^\s*case\s+(.+?)\s*(?:->|:)", s)
        if cm and not re.search(r"==|!=", cm.group(1)):
            got = [p.strip().split(sep)[-1] for p in re.split(r"[,|]", cm.group(1))]
            got = [g for g in got if g in names]
            if got and holds(j, False):
                return _uniq(got)
            continue
        bm = re.match(r"^\s*((?:" + q + r"\s*(?:,|\|)?\s*)+)(?:\s*[({][^)}]*[)}])?\s*(?:if\b[^=]*)?" + re.escape(arrow), s)
        if bm:
            return _uniq(re.findall(q, bm.group(1))) if holds(j, False) else []
        if re.search(r"(?:==|===|\bis)\s*" + q + "|" + q + r"\s*(?:==|===)", s) and not re.search(r"!=|\bis\s+not\b|\|\|.*!", s):
            early = re.search(r"\b(?:require|check|assert|debug_assert|assert_eq)!?\s*\(", s)
            if early and holds(j, False) or holds(j, True) or j == k:
                return _uniq(re.findall(q, s))
            continue
        neq = r"(?:!=|!==|\bis\s+not)\s*" + q + "|" + q + r"\s*(?:!=|!==)"
        # `!= A` alone, or `!= A && != B` (every `&&` part is a `!=` test on the enum): allowed only from A (and B)
        if re.search(neq, s) and "||" not in s and ("&&" not in s or all(re.search(neq, part) for part in s.split("&&"))):
            tail = " ".join(masked[j - 1:min(j + 2, k)])
            if re.search(r"\b(?:throw|raise|return|panic!|bail!|Err\()", tail) and holds(j, False):
                return _uniq(re.findall(q, s))
    return []


CONSTRUCTORS = {"new", "default", "__init__", "create"}


def _initial(name, states, files, text, cache):
    """The state an enum field starts in: an assignment outside every method (a Java/Kotlin field or
    constructor-property default), or one inside a constructor (Rust `new`/`default`, Python `__init__`)."""
    labels = {s for s, _ in states}
    pat = re.compile(r"\w+\s*(?::\s*[\w.?<>]+\s*)?(?:=|:)\s*(?:[\w.]+\.)?" + re.escape(name) + r"(?:\.|::)(\w+)\b")
    for f in files:
        if f not in cache or name not in "\n".join(text[f]):
            continue
        ranges = cache[f]
        for i, l in enumerate(text[f], 1):
            m = pat.search(l)
            if not m or m.group(1) not in labels:
                continue
            inside = [n for n, a, b in ranges if a <= i <= b]
            if not inside or inside[-1] in CONSTRUCTORS:
                return m.group(1)
    return None


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__.strip())
    repo = Path(sys.argv[1]).resolve()
    r = subprocess.run(["git", "-C", str(repo), "ls-files"], capture_output=True, text=True)
    all_files = r.stdout.splitlines() if r.returncode == 0 and r.stdout else [
        p.relative_to(repo).as_posix() for p in repo.rglob("*") if _isfile(p) and ".git" not in p.parts]
    code = [f for f in all_files if PurePosixPath(f).suffix in (".java", ".kt", ".rs", ".py", ".ts", ".tsx") and "/test/" not in f]
    text = {f: (repo / f).read_text(encoding="utf-8", errors="replace").splitlines() for f in code}

    def read_text(f):
        return (repo / f).read_text(encoding="utf-8", errors="replace")

    print(json.dumps({"erd": [v for _, v, _ in erd_views(code, text, all_files, read_text)],
                      "lifecycle": [v for _, v in lifecycle_views(code, text)]}, indent=1))


if __name__ == "__main__":
    main()
