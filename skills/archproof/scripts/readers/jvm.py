"""Java and Kotlin: imports, type and member declarations with exact line ranges, entry points,
and a resolver that maps imports to repo files by package path.

Regex over masked text (see common.mask), so braces in strings, chars, comments and text
blocks don't count. No type resolution: a name is what the source spells.
"""
import re
from pathlib import PurePosixPath

from .common import annotated_start, depths, find_end, mask, strip_annotations

JAVA_MODS = r"(?:(?:public|protected|private|static|final|abstract|sealed|non-sealed|strictfp|synchronized|native|default|transient|volatile)\s+)*"
JAVA_TYPE = re.compile(r"^\s*" + JAVA_MODS + r"(class|interface|enum|record|@interface)\s+([A-Za-z_$][\w$]*)")
JAVA_METHOD = re.compile(r"^\s*" + JAVA_MODS + r"(?:<[^>]*>\s*)?[\w$.]+(?:\s*<.*>)?(?:\s*\[\])*\s+([a-zA-Z_$][\w$]*)\s*\(")
JAVA_FIELD = re.compile(r"^\s*((?:(?:public|protected|private|static|final|transient|volatile)\s+)*)([\w$.]+(?:\s*<.*>)?(?:\s*\[\])*)\s+([a-zA-Z_$][\w$]*)\s*(?:=|;)")

KT_MODS = r"(?:(?:public|private|protected|internal|open|abstract|sealed|final|inner|data|enum|value|annotation|inline|expect|actual|external|override|suspend|tailrec|operator|infix|const|lateinit)\s+)*"
KT_TYPE = re.compile(r"^\s*(" + KT_MODS + r")(class|interface|object|fun\s+interface)\s+`?([A-Za-z_]\w*)`?")
KT_COMPANION = re.compile(r"^\s*" + KT_MODS + r"companion\s+object(?:\s+([A-Za-z_]\w*))?")
KT_FUN = re.compile(r"^\s*" + KT_MODS + r"fun\s+(?:<[^>]*>\s*)?(?:[\w.<>?, ]+?\.)?(`[^`]+`|[A-Za-z_]\w*)\s*\(")
KT_PROP = re.compile(r"(?<![\w$])(?:val|var)\s+`?([A-Za-z_]\w*)`?\s*:\s*([\w.]+(?:<[^=]*?>)?\??)")

KEYWORDS = {"if", "for", "while", "switch", "catch", "synchronized", "return", "new", "throw", "else", "try", "do", "when"}

PACKAGE = re.compile(r"^\s*package\s+([\w.]+)")
IMPORT_JAVA = re.compile(r"^\s*import\s+(static\s+)?([\w$.]+(?:\.\*)?)\s*;")
IMPORT_KT = re.compile(r"^\s*import\s+([\w.`]+(?:\.\*)?)(?:\s+as\s+\w+)?\s*$")

ENTRY_ANN = re.compile(r"@(RestController|Controller|SpringBootApplication|GetMapping|PostMapping|PutMapping|DeleteMapping|PatchMapping|"
                       r"RequestMapping|SchemaMapping|QueryMapping|MutationMapping|SubscriptionMapping|BatchMapping|Scheduled|"
                       r"KafkaListener|SqsListener|RabbitListener|JmsListener|StreamListener|EventListener|MessageMapping)\b(?:\s*\(([^)]*)\)?)?")
KTOR_ROUTE = re.compile(r"^\s*(get|post|put|delete|patch|route|webSocket)\s*\(\s*\"([^\"]*)\"")
MAIN = re.compile(r"\b(?:public\s+static\s+void\s+main\s*\(|fun\s+main\s*\()")


def _lang(rel):
    return "kotlin" if rel.endswith((".kt", ".kts")) else "java"


