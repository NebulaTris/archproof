"""Shared pieces for the brace-language readers (Java, Kotlin, Rust, Go).

The readers are regex-based, so they first *mask* a file: every comment and the inside of
every string, char, text block and raw string is replaced by spaces, keeping each line's
length. Braces, parentheses and keywords then only count when they are real code, and
column positions still point at the original text (which is what evidence `match` uses).
"""
import re

IDENT = r"[A-Za-z_$][\w$]*"


def mask(lines, lang):
    """Return a copy of `lines` with comments and string/char contents blanked.

    lang: "java", "kotlin", "rust" or "go". Handles // and /* */ comments (nested in Rust and
    Kotlin), "..." strings with escapes, Java text blocks and Kotlin raw strings (\"\"\"...\"\"\"),
    Rust raw strings (r"..", r#".."#), Go raw strings (`...`) and char literals; a Rust
    lifetime ('a) is left alone. String delimiters are kept so `"` still marks where a string was.
    """
    nested = lang in ("rust", "kotlin")
    out = []
    state = None  # None | "block" | "str" | "triple" | "raw" (rust, with hashes) | "bt" (go backtick)
    depth = 0  # block-comment nesting
    hashes = 0
    for line in lines:
        buf = list(line)
        i, n = 0, len(line)
        while i < n:
            c = line[i]
            if state == "block":
                if nested and line.startswith("/*", i):
                    depth += 1
                    buf[i] = buf[i + 1] = " "
                    i += 2
                    continue
                if line.startswith("*/", i):
                    depth -= 1
                    buf[i] = buf[i + 1] = " "
                    i += 2
                    if depth == 0:
                        state = None
                    continue
                buf[i] = " "
                i += 1
                continue
            if state == "str":
                if c == "\\":
                    buf[i] = " "
                    if i + 1 < n:
                        buf[i + 1] = " "
                    i += 2
                    continue
                if c == '"':
                    state = None
                    i += 1
                    continue
                buf[i] = " "
                i += 1
                continue
            if state == "triple":
                if line.startswith('"""', i):
                    # Kotlin allows extra quotes before the closing triple: """a"""" -> consume trailing quotes
                    j = i + 3
                    while j < n and line[j] == '"':
                        j += 1
                    state = None
                    i = j
                    continue
                if c == "\\" and lang == "java":
                    buf[i] = " "
                    if i + 1 < n:
                        buf[i + 1] = " "
                    i += 2
                    continue
                buf[i] = " "
                i += 1
                continue
            if state == "raw":
                if c == '"' and line[i + 1:i + 1 + hashes] == "#" * hashes:
                    state = None
                    i += 1 + hashes
                    continue
                buf[i] = " "
                i += 1
                continue
            if state == "bt":
                if c == "`":
                    state = None
                    i += 1
                    continue
                buf[i] = " "
                i += 1
                continue
            # code
            if line.startswith("//", i):
                for k in range(i, n):
                    buf[k] = " "
                break
            if line.startswith("/*", i):
                state, depth = "block", 1
                buf[i] = buf[i + 1] = " "
                i += 2
                continue
            if lang == "rust" and c in "rb" and (i == 0 or not (line[i - 1].isalnum() or line[i - 1] == "_")):
                m = re.match(r'b?r(#*)"', line[i:])
                if m:
                    hashes = len(m.group(1))
                    state = "raw"
                    i += m.end()
                    continue
            if c == '"':
                if lang in ("java", "kotlin") and line.startswith('"""', i):
                    state = "triple"
                    i += 3
                    continue
                state = "str"
                i += 1
                continue
            if c == "`" and lang == "go":
                state = "bt"
                i += 1
                continue
            if c == "'":
                if i + 1 < n and line[i + 1] == "\\":
                    j = line.find("'", i + 2)
                    if j > 0:
                        for k in range(i + 1, j):
                            buf[k] = " "
                        i = j + 1
                        continue
                if i + 2 < n and line[i + 2] == "'":
                    buf[i + 1] = " "
                    i += 3
                    continue
                i += 1  # a Rust lifetime or label
                continue
            i += 1
        out.append("".join(buf))
    return out


