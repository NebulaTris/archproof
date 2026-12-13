# What the README claims, and how each claim was checked

Every factual claim in the [README](../README.md), where it appears, and the check behind it. Checks were run on 6 December 2026 against this repo (commit history on `main`), on Linux and on macOS. "Not verified" means exactly that: the README says so too.

## Install

| Claim | Where in the README | How it was checked | Status |
|---|---|---|---|
| `npx skills add NebulaTris/archproof` installs it | Quick start · Install table | Run from GitHub on macOS; installed for Cursor, GitHub Copilot, OpenCode, Codex, Kiro, Qoder, Hermes and Claude Code | ✅ |
| `-g` installs for every project; `-a <agent>` picks agents | Install table | `npx skills add <repo> -g -a cursor -a github-copilot -a kiro-cli -a qoder -a droid -a windsurf -a gemini-cli` on Linux | ✅ |
| Windsurf, Gemini CLI, Factory Droid via `npx skills add` | Install table | Same Linux run: skill placed in `~/.agents/skills` (read by Cursor, Copilot, Droid, Gemini CLI) and symlinked for Kiro, Qoder, Windsurf | ✅ install |
| Claude Code: `/plugin marketplace add` → `/plugin install archproof@archproof` | Install table | `claude plugin marketplace add NebulaTris/archproof` and `claude plugin install archproof@archproof` from GitHub on macOS; `claude plugin details` lists the skill | ✅ |
| Codex: `codex plugin marketplace add` → `codex plugin add archproof@archproof` | Install table | Both commands from GitHub on macOS; the skill landed in the plugin cache | ✅ |
| Pi: `pi install https://github.com/NebulaTris/archproof` | Install table | Run from GitHub on macOS (Pi via `npx @earendil-works/pi-coding-agent`); repo cloned, `skills/archproof` present | ✅ |
| From a clone: `git clone … && ./archproof/install.sh`, `--project` | Install table | HTTPS and SSH clones on macOS, then `install.sh --project`; on Linux `install.sh` with no arguments and with named agents | ✅ |
| The agent picks it up | Install details | Codex and Pi: the skill appears in the request sent to the model (a stand-in OpenAI-compatible server recorded it). Hermes: `hermes skills list`. OpenCode: `opencode debug skill`. Claude Code: `claude plugin details` | ✅ |
| Cursor, Copilot, Kiro, Qoder, Windsurf, Gemini CLI, Droid load it | Header ("Installs into") | Installed into the folders their docs name; those agents were not started | Install only |
| Qoder and Factory plugin commands, Kiro URL import, Copilot plugin marketplace, Claude desktop upload | Install details | Not run | Not verified (said in README) |
| Passes `agentskills validate` and `claude plugin validate` | Install details | Both run; both pass | ✅ |
| Open-source skill, MIT | Badge · footer · GitHub description | `LICENSE` (MIT) at the repo root, `"license": "MIT"` in each plugin manifest, repo public | ✅ |

## The page

