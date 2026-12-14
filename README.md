<div align="center">

<img src="docs/img/banner.jpg" alt="Archproof by NebulaTris: architecture diagrams that can't lie" width="100%">

<br>

<a href="LICENSE"><img alt="Open-source skill, MIT" src="https://img.shields.io/badge/open--source_skill-MIT-e8855a?style=for-the-badge&labelColor=0e0e18"></a>
<a href="https://agentskills.io"><img alt="Agent Skills format" src="https://img.shields.io/badge/agent_skills-SKILL.md-5dcaa5?style=for-the-badge&labelColor=0e0e18"></a>
<a href="#03--fourteen-diagrams-one-proven-model"><img alt="14 diagram types" src="https://img.shields.io/badge/diagram_types-14-7f77dd?style=for-the-badge&labelColor=0e0e18"></a>
<a href="#04--reads-your-stack"><img alt="Reads Python, JS/TS, Java, Kotlin, Go and Rust" src="https://img.shields.io/badge/reads-py_·_ts_·_java_·_kotlin_·_go_·_rust-e8855a?style=for-the-badge&labelColor=0e0e18"></a>
<a href="#09--export-anywhere"><img alt="Exports to Figma, Mermaid, Excalidraw, Diagrams" src="https://img.shields.io/badge/export-figma_·_mermaid_·_excalidraw_·_diagrams-6fa8dd?style=for-the-badge&labelColor=0e0e18"></a>
<img alt="Works offline" src="https://img.shields.io/badge/works-offline-f5c842?style=for-the-badge&labelColor=0e0e18">
<a href=".github/workflows/ci.yml"><img alt="163 tests" src="https://img.shields.io/badge/tests-163_passing-5dcaa5?style=for-the-badge&labelColor=0e0e18"></a>

<br><br>

**Point your coding agent at any repo. Get one interactive page that maps it from the whole system down to a single function,<br>then *animates how it works*, showing the line of code behind each hop between parts of the code.<br>It reads Java, Kotlin, Go, Rust, Python and TypeScript, draws your ERD and state machines from the code, diagnoses the architecture, and shows what a PR changes.**

<br>

