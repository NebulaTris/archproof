use crate::job::JobState;

/// Everything the core can fail with. The API maps these to HTTP statuses.
#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("job {0} not found")]
    NotFound(uuid::Uuid),
    #[error("cannot {event} a job that is {from:?}")]
    BadTransition { from: JobState, event: &'static str },
    #[error("database: {0}")]
    Db(#[from] sqlx::Error),
}

pub type Result<T> = std::result::Result<T, Error>;
