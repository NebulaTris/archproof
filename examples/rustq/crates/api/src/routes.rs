use axum::extract::{Path, State};
use axum::http::StatusCode;
use axum::Json;
use rustq_core::{Event, Job};
use serde::Deserialize;
use uuid::Uuid;

use super::AppState;
use crate::error::ApiError;

#[derive(Deserialize)]
pub struct Enqueue {
    pub queue: String,
    pub payload: serde_json::Value,
}

/// POST /jobs: validates the queue name and stores a Queued job.
pub async fn enqueue(State(app): State<AppState>, Json(body): Json<Enqueue>) -> Result<(StatusCode, Json<Job>), ApiError> {
    if !rustq_core::queue::Queue::valid_name(&body.queue) {
        return Ok((StatusCode::BAD_REQUEST, Json(Job::new("invalid", serde_json::Value::Null))));
    }
    let job = Job::new(&body.queue, body.payload);
    app.store.enqueue(&job).await?;
    Ok((StatusCode::CREATED, Json(job)))
}

pub async fn get_job(State(app): State<AppState>, Path(id): Path<Uuid>) -> Result<Json<Job>, ApiError> {
    Ok(Json(app.store.get(id).await?))
}

pub async fn cancel(State(app): State<AppState>, Path(id): Path<Uuid>) -> Result<Json<Job>, ApiError> {
    let mut job = app.store.get(id).await?;
    app.store.finish(&mut job, Event::Cancel, Some("cancelled by API")).await?;
    Ok(Json(job))
}

pub async fn revive(State(app): State<AppState>, Path(id): Path<Uuid>) -> Result<Json<Job>, ApiError> {
    let mut job = app.store.get(id).await?;
    job.revive()?;
    app.store.enqueue(&job).await?;
    Ok(Json(job))
}
