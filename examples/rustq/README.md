# rustq

A tiny Postgres-backed job queue in Rust, written from scratch as an [Archproof](https://github.com/NebulaTris/archproof) demo.
MIT licensed. Not meant for production, and it is not built in CI: it exists so the scaffold has a realistic Rust workspace to read.

- `crates/core` (`rustq-core`): the `Job` model, the `JobState` state machine (`Job::apply` is one
  `match` with an arm per legal move, so the scaffold's **lifecycle** view has proven transitions)
  and the sqlx `Store`.
- `crates/core/migrations/`: the sqlx migration the **ERD** view comes from (`queues`, `jobs`, `job_attempts`).
- `crates/api` (`rustq-api`): an axum HTTP API to enqueue, read, cancel and revive jobs.
- `crates/worker` (`rustq-worker`): polls the queues, runs jobs and records each attempt.

Try it from the repo root:

```bash
ARCHPROOF_HOME=$TMPDIR/ap-home python3 skills/archproof/scripts/scaffold.py examples/rustq --out $TMPDIR/rustq.json
```
