---
name: archproof
description: Builds a code-proven, interactive HTML architecture map of any repo. Drill from the system to single functions, play request flows, take a self-playing tour, and hover any arrow to see the exact line of code that proves it. Reads Java, Kotlin, Go, Rust, Python and JS/TS; draws ERDs, state lifecycles and timelines from code; 14 diagram types; finds cycles, hubs and layer breaks; maps what a PR changes; checks diagrams for drift; writes a one-page brief; exports PNG, SVG, Mermaid, Excalidraw and Figma. Use when the user says map this repo, make an architecture diagram of this service, how does this codebase fit together, onboarding map or visual overview for a new joiner, trace a request from the API to the database, draw the ERD, show the status lifecycle, what does this PR change in the architecture, is our architecture diagram still true, what changed since commit X, find dependency cycles or god classes, write an architecture brief for Confluence, refresh the archproof map, or /archproof.
compatibility: Needs python3, git and the diagrams package, which setup.py installs once. A Chromium-family browser enables the layout check; without one the chart still builds. Works in any agent that can read files and run shell commands, with any capable model, including open-weight ones. No network calls after setup, no MCP servers required.
---

# Archproof

Builds one self-contained HTML file: an interactive, drill-down map of a repo. Scripts read the code and write the structure; you read the code and write the words; a fixed renderer draws it. Nothing is drawn until it is checked against the code.

`SKILL_DIR` is the folder containing this file. Run every script as `python3 SKILL_DIR/scripts/<name>.py`. The scripts make no network calls, except `setup.py`, which installs the `diagrams` package from PyPI once. If a step fails for a reason you can't fix, run `doctor.py` and report what it says. Set `ARCHPROOF_HOME` to an absolute path to move the saved maps and brands (default `~/.archproof`).

## Route the request first

| The user asks for… | Do | Read |
|---|---|---|
| a map / onboarding tutorial of a repo | Workflow below | `references/mapping-guide.md` once |
| an update after code changed | Workflow; step 1 finds the saved map | mapping-guide §7 |
| what a PR / branch changes | `pr.py` | `references/pr.md` |
| "is our diagram still true?" (Mermaid, draw.io, Excalidraw, PlantUML) | build or update the map, then `drift.py <map> <diagram>` | — |
| connections added or removed between two commits | `drift.py <map> --base <sha> [--head <sha>]` | — |
| architecture smells: cycles, hubs, god files, layer breaks | `diagnose.py <map> <repo> --write` | schema.md "Diagnosis" section |
| an ERD, state diagram or timeline | Workflow; the scaffold writes `erd`, `lifecycle` and `timeline` views (timeline needs 3+ commits touching the folder) | schema.md "ERD view", "Lifecycle view", "Timeline view" |
| our brand / DESIGN.md | `brand.py` after step 2 | — |
| an existing diagram imported | `import_diagram.py` after step 2 | — |
| a one-page brief for Confluence or a PR | `export.py <map> --brief out.html` | — |
| Mermaid, Excalidraw, Diagrams code | `export.py` | — |

Load a reference only when its row applies. Examples teach the shape of the JSON, not facts about this repo: never copy names, files or lines from them.

## Rules that keep the map true

1. Every claim comes from code you opened. Never infer a part, call or store from a folder name or README alone.
2. Every edge between two parts of the repo carries `evidence` (file, line, exact text). An edge you cannot prove is dropped.
3. Line ranges come from the scaffold, a parser or `grep -n`, never from memory.
4. Function pages list only real callers and callees.
5. Replace every `TODO` the scaffold leaves.
6. Say what you could not confirm. Never say the layout or visuals were reviewed unless the check ran (or a person or image-reading reviewer looked); say "skipped" when it was.

## Workflow

0. **Set up, once per machine.** Run `doctor.py`. If it reports `✗ diagrams`, run `setup.py` (it installs `diagrams` into `~/.archproof/pylib`, no admin rights) and continue; tell the user if it fails. If Graphviz is missing, setup prints the install command: pass it on, but keep going, since only the Diagrams PNG render needs it.
1. **Locate.** `repo_info.py <repo>` prints `mapPath`, `mapExists`, `mappedCommit` and `htmlPath`. If `mapExists`, update that model from `git -C <repo> diff --stat <mappedCommit> HEAD` instead of starting over.
2. **Scaffold.** `scaffold.py <repo>` writes a valid starting model to `mapPath`:
   - modules and every import between them, with evidence;
   - libraries, and the cloud services and datastores the code talks to;
   - class maps with exact line ranges;
   - `erd` views from ORM models and migrations, `lifecycle` views from status enums and their guarded transitions, and a `timeline` view from git (skipped, with a note, when fewer than 3 commits touch the folder);
   - `TODO` placeholders.
   It reads Python, JS/TS, Java, Kotlin, Go and Rust (`references/languages.md` lists the limits). For other languages, write the model by hand from `references/schema.md`.
