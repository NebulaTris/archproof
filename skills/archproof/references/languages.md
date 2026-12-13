# Languages the scaffold reads

`scripts/scaffold.py` picks a reader per file extension (`scripts/readers/`). Each reader returns the
same three things: **imports** with their exact line and text (ready to be edge `evidence`), **definitions**
with 1-based inclusive line ranges, and a **resolver** that maps an import to a repo file or a library.
`scripts/entities.py` reads data models and state enums on top of the same readers.

| Extension | Reader | How |
|---|---|---|
| `.py` | `readers/python.py` | Python's `ast` |
| `.js .jsx .ts .tsx .mjs .cjs` | `readers/javascript.py` | regex |
| `.go` | `readers/go.py` | regex over masked text |
| `.java .kt` | `readers/jvm.py` | regex over masked text |
| `.rs` | `readers/rust.py` | regex over masked text |

**Masked text** (`readers/common.py`): before any regex runs, comments and the inside of strings, chars,
Java text blocks, Kotlin raw strings, Rust raw strings (`r#"…"#`) and Go raw strings are blanked out,
keeping every line's length. Braces in a SQL string or a `'{'` char therefore never end a block, and
Rust lifetimes (`'a`) are left alone. Evidence `match` text is always copied from the original line.

## What each reader finds

**Java and Kotlin**
- Imports: `import a.b.C;`, `import static …`, wildcard `a.b.*`, Kotlin `import a.b.C as D`.
- Definitions: classes, interfaces, enums, records, `@interface`, Kotlin `object`, `companion object`,
  `data`/`sealed`/`enum class`, `fun interface`; methods and constructors inside them; Kotlin top-level
  `fun` (extension functions too). A range starts at the first annotation stacked above the declaration
  (multi-line annotations included) and ends at its closing brace, or at the `;`/last line for bodiless
  declarations (`data class P(val x: Int)`, `fun f() = …`).
- Resolver: an index of `package` + top-level type (and Kotlin top-level function) names to files, so
  `import com.acme.order.Order` finds `src/main/java/com/acme/order/Order.java` in any source root and
  any Maven/Gradle module. Imports under the repo's own package roots that match no file (generated
  code) are dropped; the JDK and `kotlin.*` are ignored; anything else is a library named by its group
  (`org.springframework.kafka`, `jakarta.persistence`, `lombok`).
- Same-package use: classes in one package use each other without imports. When a package is split
  over two boxes, a whole-word mention of the other file's class becomes the edge's evidence. Level 3
  class maps get `uses` edges the same way.
- Modules: by package below the common base package (`com.acme.shop.order` → `order/`), prefixed by the
  Maven/Gradle module when there are several.
- Entry points: `@RestController`, `@Controller`, `@SpringBootApplication`, `@*Mapping` (including
  `@SchemaMapping`, `@QueryMapping`, `@MutationMapping`, `@BatchMapping`), `@Scheduled`,
  `@KafkaListener`, `@SqsListener`, `@RabbitListener`, `@JmsListener`, `@EventListener`, `main()`,
  Ktor `routing {}` / `get("/x")` / `embeddedServer`. They are listed in the module's TODO summary.
- Services: AWS SDK v1/v2 (`software.amazon.awssdk.services.<svc>`, `com.amazonaws.services.<svc>`),
  Spring Cloud AWS (`io.awspring.cloud.<svc>`), Kafka, Redis, PostgreSQL, MySQL, MongoDB, RabbitMQ,
  Elasticsearch, Google Cloud and Azure clients, each with its import line as evidence.