def parse(lines, lang):
    """Everything the scaffold and entities.py need from one Java or Kotlin file.

    Returns {"package", "imports": [(target, line, text)], "types": [type], "funcs": [func], "masked"}
    where a type is {"kind", "name", "start", "line", "end", "bd", "pd", "parent", "anns": [(line, name, args)],
    "methods": [(name, start, end)], "fields": [field], "mods"} and a field is
    {"name", "type", "line", "anns": [(line, name, args)], "ctor": bool}. Lines are 1-based.
    """
    masked = mask(lines, lang)
    dep = depths(masked)
    info = {"package": "", "imports": [], "types": [], "funcs": [], "masked": masked}
    stack = []
    for i, s in enumerate(masked):
        while stack and i + 1 > stack[-1]["end"]:
            stack.pop()
        bd, pd = dep[i]
        if not stack and bd == 0:
            m = PACKAGE.match(s)
            if m and not info["package"]:
                info["package"] = m.group(1)
                continue
            m = (IMPORT_JAVA if lang == "java" else IMPORT_KT).match(s)
            if m:
                target = (m.group(2) if lang == "java" else m.group(1)).replace("`", "")
                info["imports"].append((target, i + 1, lines[i].strip()))
                continue
        s2 = strip_annotations(s)
        if not s2.strip():
            continue
        top = stack[-1] if stack else None
        in_body = top is None and bd == 0 and pd == 0 or top is not None and bd == top["bd"] + 1 and pd == top["pd"]
        if not in_body:
            if top is not None and lang == "kotlin" and bd == top["bd"] and pd > top["pd"] and i + 1 <= top["body"]:
                _kt_props(lines, masked, i, top, ctor=True)
            continue
        t = _type_at(s2, lang)
        if t:
            kind, name, mods = t
            start = annotated_start(masked, i)
            end = find_end(masked, i, lang)
            body = _body_line(masked, i, end)
            ty = {"kind": kind, "name": name, "start": start + 1, "line": i + 1, "end": end, "bd": bd, "pd": pd,
                  "parent": top["name"] if top else None, "anns": anns_of(lines, masked, start, i), "methods": [],
                  "fields": [], "mods": mods, "body": body}
            info["types"].append(ty)
            stack.append(ty)
            if lang == "kotlin":
                _kt_props(lines, masked, i, ty, ctor=True, first=True)
            continue
        fm = (JAVA_METHOD if lang == "java" else KT_FUN).match(s2)
        ctor = lang == "java" and top is not None and re.match(r"^\s*(?:(?:public|protected|private)\s+)?" + re.escape(top["name"]) + r"\s*\(", s2)
        if (fm and fm.group(1) not in KEYWORDS) or ctor:
            name = top["name"] if ctor and not fm else fm.group(1).strip("`")
            start = annotated_start(masked, i)
            end = find_end(masked, i, lang)
            if top is None:
                info["funcs"].append((name, start + 1, end))
            elif not ctor:
                top["methods"].append((name, start + 1, end))
            continue
        if top is None:
            continue
        if lang == "java":
            fm = JAVA_FIELD.match(s2)
            if fm and "static" not in fm.group(1):
                a = annotated_start(masked, i)
                top["fields"].append({"name": fm.group(3), "type": re.sub(r"\s+", "", fm.group(2)), "line": i + 1,
                                      "anns": anns_of(lines, masked, a, i), "ctor": False})
        else:
            _kt_props(lines, masked, i, top, ctor=False)
    return info


def _type_at(s2, lang):
    if lang == "java":
        m = JAVA_TYPE.match(s2)
        if m:
            return {"@interface": "annotation"}.get(m.group(1), m.group(1)), m.group(2), ""
        return None
    m = KT_COMPANION.match(s2)
    if m:
        return "object", m.group(1) or "Companion", "companion"
    m = KT_TYPE.match(s2)
    if m:
        mods = m.group(1)
        kind = m.group(2)
        if "enum" in mods.split():
            kind = "enum"
        elif "annotation" in mods.split():
            kind = "annotation"
        elif kind.startswith("fun"):
            kind = "interface"
        return kind, m.group(3), mods
    return None


def _body_line(masked, i, end):
    """1-based line holding the `{` that opens a declaration's body (end+1 if it has none)."""
    p = 0
    for k in range(i, end):
        for ch in masked[k]:
            if ch in "([":
                p += 1
            elif ch in ")]":
                p -= 1
            elif ch == "{" and p <= 0:
                return k + 1
    return end + 1


