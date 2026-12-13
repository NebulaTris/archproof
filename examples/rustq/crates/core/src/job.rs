use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use uuid::Uuid;

use crate::error::{Error, Result};

/// Where a job is. Queued jobs are claimed by a worker; a failed run goes back to the queue
/// until `max_attempts`, then the job is dead. Cancelled and Done are final.
#[derive(
    Debug,
    Clone,
    Copy,
    PartialEq,
    Eq,
    Serialize,
    Deserialize,
    sqlx::Type,
)]
#[sqlx(type_name = "job_state", rename_all = "snake_case")]
pub enum JobState {
    Queued,
    Running,
    Done,
    Dead,
    Cancelled,
}

/// What happened to a job; `Job::apply` turns an event into the next state.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Event {
    Claimed,
    Succeeded,
    Failed,
    Cancel,
}

#[derive(Debug, Clone, Serialize, sqlx::FromRow)]
pub struct Job {
    pub id: Uuid,
    pub queue: String,
    pub payload: serde_json::Value,
    pub state: JobState,
    pub attempts: i32,
    pub max_attempts: i32,
    pub run_after: DateTime<Utc>,
    pub last_error: Option<String>,
}

impl Job {
    pub fn new(queue: &str, payload: serde_json::Value) -> Self {
        Job {
            id: Uuid::new_v4(),
            queue: queue.to_owned(),
            payload,
            state: JobState::Queued,
            attempts: 0,
            max_attempts: 5,
            run_after: Utc::now(),
            last_error: None,
        }
    }

    /// The state machine. Every legal move is one arm; anything else is an error.
    pub fn apply(&mut self, event: Event) -> Result<JobState> {
        let next = match (self.state, event) {
            (JobState::Queued, Event::Claimed) => JobState::Running,
            (JobState::Running, Event::Succeeded) => JobState::Done,
            (JobState::Running, Event::Failed) if self.attempts + 1 < self.max_attempts => JobState::Queued,
            (JobState::Running, Event::Failed) => JobState::Dead,
            (JobState::Queued, Event::Cancel) => JobState::Cancelled,
            (from, ev) => return Err(Error::BadTransition { from, event: ev.name() }),
        };
        if event == Event::Failed {
            self.attempts += 1;
        }
        self.state = next;
        Ok(next)
    }

    /// Moves a dead job back to the queue by hand, with a fresh attempt budget.
    pub fn revive(&mut self) -> Result<()> {
        match self.state {
            JobState::Dead => {
                self.state = JobState::Queued;
                self.attempts = 0;
                Ok(())
            }
            from => Err(Error::BadTransition { from, event: "revive" }),
        }
    }

    pub fn is_final(&self) -> bool {
        matches!(self.state, JobState::Done | JobState::Dead | JobState::Cancelled)
    }
}

impl Event {
    pub fn name(self) -> &'static str {
        match self {
            Event::Claimed => "claim",
            Event::Succeeded => "complete",
            Event::Failed => "fail",
            Event::Cancel => "cancel",
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn retries_then_dies() {
        let mut job = Job::new("email", serde_json::json!({ "to": "a@example.com" }));
        job.max_attempts = 2;
        job.apply(Event::Claimed).unwrap();
        assert_eq!(job.apply(Event::Failed).unwrap(), JobState::Queued);
        job.apply(Event::Claimed).unwrap();
        assert_eq!(job.apply(Event::Failed).unwrap(), JobState::Dead);
    }
}