**Rust**
- Imports: `use` trees (`use crate::{a::B, c::{D, E as F}};` expands to one import per leaf, with the
  leaf's own line), `mod x;` declarations, and `crate::`/`super::`/`self::` paths used in code without a `use`.
- Definitions: `fn`, `struct`, `enum`, `trait`, `impl` (named `impl Trait for Type` / `impl Type`, with
  its `fn`s as members), `union`, `macro_rules!`. Ranges start at the first `#[…]` attribute. Items in
  `#[cfg(test)]` / `mod tests` are skipped.
- Resolver: every `Cargo.toml` with a `[package]` is a crate; files map to module paths
  (`src/lib.rs` → crate root, `src/a/mod.rs` and `src/a.rs` → `a`, `src/a/b.rs` → `a::b`). `crate::`,
  `super::`, `self::`, top-level local modules and workspace crates by name (`rustq_core::store`) resolve
  to files; `std`/`core`/`alloc` are ignored; other crates are libraries.
- Modules: by crate (named after its folder), then path under `src/`.
- Entry points: `fn main`, `#[tokio::main]`, axum `.route("/x", get(h))`, actix `#[get("/x")]`, `HttpServer::new`.
- Services: `aws_sdk_<svc>`, `rdkafka`, `redis`, `tokio_postgres`, `sqlx::postgres`/`PgPool`, `mongodb`, `lapin`.

**Go**
- Imports (single and grouped), `func` and methods (named `Type.Method`), `struct` and `interface` types.
- Resolver: every `go.mod` in the repo; an import under a module path maps to a file in that package directory.
- Entry points: `func main`, `http.HandleFunc`/`Handle`, gin `r.GET("/x")`, chi `r.Get("/x")`, `http.ListenAndServe`.

**Python, JavaScript/TypeScript**: unchanged from before the readers moved into `readers/`.

## Data models and state machines (`entities.py`)

- **ERD** (`erd` view): JPA/Hibernate in Java and Kotlin (`@Entity`, `@Table`, `@Column`, `@Id`,
  `@ManyToOne`, `@OneToMany`, `@OneToOne`, `@ManyToMany`, `@JoinColumn`, Kotlin constructor properties),
  SQLAlchemy declarative models, Django models, Diesel `table!`/`joinable!`, Prisma `model` blocks, and SQL
  migrations (`CREATE TABLE`, inline `REFERENCES`, `FOREIGN KEY`, `ALTER TABLE … ADD [COLUMN|CONSTRAINT …
  FOREIGN KEY]`, `DROP TABLE`, `RENAME TO`) under `db/migration*`, `db.migration`, `migrations/` and
  Alembic `versions/` (`op.create_table`). An ORM wins over migrations; when both describe a table, the
  migration's foreign keys and `NOT NULL` are merged onto matching columns and its foreign keys the ORM
  doesn't declare become relations proven by the migration line. The inverse side of a bidirectional
  relation (`mappedBy`, `relationship()`, Prisma list fields) is dropped when a foreign key between the
  same pair proves it. Up to 18 entities per view; bigger models get one view per module (at most 6).
- **Lifecycles** (`lifecycle` views, at most 3): enums named `*Status`, `*State`, `*Phase` or `*Stage`
  (Java/Kotlin `enum`, Rust `enum`, Python `Enum`, TypeScript `enum` and string unions). A transition is
  emitted only when both ends are visible in one method: an assignment (`setStatus(X.B)`, `status = X.B`,
  `.copy(status = X.B)`, `self.state = X.B`, Rust `state: X::B`) below a guard on the same enum whose scope
  still holds (`if (s == X.A) {`, `if (s != X.A) throw`, `if (s != X.A && s != X.B) { throw … }` (from A and from B), `require(s == X.A)`, `case A ->`, `X.A, X.B ->`,
  `X::A =>`), or a Rust match arm `X::A … => X::B`. `initial` marks the state a field starts in (a field or
  constructor default); `final` marks states that are entered but never left, when there are 2+ transitions.
  Nothing is inferred: an unguarded assignment adds no transition.
- **Timeline** (`timeline` view, in `scaffold.py`): `git log --no-merges` over the mapped files; the 6-12
  commits that first added the most files or changed the most lines, oldest first, with the author date
  (`--date=short`) and subject. `node` points at the level 2 box of the file the commit touched most. It
  needs at least 3 such commits; with fewer, the scaffold prints `timeline skipped: N commits touch this folder`.

## Limits

- Regex, not a compiler: no type resolution, no macro expansion, no annotation processing. A name is
  what the source spells; `var x = repo.find()` does not tell the reader what type `x` has.
- Kotlin string templates that contain a quoted string (`"${f("}")}"`) can confuse the masker.
- Java/Kotlin wildcard and static imports resolve to the first file of the package/class.
- JPA: inherited fields (`@MappedSuperclass`), `@Embedded` values and XML mappings are not read; table
  names are only set when `@Table` gives them. Relation fields show the property name and target type.
- A guard with `||`, or one whose `&&` parts are not all `!=` tests on the enum, adds no transition.
- Lifecycle guards must sit in the same method as the assignment; state machines spread across a
  dispatcher and handlers show their states with few or no transitions. Add the rest by hand with
  evidence.
- The scaffold keeps the 30 strongest module-to-module imports when there are more than 40, and on
  crowded maps each library keeps its 3 heaviest users. The dropped imports are real; add back the ones
  that matter.

## Other languages: write the model by hand

For C#, Scala, Swift, Ruby, PHP, C/C++ and the rest, the scaffold finds no source and stops. Write the
model from `references/schema.md`, the same way the scaffold would:

1. Modules: one box per package/namespace/folder that does one job (6-14 on the level 2 map).
2. Edges: for each import/`using`/`require`/`#include` between two modules, copy the line as evidence:
   `grep -n "^using \|^import \|^require\|#include" -r src/`.
3. Definitions: get line ranges from a parser, not by eye: `ctags --fields=+ne -o - <file>`
   (Universal Ctags prints `line:` and `end:`), `tree-sitter`, or the language's own tooling. Start
   ranges at the first attribute or annotation.
4. Data: `CREATE TABLE` migrations work for every language; point `erd` entities at them, or at the ORM
   class (`[Table("x")]` in EF Core, `ActiveRecord` models), and give every relation evidence.
5. Run `scripts/validate.py`; it checks every path, range and `match` against the pinned commit, so it
   catches anything mistyped.
