use axum::http::StatusCode;
use axum::response::{IntoResponse, Response};
use axum::Json;
use rustq_core::Error;

/// Wraps a core error so handlers can use `?` and still answer with the right status.
pub struct ApiError(pub Error);

impl From<Error> for ApiError {
    fn from(e: Error) -> Self {
        ApiError(e)
    }
}

impl IntoResponse for ApiError {
    fn into_response(self) -> Response {
        let status = match &self.0 {
            Error::NotFound(_) => StatusCode::NOT_FOUND,
            Error::BadTransition { .. } => StatusCode::CONFLICT,
            Error::Db(_) => StatusCode::INTERNAL_SERVER_ERROR,
        };
        (status, Json(serde_json::json!({ "error": self.0.to_string() }))).into_response()
    }
}
