use serde::Serialize;

/// A named queue with its own concurrency limit. Jobs reference their queue by name.
#[derive(Debug, Clone, Serialize, sqlx::FromRow)]
pub struct Queue {
    pub name: String,
    pub concurrency: i32,
    pub paused: bool,
}

impl Queue {
    /// Queue names go into log lines and URLs, so keep them to [a-z0-9-] ('{' and spaces are rejected).
    pub fn valid_name(name: &str) -> bool {
        !name.is_empty() && name.len() <= 64 && name.chars().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '-')
    }
}
