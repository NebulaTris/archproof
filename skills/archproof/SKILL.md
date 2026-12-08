---
name: archproof
description: Maps a repository into one self-contained, interactive HTML architecture chart that drills from the system down to components, classes and single functions, with animated flows that explain each step, a tour that plays itself as a tutorial, seven diagram types (map, sequence, swimlane, layers, matrix, tree, Diagrams-style icon cards), tracing, themes, search, code links, cloud provider icons (AWS, Google Cloud, Azure, Kubernetes, databases and queues) and PNG/SVG/Excalidraw/Mermaid/Figma/Diagrams-as-code export. Every function page, line range and piece of evidence is checked against the code at a pinned commit. An existing Mermaid, Excalidraw, draw.io or PlantUML diagram can be imported or checked for drift, and a DESIGN.md can restyle the map in a team's brand. Use when asked for an architecture map, interactive or clickable diagram, visual overview or onboarding map of a repository or codebase, to refresh such a map after code changes, to check whether an architecture diagram is still true, or on /archproof.
compatibility: Needs python3 and git. A Chromium-family browser enables the layout check and untangling; without one the chart still builds. Works in any agent that can read files and run shell commands (Claude, Claude Code, Codex, Cursor, Pi, OpenCode, Hermes and others), with any capable model, including open-weight ones.
---

# Archproof

Builds one self-contained HTML file: an interactive, drill-down map of a repo. Scripts read the code and write the structure; you read the code and write the words; a fixed renderer draws it. Levels go system → components → classes → function detail, with a guided tour (which can autoplay as a tutorial: each map builds itself, then flows play), playable flows that also open as sequence diagrams, tracing, six themes, search, code links and downloads (PNG, SVG, Excalidraw, Mermaid, Figma layers, sequence diagrams, JSON, the page itself).

`SKILL_DIR` below means the folder containing this file (it holds `scripts/`, `assets/` and `references/`). Run every script with `python3 SKILL_DIR/scripts/<name>.py`. Nothing is sent anywhere: the scripts make no network calls. If a step fails for a reason you can't fix, run `python3 SKILL_DIR/scripts/doctor.py` and report what it says.

## When to use

- "Map this repo", "make an architecture diagram of this service", "how do the parts of X connect", "give me an onboarding map"
- "Update the architecture map" after code changes (the saved model is updated from the git diff)
- "Is our architecture diagram still right?" with a Mermaid, Excalidraw or draw.io file → drift check
- `/archproof`

Not for: a static diagram pasted into a doc (write Mermaid directly), a question about one function (read and answer), runtime topology from telemetry, or changing code (this skill never edits the repo).

## Rules that keep the map true

1. Every claim comes from code you opened. Never infer a part, call or store from a folder name or README alone.
2. Every edge between two parts of the repo carries `evidence` (file, line, exact text of the import, call, query or publish). An edge you cannot prove is dropped.
3. Line ranges come from a parser or `grep -n`, never from memory. `scaffold.py` writes them for you.
4. Function pages list only real callers and callees.
5. Replace every `TODO` the scaffold leaves. The validator flags any that remain.
6. Say what you could not confirm in your final report.

## Workflow

Run the steps in order. Each script prints what to fix; fix it and re-run before moving on.

1. **Locate.** `python3 SKILL_DIR/scripts/repo_info.py <repo>` prints `mapPath` (the model, under `~/.archproof/maps/`), `mapExists`, `mappedCommit` and `htmlPath`. If `mapExists` is true, skip to step 3 and update that model from `git -C <repo> diff --stat <mappedCommit> HEAD` instead of starting over.

   If the user has a design system (a `DESIGN.md`, CSS tokens, a Tailwind theme) or names a saved brand, run `python3 SKILL_DIR/scripts/brand.py <file> --write <mapPath> --name "<Brand>"` after step 2 (or `--use <name>`); it maps their colours and fonts to the map and checks contrast.
   If they have an existing diagram, run `python3 SKILL_DIR/scripts/import_diagram.py <repo> <diagram>` after step 2: it adds a view in their boxes and words, keeping only the arrows the code proves.

