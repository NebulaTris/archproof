# Mapping a repo

The chart is only useful if it is true. Accuracy beats coverage: every file, class, method and line range in the model must exist, and you verify line ranges by reading the file, not by guessing.

## 0. Start from the scaffold

`scripts/scaffold.py` reads the code and writes the skeleton: one box per module, every import between modules as an evidence-backed edge, the main libraries, and class maps with exact line ranges. Treat it as the inventory, not the answer: it knows what imports what, not what anything is for, which parts matter, or which stores and services the code talks to at runtime. Your job is the meaning: summaries, regrouping, runtime connections (HTTP, queues, databases), flows, tour and function pages. The sections below say how.

## 1. Find the shape of the repo

Read in this order, stopping when the picture is clear:

1. Agent/contributor docs: `AGENTS.md`, `CLAUDE.md`, `README*`, `docs/`, `CONTRIBUTING*`.
2. The file list: `git ls-files` (skips vendored and build output). Count files per top-level folder to see where the weight is.
3. Build and module manifests: `package.json`, `pom.xml`, `build.gradle*`, `go.mod`, `Cargo.toml`, `pyproject.toml`, workspace files. These name the modules and how they depend on each other.
4. Entry points: `main` functions, servers and route/controller registrations, CLI commands, queue/stream consumers, scheduled jobs, UI roots, plugin descriptors.
5. Deploy and runtime config: Dockerfiles, Helm/Kubernetes, Terraform, service descriptors, CI pipelines. These reveal databases, queues and external services.

### Build an inventory before drawing anything

Write these down (in a scratch file outside the repo) before you place a single box. They are the facts the map is made of:

- **Entry points**: every way in — `main`, HTTP routes (`grep -rn "@app.route\|@router\|@GetMapping\|app.get(\|http.HandleFunc"`), CLI commands, consumers, scheduled jobs, UI roots, exported public API (`__init__.py`, `index.ts`, `package.json` `exports`).
- **Module dependencies**: who imports whom. Derive it from the code, not from folder names: `grep -rn "^import\|^from\|require(\|import .* from"` (or `go list -deps`, `ast` in Python). Count imports between top-level packages; the strongest dependencies are your level 2 edges, and each import line is ready-made `evidence`.
- **Data and outside systems**: database clients and queries, ORM models, caches, queues/topics, object stores, third-party SDKs and HTTP clients (`grep -rni "connect(\|create_engine\|redis\|kafka\|sqs\|boto3\|fetch(\|axios\|requests\.\|http.Client"`). Each becomes a `store` or `external` node with the client line as evidence.
- **Definitions with line ranges**: for each file you will show, list classes and functions with start and end lines from a parser (Python `ast` gives `lineno`/`end_lineno`; `ctags --fields=+ne`, `tree-sitter`, or `go doc`), never by eye.

### Boxes that stand for many files

When several files do the same job (one prepare script per dataset, a folder of config presets, a set of migrations), draw one box with `file` set to the folder (`data/`, `config/`) and say in the summary what is in it. Don't pick one file to stand for all of them: coverage then counts the rest as missing, and the link opens the wrong file.

### Prove every edge

An edge is a claim that one part of the code uses another. Before adding it, find the line that does it — an import, a call, a route registration, a query, a publish — and record it as the edge's `evidence` (`file`, `lines`, exact `match` text). If you cannot find such a line, the edge does not go on the map. Prefer the call site over the import when both exist, since it shows *how* the parts talk. Generate evidence with a script from your inventory rather than typing it, so it cannot drift from the code.

## 2. Decide the levels

1. **`system` (level 1)** — the repo in its world: who uses it (actors), what calls it, what it calls, where data lives, how it is built and deployed. The repo's own modules are `hub` nodes. Swimlanes by role or environment (People, The service, Data, Infrastructure, Build & CI).
2. **Level 2** — one view per hub: the module's internal components (packages, layers, features). Give each substantial component an `opens` to a level 3 view.
3. **Level 3** — 3-6 of the most important components, each showing its key classes or files (`shape: "class"`, 3-6 `members`) and the calls between them. Classes outside the component that it talks to go in a separate group as `box` or `external`.
4. **Level 4** — 10-20 of the most important functions, linked from `members[].opens` and cross-linked through `calledBy` / `calls`.

Scale this to the repo. A single package is one hub with one level 2 view, and its layers (api, services, storage) become level 2 nodes, not hubs. A monorepo has one hub per deployable or library. Go deep on the central paths — how a request, job or event enters, what it changes, where it is stored, how results come back — rather than shallow everywhere.

