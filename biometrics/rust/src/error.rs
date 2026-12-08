use serde::Deserialize;
use std::time::Duration;

/// RFC 9457 problem details; `code` is stable (subject.not_found, capture.quality_insufficient, ...).
#[derive(Debug, Clone, Deserialize)]
pub struct ApiProblem {
    #[serde(default)]
    pub status: u16,
    #[serde(default)]
    pub code: String,
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub detail: String,
    #[serde(rename = "traceId", default)]
    pub trace_id: Option<String>,
    #[serde(skip)]
    pub retry_after: Option<Duration>,
}

impl ApiProblem {
    /// The subject should retake the capture (quality, liveness, position, no face...).
    pub fn is_capture_rejected(&self) -> bool {
        self.status == 422
    }
}

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("{} {}: {}", .0.status, .0.code, .0.detail)]
    Api(ApiProblem),
    #[error("transport: {0}")]
    Http(#[from] reqwest::Error),
    #[error("token: {0}")]
    Token(String),
    #[error("invalid capture: {0}")]
    InvalidCapture(&'static str),
}

pub type Result<T> = std::result::Result<T, Error>;
