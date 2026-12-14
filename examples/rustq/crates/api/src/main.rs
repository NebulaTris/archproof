//! rustq-api: the HTTP front door. Enqueues jobs, reads them back, cancels and revives them.

mod error;
mod routes;

use axum::routing::{get, post};
use axum::Router;
use rustq_core::store::Store;
use sqlx::postgres::PgPoolOptions;

#[derive(Clone)]
pub struct AppState {
    pub store: Store,
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    tracing_subscriber::fmt::init();
    let url = std::env::var("DATABASE_URL")?;
    let pool = PgPoolOptions::new().max_connections(10).connect(&url).await?;
    let state = AppState { store: Store::new(pool) };
    let app = app(state);
    let listener = tokio::net::TcpListener::bind("0.0.0.0:8080").await?;
    tracing::info!("listening on {}", listener.local_addr()?);
    axum::serve(listener, app).await?;
    Ok(())
}

fn app(state: AppState) -> Router {
    Router::new()
        .route("/jobs", post(routes::enqueue))
        .route("/jobs/:id", get(routes::get_job))
        .route("/jobs/:id/cancel", post(routes::cancel))
        .route("/jobs/:id/revive", post(routes::revive))
        .with_state(state)
}