Two common shapes:

- **One huge class holds most of the logic.** Split it at level 3 into several `class` nodes, one per responsibility (transport, reads, writes, conversion...), each listing its methods as members. Give a node `file`/`lines` only when its methods sit in one contiguous range; otherwise leave `lines` out and keep the ranges on the detail views.
- **Code nothing calls** (dead or test-only modules). Leave it off unless a newcomer would trip over it; then show it in its own `dim` group at level 2 with a summary saying why it's unused, and no edges.

## 3. Flows

Flows are the most useful part for a newcomer. Each is a real end-to-end path through the edges of one map ("a user places an order", "the nightly job runs", "the UI loads a page"). Pick the 1-3 paths someone joining the team would ask about first. Each step's `note` says what happens at that hop in one sentence.

- Steps follow the real order of events, 3-8 per flow. A step can repeat an edge (a request and its response share one edge).
- Flows only use edges that are true on their own. If a flow needs a hop that would route badly, put that fact in a node's summary or the step note instead of adding an edge just for the flow.
- When the code cuts a flow short (a call that is stubbed, commented out, never wired, or a TODO where the next hop should be), end the flow at the last real hop and describe the break in that step's `explain`: what the code does instead and the `path:line` that shows it. Don't draw the missing hop.
- In the chart, flows appear as buttons along the bottom bar of their view; the viewer plays them with ← → and space.

### Streams

A broker box (StreamHub, Kafka, an SQS fan-out, an event bus) joins several producers to several consumers, but rarely every producer to every consumer. Drawn as plain edges, the map can't say which input feeds which output, and tracing through the box reaches every output from every input. The validator warns `stream-candidate` on a store or external box with 2+ edges of one kind in and 2+ out.

When it does, read the routing config (subscriptions, topic bindings, queue filters, event handlers) and declare one stream per channel that passes the box, tagging the edges on both sides with it, and on beyond where the same messages continue (into a queue, then its consumer). Point each stream at the config that names the channel. Leave the warning alone when every input really does reach every output.

Streams are only for message channels. A service called by two callers that calls four things is not a broker: tracing through it is right, so don't tag its edges.

### Say why it matters

For each box on levels 1 and 2, add `why`: what breaks for users or the business without it. Tag AI parts with `ai` (model calls, prompt building, retrieval, embeddings, evals, guardrails), and `data`, `security` or `user-facing` where it helps. Keep `why` true to the code.

### Tour

Write a short guided tour (`tour` in the model, 4-8 stops) as the last step of mapping: what the system is, where a request or job enters, the flow that matters most, the class map of the core, and one function worth reading. Each stop says why that part matters, not only what it is.

## 4. Writing

- Plain English, present tense, 1-3 sentences, for someone new to the repo: what the thing does and why it matters.
- Labels are short: node labels are names, edge labels are verb phrases ("publishes OrderPlaced", "reads config").
- Don't invent: if you are unsure whether two parts talk, read the code or leave the edge out.
- Summaries say what the code *does*, not what its name suggests. A class called `Cache` that only wraps a dict is "an in-memory dict keyed by user id", not "the caching layer".
- Name things as the code names them (class and function names, route paths, topic names) so a reader can search for them.

## 5. Check yourself before building

1. Run `scripts/coverage.py`. If a large folder or file is uncovered, decide on purpose whether it belongs: core logic does, tests, generated code and tiny helpers don't.
2. Pick the five summaries a newcomer would read first and the five edges you were least sure of; re-open the code for each and correct anything that overstates, misnames or is out of date.
3. Play every flow in your head against the code: each step's edge must be a real hop in that order.
4. In the final report, list anything you still could not confirm.

## 6. Large repos: split the reading

If the harness can start helper agents, give each one a slice (one hub's level 2-4 views, or one group of detail views). Send each helper: the repo path, its slice, the path of `references/schema.md` and of this guide, and the view ids it must link to. Ask it to return its views as JSON, with evidence on every edge and line ranges from a parser. Merge the views into one model yourself, then validate the whole thing. Without helpers, do the slices one after another; the result is the same.

## 7. Updating an existing map

When `repo_info.py` reports `mapExists: true`, load that model instead of starting over. List what changed since it was made:

```bash
git -C <repo> diff --stat <mappedCommit> HEAD
```

Re-read the changed files, update the views that mention them (paths, line ranges, members, edges, summaries), add views for new important code, drop views for deleted code, set `repo.commit` to the current HEAD, and validate. If `mappedCommit` is unknown to git (rebased or a different clone), re-check every view's files and line ranges instead.
