"""The Java, Kotlin, Rust and Go readers on small inline snippets that trip naive brace counting."""
import textwrap

import pytest

from aputil import SCRIPTS  # noqa: F401  (puts the scripts folder on sys.path)
from readers import go, jvm, rust  # noqa: E402
from readers.common import mask  # noqa: E402


def lines(src):
    return textwrap.dedent(src).strip("\n").splitlines()


def defs(module, rel, src):
    return module.read(None, rel, lines(src))[1]


def imports(module, rel, src):
    return module.read(None, rel, lines(src))[0]


# ---------- mask ----------

@pytest.mark.parametrize("lang", ["java", "kotlin", "rust", "go"])
def test_mask_keeps_line_count_and_lengths(lang):
    src = ['x = "a { b }"; // }', "/* { */ y = 1;", "z = '}';"]
    out = mask(src, lang)
    assert len(out) == len(src) and [len(a) for a in out] == [len(b) for b in src]
    assert all("{" not in l and "}" not in l for l in out)


def test_mask_nested_block_comments_rust_and_kotlin_only():
    src = ["/* a /* b */ still comment { */ x {"]
    assert mask(src, "rust")[0].strip() == "x {"
    assert mask(src, "kotlin")[0].strip() == "x {"
    # Java and Go block comments do not nest: the first */ ends it
    assert "{" in mask(src, "java")[0].split("x")[0]


# ---------- Java ----------

JAVA = """
    package com.x;

    import com.x.b.B;
    import static com.x.c.C.helper;

    @Service
    @Transactional(
        readOnly = true,
        timeout = 5)
    public class A {
        private static final String S = "}{ not a brace";
        private static final String Q = "a \\" } b";
        private static final String T = \"\"\"
            text block with } and { and "quotes"
            \"\"\";
        private final char c = '}';
        private final char d = '{';
        // a comment with }
        /* block { */
        public void run() {
            if (true) { System.out.println("}"); }
        }

        @GetMapping(
            value = "/x/{id}",
            produces = "application/json")
        public <T> java.util.List<T> get(@PathVariable("id") Long id) {
            return null;
        }
    }
"""


def test_java_braces_in_strings_text_blocks_and_chars():
    (kind, name, a, b, members), = defs(jvm, "src/main/java/com/x/A.java", JAVA)
    src = lines(JAVA)
    assert (kind, name) == ("class", "A")
    assert src[a - 1].strip() == "@Service" and b == len(src)
    m = dict((n, (s, e)) for n, s, e in members)
    assert set(m) == {"run", "get"}
    assert src[m["run"][0] - 1].strip().startswith("public void run()") and src[m["run"][1] - 1].strip() == "}"
    # a multi-line annotation is part of the method's range
    assert src[m["get"][0] - 1].strip() == "@GetMapping(" and src[m["get"][1] - 1].strip() == "}"


def test_java_imports_with_line_numbers():
    imps = imports(jvm, "src/main/java/com/x/A.java", JAVA)
    targets = {t: ln for t, ln, _ in imps}
    assert targets["com.x.b.B"] == 3
    assert any(t.startswith("com.x.c.C") for t in targets)
    src = lines(JAVA)
    for _, ln, text in imps:
        assert src[ln - 1].strip() == text


def test_java_record_and_enum_ranges():
    src = """
        public enum Color {
            RED("{"),
            GREEN("}");

            Color(String s) { }
        }
    """
    (kind, name, a, b, _), = defs(jvm, "a/Color.java", src)
    assert (name, a, b) == ("Color", 1, 6)


# ---------- Kotlin ----------

KOTLIN = """
    package com.x

    import com.x.b.B

    @Entity
    @Table(
        name = "k"
    )
    class K(private val b: B) {
        val raw = \"\"\"
            raw } string { ${'$'}{b} "quoted"
        \"\"\"
        /* outer /* nested } */ still comment { */
        fun go(): String {
            return "}" + "${b.name}" + "${listOf(1).map { it + 1 }}"
        }

        fun short() = 1
    }

    fun top() = 1
"""


def test_kotlin_raw_strings_nested_comments_and_annotations():
    ds = defs(jvm, "src/main/kotlin/com/x/K.kt", KOTLIN)
    src = lines(KOTLIN)
    by = {d[1]: d for d in ds}
    _, _, a, b, members = by["K"]
    assert src[a - 1].strip() == "@Entity" and src[b - 1].strip() == "}" and b == len(src) - 2
    m = {n: (s, e) for n, s, e in members}
    assert src[m["go"][0] - 1].strip().startswith("fun go()") and src[m["go"][1] - 1].strip() == "}"
    assert m["short"][0] == m["short"][1]
    assert by["top"][0] == "function" and by["top"][2] == by["top"][3] == len(src)


