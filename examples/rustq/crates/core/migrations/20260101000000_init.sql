-- sqlx migration: queues, jobs and the attempt log.

CREATE TYPE job_state AS ENUM ('queued', 'running', 'done', 'dead', 'cancelled');

CREATE TABLE queues (
    name        TEXT PRIMARY KEY,
    concurrency INTEGER NOT NULL DEFAULT 4,
    paused      BOOLEAN NOT NULL DEFAULT false
);

CREATE TABLE jobs (
    id           UUID PRIMARY KEY,
    queue        TEXT        NOT NULL REFERENCES queues (name),
    payload      JSONB       NOT NULL,
    state        job_state   NOT NULL DEFAULT 'queued',
    attempts     INTEGER     NOT NULL DEFAULT 0,
    max_attempts INTEGER     NOT NULL DEFAULT 5,
    run_after    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_error   TEXT
);

CREATE INDEX jobs_runnable_idx ON jobs (queue, run_after) WHERE state = 'queued';

CREATE TABLE job_attempts (
    job_id   UUID    NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    attempt  INTEGER NOT NULL,
    error    TEXT,
    at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, attempt)
);
