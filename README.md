<div align="center">

<img src="docs/img/banner.jpg" alt="Archproof by NebulaTris: architecture diagrams that can't lie" width="100%">

<br>

<a href="LICENSE"><img alt="Open-source skill, MIT" src="https://img.shields.io/badge/open--source_skill-MIT-e8855a?style=for-the-badge&labelColor=0e0e18"></a>
<a href="https://agentskills.io"><img alt="Agent Skills format" src="https://img.shields.io/badge/agent_skills-SKILL.md-5dcaa5?style=for-the-badge&labelColor=0e0e18"></a>
<a href="#03--seven-diagrams-one-proven-model"><img alt="7 diagram types" src="https://img.shields.io/badge/diagram_types-7-7f77dd?style=for-the-badge&labelColor=0e0e18"></a>
<a href="#07--export-anywhere"><img alt="Exports to Figma, Mermaid, Excalidraw, Diagrams" src="https://img.shields.io/badge/export-figma_·_mermaid_·_excalidraw_·_diagrams-6fa8dd?style=for-the-badge&labelColor=0e0e18"></a>
<img alt="Works offline" src="https://img.shields.io/badge/works-offline-f5c842?style=for-the-badge&labelColor=0e0e18">

<br><br>

**Point your coding agent at any repo. Get one interactive page that maps it from the whole system down to a single function,<br>then *animates how it works*, showing the line of code behind each hop between parts of the code.**

<br>