[**quick start**](#00--three-steps-then-it-explains-itself) · [how it works](#01--how-it-works-in-one-picture) · [see it explain](#02--it-shows-what-happens-not-just-boxes) · [14 diagrams](#03--fourteen-diagrams-one-proven-model) · [your stack](#04--reads-your-stack) · [diagnosis & PRs](#05--diagnosis-prs-and-drift) · [themes](#06--ember-archify-or-your-brand) · [import](#07--bring-the-diagram-you-already-have) · [cloud icons](#08--cloud-with-real-logos) · [export](#09--export-anywhere) · [every agent](#10--install-in-any-agent)

<br>

<sub>Installs into</sub><br>
`Claude Code` · `Codex` · `Cursor` · `GitHub Copilot` · `Pi` · `Kiro` · `Qoder` · `OpenCode` · `Hermes` · `Windsurf` · `Gemini CLI` · `Factory Droid`<br>
<sub>and any agent that reads <code>SKILL.md</code> (<a href="docs/verification.md">what was tested, and how</a>)</sub>

<br>

<img src="docs/demo.gif" alt="Archproof on javashop, a Java and Kotlin Spring Boot service: the map builds itself, a flow plays with the code behind each hop, the diagnosis panel lists a cycle and a layer break, then the ERD, the order lifecycle, the class diagram, data flow, call waterfall, a git timeline, a PR change map, the themes and a shareable route card" width="100%">

<sub>The demo maps <a href="examples/javashop">javashop</a>, a small Spring Boot order service in Java and Kotlin written for this repo. Download <a href="examples/javashop/javashop.archproof.html"><code>javashop.archproof.html</code></a> (or the original <a href="examples/notebox/notebox.archproof.html"><code>notebox</code></a> in Python) and open it to try every feature.</sub>

</div>

<br>

## why · out of date, *or proven by code*

<img src="docs/img/fig-why.jpg" alt="Left: an architecture diagram left out of date on purpose, with one arrow drawn backwards, one connection that doesn't exist and two real connections missing. Right: the same repo mapped by Archproof, hovering an arrow to show the line of code that proves it." width="100%">

Architecture diagrams are usually right on the day someone draws them, and then the code keeps moving. AI-drawn ones can be wrong on day one. **Archproof only draws a connection between two parts of your code when it can point at the line that makes it true**, then checks every one again before the page is built. The image above is real: the [notebox](examples/notebox) example ships with a diagram left out of date on purpose, and `archproof drift` found 2 of its 5 arrows wrong and 6 real connections missing.

<br>

## 00 · three steps, *then it explains itself*

<table>
<tr>
<td width="33%" valign="top">

**1 · Install**

```bash
npx skills add NebulaTris/archproof
```

<sub>Finds your agents and installs for each of them. On first use the agent runs <code>setup.py</code> once to add the <code>diagrams</code> package (provider logos, Diagrams export). Needs python3 and git. Other ways: <a href="#10--install-in-any-agent">every agent</a>.</sub>

</td>
<td width="33%" valign="top">

**2 · Ask**

```text
map this repo
```

<sub>In the repo you want mapped, in plain words. The agent does the rest.</sub>

</td>
<td width="33%" valign="top">

**3 · Open**

```text
<repo>.archproof.html
```

<sub>In any browser. Press <b>Take the tour → ▶ Autoplay</b> and watch it explain itself.</sub>

</td>
</tr>
</table>

No server, no account, no build step. You need `python3` and `git`; a Chrome-family browser lets the agent check its own layout. The scripts make no network calls, and the page works offline.

<br>

## 01 · how it works, *in one picture*

<img src="docs/img/fig-how.jpg" alt="How it works in four steps: 01 read the code (scaffold.py), 02 write the meaning (your agent, brand.py, import_diagram.py), 03 prove every claim (validate.py, coverage.py, claims.py), 04 draw it cleanly (optimize_layout.py, build.py, check_layout.py). You get one page: a self-playing tour, flows that explain each step, 6 diagram types, your brand or 6 themes, Figma/Mermaid/Excalidraw export, and a drift check for old diagrams." width="100%">

In plain words: **the scripts find the facts, your agent explains them, and nothing gets drawn until it's checked against the code.** The scripts write the structure, evidence and exact line ranges, so the model never has to remember line numbers. Your agent writes what each part does, why it matters and how each flow moves. Then every path, line range and proof line is checked at a pinned commit before the page is built.

<details>
<summary><b>Every script</b></summary>

<br>

| Script | Does |
|---|---|
| `repo_info.py` | repo name, commit, source-link base, output paths |
| `scaffold.py` | the starting model: modules, evidence-backed imports, libraries, classes with line ranges, plus ERD, lifecycle and timeline views; reads Python, JS/TS, Java, Kotlin, Go and Rust (`readers/`) |
| `entities.py` | ORM models and SQL migrations → ERD; status enums and their guards → lifecycles |
| `validate.py` | checks the model against the schema and the code at the mapped commit |
| `coverage.py` | how much of the source the map covers, and the biggest gaps |
| `claims.py` | lists every claim for an independent check |
| `optimize_layout.py` | untangles crowded maps, keeping each group in place |
| `build.py` | validates, then writes the single HTML page; never replaces a good page with a broken one |
| `check_layout.py` | measures every map in a headless browser |
| `brand.py` | DESIGN.md / CSS / JSON tokens / Tailwind → brand theme, with a contrast check and saved profiles |
| `import_diagram.py` | a draw.io, Mermaid, Excalidraw or PlantUML diagram → a map view of proven arrows |
| `drift.py` | checks such a diagram against the code, or compares the code at two commits |
| `diagnose.py` | cycles, hubs, god files, orphans and layer breaks, each with a fix |
| `pr.py` | a PR change map (added, changed, removed, with one hop of context) and a pasteable pr-pack |
| `finalize.py` | every gate in order, then a receipt of what passed: the one command before handing a page over |
| `export.py` | Mermaid (every level, ERD and state diagrams too), Excalidraw, sequence diagrams, Diagrams code, and the one-page brief |
| `doctor.py` | checks python, git, the browser and where the skill is installed |

The renderer is one file, `assets/template.html`: inline SVG and vanilla JavaScript, no dependencies. The model format is in [`schema.md`](skills/archproof/references/schema.md) and the method in [`mapping-guide.md`](skills/archproof/references/mapping-guide.md).

</details>

<br>

## 02 · it shows what happens, *not just boxes*

Most architecture diagrams show boxes. Archproof shows **what happens**. Pick a flow (*save a note*, *a request comes in*, *train a model*) and it plays hop by hop. Each step floats a card on the map with what happens, how, and the exact line of code behind it.

<img src="docs/img/hero-flow.jpg" alt="A flow playing on the map: step 3 of 4 says 'One INSERT into notes.db, and the row id comes back', with the code self.db = sqlite3.connect(path) at notebox/store.py:12" width="100%">

<sub><code>FIG. 01</code> · a flow playing, step 3 of 4, with the line of code behind it</sub>

<table>
<tr>
<td width="50%" valign="top">

**▶ A tutorial that plays itself**<br>
The tour can autoplay. Each map **builds itself**: groups, then boxes column by column, then every arrow drawing out from its source. Then its flow plays and explains each step, and the tour moves on to the next stop. Add `#tutorial` to the end of the address to start it straight away, which also makes it great for onboarding sessions and screen recordings. `B` replays any build.

</td>
<td width="50%" valign="top">

<img src="docs/img/build.jpg" alt="The map halfway through building itself: some boxes and arrows drawn, others still appearing" width="100%">

</td>
</tr>
<tr>
<td width="50%" valign="top">

<img src="docs/img/flow-sequence.jpg" alt="The same flow shown as a sequence diagram in a panel beside the map, in step with the animation" width="100%">

</td>
<td width="50%" valign="top">

**⇄ The same flow as a sequence diagram**<br>
Press `Q` while a flow plays: a sequence diagram opens beside the map and moves in step with it. Click a message to jump to that step. Export it as SVG or Mermaid.

</td>
</tr>
<tr>
<td width="50%" valign="top">

**✓ Every arrow has receipts**<br>
Hover a connection to see the file, line and code that makes it true, checked against the code at a pinned commit. Every connection between parts of the code needs this proof: the build stops if one doesn't have it. (Links to people or outside services, like *you → the app*, are the only ones drawn without a code line.) One click opens the line in VS Code, Cursor, IntelliJ or Zed, or on GitHub, GitLab or Bitbucket.

</td>
<td width="50%" valign="top">

<img src="docs/img/proof.jpg" alt="Hovering the server.py to search.py arrow shows the evidence: ids = index.query(q) at notebox/server.py:20" width="100%">

</td>
</tr>
<tr>
<td width="50%" valign="top">

<img src="docs/img/detail.jpg" alt="The function page for SearchIndex.query(): its code path, signature, a plain-English summary and its steps in order" width="100%">

</td>
<td width="50%" valign="top">

**⊕ From the system to one function**<br>
Four levels: system → components → classes → a single function, with its steps in plain English, what it calls and who calls it. Click ⊕ to drill in, `Esc` to come back out.

</td>
</tr>
</table>

<br>

## 03 · fourteen diagrams, *one proven model*

Press **`D`** (or the **Diagram** button) to see the same architecture another way. Every type is drawn from the same evidence-checked boxes, arrows and flows, so none of them can drift from the code. Each one animates in and exports as PNG, SVG and Figma layers.

<table>
<tr>
<td width="33%" align="center"><img src="docs/img/theme-brand.jpg" alt="Architecture map"><br><b>Architecture map</b><br><sub>swimlanes, proven arrows, drill-down</sub></td>
<td width="33%" align="center"><img src="docs/img/type-sequence.jpg" alt="Sequence diagram"><br><b>Sequence</b><br><sub>a flow as messages over time</sub></td>
<td width="33%" align="center"><img src="docs/img/type-swimlane.jpg" alt="Swimlane diagram"><br><b>Swimlane</b><br><sub>a flow, step by step, by group</sub></td>
</tr>
<tr>
<td width="33%" align="center"><img src="docs/img/type-workflow.jpg" alt="Workflow: the Place an order flow of javashop as a top-down flowchart"><br><b>Workflow</b> <sup>new</sup><br><sub>a flow as a top-down flowchart</sub></td>
<td width="33%" align="center"><img src="docs/img/type-dataflow.jpg" alt="Data flow of javashop: sources, processors and stores, only the data lines"><br><b>Data flow</b> <sup>new</sup><br><sub>sources → processors → stores</sub></td>
<td width="33%" align="center"><img src="docs/img/type-waterfall.jpg" alt="Call waterfall of the Place an order flow, by call depth"><br><b>Call waterfall</b> <sup>new</sup><br><sub>a flow by call depth, step by step</sub></td>
</tr>
<tr>
<td width="33%" align="center"><img src="docs/img/type-class.jpg" alt="Class diagram of javashop's order package with members"><br><b>Class diagram</b> <sup>new</sup><br><sub>class boxes with members, UML style</sub></td>
<td width="33%" align="center"><img src="docs/img/type-layers.jpg" alt="Layer stack"><br><b>Layer stack</b><br><sub>groups as layers, with calls out</sub></td>
<td width="33%" align="center"><img src="docs/img/type-matrix.jpg" alt="Dependency matrix"><br><b>Dependency matrix</b><br><sub>who calls whom; hover a cell for proof</sub></td>
</tr>
<tr>
<td width="33%" align="center"><img src="docs/img/view-erd.jpg" alt="ERD of javashop: Order, OrderLine, Customer and Notification with keys, types and crow's-foot relations"><br><b>ERD</b> <sup>new</sup><br><sub>JPA, SQLAlchemy, Django, Prisma, Diesel and SQL migrations</sub></td>
<td width="33%" align="center"><img src="docs/img/view-lifecycle.jpg" alt="Order lifecycle: NEW to PAID to SHIPPED, NEW or PAID to CANCELLED, each arrow labelled with the method that makes the change"><br><b>Lifecycle</b> <sup>new</sup><br><sub>a status enum and the guards that change it</sub></td>
<td width="33%" align="center"><img src="docs/img/view-timeline.jpg" alt="Timeline of Spring Petclinic: the commits that added or most changed the mapped files"><br><b>Timeline</b> <sup>new</sup><br><sub>how it grew, from git history</sub></td>
</tr>
<tr>
<td width="33%" align="center"><img src="docs/img/type-tree.jpg" alt="Tree of every level"><br><b>Tree</b><br><sub>every level, system to function</sub></td>
<td colspan="2" align="center"><img src="docs/img/type-icons.jpg" alt="Diagrams (icons) view of the photoshare example: each box an icon card, groups as clusters" width="66%"><br><b>Diagrams (icons)</b><br><sub>icon cards, groups as clusters, the way <a href="https://diagrams.mingrammer.com">diagrams.mingrammer.com</a> draws architecture (<a href="#08--cloud-with-real-logos">cloud, with real logos</a>)</sub></td>
</tr>
</table>

The ERD, lifecycle and timeline are views of their own, opened from the box that owns them (the database box opens the ERD, a status class opens its lifecycle), and checked like everything else: every relation needs the field or foreign key that makes it, every transition the line that guards it, and every timeline commit must exist with the date git gives it.

<table>
<tr>
<td width="50%" valign="top">

**🔍 More detail as you zoom in**<br>
Far out you see labels; closer in, subtitles and line labels appear; close up, each box shows its summary and proof chips. A **minimap** (`M`) appears whenever the map is bigger than the screen; drag it to pan.

**⇪ Share a route as a card**<br>
Shift-click two boxes to trace the route between them, then **Share card** downloads a 1200×630 image of the path with the line of code behind every hop, ready for a PR, a doc or Slack.

</td>
<td width="50%" valign="top">

<img src="docs/img/share-card.jpg" alt="A route card: OrderController to Mail provider API in 5 hops, each with its proof line and file" width="100%">

</td>
</tr>
</table>

<br>

## 04 · reads *your stack*

<img src="docs/img/java-map.jpg" alt="javashop's component map: an HTTP controller, an SQS payment listener and a nightly job feed the order core, which publishes to Kafka; a Kotlin notifier listens and emails customers; PostgreSQL holds four tables" width="100%">

The scaffold reads the code itself, so the agent starts from facts, not guesses:

| Language | Modules and imports | Also finds |
|---|---|---|
| **Java** · **Kotlin** | packages under `src/main/java|kotlin`, imports, entry points: Spring `@RestController`, request and GraphQL mappings, `@Scheduled`, `@KafkaListener`, `@SqsListener`, `@RabbitListener` | JPA `@Entity` with `@ManyToOne`/`@OneToMany`/`@JoinColumn`, Kotlin constructor properties; status enums and their `if`/`when`/`require` guards |
| **Go** | packages, import blocks, `go.mod` | SQL migrations |
| **Rust** | crates, `mod`/`use`, Cargo workspaces | Diesel `table!`, sqlx migrations, `enum` states and `match` arms |
| **Python** | modules and imports | SQLAlchemy and Django models, Alembic migrations, `Enum` states |
| **JavaScript** · **TypeScript** | modules and imports | Prisma models, `enum` and string-union states |

Any repo: SQL migrations (`CREATE TABLE`, `REFERENCES`, `ALTER TABLE … FOREIGN KEY`) under `db/migration*`, `migrations/` and Alembic `versions/` are merged into the ERD, so a foreign key the ORM doesn't declare still shows up, proven by its migration line. Lifecycles are only drawn from what the code proves: a transition needs a guard and an assignment in the same method, nothing is inferred.

Each reader masks strings and comments (text blocks, raw strings, Go backticks, Rust lifetimes) before it counts a brace, so line ranges end where the function really ends. Details and limits are in [`languages.md`](skills/archproof/references/languages.md).

**Tested on real backends.** Every stage (scaffold, validate, diagnose, every export, two-commit drift, PR map and finalize with the browser layout check) passed on these open-source repos, plus four large private Java and Kotlin services of up to 6,600 files:

| Repo | Stack | Found |
|---|---|---|
| [spring-petclinic](https://github.com/spring-projects/spring-petclinic) | Java, Spring, JPA | ERD (6 entities), timeline |
| [spring-boot-realworld](https://github.com/gothinkster/spring-boot-realworld-example-app) | Java, MyBatis, Flyway | ERD (7, from migrations), timeline |
| [spring-petclinic-kotlin](https://github.com/spring-petclinic/spring-petclinic-kotlin) | Kotlin, Spring, JPA | ERD (6), timeline |
| [ktor-samples](https://github.com/ktorio/ktor-samples) | Kotlin, Ktor | module map |
| [golang-gin-realworld](https://github.com/gothinkster/golang-gin-realworld-example-app) · [go-clean-arch](https://github.com/bxcodec/go-clean-arch) | Go, Gin, Echo | layers, timeline |
| [realworld-axum-sqlx](https://github.com/launchbadge/realworld-axum-sqlx) · [zero-to-production](https://github.com/LukeMathWalker/zero-to-production) | Rust, axum, actix, sqlx | ERD (5, 6), timeline |
| [full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template) · [Django-Styleguide-Example](https://github.com/HackSoftware/Django-Styleguide-Example) | Python, FastAPI, Django | ERD (2, 12), Docker services |
| [nestjs-realworld](https://github.com/lujakob/nestjs-realworld-example-app) · [node-express-realworld](https://github.com/gothinkster/node-express-realworld-example-app) | TypeScript, NestJS, Express, Prisma | modules, ERD (4), timeline |

<sub>Scaffold time: 0.2–7 s for these, 68 s for the largest private service. How each run was checked is in <a href="docs/verification.md">verification.md</a>.</sub>

<br>

## 05 · diagnosis, *PRs and drift*

<table>
<tr>
<td width="50%" valign="top">

**⚕ Architecture diagnosis**<br>
Press **`G`**: the map marks import and reference cycles, layer breaks, hubs, god files and orphans, and a panel lists each one with the line that proves it and a fix. Thresholds adapt to the repo (a hub is far above the mean fan-out, not over a fixed number), your own rules (`layers`, `forbid`) can be added, and a finding you accept on purpose goes in `diagnosis.allow`.

</td>
<td width="50%" valign="top">

<img src="docs/img/diagnosis.jpg" alt="The diagnosis panel on javashop: an order to events cycle and a notify to events layer break as errors, two hubs and a JPA reference cycle as warnings, each marked on the map" width="100%">

</td>
</tr>
<tr>
<td width="50%" valign="top">

<img src="docs/img/pr-view.jpg" alt="A PR change map: a new refund module and its arrows in green, changed parts in gold, the removed nightly job as a dashed ghost, with one hop of unchanged context" width="100%">

</td>
<td width="50%" valign="top">

**± What a PR changes**<br>
`pr.py <repo> --base main` maps the change: what it **adds**, **changes** and **removes**, with one hop of unchanged context and removed parts as ghosts checked at the base. Press **`C`** to turn the change colouring on or off. It also writes a `pr-pack.md` of Mermaid diagrams to paste into the PR description (`--splice` updates it in place).

</td>
</tr>
</table>

What the agent runs (real output on [javashop](examples/javashop)):

```console
$ python3 scripts/diagnose.py javashop.archproof.json .
diagnosis at cdd7011964: 2 error(s), 3 warning(s), 0 info
  E [diagnose-cycle] comp/order,events: order/ → events/ → order/ reference cycle  [src/main/java/com/acme/shop/order/OrderService.java:37]
      fix: break the cycle: move what both sides share into its own module, or invert one dependency
  E [diagnose-layer] comp/notify,events: notify/ → events/: notify → events is forbidden  [src/main/kotlin/com/acme/shop/notify/NotificationService.kt:4]
  W [diagnose-hub] c-notify/notificationservice-0: NotificationService has fan-out 6 (threshold 5.1: max(5, mean 1.0 + 2σ 2.1))

$ python3 scripts/pr.py . --base 1601ebb --head 5ac5a9f
### Architecture changes · Add refunds; drop the nightly stale-order job
`1601ebb` → `5ac5a9f` · 16 added · 8 modified · 2 removed (boxes and connections on the map) · 10 file(s) changed
```

**Drift between two commits.** `drift.py <map> --base <commit> --check` lists the connections that appeared and disappeared since that commit, and with `--check` exits 1 when one breaks a layer rule, a `forbid` pair, or adds a new cycle. It fits in CI next to your tests.

**The one-page brief.** `export.py <map> --brief brief.md` (or `brief.html`) writes what the system is, every level, the flows as sequence diagrams, the diagnosis, coverage and a chart of files by language: Markdown with Mermaid for a PR or wiki, or light, script-free HTML with inline SVG that pastes into Confluence.

<br>

## 06 · Ember, Archify, *or your brand*

The page opens in **Ember**, the look of this README: a `#08080e` canvas, warm paper text, one coral accent, set in Georgia, the serif of Archify's diagrams, with JetBrains Mono labels. Fifteen themes in all, switched with **`T`** or the palette button; **`⇧T`** flips the current theme between its dark and light version. The page remembers each reader's choice.

The four presets of [Archify](https://github.com/tt-a1i/archify) come in dark and light: **classic**, **signal flow**, **blueprint** and **editorial**.

<table>
<tr>
<td width="25%" align="center"><img src="docs/img/theme-archify-classic-dark.jpg" alt="Archify classic, dark"><br><sub><b>Archify classic</b> · dark</sub></td>
<td width="25%" align="center"><img src="docs/img/theme-signal-flow-dark.jpg" alt="Signal flow, dark"><br><sub><b>Signal flow</b> · dark</sub></td>
<td width="25%" align="center"><img src="docs/img/theme-archify-blueprint-dark.jpg" alt="Archify blueprint, dark"><br><sub><b>Archify blueprint</b> · dark</sub></td>
<td width="25%" align="center"><img src="docs/img/theme-archify-editorial-dark.jpg" alt="Archify editorial, dark"><br><sub><b>Archify editorial</b> · dark</sub></td>
</tr>
<tr>
<td width="25%" align="center"><img src="docs/img/theme-archify-classic-light.jpg" alt="Archify classic, light"><br><sub><b>Archify classic</b> · light</sub></td>
<td width="25%" align="center"><img src="docs/img/theme-signal-flow-light.jpg" alt="Signal flow, light"><br><sub><b>Signal flow</b> · light</sub></td>
<td width="25%" align="center"><img src="docs/img/theme-archify-blueprint-light.jpg" alt="Archify blueprint, light"><br><sub><b>Archify blueprint</b> · light</sub></td>
<td width="25%" align="center"><img src="docs/img/theme-archify-editorial-light.jpg" alt="Archify editorial, light"><br><sub><b>Archify editorial</b> · light</sub></td>
</tr>
</table>

And the six that shipped before:

<table>
<tr>
<td width="33%" align="center"><img src="docs/img/theme-midnight.jpg" alt="Midnight theme"><br><sub><b>Midnight</b> · dark</sub></td>
<td width="33%" align="center"><img src="docs/img/theme-daylight.jpg" alt="Daylight theme"><br><sub><b>Daylight</b> · light</sub></td>
<td width="33%" align="center"><img src="docs/img/theme-blueprint.jpg" alt="Blueprint theme"><br><sub><b>Blueprint</b> · deep blue</sub></td>
</tr>
<tr>
<td width="33%" align="center"><img src="docs/img/theme-paper.jpg" alt="Paper theme"><br><sub><b>Paper</b> · warm light</sub></td>
<td width="33%" align="center"><img src="docs/img/theme-contrast.jpg" alt="High contrast theme"><br><sub><b>High contrast</b> · for accessibility</sub></td>
<td width="33%" align="center"><img src="docs/img/theme-editorial.jpg" alt="Editorial theme"><br><sub><b>Editorial</b> · one accent, for docs and print</sub></td>
</tr>
</table>

### onboard your organisation's *DESIGN.md*

Bring your design system and the map wears it: your background, text, accent, card, muted and border colours, your secondary accents, and your body, heading and code fonts. Ask your agent:

```text
map this repo in our brand, using docs/DESIGN.md
```

It reads a **DESIGN.md**, **CSS variables**, a **JSON token file** or a **Tailwind config** (one of each is in [`examples/design`](examples/design)), works out which colour is which from the names and words around it, and reports the text and accent contrast against WCAG AA. It reads both the Markdown-table style and the YAML front matter that [getdesign.md](https://getdesign.md) files use. Here is the same map from four real design files on getdesign.md (third-party analyses; Archproof isn't affiliated with any of these companies), and this README's own:

<table>
<tr>
<td width="50%" valign="top">

**Stripe** · [`stripe-DESIGN.md`](examples/design/stripe-DESIGN.md)

```yaml
primary: "#533afd"
background: "#ffffff"
border: "#e5edf5"
fontFamily: "sohne-var, SF Pro Display"
```

<img src="docs/img/brand-stripe.jpg" alt="The notebox map styled from Stripe's DESIGN.md: white page, purple accent" width="100%">

</td>
<td width="50%" valign="top">

**Apple** · [`apple-DESIGN.md`](examples/design/apple-DESIGN.md)

```yaml
primary: "#2997ff"
surface: "#f5f5f7"
text: "#1d1d1f"
fontFamily: "SF Pro Display, Helvetica Neue"
```

<img src="docs/img/brand-apple.jpg" alt="The notebox map styled from Apple's DESIGN.md: white page, blue accent" width="100%">

</td>
</tr>
<tr>
<td width="50%" valign="top">

**Netflix** · [`netflix-DESIGN.md`](examples/design/netflix-DESIGN.md)

```yaml
primary: "#e50914"
background: "#232323"
surface: "#2d2d2d"
text: "#ffffff"
```

<img src="docs/img/brand-netflix.jpg" alt="The notebox map styled from Netflix's DESIGN.md: charcoal page, red accent" width="100%">

</td>
<td width="50%" valign="top">

**Atlassian** · [`atlassian-DESIGN.md`](examples/design/atlassian-DESIGN.md)

```yaml
background: "#ffffff"
surface: "#cfe1fd"
text: "#292a2e"
fontFamily: "Charlie Display"
```

<img src="docs/img/brand-atlassian.jpg" alt="The notebox map styled from Atlassian's DESIGN.md: white page, pale blue cards" width="100%">

</td>
</tr>
<tr>
<td colspan="2" valign="top">

**NebulaTris** · this README · the banner, the GIF and the feature screenshots here wear the design system of [nebulatris.co](https://nebulatris.co): `#08080e` canvas, `#e8e4d9` warm paper text, one coral accent `#e8855a`, gold, purple and teal as secondary accents, *Playfair Display* headings, Inter body and JetBrains Mono labels, read straight from its design-system document by `brand.py`.

<img src="docs/img/theme-brand.jpg" alt="The notebox map in the Ember theme: near-black canvas, warm off-white text, coral accent, serif headings" width="100%">

</td>
</tr>
</table>

What the agent runs behind the scenes (real output, JSON folded onto fewer lines):

```console
$ python3 scripts/brand.py examples/design/stripe-DESIGN.md --name Stripe --save stripe
{ "name": "Stripe", "paper": "#ffffff", "ink": "#000000", "accent": "#533afd",
  "surface": "#f8fafd", "line": "#e5edf5", "accents": ["#50617a"],
  "display": "sohne-var", "font": "sohne-var" }
  text contrast 21.0:1 ok (WCAG AA)
  accent contrast 6.2:1 ok for lines and focus
```

`--save stripe` keeps the profile in `~/.archproof/brands/`, so every repo after that is one line: `brand.py --use stripe --write <model>`. Your brand becomes the default theme, with the fifteen built-in themes still one click away. Fonts show when the reader has them installed (Söhne and Charlie are paid fonts, so most readers see the fallback); add a Google Fonts or Bunny Fonts stylesheet as `fontUrl` to load them for everyone.

<br>

## 07 · bring the diagram *you already have*

Already have an architecture diagram in **draw.io**, **Mermaid**, **Excalidraw** or **PlantUML**? Archproof reads all four, including `.drawio.svg` and `.drawio.png` exports that carry the diagram inside.

**Import it**, keeping your team's boxes and names but only the arrows the code proves. This is real output on [`examples/notebox/docs/system.puml`](examples/notebox/docs/system.puml):

```console
$ python3 scripts/import_diagram.py . docs/system.puml --title "Our PlantUML, checked"
import: plantuml system.puml → view 'imported' in ~/.archproof/maps/notebox.json
  5/5 boxes matched the code; 2 arrows proven, 1 turned the right way round, 1 proven connections added, 1 left out
  ✗ left out: server.py → notes.db: the code does not prove it
```

**Or check it for drift**, for example in CI (exit code 1 when the diagram is wrong). Real output on [`examples/notebox/docs/architecture.mmd`](examples/notebox/docs/architecture.mmd):

```console
$ python3 scripts/drift.py ~/.archproof/maps/notebox.json docs/architecture.mmd
mermaid diagram: 7/7 boxes match the code map, 3/5 arrows are proven by code
  ✗ search.py → server.py: drawn the wrong way round: the code goes server.py → search.py
  ✗ app.js → store.py: no such connection in the code map
  + missing from the diagram: cli.py → search.py (proven in code)
  + missing from the diagram: cli.py → server.py (proven in code)
  + missing from the diagram: cli.py → worker.py (proven in code)
  + missing from the diagram: sync.py → store.py (proven in code)
  + missing from the diagram: web/app.js → server.py (proven in code)
  + missing from the diagram: worker.py → search.py (proven in code)
```

To compare the code with itself at two commits instead, use `--base <commit>` ([diagnosis, PRs and drift](#05--diagnosis-prs-and-drift)).

Or just ask: *"import docs/architecture.drawio and check it against the code"*, or *"is our diagram in docs/arch.mmd still true?"*

<br>

## 08 · cloud, *with real logos*

<img src="docs/img/cloud-map.jpg" alt="The photoshare example mapped by Archproof in the Ember theme: Python modules on the left, and the AWS services the code calls (ElastiCache, SNS, SQS, S3, DynamoDB) on the right, each with its AWS icon; handler.py shows the Lambda icon because Terraform runs it as a Lambda." width="100%">

When the code talks to a cloud service or a datastore, the map says so with that product's icon. The scaffold finds them on its own and proves each one:

- **in the code:** `boto3.client("s3")`, `@aws-sdk/client-sqs`, `aws-sdk-go-v2/service/dynamodb`, and clients for Redis, PostgreSQL, MySQL, MongoDB, Kafka, RabbitMQ, Elasticsearch, Google Cloud Storage, Pub/Sub, BigQuery, Firestore, Azure Blob Storage, Service Bus and Cosmos DB, each with the line that calls it;
- **in the infrastructure:** Terraform `resource` blocks for AWS, Google Cloud and Azure, and `image:` lines in docker-compose. A service the code uses is then proven twice, and a Lambda whose `handler` points at a file in the repo puts the Lambda icon on that file's box.

The icons are the ones [Diagrams](https://diagrams.mingrammer.com) uses (`aws.storage.S3`, `gcp.analytics.Pubsub`, `onprem.inmemory.Redis`…), and any box can name one with an `icon` field. The skill's one-time `setup.py` installs that package (into `~/.archproof/pylib`, no admin rights), and the build embeds its logos; if setup hasn't run, boxes keep a plain glyph and the provider's name. Each logo sits on a small light tile, so it reads on every theme, including your DESIGN.md. Press **`D`** for the **Diagrams (icons)** view: every box as an icon card, the way Diagrams draws it, right in the page.

<table>
<tr>
<td width="50%" valign="top">

**Diagrams, as code.** Download → *Diagrams (Python)* writes the current view, or every level, as [Diagrams](https://diagrams.mingrammer.com) code: provider icons, groups as clusters, the colours and fonts of the theme on screen, and the file and line that prove each arrow as a comment after it. Run it to get a PNG (it needs the `diagrams` package from `setup.py`, and Graphviz: `brew install graphviz`), or keep it in the repo as architecture-as-code.

From the command line: `export.py <model> --diagrams arch.py [--view <id>] [--render]`, in the model's brand.

The [photoshare](examples/photoshare) example (S3, SQS, SNS, DynamoDB, ElastiCache and a Lambda, written for this repo) has both.

</td>
<td width="50%" valign="top">

<img src="docs/img/cloud-diagrams.jpg" alt="The same photoshare system map exported as Diagrams code and rendered: users, the repo, and the five AWS services as icon cards in the Ember colours." width="100%">

</td>
</tr>
</table>

<br>

## 09 · export *anywhere*

<table>
<tr>
<td width="55%" valign="top">

| From the **Download** button | You get |
|---|---|
| **PNG** · **SVG** | the current view in any type and theme, framed clean: no hover, trace dimming, tour, flow tokens or badges |
| **SVG (light + dark)** | one file holding both versions of the theme; it follows the reader's system setting, so it fits a README in GitHub's light or dark mode |
| **Figma** | copies the view as clean SVG with every colour, stroke and font written in, so Figma turns it into editable vector layers when you paste (⌘V / Ctrl+V) |
| **Excalidraw** | an editable `.excalidraw` file with bound arrows and code links |
| **Mermaid** | the map as a flowchart, or the current flow as a `sequenceDiagram` |
| **Diagrams (Python)** | the view, or every level, as [Diagrams](https://diagrams.mingrammer.com) code with provider icons, in the current theme |
| **Every level** · **Every flow** | one Markdown file of Mermaid diagrams, which GitHub, GitLab and other Mermaid-aware tools render |
| **Share card** | a traced route as a 1200×630 PNG with the proof line of each hop |
| **JSON** · **HTML** | the model, or the interactive page itself |

</td>
<td width="45%" valign="top">

<img src="docs/img/export.jpg" alt="The download menu: PNG, SVG, Excalidraw, Mermaid, Figma, every level, flows as sequence diagrams, JSON and the page" width="100%">

</td>
</tr>
</table>

From the command line: `export.py <model> --mermaid out.md` (ERDs as `erDiagram`, lifecycles as `stateDiagram-v2`, the timeline as `timeline`), `--excalidraw out.excalidraw`, `--sequence flows.md`, `--diagrams arch.py`, and `--brief brief.md|brief.html` for the [one-page brief](#05--diagnosis-prs-and-drift). `check_layout.py <page> --export-svg <view> --theme <id> --out view.svg` writes any view's SVG from the command line. If the browser blocks the clipboard, the Figma export downloads a `-figma.svg` to drag into Figma instead.

<br>

## 10 · install in *any agent*

`npx skills add NebulaTris/archproof` covers almost everything. Each agent's own route:

| Agent | Install | Verified |
|---|---|:---:|
| **Any Agent Skills host** | `npx skills add NebulaTris/archproof` (add `-g` for every project, `-a <agent>` to choose) | ✅ |
| **Claude Code** | `/plugin marketplace add NebulaTris/archproof` → `/plugin install archproof@archproof` | ✅ |
| **Codex** | `codex plugin marketplace add NebulaTris/archproof` → `codex plugin add archproof@archproof` | ✅ |
| **Pi** | `pi install https://github.com/NebulaTris/archproof`, then start a new session | ✅ |
| **Cursor** | `npx skills add NebulaTris/archproof -a cursor` | ✅ |
| **GitHub Copilot** | `npx skills add NebulaTris/archproof -a github-copilot` | ✅ |
| **Kiro** | `npx skills add NebulaTris/archproof -a kiro-cli` | ✅ |
| **Qoder** | `npx skills add NebulaTris/archproof -a qoder` | ✅ |
| **OpenCode** | `npx skills add NebulaTris/archproof -a opencode` | ✅ |
| **Hermes** | `npx skills add NebulaTris/archproof -a hermes-agent` | ✅ |
| **Windsurf · Gemini CLI · Factory Droid** | `npx skills add NebulaTris/archproof -a windsurf` (or `gemini-cli`, `droid`) | ✅ |
| **From a clone** | `git clone https://github.com/NebulaTris/archproof && ./archproof/install.sh` (`install.sh codex pi` for just those, `--project` for your team's repo) | ✅ |
| **Claude** (desktop, web) | zip the `skills/archproof` folder and upload it as a skill in Settings | — |

Then ask for a map in plain words. Check the setup any time with `python3 <skills folder>/archproof/scripts/doctor.py`.

<details>
<summary><b>How each install was verified</b></summary>

<br>

- **From GitHub, on macOS:** `npx skills add NebulaTris/archproof` installed it for Cursor, Copilot, OpenCode, Codex, Kiro, Qoder, Hermes and Claude Code. `claude plugin marketplace add` + `install`, `codex plugin marketplace add` + `add`, and `pi install` each pulled this repo and installed the skill.
- **On Linux:** `npx skills add` for Windsurf, Gemini CLI and Factory Droid; Pi includes the skill in what it sends the model; `hermes skills list` and `opencode debug skill` show it; `install.sh` and `install.sh --project` install it.
- **Checks:** the skill passes `agentskills validate`; the plugin passes `claude plugin validate`.
- **Not yet verified:** Qoder's and Factory's own plugin commands (manifests are in `.qoder-plugin/` and `.factory-plugin/`), Kiro's URL import, Copilot's plugin marketplace and the Claude desktop upload. `npx skills add` is verified for all of those agents. Installing puts the skill where each agent's docs say it looks. The agent itself was seen to pick it up (in its own skill list, or in the request it sends the model) for Claude Code, Codex, Pi, Hermes and OpenCode.
- **Everything else** in this README is listed with how it was checked in [docs/verification.md](docs/verification.md).

</details>

<br>

## 11 · just *ask*

Ask in plain words:

> *"Map this repo."* · *"Map just `services/billing`."*<br>
> *"I'm new here. Give me a tutorial of how this codebase fits together."*<br>
> *"Update the architecture map; I've merged a few PRs."* (the skill updates the existing map from the git diff)<br>
> *"Map this repo in our brand from `DESIGN.md`."*<br>
> *"Import `docs/system.puml` and check it against the code."*<br>
> *"Give me Mermaid and Excalidraw versions too."*<br>
> *"Show me the ERD and the order lifecycle."* · *"What does this PR change in the architecture?"*<br>
> *"Any cycles or layer breaks?"* · *"What changed in the architecture since v1.4?"* · *"Write a one-page brief for Confluence."*

What the agent does:

1. **Scaffolds** the map from the code: modules, every import with the line that proves it, libraries, classes and functions with exact line ranges, the ERD, state lifecycles and a git timeline. Python, JavaScript/TypeScript, Java, Kotlin, Go and Rust are read automatically; other languages are mapped by hand.
2. **Writes** what each part does and why it matters, animated flows with an explanation per step, a tour and function pages.
3. **Checks** everything against the code at the current commit, measures coverage, and re-checks its own claims (with a separate sub-agent where the tool has one).
4. **Finalizes**: `finalize.py` runs every gate in order (validate, coverage, diagnosis, build, the browser layout check) and writes a receipt beside the page with what passed, what was skipped and the sha256 of the model and page. Then it tells you where the file is and anything it couldn't confirm.

The page lands in the repo root as `<repo>.archproof.html`; the model stays in `~/.archproof/maps/`, so the next run is an update. Nothing else in your repo is touched.

<details>
<summary><b>Every shortcut and control</b></summary>

| Do | How |
|---|---|
| Learn the codebase | **Take the tour** (top right), **▶ Autoplay** for a hands-free tutorial |
| Play a flow | pick one in the bottom bar · `←` `→` step · `space` play/pause · `Q` sequence diagram |
| See what a part does | hover or Tab to a box: what it does, why it matters, its code, members, connections |
| See why a line exists | hover the line: the code that proves it, with a link |
| Drill in / out | click ⊕ (or Enter) · `Esc` or the breadcrumbs |
| Switch diagram type | `D` or the **Diagram** button |
| Switch theme | `T` or the palette button · `⇧T` its light or dark version |
| Diagnosis · PR changes · minimap | `G` · `C` · `M` |
| Replay the build | `B` |
| Trace / find a route | shift-click a box; shift-click a second one for the path between them, then **Share card** |
| Search | `/` |
| Zoom and view | scroll or pinch (more detail appears as you zoom in) · `⇧1` fit · `⇧0` 100% · `F` full screen · `L` legend |
| Share a view | the address keeps the view, diagram type, flow step and trace |


</details>

<br>

## 12 · open-weight *models*

Archproof doesn't depend on any one model or vendor feature: it needs an agent that can read files and run shell commands. So it's built to work with open-weight models (Qwen, Llama, DeepSeek, GLM, Kimi, gpt-oss…) served by Ollama, vLLM, llama.cpp, LM Studio or OpenRouter, from agents like Pi, OpenCode, Hermes or Codex.

- **Scripts do the exact work.** The scaffold writes structure, evidence and line ranges; the model writes words. Nothing depends on a model remembering line numbers.
- **Every check prints its own fix**, as a `fix:` line the model can act on.
- **A compact path** in `SKILL.md` for small contexts: one view at a time, validate after each.
- **One command to finish.** `finalize.py` runs every gate and says what failed, so a small model doesn't have to remember the order. Each repair rule allows two tries per problem, then reports instead of looping.
- **Sub-agents are optional**, and `SKILL.md` is about 1,650 words, with a table that routes each request to its few steps.

```bash
# Pi with a local Ollama model, set in ~/.pi/agent/models.json:
# { "providers": { "ollama": { "baseUrl": "http://localhost:11434/v1", "api": "openai-completions",
#   "apiKey": "ollama", "models": [{ "id": "qwen2.5-coder:32b" }] } } }
pi --provider ollama --model qwen2.5-coder:32b "map this repo"
```

<sub>Tested so far with a stand-in OpenAI-compatible server: Pi and Codex loaded the skill and sent it to the model. It hasn't been run end to end with a real open-weight model yet. Models that edit JSON reliably will do best; smaller ones should use the compact path. The <a href="evals">evals</a> folder has four tasks, a scorer and an empty results table, so anyone can run a model and add a row.</sub>

<br>

## 13 · how it *stays accurate*

1. **Every connection between parts of the code carries evidence**: the file, line and exact text of the import, call, query or publish. The validator checks that the text is really there at the mapped commit, and refuses to build while any such connection has none.
2. **Every line range is checked**: each function page must contain the function it names, or the build stops. The calls and callers it lists are checked against the function body too, and any that don't appear are flagged.
3. **Coverage is measured**: the biggest files and folders no box points at are listed.
4. **Claims are re-checked** by a reader who didn't write them. In testing this caught a summary saying a file was written only on improvement, when the code writes it every time.
5. **Placeholders can't ship** (the build stops while any are left), and the layout is measured in a real browser for lines through boxes, overlaps and crossings.
6. **Data models and states are proven too**: every ERD relation needs the field or foreign key behind it, every lifecycle transition the guard and assignment, every timeline commit must exist with its real date.
7. **A receipt records it**: `finalize.py` writes `<page>.receipt.json` with each gate's result and the sha256 of the model and the page, so anyone can tell whether the page they hold is the one that was checked.
8. **The skill is tested**: 163 tests run on fixture git repos (scaffold goldens for every example, each validation error, every reader's edge cases, PR maps, drift, exports, the page in a headless browser), on Linux and macOS in [CI](.github/workflows/ci.yml).

Every diagram type, export and import is drawn from this one checked model.

<br>

## 14 · *questions*

<details><summary><b>Does it change my code or send it anywhere?</b></summary><br>No. The only file it writes in your repo is the HTML page, and the scripts make no network calls. Your agent reads the code the way it reads any file you work on together; with a local model nothing leaves your machine. One thing the page itself does: when online, it loads Inter and Playfair Display from Google Fonts, plus any brand <code>fontUrl</code> you set; JetBrains Mono is embedded in the page, and offline the rest fall back to system fonts.<br><br></details>

<details><summary><b>How big a repo can it map?</b></summary><br>There's no hard limit. The skill tells the agent to split a large repo into one drill-down per module, and the validator warns when a single map passes 22 boxes, so each one reads at a glance.<br><br></details>

<details><summary><b>Which languages?</b></summary><br>The scaffold reads Python, JavaScript/TypeScript, Java, Kotlin, Go and Rust, including their ORM models, migrations and status enums. Any other language works too: the agent writes the structure by hand, and everything else (validation, coverage, diagrams, exports) works the same.<br><br></details>

<details><summary><b>Why fourteen diagram types and not dozens?</b></summary><br>Tools that draw from a prompt can show anything, including things that aren't true. Archproof only offers types it can derive from the code-checked model, so each one stays honest. A type that has nothing to draw (a data flow on a map with no data lines) says so instead of drawing an empty picture.<br><br></details>

<details><summary><b>How is this different from Archify?</b></summary><br><a href="https://github.com/tt-a1i/archify">Archify</a> is a lovely diagram tool, and several ideas here come from it: its four theme presets, finalize with a receipt, structured repair hints, PR change maps with ghosts and drift between commits. Archproof's difference is the proof: every arrow, relation and state change must be found in the code at a pinned commit before the page is built. No Archify code is included; see <a href="NOTICE">NOTICE</a>.<br><br></details>

<details><summary><b>Can it run in CI?</b></summary><br>Yes, with no browser and no network: <code>drift.py --base &lt;commit&gt; --check</code>, <code>diagnose.py --check</code> exit 1 when something breaks, and <code>finalize.py --skip-layout</code> exits 1 when a gate fails (2 only means the layout check was skipped).<br><br></details>

<details><summary><b>No browser on the machine?</b></summary><br>The page still builds. Only the automatic layout check and untangling are skipped, and the agent says so.<br><br></details>

<br>


<br>

<div align="center">

<img src="docs/img/fig-end.jpg" alt="Archproof: architecture diagrams that can't lie. npx skills add NebulaTris/archproof" width="100%">

**If Archproof saves you an onboarding week, [star the repo](https://github.com/NebulaTris/archproof) so other people find it.**<br>
<sub>Issues and ideas are welcome in <a href="https://github.com/NebulaTris/archproof/issues">GitHub issues</a>.</sub>

</div>

<div align="center">
<sub><a href="LICENSE">MIT licensed</a> · made by <a href="https://nebulatris.co">NebulaTris</a> · diagram-craft ideas inspired by <a href="https://github.com/cathrynlavery/diagram-design">diagram-design</a> · themes and workflow ideas from <a href="https://github.com/tt-a1i/archify">Archify</a> (Apache-2.0, see <a href="NOTICE">NOTICE</a>)</sub>
</div>