def test_kotlin_imports():
    imps = imports(jvm, "src/main/kotlin/com/x/K.kt", KOTLIN)
    assert [(t, ln) for t, ln, _ in imps] == [("com.x.b.B", 3)]


@pytest.mark.parametrize("template", [
    '"v=${if (ok) "yes" else "no"}"',
    '"v=${map["k"]}"',
    '"${listOf(1).map { it + 1 }}"',
])
def test_kotlin_string_templates(template):
    src = f"""
        class K {{
            fun a(ok: Boolean): String {{
                return {template}
            }}
            fun b() = 2
        }}
    """
    (_, _, _, _, members), = defs(jvm, "a/K.kt", src)
    assert dict((n, (s, e)) for n, s, e in members)["a"] == (2, 4)


@pytest.mark.xfail(strict=True, reason="readers/common.py mask(): a string inside a Kotlin ${...} template is "
                                       "treated as the end of the outer string, so a brace in it counts as code")
def test_kotlin_string_template_with_braces_in_nested_string():
    src = """
        class K {
            fun a(x: Int): String {
                return "v=${ if (x > 0) "}" else "{" }"
            }
            fun b() = 2
        }
    """
    (_, _, _, _, members), = defs(jvm, "a/K.kt", src)
    assert dict((n, (s, e)) for n, s, e in members)["a"] == (2, 4)


# ---------- Rust ----------

RUST = """
    use crate::store::Store;
    use super::error::{Error, Result};

    /* outer /* nested } */ still { */
    #[derive(
        Debug,
        Clone,
    )]
    pub struct Job {
        name: String,
    }

    impl Job {
        pub fn new() -> Self {
            let s = r#"raw } " string {"#;
            let t = r##"has "# and } inside"##;
            let b = b"}";
            let c = '}';
            let q = '"';
            let l: &'static str = "}";
            Job { name: s.to_string() }
        }
    }

    pub fn free<'a>(x: &'a str) -> &'a str {
        x
    }
"""


def test_rust_raw_strings_lifetimes_nested_comments_and_attributes():
    ds = defs(rust, "src/lib.rs", RUST)
    src = lines(RUST)
    by = {d[1]: d for d in ds}
    assert set(by) == {"Job", "impl Job", "free"}
    _, _, a, b, _ = by["Job"]
    assert src[a - 1].strip() == "#[derive(" and src[b - 1].strip() == "}"
    _, _, a, b, members = by["impl Job"]
    assert src[a - 1].strip() == "impl Job {" and src[b - 1].strip() == "}"
    (name, s, e), = members
    assert name == "new" and src[s - 1].strip().startswith("pub fn new()") and src[e - 1].strip() == "}"
    _, _, a, b, _ = by["free"]
    assert (a, b) == (len(src) - 2, len(src))


def test_rust_use_imports():
    targets = [(t, ln) for t, ln, _ in imports(rust, "src/lib.rs", RUST)]
    assert ("crate::store::Store", 1) in targets
    assert any(t.startswith("super::error") and ln == 2 for t, ln in targets)


# ---------- Go ----------

GO = """
    package main

    import (
    	"fmt"
    	// "commented/out"
    	store "example.com/x/store"
    )

    import "os"

    type Server struct {
    	name string // }
    }

    func (s *Server) Run() {
    	msg := `raw } { string
    } on a second line {`
    	r := '}'
    	fmt.Println("}", msg, r)
    }

    func main() {
    	store.Open()
    	os.Exit(0)
    }
"""


def test_go_raw_strings_runes_and_receivers():
    ds = defs(go, "main.go", GO)
    src = lines(GO)
    by = {d[1]: d for d in ds}
    assert set(by) == {"Server", "Server.Run", "main"}
    assert by["Server"][0] == "class"
    for name in by:
        _, _, a, b, _ = by[name]
        assert src[b - 1].strip() == "}", name
    _, _, a, b, _ = by["Server.Run"]
    assert src[a - 1].startswith("func (s *Server) Run()") and src[b - 2].strip() == 'fmt.Println("}", msg, r)'


def test_go_import_block_skips_comments():
    targets = [(t, ln) for t, ln, _ in imports(go, "main.go", GO)]
    assert targets == [("fmt", 4), ("example.com/x/store", 6), ("os", 9)]
