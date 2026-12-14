//! rustq-worker: polls each queue, runs what it claims, and records the outcome.

mod runner;

use std::time::Duration;

use rustq_core::store::Store;
use sqlx::postgres::PgPoolOptions;

const QUEUES: &[&str] = &["email", "thumbnails"];
const IDLE: Duration = Duration::from_millis(500);

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    tracing_subscriber::fmt::init();
    let pool = PgPoolOptions::new().connect(&std::env::var("DATABASE_URL")?).await?;
    let store = Store::new(pool);
    loop {
        let mut worked = false;
        for queue in QUEUES {
            if let Some(job) = store.claim(queue).await? {
                runner::run(&store, job).await?;
                worked = true;
            }
        }
        if !worked {
            tokio::time::sleep(IDLE).await;
        }
    }
}
