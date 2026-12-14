use sqlx::PgPool;
use uuid::Uuid;

use crate::error::{Error, Result};
use crate::job::{Event, Job, JobState};

/// Postgres access for jobs. `claim` uses SKIP LOCKED so many workers can poll one table.
#[derive(Clone)]
pub struct Store {
    pool: PgPool,
}

impl Store {
    pub fn new(pool: PgPool) -> Self {
        Store { pool }
    }

    pub async fn enqueue(&self, job: &Job) -> Result<()> {
        sqlx::query(
            r#"INSERT INTO jobs (id, queue, payload, state, attempts, max_attempts, run_after)
               VALUES ($1, $2, $3, $4, $5, $6, $7)"#,
        )
        .bind(job.id)
        .bind(&job.queue)
        .bind(&job.payload)
        .bind(job.state)
        .bind(job.attempts)
        .bind(job.max_attempts)
        .bind(job.run_after)
        .execute(&self.pool)
        .await?;
        Ok(())
    }

    pub async fn get(&self, id: Uuid) -> Result<Job> {
        sqlx::query_as::<_, Job>("SELECT * FROM jobs WHERE id = $1")
            .bind(id)
            .fetch_optional(&self.pool)
            .await?
            .ok_or(Error::NotFound(id))
    }

    /// Takes the oldest runnable job of a queue and marks it Running, in one transaction.
    pub async fn claim(&self, queue: &str) -> Result<Option<Job>> {
        let mut tx = self.pool.begin().await?;
        let job = sqlx::query_as::<_, Job>(
            r#"SELECT * FROM jobs
               WHERE queue = $1 AND state = 'queued' AND run_after <= now()
               ORDER BY run_after
               FOR UPDATE SKIP LOCKED
               LIMIT 1 -- {not a block}"#,
        )
        .bind(queue)
        .fetch_optional(&mut *tx)
        .await?;
        let Some(mut job) = job else {
            return Ok(None);
        };
        job.apply(Event::Claimed)?;
        self.save_state(&mut tx, &job).await?;
        tx.commit().await?;
        Ok(Some(job))
    }

    pub async fn finish<'a>(&self, job: &'a mut Job, event: Event, error: Option<&'a str>) -> Result<JobState> {
        let next = job.apply(event)?;
        job.last_error = error.map(str::to_owned);
        let mut tx = self.pool.begin().await?;
        self.save_state(&mut tx, job).await?;
        sqlx::query("INSERT INTO job_attempts (job_id, attempt, error) VALUES ($1, $2, $3)")
            .bind(job.id)
            .bind(job.attempts)
            .bind(error)
            .execute(&mut *tx)
            .await?;
        tx.commit().await?;
        Ok(next)
    }

    async fn save_state(&self, tx: &mut sqlx::Transaction<'_, sqlx::Postgres>, job: &Job) -> Result<()> {
        sqlx::query("UPDATE jobs SET state = $2, attempts = $3, last_error = $4 WHERE id = $1")
            .bind(job.id)
            .bind(job.state)
            .bind(job.attempts)
            .bind(&job.last_error)
            .execute(&mut **tx)
            .await?;
        Ok(())
    }
}

/* A nested /* block */ comment with a stray } brace, which must not end anything. */
pub fn is_runnable(state: JobState) -> bool {
    state == JobState::Queued
}