3. **Read and write.** Edit the model view by view, using small targeted edits or a short script, never by retyping the whole file:
   - Open the code each box points at, and replace its `TODO` with 1–2 plain sentences (`summary`) and, on levels 1–2, why it matters (`why`).
   - Rename, merge or regroup boxes so each level reads well.
   - Add the stores, services and actors the code reveals.
   - Write 1–3 `flows` per level-1/2 map, each step with a `note` and an `explain`.
   - Write 4–8 `tour` stops and 5–15 function pages.
   - Mark 1–2 `focus` boxes per map, and give cloud and product boxes an `icon`.
   - Check the scaffold's ERD and lifecycle views against the code: drop entities or states a newcomer doesn't need, and keep every relation and transition proven. Link them from boxes with `opens` (the database box → its `erd`, the status class → its `lifecycle`).
   - A function page's `parent` must be a level-3 view.
4. **Finalize.** `finalize.py <mapPath> <repo> <htmlPath>` runs every gate in order and stops at the first failure: validate → coverage (advisory) → diagnose (advisory) → build → layout check. It writes `<repo>.archproof.receipt.json` next to the page.
   - Exit 0 means every gate passed. Exit 2 means the page built but the layout wasn't checked (no browser), so say so. Exit 1 means a gate failed; each diagnostic names its `code`, `where` and a `fix:`.
   - **Repair rule:** change only what a diagnostic names, then re-run. If the same `code` at the same `where` survives two repairs, stop trying, leave it, and report it as a gap.
   - Layout errors: move `col`/`row` as the `fix:` says. If a map still fails after two rounds, run `optimize_layout.py <mapPath> --write`, then split the map or drop weak edges.
5. **Coverage and diagnosis.** Read the advisory results in the receipt. Add what a newcomer needs from the biggest uncovered folders, and skip tests and generated code. Mention real diagnosis findings in your report; run `diagnose.py <mapPath> <repo> --write` if the user wants them shown on the map (key `G`).
6. **Check the claims.** `claims.py <mapPath> > claims.txt`, then check each claim by the rules in `references/verify.md`, using a separate sub-agent if your environment has one. Fix what's wrong and finalize again with `--claims verdicts.jsonl`, which records the counts in the receipt. Skip only for a quick sketch, and say so.
7. **Report:**
   - the HTML path and how to open it;
   - the levels, flows and extra views;
   - the receipt's gate results, exactly as written (including `skipped`);
   - coverage, and the claim-check result;
   - anything unconfirmed.
   Then one line on what readers can do: `#tutorial` autoplays the tour, `D` switches the diagram type, `T` the theme, `G` shows the diagnosis, and Download has PNG/SVG/Figma/Mermaid/Excalidraw/Diagrams. Keep the report short, and don't recap the commands you ran.

### Compact path (small context or smaller models)

Do one view at a time: `repo_info` → `scaffold` → for each view, open its files, replace its TODOs and run `validate.py <mapPath> <repo>` → `finalize`. Skip step 6 and say so. Keep each edit small. Never rewrite the whole model in one go.

## Other tasks

- **PR change map:** `pr.py <repo> --base <sha> [--head <sha>] [--model <mapPath>] [--out <dir>]`. It writes `pr.archproof.html`, a model with `change` marks, and `pr-pack.md`.
  - To post the pack, put it in the PR description or a comment, replacing only the block between the `archproof-pr` markers (`pr.py --splice <body.md> <pr-pack.md>`): use `gh` on GitHub, or the Bitbucket MCP tools or `twg` on Bitbucket.
  - Post only when the user asks. Details are in `references/pr.md`.
- **Drift:** `drift.py <mapPath> <diagram>` checks a team's diagram against the code. `drift.py <mapPath> --base <sha>` lists the proven connections added and removed since a commit. `--check` exits 1 for CI.
- **Import:** `import_diagram.py <repo> <diagram>` adds a view in the team's own boxes, keeping only the arrows the code proves.
- **Export:** `export.py <mapPath>` with one of:
  - `--mermaid out.md` (every level, including `erDiagram`, `stateDiagram-v2` and `timeline`);
  - `--excalidraw out.excalidraw`;
  - `--sequence flows.md`;
  - `--diagrams arch.py [--render]`;
  - `--brief out.html|out.md`.
- **Brand:** `brand.py <DESIGN.md|tokens.json|tailwind.config.js|theme.css> --write <mapPath> --name "<Brand>"`, with `--save <name>` to reuse it. Without a brand, the page opens in the Ember theme, and readers can switch to the Archify presets, Daylight, Blueprint, Paper, High contrast or Editorial.

## Boundaries

- The only file written inside the repo is the HTML at `htmlPath` and its receipt. Don't edit code, `.gitignore` or git state, and don't commit.
- `pr.py` and two-commit drift use a temporary detached `git worktree` and always remove it.
- The model lives in `$ARCHPROOF_HOME/maps/`. If a sandbox blocks writing there, ask for that one write to be allowed, or set `ARCHPROOF_HOME` (absolute).
- Never guess a line range or an edge.

## Reference

- `references/mapping-guide.md`: survey, proving edges, levels, flows, tour, writing, self-check, updating
- `references/schema.md`: every model field, the new view types, diagnosis, PR marks, brand
- `references/languages.md`: what each language reader detects and its limits
- `references/pr.md`: PR change maps and posting the pack
- `references/verify.md`: rules for checking claims; `references/cloud.md`: cloud detection and icons; `references/example.json`: a small complete model
- `assets/template.html`: the renderer (inline SVG and vanilla JS, JetBrains Mono embedded)