| Claim | Where | How it was checked | Status |
|---|---|---|---|
| One self-contained page, works offline | Quick start · badges | The HTML embeds all code and data; with no network the fonts fall back to system fonts | ✅ |
| The page loads Inter and JetBrains Mono from Google Fonts when online | FAQ | The template's `<link>` tags | ✅ (disclosed) |
| Scripts make no network calls | Quick start · FAQ | `grep` for `urlopen`, `requests`, `http.client`, `socket`, `urllib.request` in `scripts/`: none | ✅ |
| Flows play hop by hop with a card: what happens, how, and the code line | It explains itself | Browser test: the step card shows the note, the edge summary and the evidence (`notebox/store.py:12 self.db = sqlite3.connect(path)`) | ✅ |
| Tour autoplay; `#tutorial` starts it; maps build themselves; `B` replays | It explains itself · Reading the map | Browser test: `#tutorial` ran all 5 stops and closed itself (about 31 s); build animation captured mid-way | ✅ |
| `Q` opens the flow as a sequence diagram, in step; click a message to jump; export SVG or Mermaid | It explains itself | Browser test: panel opens, clicking message 1 moved to step 1/4, both export buttons downloaded files (`.mmd`, `.svg`), SVG renders | ✅ |
| Hover a connection to see file, line and code, checked at a pinned commit | It explains itself | Browser test (screenshot `proof.jpg`); `validate.py` reads files as of `repo.commit` | ✅ |
| Links to people or outside services are the only ones without a code line; the build stops if a code-to-code connection has no proof | It explains itself · Why · How it stays accurate | `edge-unproven` is an error in `validate.py`, and `build.py` refuses to write on errors (made an error during this review; it was a warning). notebox: the only edge without evidence is *You → notebox* | ✅ |
| Opens lines in VS Code, Cursor, IntelliJ or Zed, or on GitHub, GitLab or Bitbucket | It explains itself | The template's IDE link table; `repo_info.py` builds GitHub, GitLab and Bitbucket source links | ✅ |
| Four levels, function pages with steps, calls and callers | It explains itself | notebox has levels 1–4; screenshot `detail.jpg` | ✅ |
| Fourteen diagram types; `D` switches; drawn from the same model | Fourteen diagram types | Browser test of the eleven `D` types on the notebox and javashop maps and of the erd, lifecycle and timeline views through `#view=…` (`tests/test_browser.py`: no page errors, SVG text drawn); screenshots of each in this README | ✅ |
| Each type animates in and exports PNG, SVG and Figma | Seven diagram types | Browser test: swimlane exported SVG and PNG; matrix copied to the clipboard as Figma SVG (no classes, no CSS variables) | ✅ |
| Matrix cells show the proof on hover | Seven diagram types | Each filled cell carries a tooltip with file, line and code | ✅ |
| Fifteen themes, NebulaTris the default; `T` switches, `⇧T` flips dark/light; the choice is remembered | NebulaTris, Archify, or your brand | Screenshots of all fifteen on javashop; with no saved choice the page opens in `nebulatris` (the inline script's fallback); choice stored in `localStorage` | ✅ |
| The address keeps the view, diagram type, flow step and trace | Reading the map | `#view=comp&type=matrix` reopens the matrix; flow and step are in the hash | ✅ |
| Keyboard: `/` search, `F` full screen, `L` legend, `⇧1`, `⇧0`, Tab and Enter on boxes | Reading the map | The template's key handlers | ✅ |

## Brand from a design system

| Claim | Where | How it was checked | Status |
|---|---|---|---|
| Reads a DESIGN.md | Onboard your DESIGN.md | `lumen-DESIGN.md` (table), `ember-DESIGN.md` (bullets and table), a real blog design system, and the YAML front-matter files from getdesign.md for Stripe, Apple, Netflix, Atlassian, Claude and OpenAI: colours and fonts found, font sizes not mistaken for fonts, and a text token that fails contrast on the page (Netflix's black `text-muted` on charcoal) skipped | ✅ |
| Reads CSS variables | same | A CSS file with `--bg`, `--text`, `--accent`, `--border`, `--font-*` | ✅ |
| Reads a JSON token file | same | [`examples/design/tokens.json`](../examples/design/tokens.json): all six colours and two fonts found | ✅ (fixed during this review: it failed before) |
| Reads a Tailwind config | same | [`examples/design/tailwind.config.js`](../examples/design/tailwind.config.js): six colours and three fonts found | ✅ (fixed during this review: it failed before) |
| Reports contrast against WCAG AA | same | Output above each brand: text 14.8:1, accent 4.9:1 for Lumen | ✅ |
| `--save` / `--use` profiles in `~/.archproof/brands/` | same | Saved `lumen`, listed it, applied it to another model | ✅ |
| The brand becomes the default theme | same | Screenshots `brand-stripe.jpg`, `brand-apple.jpg`, `brand-netflix.jpg`, `brand-atlassian.jpg` open in the brand theme | ✅ |
| Fonts show if installed, or via `fontUrl` (Google Fonts or Bunny Fonts) | same | The template only loads `fontUrl` from those two hosts; the validator warns otherwise | ✅ |
| The `brand.py` output block | same | Real output, with the JSON folded onto fewer lines | ✅ |
| This README's banner, GIF and feature screenshots use the NebulaTris design system | same | Brand produced by `brand.py` from the nebulatris.co design-system document (paper `#08080e`, ink `#e8e4d9`, accent `#e8855a`, accents gold `#f5c842`, purple `#7f77dd`, teal `#5dcaa5`, Inter, Playfair Display, JetBrains Mono); screenshots taken with those fonts installed. Theme-gallery and Stripe/Apple/Netflix/Atlassian screenshots show their own themes | ✅ |

## Existing diagrams

| Claim | Where | How it was checked | Status |
|---|---|---|---|
| Reads draw.io, Mermaid, Excalidraw and PlantUML | Bring the diagram you already have | `drift.py` and `import_diagram.py` on a `.mmd`, an `.excalidraw` exported by Archproof, a `.puml`, a `.drawio.svg` and a `.drawio.png` | ✅ |
| `.drawio.svg` / `.drawio.png` with the diagram inside | same | Test files built in draw.io's embedding format (the diagram in the SVG `content` attribute and the PNG `mxfile` text chunk); not yet tried on an export from the draw.io app | ✅ format |
| The import output block | same | Real output on `examples/notebox/docs/system.puml` (path shortened to `~`) | ✅ |
| The drift output block; exit code 1 on drift | same | Real output on `examples/notebox/docs/architecture.mmd`; exit status 1 | ✅ |
| Imported views validate | same | After importing each format, `validate.py`: 0 errors, 0 warnings | ✅ |

## Export

| Claim | Where | How it was checked | Status |
|---|---|---|---|
| PNG and SVG of the current view in any type and theme | Export anywhere | Downloads from the map and from the swimlane view | ✅ |
| Figma: clean SVG with colours, strokes and fonts written in | Export anywhere | Clipboard text: SVG with no classes and no CSS variables; renders correctly in a browser | ✅ |
| Figma turns the pasted SVG into editable layers | Export anywhere | Figma's own paste-SVG behaviour; not yet pasted into Figma for this project | Not verified here |
| Excalidraw: editable file with bound arrows and code links | Export anywhere | Downloaded file: 15 arrows, all bound at both ends, 9 elements with links; renders with the official `@excalidraw/excalidraw` library | ✅ |
| Mermaid map and flow; every level; every flow | Export anywhere | All generated Mermaid renders with Mermaid CLI | ✅ |
| GitHub and GitLab render the Mermaid | Export anywhere | Both render fenced `mermaid` blocks | ✅ |
| `export.py --mermaid`, `--excalidraw`, `--sequence` | Export anywhere | Run on notebox and express | ✅ |
| If the clipboard is blocked, Figma export downloads `-figma.svg` | Export anywhere | The fallback in `copyForFigma` | ✅ code |

## The README figures

| Claim | Where | How it was checked | Status |
|---|---|---|---|
| The left half of the *why* figure is the old diagram, with 2 of 5 arrows wrong and 6 real connections missing (7 before 2.0, when the true direction of the reversed arrow was also listed as missing) | Why | Drawn from `examples/notebox/docs/architecture.mmd` (the same 7 boxes and 5 arrows); counts from `drift.py` output | ✅ |
| The *how it works* figure | How it works | Each step names the scripts that do it; the outputs match the features listed here | ✅ |
| The GIF | Header | Recorded from `notebox.archproof.html` in the NebulaTris brand: build, proof, flow, sequence, diagram types, drill-down, themes, export | ✅ |

## Accuracy and models

| Claim | Where | How it was checked | Status |
|---|---|---|---|
| Evidence and line ranges are checked at the mapped commit; missing evidence and wrong function ranges stop the build; calls and callers are flagged | How it stays accurate | `validate.py`: `evidence-not-in-range`, `name-not-in-range`, `lines-out-of-range` and `edge-unproven` are errors; `call-not-in-body` and `caller-does-not-call` are warnings | ✅ |
| Coverage lists the biggest unmapped files | same | `coverage.py` on notebox | ✅ |
| The claim check once caught a wrong summary | same | Happened while testing on a public ML repo: a summary said a file was written only on improvement; the code writes it every run | ✅ |
| Placeholders can't ship; layout measured in a browser | same | `placeholder-text` is an error, so `build.py` refuses (made an error during this review); `check_layout.py` | ✅ |
| Validator warns past 22 boxes per map | FAQ | `map-crowded` warning in `validate.py` | ✅ |
| Scaffold reads Python, JavaScript/TypeScript, Java, Kotlin, Go and Rust | Reads your stack · FAQ | `readers/` per language; `tests/test_readers.py` and `tests/test_scaffold.py`; the 16-repo run below | ✅ |
| `SKILL.md` is about 1,650 words | Open-weight models | 1,635 words with the front matter (`wc -w`) | ✅ |
| Open-weight models | Open-weight models | Only with a stand-in OpenAI-compatible server (Pi and Codex sent the skill to it); not run end to end with a real open-weight model | Partly (said in README) |

## Cloud icons and Diagrams export

| Claim | How it was checked |
|---|---|
| The scaffold finds cloud services in the code, each with the line that proves it | `scaffold.py` on `examples/photoshare` found S3 (`storage.py:6`), SQS and SNS (`jobs.py:8-9`), DynamoDB (`catalog.py:9`) and Redis (`catalog.py:5`); `cloud.py` found nothing in notebox, nanoGPT and itsdangerous, which use no services, and Redis in Express only where its `examples/search` and `examples/online` call `require('redis')` |
| Terraform and docker-compose declarations prove the same boxes | photoshare's `infra/main.tf` blocks became each AWS box's `file`/`lines`; Redis in the code plus `aws_elasticache_cluster` became one ElastiCache box; the Lambda's `handler = "lambda.handler.handler"` put the Lambda icon on `lambda/handler.py` |
| Every icon name in the catalogue is a real Diagrams node | all 61 names in `cloud.py` resolve to a class and a PNG in `diagrams` 0.25.1 |
| Logos come from the installed Diagrams package; without it the map shows glyphs | built photoshare with and without `diagrams` installed (a clean venv): logos embedded in one, plain glyphs and a provider tag in the other, no page errors |
| Logos show on every theme and in PNG, SVG and Figma exports | photoshare screenshots in Midnight, Daylight and the NebulaTris brand; the PNG and SVG downloads and `figmaSVG()` contain the images |
| Diagrams export, from the page and from `export.py`, runs and renders | the page's "Diagrams" and "every level" downloads and `export.py --diagrams --render` were run with `diagrams` 0.25.1 and Graphviz on notebox and photoshare, in Midnight and the NebulaTris brand |
| An agent maps a new cloud repo end to end | Claude Code 2.1.336 (`claude -p`, the skill as a project skill, nothing installed) on a fresh repo of three Python modules using DynamoDB, SQS, SNS and Redis, with Terraform: it gave every service its `icon`, marked the Lambda handler, built a clean map (0 errors, layout clean) and wrote Diagrams code; that code rendered all five diagrams with `diagrams` 0.25.1 and Graphviz |
| The seventh diagram type, Diagrams icon cards, draws every map | Browser test on notebox, photoshare and a four-language multi-cloud repo (AWS, Google Cloud, Azure, Redis, Postgres, Kafka): no page errors; curves that would cross a card run along the gap between rows |


## Added in 2.0 (Java, Kotlin, Rust, ERD, lifecycles, diagnosis, PR maps)

Checked on 13 December 2026 on macOS, Python 3.9, Chrome 143, at the branch that adds them.

| Claim | Where | How it was checked | Status |
|---|---|---|---|
| ERD from JPA, SQLAlchemy, Django, Prisma, Diesel and SQL migrations; a foreign key only in a migration still becomes a relation | Fourteen diagrams · Reads your stack | `tests/test_scaffold.py` (javashop: 4 entities, 4 relations including the Flyway-only `notifications.order_id`; rustq from its sqlx migration); petclinic, Django, Rust and Prisma repos in the run below | ✅ |
| Lifecycles only from a guard plus an assignment in one method | same | `tests/test_scaffold.py`: OrderStatus, DeliveryState and JobState give guarded transitions only, constructor and test assignments excluded | ✅ |
| Timeline commits exist with the date git gives | same | `tests/test_scaffold.py` (5-commit history); `timeline-commit-unknown` and `date-mismatch` in `tests/test_validate.py` | ✅ |
| More detail as you zoom; minimap when the map is bigger than the screen | Fourteen diagrams | The template's reading-depth classes; minimap shown only while part of the map is off screen (screenshots: absent on maps that fit) | ✅ |
| Share card: a route as a 1200×630 PNG with its proof lines | same · Export | Generated on javashop by the page's Share card button (`share-card.jpg` is that image) | ✅ |
| Diagnosis finds cycles, layer breaks, hubs, god files, orphans; `allow` skips accepted findings | Diagnosis, PRs and drift | `tests/test_diagnose.py` on a synthetic repo; the javashop output in the README is real | ✅ |
| PR maps: added, changed, removed with ghosts proven at the base; pr-pack and `--splice` | same | `tests/test_pr.py` (3-commit repo: 4 added, 3 modified, 6 removed, each mark checked); the javashop refund PR in the README (16 added, 8 modified, 2 removed) | ✅ |
| Drift between two commits, `--check` fails on new layer breaks, forbidden pairs and cycles | same | `tests/test_drift.py`; a temp repo with a new cycle exits 1 | ✅ |
| The brief pastes into Confluence | same | `tests/test_export.py`: the HTML has no script, inline SVG only, no external links. Pasting into Confluence itself was not tried | Partly |
| SVG (light + dark) follows the reader's system | Export | The file holds both themes behind `@media (prefers-color-scheme)` (the template's `exportDualSVG`); not yet opened in a viewer in both modes | Partly |
| Clean exports: no hover, dimming, tour, tokens or badges | Export | The template's export path clears them before framing; `tests/test_browser.py` checks the exported SVG parses for 3 views and themes; the downloads were not reviewed image by image | Partly |
| Figma paste of the new types | Export | Not tried | Not verified |
| `finalize.py` receipt with each gate and the sha256 of model and page | How it stays accurate | `tests/test_finalize.py`; `examples/javashop/javashop.archproof.receipt.json` matches its files | ✅ |
| 163 tests, CI on Linux and macOS | How it stays accurate | `python3 -m pytest -q`: 163 passed, 1 expected failure (a Kotlin `${…}` template with a brace inside a nested string). The CI workflow has not run on GitHub yet | ✅ locally |
| Tested on 12 open-source backends plus four private Java/Kotlin services | Reads your stack | Each repo cloned, scaffolded, filled with placeholder text by a script, then validate, diagnose, every export, two-commit drift, a PR map on its last three commits and finalize with the browser layout check: every stage passed on all 16 (layout warnings only). Five bugs this found were fixed first | ✅ |
| An agent following `SKILL.md` maps a Java/Kotlin repo end to end | — | Claude Code on `examples/javashop`: 0 errors, 100% coverage, a claim check of 243 claims (2 wrong and 2 not found, all fixed before the final build); 13 issues it reported were fixed | ✅ |
| Demo GIF | Header | Recorded from `examples/javashop/javashop.archproof.html` in headless Chrome; the theme part is stills (headless Chrome stalls on rapid theme switches; the page at 60 fps in the same browser otherwise) | ✅ |
