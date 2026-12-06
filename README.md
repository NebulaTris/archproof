<div align="center">

# Archproof

**Architecture diagrams that can't lie.**

An agent skill that turns any repository into one interactive architecture map: from the whole system down to a single function, with every connection proven by real code.

Works in **Claude** · **Claude Code** · **Codex** · **Cursor** · **Pi** · **OpenCode** · **Hermes**, with frontier or open-weight models

<img src="docs/demo.gif" alt="Archproof on notebox, a small demo app: the map building itself, the guided tour, hovering a connection to see the code that proves it, playing a flow as a sequence diagram, drilling down to a function and opening the download menu" width="100%">

The demo maps [notebox](examples/notebox), a tiny note app written for this repo: 10 files, 4 levels, every connection proven

[What you get](#what-you-get) · [Install](#install) · [Use it](#use-it) · [Open-weight models](#open-weight-models) · [Reading the map](#reading-the-map) · [Check an existing diagram](#check-an-existing-diagram-drift) · [Download and convert](#download-and-convert) · [How it stays accurate](#how-it-stays-accurate) · [How it works](#how-it-works)

</div>

---

## What you get

Ask your agent to *"map this repo"*. A few minutes later you have **one HTML file** in the repo root (`<repo>.archproof.html`) that opens in any browser, offline, with nothing to install.

| | |
|---|---|
| **Four levels** | System → components → classes → one function. Click a box marked ⊕ (or Tab to it and press Enter) to drill in; `Esc` goes back up. |
| **Proven connections** | Every line between two parts of the code carries the exact line that makes it true. Hover it to see the code and jump to it. |
| **Playable flows** | "A request comes in", "train a model": press play and watch it move hop by hop. A note floats over each hop, and the rest of the map stays readable. |
| **Guided tour, or a tutorial that plays itself** | A 4–8 stop walk for a first-time reader. Press **▶ Autoplay** (or open the file with `#tutorial`) and it runs like a short tutorial: each map builds itself box by box, arrows draw from their source, flows play, then it moves on. `B` replays the build on any map. |
| **Flows as sequence diagrams** | Any playing flow opens as a sequence diagram beside the map (`Q`), in step with the animation; click a message to jump to it. Export it as SVG or Mermaid. |
| **Focus** | One or two boxes per map carry the accent colour: the parts that matter most. Everything else stays quiet. |
| **Why it matters** | Each main part says what it does *and* what breaks without it, so engineers and non-engineers can read the same map. AI parts get an **AI** badge. |
| **Trace and route** | Shift-click a box to light up everything it reaches, upstream or downstream; shift-click a second box to find the path between them. |
| **Six themes, or yours** | Midnight, Daylight, Blueprint, Paper, High contrast and **Editorial** (light, one coral accent, no glow: for docs and print). Or give it your brand colours and font. `T` cycles. |
| **Download and convert** | PNG, SVG, **Excalidraw**, **Mermaid**, **Figma** (copy, paste, editable layers), sequence diagrams, the model as JSON, or the page itself. |
| **Drift check** | Point it at your team's existing Mermaid, Excalidraw or draw.io diagram: it tells you which boxes and arrows the code still backs up. |
| **Accessible** | Screen readers get each map's title and a description; every box is reachable by keyboard. |
| **Code links** | Every box links to its file and lines on GitHub, GitLab or Bitbucket, or opens it in VS Code, Cursor, IntelliJ or Zed. |

Nothing leaves your machine: the scripts make no network calls, and the chart is a single self-contained file.

---

## Install

The skill is the `archproof/` folder (`SKILL.md`, `scripts/`, `assets/`, `references/`). It follows the open [Agent Skills](https://agentskills.io) format, so every agent below reads the same folder; only the location differs. You need `python3` and `git`; a Chromium-family browser (Chrome, Chromium, Edge, Brave) enables the automatic layout check.

### One command, every agent

```bash
git clone https://github.com/<you>/archproof /tmp/archproof
/tmp/archproof/archproof/install.sh            # every agent found on this machine
/tmp/archproof/archproof/install.sh codex pi   # or name them: claude codex pi opencode hermes cursor agents
/tmp/archproof/archproof/install.sh --project  # or into the current repo, for your whole team
```

Then check the setup: `python3 ~/.agents/skills/archproof/scripts/doctor.py`.

### Or copy the folder yourself

| Agent | For you (every project) | For one repo | How to invoke |
|---|---|---|---|
| **Claude** (desktop/web) | Settings → Capabilities → Skills → **Upload skill** (zip the folder) | — | Ask for an architecture map |
| **Claude Code** | `~/.claude/skills/archproof` | `.claude/skills/archproof` | `/archproof` or ask |
| **Codex** (CLI, IDE, app) | `~/.codex/skills/archproof` | `.agents/skills/archproof` | `$archproof`, `/skills`, or ask |
| **Cursor** | `~/.agents/skills/archproof` (also reads `~/.claude/skills`, `~/.codex/skills`) | `.cursor/skills/archproof` | `/archproof` or ask |
| **Pi** | `~/.pi/agent/skills/archproof` or `~/.agents/skills/archproof` | `.pi/skills/archproof` or `.agents/skills/archproof` | `/skill:archproof` or ask |
| **OpenCode** | `~/.config/opencode/skills/archproof` (also reads `~/.claude/skills`, `~/.agents/skills`) | `.opencode/skills/archproof` | ask; it loads via the skill tool |
| **Hermes** | `~/.hermes/skills/archproof` | — | `/skills`, or ask |
| **Anything else** reading `SKILL.md` | its skills folder | | |

Restart the agent after installing. The skill finds its scripts relative to its own `SKILL.md`, so it works from any of these locations.

> **Tested:** the folder validates with the Agent Skills reference validator (`agentskills validate`), and the real agents discover it: `hermes skills list`, `opencode debug skill`, and both Pi and the Codex CLI list it in the skills they send to the model.

---

## Use it

Ask in plain words:

- *"Map this repo."*
- *"Make an architecture map of the `services/billing` folder."*
- *"I'm new here. Give me a clickable overview of how this codebase fits together."*
- *"Update the architecture map; I've merged a few PRs since."* (it updates from the git diff instead of starting over)
- *"Is our architecture diagram in `docs/arch.mmd` still true?"*
- *"Map this repo in our brand colours, and give me Mermaid and Excalidraw versions too."*

What the agent does:

1. **Scaffolds** the map straight from the code: modules, every import between them with the line that proves it, the libraries used, classes and functions with exact line ranges (Python, JavaScript/TypeScript, Go; other languages are mapped by hand).
2. **Reads and writes**: replaces every placeholder with what the code does and why it matters, regroups boxes, adds the stores, services and actors the code talks to, writes flows, a tour and function pages.
3. **Validates** everything against the code at the current commit and fixes what it flags.
4. **Checks coverage**, so no big part of the code is left out.
5. **Checks its own claims** against the code, with a separate sub-agent where the tool has one.
6. **Untangles, builds and measures** the layout in a headless browser.
7. Tells you where the file is and anything it couldn't confirm.

The chart lands in the repo root as `<repo>.archproof.html`. The model is kept in `~/.archproof/maps/<repo>.json`, so the next run is an update. Nothing else in your repo is touched.

---

## Open-weight models

Archproof doesn't depend on any one model or vendor feature. It runs anywhere an agent can read files and run shell commands, including open-weight models (Qwen, Llama, DeepSeek, GLM, Kimi, gpt-oss…) served through Ollama, vLLM, llama.cpp, LM Studio or OpenRouter and used from Pi, OpenCode, Hermes, Codex or Cursor.

It's built so smaller models succeed:

- **The scripts do the hard, exact parts.** `scaffold.py` writes the structure, evidence and line ranges; the model writes words. Nothing depends on a model remembering line numbers.
- **Every check prints its own fix.** Each problem comes with a `fix:` line the model can act on directly.
- **A compact path** in `SKILL.md` for small contexts: one view at a time, validate after each, never rewrite the whole model.
- **Sub-agents are optional.** The claim check uses one where the host has it and runs inline otherwise.
- **Short instructions:** `SKILL.md` is about 1,300 words, well under the ~5,000-token budget hosts like Hermes recommend.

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
| Take the tour | **Take the tour**, top right. |
| Play a flow | Pick one in the bottom bar. `←` `→` step, `space` plays. |
| Trace / route | Shift-click a box; shift-click another to find the path between them. |
| Find something | `/`, then type. |
| Change theme | Palette button, bottom right, or `T`. |
| Download or convert | Download button, bottom right. |
| Pan and zoom | Drag or scroll; `⌘`/`Ctrl` + scroll or pinch to zoom; `⇧1` fits, `⇧0` is 100%. |
| Share a view | The URL keeps the view, flow step and trace. |

**Your brand.** Add your colours and font to the model and they become the default theme:

```json
"brand": { "name": "Acme", "paper": "#ffffff", "ink": "#111827", "accent": "#e4572e", "font": "Inter" }
```

Ask the agent to take them from your site or CSS.

---

## Check an existing diagram (drift)

Most architecture diagrams are drawn once and slowly stop being true. Archproof can tell you how far yours has drifted:

```bash
python3 archproof/scripts/drift.py ~/.archproof/maps/myrepo.json docs/architecture.mmd
```

```
mermaid diagram: 7/8 boxes match the code map, 4/8 arrows are proven by code
  ? box not in the code map: 'S3 bucket' (stale, renamed, or not code?)
  ✗ model.py → train.py: drawn the wrong way round: the code goes train.py → model.py
  ✗ sample.py → Weights & Biases: no such connection in the code map
  + missing from the diagram: train.py → train.bin / val.bin (proven in code)
```

It reads Mermaid (`.mmd`, or Markdown with mermaid blocks), Excalidraw (`.excalidraw`) and draw.io (`.drawio`, compressed or not). Exit code 1 when there's drift, so it can run in CI.

---

## Download and convert

From the **Download** button in the chart:

| Format | What you get |
|---|---|
| **PNG** / **SVG** | The current map as an image, exactly as it looks now (try the Editorial theme for docs). |
| **Excalidraw** | The current map as an editable `.excalidraw` file: boxes, swimlanes and bound arrows at the chart's positions, with code links. |
| **Mermaid** | The current map as a `.mmd` flowchart, swimlanes as subgraphs. |
| **Figma** | Copies the current map as clean SVG with every colour, stroke and font baked in. Press ⌘V / Ctrl+V in Figma and each box, line and label arrives as an editable layer. Where the clipboard is blocked, it downloads `-figma.svg` instead (drag it into Figma). |
| **Mermaid, every level** | One Markdown file with a diagram per level, ready for GitHub, Notion or Confluence. |
| **Flows as sequence diagrams** | One Markdown file with a Mermaid `sequenceDiagram` per flow. A playing flow's panel also exports its own SVG or `.mmd`. |
| **Model (JSON)** | The whole architecture model. |
| **This interactive page** | The HTML file itself, to send to someone. |

Where downloads are blocked (some hosted viewers), the chart opens a preview to save from instead. From the command line:

```bash
python3 archproof/scripts/export.py ~/.archproof/maps/myrepo.json --mermaid architecture.md
python3 archproof/scripts/export.py ~/.archproof/maps/myrepo.json --excalidraw system.excalidraw [--view comp]
```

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
            export.py (Mermaid, Excalidraw) · drift.py (check an existing diagram)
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
| `export.py` | Mermaid and Excalidraw. |
| `drift.py` | Checks a Mermaid, Excalidraw or draw.io diagram against the code. |
| `doctor.py` | Checks python, git, the browser and where the skill is installed. |

The model format is in [`archproof/references/schema.md`](archproof/references/schema.md); the mapping method in [`archproof/references/mapping-guide.md`](archproof/references/mapping-guide.md).

---

## FAQ

**Does it change my code?** No. The only file it writes inside the repo is the HTML chart. No code edits, no commits.

**Does it send my code anywhere?** No. The scripts make no network calls. Your agent reads the code the way it reads any file you work on with it (with a local model, nothing leaves your machine at all).

**How big a repo can it map?** Any size: large repos are split into one drill-down per module. Each map stays around 22 boxes or fewer so it reads at a glance.

**What languages?** The scaffold reads Python, JavaScript/TypeScript and Go. Any other language works too; the agent builds the structure by hand, and validation, coverage and everything else work the same.

**No browser on the machine?** The map still builds; only the automatic layout check and untangling are skipped, and the agent says so.
