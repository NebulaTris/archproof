<div align="center">

# Archproof

**Architecture diagrams that can't lie.**

Point your coding agent at any repo. Archproof maps it into one interactive page, from the whole system down to a single function, then **animates how it works**: each flow plays hop by hop with a plain-English explanation and the exact line of code that makes each step true.

<img src="docs/demo.gif" alt="Archproof on notebox, a small demo app: the map building itself, hovering a connection to see the code that proves it, playing a flow as a sequence diagram, drilling down to a function, and the export menu" width="100%">

Works in **Claude Code · Codex · Cursor · GitHub Copilot · Pi · Kiro · Qoder · OpenCode · Hermes · Windsurf · Gemini CLI · Factory Droid** and any agent that reads `SKILL.md`, with frontier or open-weight models.

[Quick start](#quick-start) · [What makes it different](#what-makes-it-different) · [Diagram types](#six-diagram-types-one-proven-model) · [Your brand](#make-it-look-like-your-brand) · [Import](#start-from-a-diagram-you-already-have) · [Export](#download-and-convert) · [Install per agent](#install-per-agent) · [Open-weight models](#open-weight-models)

</div>

---

## Quick start

**1. Install** (one command, finds every agent on your machine):

```bash
npx skills add NebulaTris/archproof
```

**2. Ask** your agent, in the repo you want mapped:

```text
map this repo
```

**3. Open** the page it writes, `<repo>.archproof.html`, in any browser. Press **▶ Take the tour → Autoplay**, or open it with `#tutorial` at the end of the address, and watch it explain itself.

That's it. No server, no account, nothing leaves your machine. You need `python3` and `git`; a Chrome-family browser lets it check its own layout.

> Prefer a plugin? `/plugin marketplace add NebulaTris/archproof` in Claude Code, `codex plugin marketplace add NebulaTris/archproof` in Codex, `pi install https://github.com/NebulaTris/archproof` in Pi. [Every agent →](#install-per-agent)

---

## What makes it different

| | |
|---|---|
| **It animates how the code works** | Flows like *save a note* or *a request comes in* play hop by hop. Each step floats a card on the map: what happens, how, and the line of code that proves it (`server.py:28 · note = store.save(...)`). The same flow runs as a sequence diagram beside it (`Q`). |
| **A tutorial that plays itself** | The tour can autoplay: each map **builds itself** (groups, then boxes column by column, then every arrow drawn from its source), its flow plays, and it moves on to the next level. Great for onboarding, demos and screen recordings. `B` replays any build. |
| **Every arrow is proven** | Each connection carries the exact file, line and code that makes it true, checked against the code at a pinned commit. Hover any arrow to see it. If the code doesn't prove it, it isn't drawn. |
| **System → function** | Four levels: system, components, classes, one function (with its steps in plain words). Click ⊕ to drill in, `Esc` to go back. |
| **Checks old diagrams** | Point it at your team's Mermaid, Excalidraw, draw.io or PlantUML diagram: it lists boxes that no longer exist, arrows that are wrong or backwards, and connections the diagram misses. |
| **One self-contained file** | Opens offline, sends as an attachment, works in any browser, readable by keyboard and screen reader. |

Also: focus boxes, *why it matters* on every part, trace and route (shift-click), search (`/`), code links to GitHub/GitLab/Bitbucket or straight into VS Code, Cursor, IntelliJ or Zed.

---

## Six diagram types, one proven model

Press **D** (or the **Diagram** button) to see the same architecture another way. Every type is drawn from the same evidence-checked boxes, arrows and flows, so none of them can drift from the code.

| Type | Shows | Best for |
|---|---|---|
| **Architecture map** | boxes in swimlanes, proven arrows, drill-down | the big picture |
| **Sequence** | a flow as messages over time, with a note per step | how a request or job moves |
| **Swimlane** | a flow step by step, laid out by team or layer | handoffs between parts |
| **Layer stack** | groups as layers, top to bottom, with calls out | explaining layering to non-engineers |
| **Dependency matrix** | who calls whom; hover a cell for the proof | spotting coupling and hubs |
| **Tree** | every level from system to single function | finding your way around |

Each one animates in, exports to PNG, SVG and Figma, and sequence and swimlane also export as Mermaid.

---

## Make it look like your brand

Bring your `DESIGN.md`, CSS tokens, a JSON token file or a Tailwind config and the map takes your colours and fonts:

```text
map this repo in our brand, using docs/DESIGN.md
```

Under the hood that's `scripts/brand.py`. It finds your background, text, accent, surface, muted and border colours plus your body, heading and code fonts, checks contrast (WCAG AA), and makes them the map's default theme. Save it once (`--save acme`) and reuse it on every repo (`--use acme`). Six built-in themes are there too: Midnight, Daylight, Blueprint, Paper, High contrast and Editorial (`T` cycles).

---

## Start from a diagram you already have

Already have an architecture diagram? Import it, and keep your team's boxes and names:

```text
import docs/architecture.drawio into the map and check it against the code
```

`scripts/import_diagram.py` reads **draw.io** (`.drawio`, `.xml`, `.drawio.svg`, `.drawio.png`), **Mermaid** (`.mmd` or Markdown), **Excalidraw** and **PlantUML** (`.puml`). It adds a view drawn in your diagram's words. Arrows the code proves stay, with evidence. Backwards arrows are turned round. Arrows the code doesn't prove are left out and listed. Connections you missed are added. The same readers power the drift check.

---

## Download and convert

From the **Download** button:

| Format | What you get |
|---|---|
| **PNG** / **SVG** | The current view as an image, exactly as it looks (any diagram type, any theme). |
| **Figma** | Copies the current view with every colour, stroke and font baked in. Press ⌘V / Ctrl+V in Figma and each box, line and label arrives as an editable layer. If the clipboard is blocked, it downloads a `-figma.svg` instead. |
| **Excalidraw** | An editable `.excalidraw` file: boxes, swimlanes and bound arrows at the chart's positions, with code links. |
| **Mermaid** | The current map as a flowchart (or the current flow as a `sequenceDiagram`). |
| **Mermaid, every level** / **Flows as sequence diagrams** | One Markdown file per kind, ready for GitHub, Notion or Confluence. |
| **Model (JSON)** / **This page** | The whole model, or the interactive HTML to send to someone. |

From the command line: `export.py <model> --mermaid out.md`, `--excalidraw out.excalidraw`, `--sequence flows.md`.

---

## Install per agent

`npx skills add NebulaTris/archproof` covers almost everything. Here is each agent's own way, all tested on the repo except where marked:

| Agent | Install | Then |
|---|---|---|
| **Any Agent Skills host** (Cursor, Copilot, Gemini CLI, Windsurf, Amp, Cline, Droid, Kiro, Qoder…) | `npx skills add NebulaTris/archproof` | ask *"map this repo"* |
| **Claude Code** | `/plugin marketplace add NebulaTris/archproof` then `/plugin install archproof@archproof` | `/archproof` or ask |
| **Codex** | `codex plugin marketplace add NebulaTris/archproof` then `codex plugin add archproof@archproof` | `$archproof` or ask |
| **Pi** | `pi install https://github.com/NebulaTris/archproof`, then `/reload` | `/skill:archproof` or ask |
| **GitHub Copilot** | `npx skills add NebulaTris/archproof -a github-copilot` (or copy to `~/.copilot/skills/archproof`) | ask |
| **Cursor** | `npx skills add NebulaTris/archproof -a cursor` (or `~/.cursor/skills/archproof`) | `/archproof` or ask |
| **Kiro** | `npx skills add NebulaTris/archproof -a kiro-cli`, or import `https://github.com/NebulaTris/archproof/tree/main/skills/archproof` in Kiro | ask |
| **Qoder** | `npx skills add NebulaTris/archproof -a qoder` (a `.qoder-plugin` manifest is included, untested) | ask |
| **OpenCode** | `npx skills add NebulaTris/archproof -a opencode` (or `~/.config/opencode/skills/archproof`) | ask |
| **Hermes** | `npx skills add NebulaTris/archproof -a hermes-agent` (or `~/.hermes/skills/archproof`) | `/skills` or ask |
| **Claude** (desktop/web) | Settings → Capabilities → Skills → Upload skill (zip `skills/archproof`) | ask |
| **From a clone** | `git clone https://github.com/NebulaTris/archproof && ./archproof/install.sh` (every agent found), `install.sh codex pi` (just those), `install.sh --project` (into the current repo for your team) | |

Check the setup any time: `python3 <skills folder>/archproof/scripts/doctor.py`.

> **Tested:** the skill passes `agentskills validate`. `claude plugin validate` passes, and the Claude Code and Codex marketplaces install it end to end. `pi install` loads it into Pi's skill list. `npx skills add` installs it for Cursor, Copilot, Droid, Gemini CLI, Kiro, Qoder and Windsurf. Hermes and OpenCode list it. The Qoder and Factory plugin manifests and Copilot's plugin marketplace are included but untested.
> **While the repo is private**, remote installs need your GitHub access (git credentials or `gh auth login`).

---

## Use it

Ask in plain words:

- *"Map this repo."* · *"Map the `services/billing` folder."*
- *"I'm new here. Give me a tutorial of how this codebase fits together."*
- *"Update the architecture map; I've merged a few PRs since."* (it updates from the git diff)
- *"Is our diagram in `docs/arch.mmd` still true?"* · *"Import `docs/system.puml` and check it."*
- *"Map this repo in our brand from `DESIGN.md`, and give me Mermaid and Excalidraw versions too."*

What the agent does:

1. **Scaffolds** the map straight from the code: modules, every import with the line that proves it, libraries, classes and functions with exact line ranges (Python, JavaScript/TypeScript and Go; other languages are mapped by hand).
2. **Reads and writes**: replaces placeholders with what each part does and why it matters, writes animated flows with an explanation per step, a tour and function pages.
3. **Validates** everything against the code at the current commit, checks coverage, and checks its own claims (with a separate sub-agent where the tool has one).
4. **Untangles, builds and measures** the layout in a headless browser, then tells you where the file is and anything it couldn't confirm.

The page lands in the repo root as `<repo>.archproof.html`. The model is kept in `~/.archproof/maps/<repo>.json`, so the next run is an update. Nothing else in your repo is touched.

---

## Open-weight models

Archproof doesn't depend on any one model or vendor feature. It runs anywhere an agent can read files and run shell commands, including open-weight models (Qwen, Llama, DeepSeek, GLM, Kimi, gpt-oss…) served through Ollama, vLLM, llama.cpp, LM Studio or OpenRouter and used from Pi, OpenCode, Hermes, Codex or Cursor.

It's built so smaller models succeed:

- **The scripts do the hard, exact parts.** `scaffold.py` writes the structure, evidence and line ranges; the model writes words. Nothing depends on a model remembering line numbers.
- **Every check prints its own fix.** Each problem comes with a `fix:` line the model can act on directly.
- **A compact path** in `SKILL.md` for small contexts: one view at a time, validate after each, never rewrite the whole model.
- **Sub-agents are optional.** The claim check uses one where the host has it and runs inline otherwise.
- **Short instructions:** `SKILL.md` is about 1,500 words, well under the ~5,000-token budget hosts like Hermes recommend.

Example: Pi with a local Ollama model

```json
// ~/.pi/agent/models.json
{ "providers": { "ollama": { "baseUrl": "http://localhost:11434/v1", "api": "openai-completions", "apiKey": "ollama",
  "models": [{ "id": "qwen2.5-coder:32b" }] } } }
```

```bash
pi --provider ollama --model qwen2.5-coder:32b "map this repo"
```

For good maps, use a model that can reliably edit JSON and follow multi-step instructions (roughly 30B+ coding models). Smaller ones work best on the compact path.

---

## Reading the map

| Do | How |
|---|---|
| See what a box is | Hover it (or Tab to it). The side panel shows what it does, why it matters, its code path, members and connections. |
| See why a line exists | Hover the line: the panel shows the code that proves it, with a link. |
| Drill in / back out | Click a box with ⊕ or press Enter on it / press `Esc` or use the breadcrumbs. |
| Take the tour | **Take the tour**, top right; **▶ Autoplay** in the card plays it as a tutorial. |
| Change diagram type | **Diagram** button, bottom right, or `D`. |
| Play a flow | Pick one in the bottom bar. `←` `→` step, `space` plays, `Q` shows it as a sequence diagram. |
| Replay the build | `B`. |
| Trace / route | Shift-click a box; shift-click another to find the path between them. |
| Find something | `/`, then type. |
| Change theme | Palette button, bottom right, or `T`. |
| Download or convert | Download button, bottom right. |
| Pan and zoom | Drag or scroll; `⌘`/`Ctrl` + scroll or pinch to zoom; `⇧1` fits, `⇧0` is 100%. |
| Share a view | The URL keeps the view, flow step and trace. |

---

## Check an existing diagram (drift)

Most architecture diagrams are drawn once and slowly stop being true. Archproof can tell you how far yours has drifted:

```bash
python3 skills/archproof/scripts/drift.py ~/.archproof/maps/myrepo.json docs/architecture.mmd
```

```
mermaid diagram: 7/7 boxes match the code map, 3/5 arrows are proven by code
  ✗ search.py → server.py: drawn the wrong way round: the code goes server.py → search.py
  ✗ app.js → store.py: no such connection in the code map
  + missing from the diagram: web/app.js → server.py (proven in code)
  + missing from the diagram: sync.py → store.py (proven in code)
```

That's real output on `examples/notebox/docs/architecture.mmd`. It reads Mermaid (`.mmd`, or Markdown with mermaid blocks), Excalidraw (`.excalidraw`), draw.io (`.drawio`, `.xml`, `.drawio.svg`, `.drawio.png`) and PlantUML (`.puml`). Exit code 1 when there's drift, so it can run in CI. To redraw the diagram as a proven map instead, use `import_diagram.py` ([above](#start-from-a-diagram-you-already-have)).

---


## How it stays accurate

1. **Every connection carries evidence**: the file, line and exact text of the import, call, query or publish. The validator checks that text is really there at the mapped commit; unproven edges are flagged and dropped.
2. **Every line range is checked**: each function page must name a function inside its lines; listed calls must appear in its body (including calls that don't name the function, like PyTorch's `model(x)` running `forward`); linked callers must really call it.
3. **Coverage is measured**: `coverage.py` lists the biggest source files and folders no box points at.
4. **Claims are re-checked**: `claims.py` lists every claim, and a reader who didn't write them checks each one against the code. In testing this caught a real mistake: a summary claimed a file was only written on improvement, when the code writes it every time.
5. **Placeholders can't ship**: anything the agent didn't fill in is flagged.

All of it runs against the code **as committed** at a pinned commit.

---

## How it works

```
repo ──scaffold.py──▶ model.json ◀── the agent writes what each part does
                          │
          validate.py · coverage.py · claims.py   (checked against the code)
                          │
     optimize_layout.py ──▶ build.py ──▶ <repo>.archproof.html ──▶ check_layout.py
                          │
  export.py (Mermaid, Excalidraw, sequence) · drift.py / import_diagram.py (existing diagrams) · brand.py
```

Scripts write the structure, the agent writes the meaning, a fixed renderer (`assets/template.html`, inline SVG and vanilla JS, no dependencies) draws it. Every fact sits in plain JSON next to a file, line range or evidence string that a script can verify.

| Script | Does |
|---|---|
| `repo_info.py` | Repo name, commit, source-link base, output paths. |
| `scaffold.py` | Starting model from the code: modules, evidence-backed imports, libraries, classes with line ranges. |
| `validate.py` | Checks the model against the schema and the code at the mapped commit. |
| `coverage.py` | How much of the source the map covers, and the biggest gaps. |
| `claims.py` | Lists every claim for an independent check; `--changed` lists only what changed. |
| `optimize_layout.py` | Untangles crowded maps, keeping each group in place. |
| `build.py` | Validates, then embeds the model into the renderer. Never replaces a good chart with a broken one. |
| `check_layout.py` | Measures every map in a headless browser for lines through boxes, overlaps and crossings. |
| `export.py` | Mermaid (every level), Excalidraw, and every flow as a Mermaid sequence diagram. |
| `drift.py` | Checks a Mermaid, Excalidraw, draw.io or PlantUML diagram against the code. |
| `import_diagram.py` | Turns such a diagram into a map view in its own words, keeping only proven arrows. |
| `brand.py` | Reads a DESIGN.md, CSS, JSON tokens or Tailwind config into a brand theme, with a contrast check. |
| `doctor.py` | Checks python, git, the browser and where the skill is installed. |

The model format is in [`skills/archproof/references/schema.md`](skills/archproof/references/schema.md); the mapping method in [`skills/archproof/references/mapping-guide.md`](skills/archproof/references/mapping-guide.md).

---

## FAQ

**Does it change my code?** No. The only file it writes inside the repo is the HTML chart. No code edits, no commits.

**Does it send my code anywhere?** No. The scripts make no network calls. Your agent reads the code the way it reads any file you work on with it (with a local model, nothing leaves your machine at all).

**How big a repo can it map?** Any size: large repos are split into one drill-down per module. Each map stays around 22 boxes or fewer so it reads at a glance.

**What languages?** The scaffold reads Python, JavaScript/TypeScript and Go. Any other language works too; the agent builds the structure by hand, and validation, coverage and everything else work the same.

**Why not 45 diagram types like diagram-design?** Those are drawn from a prompt, so they can show anything, including things that aren't true. Archproof's six types are all derived from the same evidence-checked model, so each one stays honest. More types will come the same way.

**No browser on the machine?** The map still builds; only the automatic layout check and untangling are skipped, and the agent says so.
