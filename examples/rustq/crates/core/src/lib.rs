//! rustq-core: the job model, its state machine and the Postgres store shared by the API and the worker.

pub mod error;
pub mod job;
pub mod queue;
pub mod store;

pub use error::{Error, Result};
pub use job::{Event, Job, JobState};