2. **Scaffold.** `python3 SKILL_DIR/scripts/scaffold.py <repo>` writes a valid starting model to `mapPath`: modules, every import between them with evidence, the libraries used, the cloud services and datastores the code talks to (S3, SQS, DynamoDB, Pub/Sub, Blob Storage, Redis, Postgres, Kafka… each with the line that proves it and the provider's icon), what Terraform and docker-compose declare, and class maps with exact line ranges, plus `TODO` placeholders. (Supports Python, JavaScript/TypeScript and Go. For other languages, write the model by hand from `references/schema.md` and `references/example.json`.)

3. **Read and write.** Read `SKILL_DIR/references/mapping-guide.md` once, and `references/schema.md` when you need a field. Then edit the model view by view: open the code each box points at and replace its `TODO` with 1–2 plain sentences of what it does (`summary`) and, on levels 1–2, why it matters (`why`). Rename, merge or regroup boxes so each level reads well; add stores, outside services and actors the code reveals (with evidence where a line shows them); write 1–3 `flows` per level-1/2 map (the headline feature: each step gets a `note`, and an `explain` of what happens and how, in plain words; the step card also shows the edge's proof line), 4–8 `tour` stops, and 5–15 function pages (`type: "detail"`) for the functions a newcomer must read. Mark 1–2 `focus` boxes per map: the parts that matter most. Any box that stands for a cloud service, datastore, queue or other known product gets an `icon` (a Diagrams node name such as `aws.storage.S3`, `gcp.analytics.Pubsub`, `onprem.inmemory.Redis`; see `references/cloud.md`), so the map shows its logo. Edit the JSON with small, targeted edits or a short script, not by retyping the whole file.

4. **Validate.** `python3 SKILL_DIR/scripts/validate.py <mapPath> <repo>` checks every path, line range, evidence string, call and caller against the code at the pinned commit. Repeat until there are no errors; treat `edge-unproven`, `call-not-in-body`, `caller-does-not-call` and `placeholder-text` as bugs to fix.

5. **Coverage.** `python3 SKILL_DIR/scripts/coverage.py <mapPath> <repo>` lists the biggest files and folders no box points at. Add what a newcomer would need; skip tests, generated code and small helpers.

6. **Check the claims.** `python3 SKILL_DIR/scripts/claims.py <mapPath> > claims.txt` lists every claim. Check them against the code by the rules in `references/verify.md`: give that file and `claims.txt` to a separate sub-agent if your environment has one, otherwise do it yourself, opening the code for each claim. Fix anything wrong, re-validate. Skip only for a quick sketch, and say so.

7. **Lay out.** `python3 SKILL_DIR/scripts/optimize_layout.py <mapPath> --write` untangles crowded maps (exit 2 = no browser; carry on).

8. **Build.** `python3 SKILL_DIR/scripts/build.py <mapPath> <htmlPath>` validates again and writes the chart only if the model is clean. When the map has `icon`s, the build embeds each provider's logo from the `diagrams` Python package if it's installed. If it isn't, the build says so and draws plain glyphs: tell the user that `pip install diagrams` adds the real logos (ask before installing anything yourself).

9. **Check the layout.** `python3 SKILL_DIR/scripts/check_layout.py <htmlPath>`. Fix errors by moving `col`/`row` as each `fix:` line says, rebuild, re-check. If a map still has errors after two rounds, split it or drop weak edges. Exit 2 = no browser: say the layout is unchecked.

10. **Report** the HTML path and how to open it (`open`, `xdg-open` or `start`), the levels and flows, coverage, the claim-check result (or that it was skipped), any warnings left and anything unconfirmed. Mention that readers can let the tour autoplay as a tutorial (open the file with `#tutorial`: each map builds itself, then each flow plays with an explanation per step), switch the diagram type (`D`: map, sequence, swimlane, layer stack, dependency matrix, tree, Diagrams icon cards), switch themes (`T`), and download PNG, SVG, Excalidraw, Mermaid, Diagrams code (Python, with provider icons, in the current theme) or copy the map into Figma as editable layers. If the user asked for Mermaid, Excalidraw, Diagrams or sequence-diagram files, write them with `export.py`.

### Compact path (small context or smaller models)

If your context is short or the repo is large, keep to this loop and do one view at a time: `repo_info` → `scaffold` → for each view: open its files, replace its TODOs, run `validate` → `build` → `check_layout`. Skip step 6 and say so. Keep each edit small; re-run `validate` after every view; never rewrite the whole model in one go.

## Other tasks

- **Drift check:** `python3 SKILL_DIR/scripts/drift.py <mapPath> <diagram>` compares a team's Mermaid (`.mmd`, or Markdown with mermaid blocks), Excalidraw, draw.io (also `.drawio.svg` / `.drawio.png`) or PlantUML diagram with the model: boxes it can't find, arrows the code doesn't prove (or that point the wrong way), and proven connections the diagram leaves out. Build or update the model first.
- **Import:** `python3 SKILL_DIR/scripts/import_diagram.py <repo> <diagram>` turns the same formats into a map view of their own boxes, proven arrows only, with a report of what was dropped, flipped or added.
- **Export:** `python3 SKILL_DIR/scripts/export.py <mapPath> --mermaid out.md` (every level) or `--mermaid out.mmd --view <id>`, `--excalidraw out.excalidraw [--view <id>]`, `--sequence flows.md` (every flow as a Mermaid sequence diagram), and `--diagrams arch.py [--view <id>] [--render]` (Diagrams as code, diagrams.mingrammer.com: provider icons, groups as clusters, the proof line after each arrow, in the brand's colours and fonts; `--render` draws the PNGs and needs `pip install diagrams` plus Graphviz). Figma: the chart's download menu copies the map as editable layers.
- **Brand:** `brand.py` (above) reads a DESIGN.md, CSS, JSON tokens or Tailwind config; `--save <name>` keeps it in `~/.archproof/brands/` for other repos. Or write `"brand"` by hand: `paper`, `ink`, `accent` required; `surface`, `muted`, `line`, `accents` (up to 3), `font`, `display`, `mono`, `fontUrl` optional. The **Editorial** theme (light, one coral accent, no glow) suits docs and print.

## Boundaries

- The only file written inside the repo is the HTML at `htmlPath`. Don't edit code, `.gitignore` or git state; don't commit.
- The model lives in `~/.archproof/maps/`. If a sandbox blocks writing there, ask for that one write to be allowed rather than saving elsewhere.
- Never guess a line range or an edge.

## Reference

- `references/mapping-guide.md`: survey, proving edges, levels, flows, tour, writing, self-check, updating
- `references/schema.md`: every model field, evidence, layout rules, streams, brand, tour
- `references/verify.md`: rules for checking claims; `references/example.json`: a small complete model
- `references/cloud.md`: what the scaffold detects as a cloud service, the `icon` names, and how logos and the Diagrams export work.
- `scripts/`: `repo_info`, `scaffold`, `validate`, `coverage`, `claims`, `optimize_layout`, `build`, `check_layout`, `export`, `drift`, `import_diagram`, `brand`, `cloud`, `doctor`
- `assets/template.html`: the renderer (inline SVG and vanilla JS); `assets/optimize.js`: its layout search
