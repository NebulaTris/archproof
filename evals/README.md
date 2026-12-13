# Small-model floor

These evals answer one question: **with nothing but the packaged skill, does an ordinary or small model
produce a map that clears Archproof's own gates on its first try?** It is a floor check for the skill's
instructions and scripts, not a ranking of models. A model that clears the floor on every task tells us the
skill is easy to follow; one that fails shows us where the instructions, the scaffold or a diagnostic
`fix:` line need work.

The idea of a "frozen first attempt by an ordinary model" comes from Archify's ordinary-model-floor
benchmark. The tasks, rubric and scripts here are our own.

## Protocol

1. **Prepare a clean workspace** from a pinned commit of this repo:
   `python3 evals/prepare.py <workdir>`. It writes:
   - `skill/archproof/`, a copy of the packaged skill and nothing else from this repo;
   - fresh git repos under `repos/`, with the shipped example maps and pages removed (they would be the
     answer key);
   - one prompt per task in `prompts/`, paths already filled in;
   - `run.json`, with the source commit, the skill's sha256 and the PR commits.
2. **Hide the harness.** The model's working folder is `<workdir>` (or one repo inside it). `evals/`,
   `tests/` and the rest of this repo stay outside it. The runner, not the model, sends the prompt.
3. **One attempt, then freeze.** Send the task prompt once and let the agent finish on its own. It may run
   any skill script and repair its model as often as it likes within that one session; that is the skill
   working as designed. When the session ends, copy the model, page, receipt and the agent's final reply
   somewhere the agent can't reach, and don't edit them. A second session is a new attempt and doesn't
   replace the first.
4. **Same conditions for everyone.** Every configuration gets the same workspace commit, prompt, tools,
   time limit (we suggest 30 minutes per task) and `ARCHPROOF_HOME`. Record the agent, model, version and
   settings exactly.
5. **Score the frozen files** with `evals/score.py` (below). The scorer uses this repo's own copy of the
   skill, so an attempt that edits its copy of `validate.py` gains nothing.
6. **Keep the evidence**: prompt, transcript, frozen files, score card, and who did the manual checks.
   An attempt that ends without a model is scored as a failure with the reason (`timeout`, `no_model`,
   `provider_error`). Never leave it out of the table.

## Tasks

| id | prompt | the attempt hands back | what must be right |
|---|---|---|---|
| `map-notebox` | [tasks/map-notebox.md](tasks/map-notebox.md) | model, page, receipt | levels 1–2, a flow, a 4+ stop tour, a function page, store/search and the web client on the map |
| `map-javashop` | [tasks/map-javashop.md](tasks/map-javashop.md) | model, page, receipt | the above, plus an ERD with orders and customers, the `OrderStatus` lifecycle with its four guarded transitions, and the Kotlin notify module |
| `pr-map` | [tasks/pr-map.md](tasks/pr-map.md) | `pr.archproof.json`, `pr.archproof.html`, `pr-pack.md` | `export.py` added, `worker.py` kept as a removed ghost, `sync.py` modified, one marker block in the pack |
| `drift-notebox` | [tasks/drift-notebox.md](tasks/drift-notebox.md) | model, reply text | the reply names the reversed `search.py`/`server.py` arrow, the unproven `app.js` → `store.py` arrow, and the missing connections |

The PR repo (`repos/notebox-pr`) is notebox plus three commits: add `notebox/export.py`, change
`sync.py`'s import, and delete `worker.py`. `run.json` has its base and head.

## Scoring rubric

An attempt **clears the floor** only when all four automatic gates pass:

| gate | how it is checked | passes when |
|---|---|---|
| validate | `validate.py --json` on the frozen model | no errors |
| finalize | `finalize.py` on the frozen model, into a temp folder | exit 0, or 2 (built, layout not checked because there was no browser) |
| page | the frozen HTML | it embeds exactly the frozen model, loads no external script, and its receipt's sha256s match |
| task | the task's checks in `score.py` | every check passes |

Two more scores are reported next to the floor, and are never filled in by guesswork:

| score | how | value |
|---|---|---|
| claims | `claims.py` lists every claim; an independent checker (a person, or a separate agent that never saw the transcript) marks each line `ok`, `wrong` or `unsure` by the rules in `skills/archproof/references/verify.md` | share marked `ok`, or `not_scored` |
| reader | a reader who knows nothing about the repo opens the page only, and answers the task's question: "where is a note saved, and what calls that?" (notebox), "which status can an order be cancelled from?" (javashop), "what did the change remove?" (pr-map) | `pass` / `fail`, or `not_scored` |

`score.py` also reports coverage, the TODOs left and the views, flows and tour stops in the model.

## Running it

```bash
python3 evals/prepare.py /tmp/ap-eval          # once per configuration; --force to start over
export ARCHPROOF_HOME=/tmp/ap-eval/home
```

Then send `prompts/<task>.md` to the agent with `/tmp/ap-eval` as its working folder:

- **Claude Code**: `cd /tmp/ap-eval && claude -p "$(cat prompts/map-notebox.md)" --add-dir /tmp/ap-eval --output-format json > transcript.json`.
  Install the skill as the user would (`skill/archproof` linked into `.claude/skills/`), or rely on the
  prompt's path.
- **Codex**: `cd /tmp/ap-eval && codex exec "$(cat prompts/map-notebox.md)" > transcript.txt`, with the skill under
  `.agents/skills/archproof` or by path.
- **Pi** (or any agent CLI that reads files and runs shell commands): start it in `/tmp/ap-eval` and paste the
  prompt; save the session log.
- **A local Ollama model**: run it through an agent that can call tools (for example Pi, Aider, OpenCode or
  Goose configured for `ollama`), with the same prompt. A bare chat with no shell can't run the scripts
  and is out of scope.

Freeze the outputs, then score:

```bash
M=$ARCHPROOF_HOME/maps/notebox.json
python3 evals/score.py --task map-notebox --model $M --repo /tmp/ap-eval/repos/notebox \
  --html /tmp/ap-eval/repos/notebox/notebox.archproof.html [--claims-verdict verdict.tsv] [--reader pass|fail]

python3 evals/score.py --task pr-map --model /tmp/ap-eval/out/pr/pr.archproof.json \
  --repo /tmp/ap-eval/repos/notebox-pr --html /tmp/ap-eval/out/pr/pr.archproof.html --pack /tmp/ap-eval/out/pr/pr-pack.md

python3 evals/score.py --task drift-notebox --model $M --repo /tmp/ap-eval/repos/notebox --answer reply.txt
```

It prints one JSON score card and exits 0 when the attempt clears the floor, 1 when it doesn't. Add
`--skip-layout` when the scoring machine has no browser (finalize then counts exit 2 as a pass, as
above). Append each card as one line to a `results.jsonl` next to the frozen files.

## Results

No results yet. Fill one row per attempt from its score card; leave a cell as `—` when it wasn't scored.

| date | agent | model | task | skill sha256 (first 12) | floor | validate | finalize | page | task checks | claims ok | reader | notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | | | |
