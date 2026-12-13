use rustq_core::job::{Event, Job, JobState};
use rustq_core::store::Store;

/// Runs one claimed job and reports success or failure back to the store.
pub async fn run(store: &Store, mut job: Job) -> anyhow::Result<JobState> {
    let outcome = execute(&job).await;
    let state = match outcome {
        Ok(()) => store.finish(&mut job, Event::Succeeded, None).await?,
        Err(e) => {
            let msg = format!("{e:#}");
            store.finish(&mut job, Event::Failed, Some(msg.as_str())).await?
        }
    };
    tracing::info!(job = %job.id, ?state, "job finished");
    Ok(state)
}

/// The work itself. A real worker would dispatch on the queue name; this one only checks the payload.
async fn execute(job: &Job) -> anyhow::Result<()> {
    match job.payload.get("fail") {
        Some(serde_json::Value::Bool(true)) => anyhow::bail!("payload asked to fail: {{\"fail\": true}}"),
        _ => Ok(()),
    }
}