def depths(masked):
    """(brace depth, paren depth) at the start of each line, 0-based list."""
    res, b, p = [], 0, 0
    for line in masked:
        res.append((b, p))
        for ch in line:
            if ch == "{":
                b += 1
            elif ch == "}":
                b -= 1
            elif ch in "([":
                p += 1
            elif ch in ")]":
                p -= 1
    return res


def close_brace(masked, li, col):
    """1-based line of the brace that closes the `{` at masked[li][col]."""
    depth = 0
    for i in range(li, len(masked)):
        line = masked[i]
        for j in range(col if i == li else 0, len(line)):
            ch = line[j]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i + 1
    return len(masked)


CONTINUES = re.compile(r"^\s*(?:[{:.,)=]|\?\.|->|where\b|&&|\|\||\+|-(?!-)|\*|/(?![/*])|\?:|throws\b|extends\b|implements\b)")


def find_end(masked, li, lang, col=0):
    """1-based last line of the declaration starting at 0-based line `li`.

    The body is the first `{` outside parentheses; a `;` before it ends the declaration
    (an abstract method, `struct Unit;`). Kotlin declarations may have no body at all
    (`data class P(val x: Int)`, `fun f() = x + 1`): they end at the first line, outside
    parentheses, that the next line does not continue.
    """
    p = 0
    n = len(masked)
    for i in range(li, n):
        line = masked[i]
        for j in range(col if i == li else 0, len(line)):
            ch = line[j]
            if ch in "([":
                p += 1
            elif ch in ")]":
                p -= 1
            elif ch == "{" and p <= 0:
                return close_brace(masked, i, j)
            elif ch == ";" and p <= 0:
                return i + 1
        if lang == "kotlin" and p <= 0:
            nxt = next((k for k in range(i + 1, n) if masked[k].strip()), None)
            if nxt is None:
                return i + 1
            ends_open = re.search(r"(?:[=(,.:+\-*/]|->|&&|\|\|)\s*$", line)
            if not ends_open and not CONTINUES.match(masked[nxt]):
                return i + 1
    return li + 1


def annotated_start(masked, li, attr="@"):
    """0-based first line of the annotations (Java/Kotlin `@...`) or attributes (Rust `#[...]`)
    stacked directly above line `li`, multi-line ones included. Blank lines and comments stop it
    (comments are blank once masked, so a Javadoc above the annotations is not included)."""
    start = li
    k = li - 1
    while k >= 0:
        s = masked[k].strip()
        if not s:
            break
        if s.startswith(attr):
            start = k
            k -= 1
            continue
        # the tail of a multi-line annotation: walk up to its first line and check the parens balance
        j = k
        while j >= 0 and masked[j].strip() and not masked[j].strip().startswith(attr):
            j -= 1
        if j < 0 or not masked[j].strip():
            break
        bal, ok = 0, True
        for t in range(j, k + 1):
            for ch in masked[t]:
                if ch in "([":
                    bal += 1
                elif ch in ")]":
                    bal -= 1
            if t < k and bal <= 0:
                ok = False
                break
        if ok and bal == 0:
            start = j
            k = j - 1
            continue
        break
    return start


def strip_annotations(s):
    """Drop leading `@Foo` / `@Foo(...)` annotations from a masked line, for matching a declaration after them."""
    while True:
        m = re.match(r"\s*@[\w.]+", s)
        if not m or s.lstrip().startswith("@interface"):
            return s
        rest = s[m.end():]
        if rest.lstrip().startswith("("):
            p, k = 0, 0
            for k, ch in enumerate(rest):
                if ch == "(":
                    p += 1
                elif ch == ")":
                    p -= 1
                    if p == 0:
                        break
            if p:
                return ""  # an annotation that continues on the next line: no declaration here
            rest = rest[k + 1:]
        s = rest


def word_line(lines, a, b, word):
    """First 1-based line in a..b (inclusive) that contains `word` as a whole word, else None."""
    pat = re.compile(r"(?<![\w$])" + re.escape(word) + r"(?![\w$])")
    for i in range(a, min(b, len(lines)) + 1):
        if pat.search(lines[i - 1]):
            return i
    return None