ANN = re.compile(r"@([\w.]+)(\s*\()?")


def anns_of(lines, masked, a, b, col_from=0, col_to=None):
    """Annotations on lines a..b (0-based, inclusive) as [(1-based line, simple name, raw args)]."""
    out = []
    for k in range(a, b + 1):
        seg_m = masked[k]
        lo = col_from if k == b and col_to is not None else 0
        hi = col_to if (k == b and col_to is not None) else len(seg_m)
        for m in ANN.finditer(seg_m, lo, hi):
            if seg_m[m.start():].startswith("@interface"):
                continue
            args = ""
            if m.group(2):
                args = _paren_text(lines, k, m.end() - 1)
            out.append((k + 1, m.group(1).split(".")[-1], args))
    return out


def _paren_text(lines, k, col):
    """Original text inside the parentheses opening at lines[k][col] (may span lines)."""
    depth, buf = 0, []
    for i in range(k, min(k + 30, len(lines))):
        line = lines[i]
        for j in range(col if i == k else 0, len(line)):
            ch = line[j]
            if ch == "(":
                depth += 1
                if depth == 1:
                    continue
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return "".join(buf)
            buf.append(ch)
        buf.append(" ")
    return "".join(buf)


def _kt_props(lines, masked, i, ty, ctor, first=False):
    s = masked[i]
    lo = 0
    if first:  # the declaration line: only what follows the opening parenthesis of the primary constructor
        p = s.find("(", s.find(ty["name"]))
        if p < 0:
            return
        lo = p
    if ctor and i + 1 == ty["body"]:
        s = s[: s.find("{")]
    cut = lo
    for m in KT_PROP.finditer(s, lo):
        anns = anns_of(lines, masked, i, i, col_from=cut, col_to=m.start())
        if cut == lo and not first:  # first property on its line: annotations stacked on the lines above count too
            a = annotated_start(masked, i)
            if a < i:
                anns = anns_of(lines, masked, a, i - 1) + anns
        ty["fields"].append({"name": m.group(1), "type": m.group(2).strip(), "line": i + 1, "anns": anns, "ctor": ctor})
        cut = m.end()


def enum_constants(lines, masked, ty):
    """[(name, 1-based line)] of an enum's constants, from the opening brace to the first `;` or the closing brace."""
    b = ty["body"]
    if b > ty["end"]:
        return []
    out = []
    li = b - 1
    col = masked[li].find("{", masked[li].find(ty["name"]) if li == ty["line"] - 1 else 0) + 1
    depth_b = depth_p = 0
    token, tok_line = "", None
    for k in range(li, ty["end"]):
        line = masked[k]
        for j in range(col if k == li else 0, len(line)):
            ch = line[j]
            if ch in "([":
                depth_p += 1
            elif ch in ")]":
                depth_p -= 1
            elif ch == "{":
                depth_b += 1
            elif ch == "}":
                if depth_b == 0:
                    _enum_tok(token, tok_line, out)
                    return out
                depth_b -= 1
            elif depth_b == 0 and depth_p == 0:
                if ch in ",;":
                    _enum_tok(token, tok_line, out)
                    token, tok_line = "", None
                    if ch == ";":
                        return out
                else:
                    if not token.strip() and ch.strip():
                        tok_line = k + 1
                    token += ch
        token += " "
    return out


def _enum_tok(token, line, out):
    t = strip_annotations(token).strip()
    m = re.match(r"([A-Za-z_]\w*)", t)
    if m and line:
        out.append((m.group(1), line))


# ---------- scaffold interface ----------

def read(repo, rel, lines):
    """(imports, defs) in the scaffold's shape: imports [(target, line, text)], defs [(kind, name, start, end, members)]."""
    info = parse(lines, _lang(rel))
    defs = []
    for t in info["types"]:
        if t["parent"] is None:
            defs.append(("class", t["name"], t["start"], t["end"], list(t["methods"])))
    for name, a, b in info["funcs"]:
        defs.append(("function", name, a, b, []))
    return info["imports"], defs


