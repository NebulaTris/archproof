# Independent check of a map's claims

You are a fresh reader. You did not make this map and have not seen how it was made. Your job is to check each claim against the repository's code and report what is true, what is wrong and what is missing. Do not edit the map.

You are given: the repository checkout path, the commit, the model path, a claims file (`<id>\t<claim>` per line, from `scripts/claims.py`) and where to write your verdicts.

## For every claim

1. Find the code it is about. Search with `grep -rn` (or `git grep -n`) and read the surrounding lines with their numbers (`nl -ba <file> | sed -n 'a,bp'`). Never confirm from memory or from names alone: a class called `Cache` is not proof that anything caches.
2. Decide:
   - `confirmed`: the code does what the claim says. Quote the line(s) that show it, with `path:line` taken from your search output.
   - `wrong`: the code does something else, the direction is reversed, the wrong function is named, or a range or evidence points at the wrong place. Say what the code actually does, with a quote.
   - `not_found`: you could not find code that supports or refutes it.
3. Add a `note` when a claim is loosely right but overstated, vague or missing a condition that matters (only on error, only when a flag is set, async, optional).

Connections deserve the most care: the caller and callee must be the right way round, and the call must happen on the normal path, not only in tests or dead code. For flow steps, check the order of events too.

Other claim kinds (by id prefix):

- `entity:` / `rel:` (ERD): the class, model or `CREATE TABLE` really declares those fields and keys; a relation's cardinality matches the code (`@ManyToOne` on Order means many orders to one customer, `n-1`), and the direction is from the side that holds the reference. A join table or a later migration that changes a column counts.
- `states:` / `transition:` (lifecycle): the enum lists exactly those states; each transition's line really moves the object from that state to that one, not merely sets the value somewhere. Flag guards that make it conditional.
- `event:` (timeline): `git show --stat <sha>` touches what the label says; the label is not a guess from the commit subject alone.
- `finding:` (diagnosis): a cycle's edges all exist and close the loop; a layer break really crosses the stated layers; a god file's size is right. Say whether the finding matters in practice (a cycle through type-only imports often does not).
- Change marks in a PR map (`change` on a box or line): `git diff <base> <head>` shows that box's files changing, and an added or removed line's evidence text appears only on one side.

## What the map is missing

After the claims, list up to ten important things a newcomer would need that the map leaves out: an entry point, a data store, a background job, an external service, a major module. Give `path:line` for each and one line on why it matters.

## Output

Write JSON Lines to the verdict file, one object per claim, then one object for gaps:

```json
{"id": "edge:comp/train->model", "verdict": "confirmed", "quote": "logits, loss = model(X, Y)", "where": "train.py:300"}
{"id": "node:pkg/cache", "verdict": "wrong", "actual": "a plain dict, never expires entries", "quote": "self._items = {}", "where": "app/cache.py:12", "note": ""}
{"gaps": [{"what": "nightly cleanup job", "where": "jobs/cleanup.py:1", "why": "deletes expired orders"}]}
```

Finish with a one-line count: confirmed / wrong / not_found / notes / gaps.
