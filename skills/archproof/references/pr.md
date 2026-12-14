# Architecture changes for a pull request

Use this when someone asks what a PR, branch or diff changes in the architecture, or wants a
change diagram on a PR. Everything runs on the local checkout. Nothing is posted by the scripts:
you post the pack yourself, with the user's go-ahead, as described below.

## 1. Build the pack

```sh
python3 SKILL_DIR/scripts/pr.py <repo> --base <base-sha-or-ref> [--head <sha>] [--model <mapPath>] [--out <dir>] [--title "..."]
```

- `--base` is the PR's merge base: `git merge-base origin/<target> HEAD`. `--head` defaults to `HEAD` (or the
  `--model`'s commit).
- The head side is `--model`, or the saved map when it is pinned at the head commit; otherwise the head is
  scaffolded. A written map gives better boxes and words, so update the map first when there is time.
- The base is scaffolded in a temporary detached worktree (`git worktree add --detach`), removed afterwards.
  The user's checkout, branch and saved maps are never touched.
- Nodes are matched by id, then by file. A connection counts as **added** only when its evidence text is new
  in the diff, and as **removed** only when the base's evidence text is gone at the head, so the marks are
  proven by the code. Removed boxes and lines stay as ghosts and are checked against the base commit.
- Each changed map gets a `pr-<view>` map: the changed boxes and lines plus one hop of unchanged neighbours.
- ERD and lifecycle views are marked in place: entities, relations, states and transitions get `change`, removed ones stay as ghosts, and `pr-pack.md` lists them under "Data model and states". `pr.counts` covers the `pr-<view>` maps only.

It writes to `--out` (default `./archproof-pr`, keep it outside the repo or delete it afterwards):

| file | what |
|---|---|
| `pr.archproof.json` | the merged model with the `pr` block and `change` marks (see `schema.md`) |
| `pr.archproof.html` | the interactive chart; press `C` for change colours |
| `pr-pack.md` | the block to post |

Exit 0: written and valid. Exit 1: written, but the merged model has validation or build errors (listed; fix
the map and re-run). Exit 2: bad arguments, an unknown commit, or a failed scaffold; nothing written.

For a quick text answer without the pack, `drift.py <mapPath> --base <sha> [--check]` lists the proven
module-to-module connections the change adds and removes, and with `--check` fails when an added one breaks
the map's `diagnosis.rules`.

## 2. Read it before posting

Open `pr-pack.md` and check each changed connection against `git diff --find-renames <base> <head>`: the
proof line must be the line that changed. If the pack says "No mapped box or connection changes", say so;
don't pad it.

## 3. Post it (only when the user asks)

The pack's content sits between `<!-- archproof-pr:start -->` and `<!-- archproof-pr:end -->`. Replace only
that block, so a re-run updates the diagram in place and nothing else in the description or comment changes.
`pr.py --splice <old-body.md> <pr-pack.md>` prints the old text with just that block swapped (or appended
when there is none).

**GitHub (`gh`)**

```sh
# as a comment
gh pr comment <number> --body-file archproof-pr/pr-pack.md
# or inside the PR description, replacing an earlier block
gh pr view <number> --json body -q .body > /tmp/body.md
python3 SKILL_DIR/scripts/pr.py --splice /tmp/body.md archproof-pr/pr-pack.md > /tmp/new-body.md
gh pr edit <number> --body-file /tmp/new-body.md
```

To update an earlier comment instead of adding another, find it with
`gh api repos/{owner}/{repo}/issues/<number>/comments` (the one whose body contains `archproof-pr:start`),
splice, and `gh api -X PATCH repos/{owner}/{repo}/issues/comments/<id> -f body=@/tmp/new-body.md`.

**Bitbucket**

- With the Bitbucket MCP tools: read the PR (its description and comments), splice the block into the
  description and update the PR, or add a PR comment with the pack's text. Use whichever update or comment
  tool the connected server offers; look for an existing comment holding `archproof-pr:start` first.
- With the `twg` CLI: use its Bitbucket pull-request commands to read the description, then write the spliced
  body back, or to add the pack as a comment.
- Bitbucket renders Mermaid in Markdown on Bitbucket Cloud; if a server shows the code instead, the table of
  changed connections still reads on its own. Attach `pr.archproof.html` or a screenshot when the reviewer
  wants the picture.

Never post without being asked, never post to a PR other than the one the user named, and never include
secrets or file contents beyond the proof lines already in the pack.