[**quick start**](#00--three-steps-then-it-explains-itself) · [how it works](#01--how-it-works-in-one-picture) · [see it explain](#02--it-shows-what-happens-not-just-boxes) · [7 diagrams](#03--seven-diagrams-one-proven-model) · [your brand](#04--dark-light-or-your-brand) · [import](#05--bring-the-diagram-you-already-have) · [cloud icons](#06--cloud-with-real-logos) · [export](#07--export-anywhere) · [every agent](#08--install-in-any-agent)

<br>

<sub>Installs into</sub><br>
`Claude Code` · `Codex` · `Cursor` · `GitHub Copilot` · `Pi` · `Kiro` · `Qoder` · `OpenCode` · `Hermes` · `Windsurf` · `Gemini CLI` · `Factory Droid`<br>
<sub>and any agent that reads <code>SKILL.md</code> (<a href="docs/verification.md">what was tested, and how</a>)</sub>

<br>

<img src="docs/demo.gif" alt="Archproof on notebox: the map builds itself, a connection shows the code that proves it, a flow plays and explains each step, the seven diagram types, drilling down to a function, themes, the export menu, then the photoshare example with AWS logos, its Diagrams icon-card view and the Diagrams code export" width="100%">

<sub>The demo maps <a href="examples/notebox">notebox</a>, a tiny note app written for this repo. Download <a href="examples/notebox/notebox.archproof.html"><code>notebox.archproof.html</code></a> and open it to try every feature.</sub>

</div>

<br>

## why · out of date, *or proven by code*

<img src="docs/img/fig-why.jpg" alt="Left: an architecture diagram left out of date on purpose, with one arrow drawn backwards, one connection that doesn't exist and two real connections missing. Right: the same repo mapped by Archproof, hovering an arrow to show the line of code that proves it." width="100%">

Architecture diagrams are usually right on the day someone draws them, and then the code keeps moving. AI-drawn ones can be wrong on day one. **Archproof only draws a connection between two parts of your code when it can point at the line that makes it true**, then checks every one again before the page is built. The image above is real: the [notebox](examples/notebox) example ships with a diagram left out of date on purpose, and `archproof drift` found 2 of its 5 arrows wrong and 7 real connections missing.

<br>

## 00 · three steps, *then it explains itself*

<table>
<tr>
<td width="33%" valign="top">

**1 · Install**

```bash
npx skills add NebulaTris/archproof
```

<sub>Finds your agents and installs for each of them. Other ways: <a href="#08--install-in-any-agent">every agent</a>.</sub>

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
| `scaffold.py` | the starting model: modules, evidence-backed imports, libraries, classes with line ranges |
| `validate.py` | checks the model against the schema and the code at the mapped commit |
| `coverage.py` | how much of the source the map covers, and the biggest gaps |
| `claims.py` | lists every claim for an independent check |
| `optimize_layout.py` | untangles crowded maps, keeping each group in place |
| `build.py` | validates, then writes the single HTML page; never replaces a good page with a broken one |
| `check_layout.py` | measures every map in a headless browser |
| `brand.py` | DESIGN.md / CSS / JSON tokens / Tailwind → brand theme, with a contrast check and saved profiles |
| `import_diagram.py` | a draw.io, Mermaid, Excalidraw or PlantUML diagram → a map view of proven arrows |
| `drift.py` | checks such a diagram against the code |
| `export.py` | Mermaid (every level), Excalidraw, every flow as a sequence diagram |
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

## 03 · seven diagrams, *one proven model*

Press **`D`** (or the **Diagram** button) to see the same architecture another way. Every type is drawn from the same evidence-checked boxes, arrows and flows, so none of them can drift from the code. Each one animates in and exports as PNG, SVG and Figma layers.

<table>
<tr>
<td width="33%" align="center"><img src="docs/img/theme-brand.jpg" alt="Architecture map"><br><b>Architecture map</b><br><sub>swimlanes, proven arrows, drill-down</sub></td>
<td width="33%" align="center"><img src="docs/img/type-sequence.jpg" alt="Sequence diagram"><br><b>Sequence</b><br><sub>a flow as messages over time</sub></td>
<td width="33%" align="center"><img src="docs/img/type-swimlane.jpg" alt="Swimlane diagram"><br><b>Swimlane</b><br><sub>a flow, step by step, by group</sub></td>
</tr>
<tr>
<td width="33%" align="center"><img src="docs/img/type-layers.jpg" alt="Layer stack"><br><b>Layer stack</b><br><sub>groups as layers, with calls out</sub></td>
<td width="33%" align="center"><img src="docs/img/type-matrix.jpg" alt="Dependency matrix"><br><b>Dependency matrix</b><br><sub>who calls whom; hover a cell for proof</sub></td>
<td width="33%" align="center"><img src="docs/img/type-tree.jpg" alt="Tree of every level"><br><b>Tree</b><br><sub>every level, system to function</sub></td>
</tr>
<tr>
<td colspan="3" align="center"><img src="docs/img/type-icons.jpg" alt="Diagrams (icons) view of the photoshare example: each box an icon card, with Python, JavaScript, Lambda, S3, SQS, SNS, DynamoDB and ElastiCache icons, groups as clusters" width="66%"><br><b>Diagrams (icons)</b><br><sub>icon cards, groups as clusters, the way <a href="https://diagrams.mingrammer.com">diagrams.mingrammer.com</a> draws architecture; export it as Diagrams code (<a href="#06--cloud-with-real-logos">cloud, with real logos</a>)</sub></td>
</tr>
</table>

<br>

## 04 · dark, light, *or your brand*

Six built-in themes, switched with **`T`** or the palette button. The page remembers each reader's choice.

<table>
<tr>
<td width="33%" align="center"><img src="docs/img/theme-midnight.jpg" alt="Midnight theme"><br><sub><b>Midnight</b> · dark, the default</sub></td>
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

<img src="docs/img/theme-brand.jpg" alt="The notebox map in NebulaTris's brand: near-black canvas, warm off-white text, coral accent, Playfair Display headings" width="100%">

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

`--save stripe` keeps the profile in `~/.archproof/brands/`, so every repo after that is one line: `brand.py --use stripe --write <model>`. Your brand becomes the default theme, with the six built-in themes still one click away. Fonts show when the reader has them installed (Söhne and Charlie are paid fonts, so most readers see the fallback); add a Google Fonts or Bunny Fonts stylesheet as `fontUrl` to load them for everyone.

<br>

## 05 · bring the diagram *you already have*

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
  + missing from the diagram: web/app.js → server.py (proven in code)
  + missing from the diagram: sync.py → store.py (proven in code)
```

Or just ask: *"import docs/architecture.drawio and check it against the code"*, or *"is our diagram in docs/arch.mmd still true?"*

<br>

## 06 · cloud, *with real logos*

<img src="docs/img/cloud-map.jpg" alt="The photoshare example mapped by Archproof in the NebulaTris theme: Python modules on the left, and the AWS services the code calls (ElastiCache, SNS, SQS, S3, DynamoDB) on the right, each with its AWS icon; handler.py shows the Lambda icon because Terraform runs it as a Lambda." width="100%">

When the code talks to a cloud service or a datastore, the map says so with that product's icon. The scaffold finds them on its own and proves each one:

- **in the code:** `boto3.client("s3")`, `@aws-sdk/client-sqs`, `aws-sdk-go-v2/service/dynamodb`, and clients for Redis, PostgreSQL, MySQL, MongoDB, Kafka, RabbitMQ, Elasticsearch, Google Cloud Storage, Pub/Sub, BigQuery, Firestore, Azure Blob Storage, Service Bus and Cosmos DB, each with the line that calls it;
- **in the infrastructure:** Terraform `resource` blocks for AWS, Google Cloud and Azure, and `image:` lines in docker-compose. A service the code uses is then proven twice, and a Lambda whose `handler` points at a file in the repo puts the Lambda icon on that file's box.

The icons are the ones [Diagrams](https://diagrams.mingrammer.com) uses (`aws.storage.S3`, `gcp.analytics.Pubsub`, `onprem.inmemory.Redis`…), and any box can name one with an `icon` field. With `pip install diagrams`, the build embeds the logos from that package; without it, boxes keep a plain glyph and the provider's name. Each logo sits on a small light tile, so it reads on every theme, including your DESIGN.md. Press **`D`** for the **Diagrams (icons)** view: every box as an icon card, the way Diagrams draws it, right in the page.

<table>
<tr>
<td width="50%" valign="top">

**Diagrams, as code.** Download → *Diagrams (Python)* writes the current view, or every level, as [Diagrams](https://diagrams.mingrammer.com) code: provider icons, groups as clusters, the colours and fonts of the theme on screen, and the file and line that prove each arrow as a comment after it. Run it to get a PNG (it needs `pip install diagrams` and Graphviz), or keep it in the repo as architecture-as-code.

From the command line: `export.py <model> --diagrams arch.py [--view <id>] [--render]`, in the model's brand.

The [photoshare](examples/photoshare) example (S3, SQS, SNS, DynamoDB, ElastiCache and a Lambda, written for this repo) has both.

</td>
<td width="50%" valign="top">

<img src="docs/img/cloud-diagrams.jpg" alt="The same photoshare system map exported as Diagrams code and rendered: users, the repo, and the five AWS services as icon cards in the NebulaTris colours." width="100%">

</td>
</tr>
</table>

<br>

## 07 · export *anywhere*

<table>
<tr>
<td width="55%" valign="top">

| From the **Download** button | You get |
|---|---|
| **PNG** · **SVG** | the current view, exactly as it looks, in any type and theme |
| **Figma** | copies the view as clean SVG with every colour, stroke and font written in, so Figma turns it into editable vector layers when you paste (⌘V / Ctrl+V) |
| **Excalidraw** | an editable `.excalidraw` file with bound arrows and code links |
| **Mermaid** | the map as a flowchart, or the current flow as a `sequenceDiagram` |
| **Diagrams (Python)** | the view, or every level, as [Diagrams](https://diagrams.mingrammer.com) code with provider icons, in the current theme |
| **Every level** · **Every flow** | one Markdown file of Mermaid diagrams, which GitHub, GitLab and other Mermaid-aware tools render |
| **JSON** · **HTML** | the model, or the interactive page itself |

</td>
<td width="45%" valign="top">

<img src="docs/img/export.jpg" alt="The download menu: PNG, SVG, Excalidraw, Mermaid, Figma, every level, flows as sequence diagrams, JSON and the page" width="100%">

</td>
</tr>
</table>

From the command line: `export.py <model> --mermaid out.md`, `--excalidraw out.excalidraw`, `--sequence flows.md`, `--diagrams arch.py`. If the browser blocks the clipboard, the Figma export downloads a `-figma.svg` to drag into Figma instead.

<br>

## 08 · install in *any agent*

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

## 09 · just *ask*

Ask in plain words:

> *"Map this repo."* · *"Map just `services/billing`."*<br>
> *"I'm new here. Give me a tutorial of how this codebase fits together."*<br>
> *"Update the architecture map; I've merged a few PRs."* (the skill updates the existing map from the git diff)<br>
> *"Map this repo in our brand from `DESIGN.md`."*<br>
> *"Import `docs/system.puml` and check it against the code."*<br>
> *"Give me Mermaid and Excalidraw versions too."*

What the agent does:

1. **Scaffolds** the map from the code: modules, every import with the line that proves it, libraries, classes and functions with exact line ranges. Python, JavaScript/TypeScript and Go are read automatically; other languages are mapped by hand.
2. **Writes** what each part does and why it matters, animated flows with an explanation per step, a tour and function pages.
3. **Checks** everything against the code at the current commit, measures coverage, and re-checks its own claims (with a separate sub-agent where the tool has one).
4. **Lays out, builds and measures** the page in a headless browser, then tells you where the file is and anything it couldn't confirm.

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
| Switch theme | `T` or the palette button |
| Replay the build | `B` |
| Trace / find a route | shift-click a box; shift-click a second one for the path between them |
| Search | `/` |
| Zoom and view | scroll or pinch · `⇧1` fit · `⇧0` 100% · `F` full screen · `L` legend |
| Share a view | the address keeps the view, diagram type, flow step and trace |


</details>

<br>

## 10 · open-weight *models*

Archproof doesn't depend on any one model or vendor feature: it needs an agent that can read files and run shell commands. So it's built to work with open-weight models (Qwen, Llama, DeepSeek, GLM, Kimi, gpt-oss…) served by Ollama, vLLM, llama.cpp, LM Studio or OpenRouter, from agents like Pi, OpenCode, Hermes or Codex.

- **Scripts do the exact work.** The scaffold writes structure, evidence and line ranges; the model writes words. Nothing depends on a model remembering line numbers.
- **Every check prints its own fix**, as a `fix:` line the model can act on.
- **A compact path** in `SKILL.md` for small contexts: one view at a time, validate after each.
- **Sub-agents are optional**, and `SKILL.md` is about 1,500 words.

```bash
# Pi with a local Ollama model, set in ~/.pi/agent/models.json:
# { "providers": { "ollama": { "baseUrl": "http://localhost:11434/v1", "api": "openai-completions",
#   "apiKey": "ollama", "models": [{ "id": "qwen2.5-coder:32b" }] } } }
pi --provider ollama --model qwen2.5-coder:32b "map this repo"
```

<sub>Tested so far with a stand-in OpenAI-compatible server: Pi and Codex loaded the skill and sent it to the model. It hasn't been run end to end with a real open-weight model yet. Models that edit JSON reliably will do best; smaller ones should use the compact path.</sub>

<br>

## 11 · how it *stays accurate*

1. **Every connection between parts of the code carries evidence**: the file, line and exact text of the import, call, query or publish. The validator checks that the text is really there at the mapped commit, and refuses to build while any such connection has none.
2. **Every line range is checked**: each function page must contain the function it names, or the build stops. The calls and callers it lists are checked against the function body too, and any that don't appear are flagged.
3. **Coverage is measured**: the biggest files and folders no box points at are listed.
4. **Claims are re-checked** by a reader who didn't write them. In testing this caught a summary saying a file was written only on improvement, when the code writes it every time.
5. **Placeholders can't ship** (the build stops while any are left), and the layout is measured in a real browser for lines through boxes, overlaps and crossings.

Every diagram type, export and import is drawn from this one checked model.

<br>

## 12 · *questions*

<details><summary><b>Does it change my code or send it anywhere?</b></summary><br>No. The only file it writes in your repo is the HTML page, and the scripts make no network calls. Your agent reads the code the way it reads any file you work on together; with a local model nothing leaves your machine. One thing the page itself does: when online, it loads its two fonts (Inter and JetBrains Mono) from Google Fonts, plus any brand <code>fontUrl</code> you set; offline it uses system fonts.<br><br></details>

<details><summary><b>How big a repo can it map?</b></summary><br>There's no hard limit. The skill tells the agent to split a large repo into one drill-down per module, and the validator warns when a single map passes 22 boxes, so each one reads at a glance.<br><br></details>

<details><summary><b>Which languages?</b></summary><br>The scaffold reads Python, JavaScript/TypeScript and Go. Any other language works too: the agent writes the structure by hand, and everything else (validation, coverage, diagrams, exports) works the same.<br><br></details>

<details><summary><b>Why seven diagram types and not dozens?</b></summary><br>Tools that draw from a prompt can show anything, including things that aren't true. Archproof only offers types it can derive from the code-checked model, so each one stays honest. More will come the same way.<br><br></details>

<details><summary><b>No browser on the machine?</b></summary><br>The page still builds. Only the automatic layout check and untangling are skipped, and the agent says so.<br><br></details>

<br>


<br>

<div align="center">

<img src="docs/img/fig-end.jpg" alt="Archproof: architecture diagrams that can't lie. npx skills add NebulaTris/archproof" width="100%">

**If Archproof saves you an onboarding week, [star the repo](https://github.com/NebulaTris/archproof) so other people find it.**<br>
<sub>Issues and ideas are welcome in <a href="https://github.com/NebulaTris/archproof/issues">GitHub issues</a>.</sub>

</div>

<div align="center">
<sub><a href="LICENSE">MIT licensed</a> · made by <a href="https://nebulatris.co">NebulaTris</a> · diagram-craft ideas inspired by <a href="https://github.com/cathrynlavery/diagram-design">diagram-design</a></sub>
</div>