def entries(rel, lines):
    """Entry points: [(line, label, text)] for Spring mappings/listeners/schedules, Ktor routes and main()."""
    lang = _lang(rel)
    masked = mask(lines, lang)
    out = []
    for i, s in enumerate(masked):
        for m in ENTRY_ANN.finditer(s):
            arg = ""
            if m.group(2) is not None:
                raw = _paren_text(lines, i, s.index("(", m.start()))
                q = re.search(r'"([^"]*)"', raw)
                arg = q.group(1) if q else ""
            out.append((i + 1, ("@" + m.group(1) + (" " + arg if arg else ""))[:40], lines[i].strip()))
        if MAIN.search(s):
            out.append((i + 1, "main()", lines[i].strip()))
        if lang == "kotlin":
            m = KTOR_ROUTE.match(s)
            if m and '"' in s:
                q = re.search(r'"([^"]*)"', lines[i])
                out.append((i + 1, (m.group(1).upper() + " " + (q.group(1) if q else ""))[:40], lines[i].strip()))
            if re.search(r"\b(?:routing|embeddedServer)\s*[({]", s):
                out.append((i + 1, "Ktor " + ("routing" if "routing" in s else "server"), lines[i].strip()))
    return out


# ---------- resolver ----------

JDK = ("java.", "javax.annotation.processing", "kotlin.", "sun.", "jdk.")
TLDS = {"org", "com", "io", "net", "dev", "me", "co", "app", "ai", "uk", "de"}


def index(files, text):
    """FQN -> file for every top-level type (and Kotlin top-level fun) in the repo, and package -> files."""
    fq, pkgs = {}, {}
    for f in files:
        if not f.endswith((".java", ".kt", ".kts")):
            continue
        lang = _lang(f)
        info = parse(text[f], lang)
        pkg = info["package"]
        pkgs.setdefault(pkg, []).append(f)
        names = {PurePosixPath(f).stem}
        names.update(t["name"] for t in info["types"] if t["parent"] is None)
        names.update(n for n, _, _ in info["funcs"])
        for n in names:
            fq.setdefault(f"{pkg}.{n}" if pkg else n, f)
    return fq, pkgs


TWO_PART = {"jakarta", "javax", "android", "androidx", "kotlinx"}


def lib_name(target):
    """The library an unresolved import belongs to: its group, e.g. org.springframework.kafka,
    jakarta.persistence, lombok. Stops before the first capitalised segment (a class name)."""
    parts = target.replace(".*", "").split(".")
    n = 3 if parts[0] in TLDS else 2 if parts[0] in TWO_PART else 1
    out = []
    for p in parts[:n]:
        if out and p[:1].isupper():
            break
        out.append(p)
    return ".".join(out)


def make_resolver(files, text):
    fq, pkgs = index(files, text)
    roots = {".".join(p.split(".")[:3]) for p in pkgs if p}

    def resolve(src, target):
        t = target[:-2] if target.endswith(".*") else target
        if target.endswith(".*") and t in pkgs:
            return "file", pkgs[t][0]
        parts = t.split(".")
        for k in range(len(parts), 1, -1):
            hit = fq.get(".".join(parts[:k]))
            if hit:
                return "file", hit
        if t.startswith(JDK) or any(t == r or t.startswith(r + ".") for r in roots):
            return None, None
        return "lib", lib_name(t)

    resolve.fq, resolve.pkgs = fq, pkgs
    return resolve


def same_package_refs(files, text, pkgs):
    """Evidence for same-package use without an import: {(src_file, dst_file): (line, text)}.
    Cheap: a whole-word mention of another file's class name, outside comments and strings."""
    out = {}
    for pkg, members in pkgs.items():
        if len(members) < 2 or len(members) > 80:
            continue
        names = {PurePosixPath(f).stem: f for f in members}
        pat = re.compile(r"(?<![\w$.])(" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")(?![\w$])")
        for f in members:
            masked = mask(text[f], _lang(f))
            for i, s in enumerate(masked):
                if s.lstrip().startswith(("package", "import")):
                    continue
                for m in pat.finditer(s):
                    dst = names[m.group(1)]
                    if dst != f:
                        out.setdefault((f, dst), (i + 1, text[f][i].strip()))
    return out
