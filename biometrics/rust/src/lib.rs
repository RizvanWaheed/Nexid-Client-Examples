//! Async client for the Nexid Biometrics API (through the gateway).
mod error;
mod models;
mod token;

pub use error::{ApiProblem, Error, Result};
pub use models::*;
pub use token::{ClientCredentials, TokenSource};

use reqwest::{multipart, Method, RequestBuilder, Response};
use serde::de::DeserializeOwned;
use serde_json::json;
use std::{sync::Arc, time::Duration};

/// Client for the gateway. Cheap to clone; share one instance.
#[derive(Clone)]
pub struct Client {
    base: Arc<str>,
    http: reqwest::Client,
    tokens: Arc<Option<TokenSource>>,
}

impl Client {
    /// `base_url` is the gateway root, e.g. `http://localhost:8080`.
    pub fn new(base_url: &str, tokens: Option<TokenSource>) -> Result<Self> {
        let http = reqwest::Client::builder()
            .timeout(Duration::from_secs(60))
            .build()?;
        Ok(Self {
            base: base_url.trim_end_matches('/').into(),
            http,
            tokens: Arc::new(tokens),
        })
    }

    // ------------------------------------------------------------ subjects
    pub async fn create_subject(
        &self,
        external_id: &str,
        display_name: Option<&str>,
    ) -> Result<Subject> {
        self.json(
            Method::POST,
            "/v1/biometrics/subjects",
            Some(json!({ "externalId": external_id, "displayName": display_name })),
        )
        .await
    }

    pub async fn get_subject(&self, id: &str) -> Result<Subject> {
        self.json(Method::GET, &format!("/v1/biometrics/subjects/{id}"), None)
            .await
    }

    pub async fn find_subject(&self, external_id: &str) -> Result<Subject> {
        let req = self
            .http
            .get(format!("{}/v1/biometrics/subjects/lookup", self.base))
            .query(&[("externalId", external_id)]);
        self.execute(req).await
    }

    /// `status`: Active or Suspended (scope biometrics.admin).
    /// Pages through the organisation's subjects, newest first.
    pub async fn list_subjects(&self, query: &SubjectQuery) -> Result<SubjectPage> {
        let mut params: Vec<(&str, String)> = Vec::new();
        if let Some(v) = query.search.as_deref().filter(|v| !v.trim().is_empty()) {
            params.push(("search", v.to_string()));
        }
        if let Some(v) = query
            .external_id
            .as_deref()
            .filter(|v| !v.trim().is_empty())
        {
            params.push(("externalId", v.to_string()));
        }
        if let Some(v) = query.linked_to_user {
            params.push(("linkedToUser", v.to_string()));
        }
        if let Some(v) = query.skip {
            params.push(("skip", v.to_string()));
        }
        if let Some(v) = query.take {
            params.push(("take", v.to_string()));
        }
        let req = self
            .http
            .get(format!("{}/v1/biometrics/subjects", self.base))
            .query(&params);
        self.execute(req).await
    }

    /// Renames, suspends or reactivates a subject (scope `biometrics.admin`).
    pub async fn update_subject(&self, id: &str, update: &SubjectUpdate) -> Result<Subject> {
        let mut body = serde_json::Map::new();
        if let Some(name) = &update.display_name {
            body.insert("displayName".into(), json!(name));
        }
        if let Some(status) = update.status {
            body.insert("status".into(), json!(status));
        }
        self.json(
            Method::PATCH,
            &format!("/v1/biometrics/subjects/{id}"),
            Some(serde_json::Value::Object(body)),
        )
        .await
    }

    pub async fn set_subject_status(&self, id: &str, status: SubjectStatus) -> Result<Subject> {
        self.json(
            Method::PATCH,
            &format!("/v1/biometrics/subjects/{id}/status"),
            Some(json!({ "status": status })),
        )
        .await
    }

    /// 202: every deployed modality erases the subject's templates asynchronously.
    pub async fn delete_subject(&self, id: &str) -> Result<()> {
        self.empty(Method::DELETE, &format!("/v1/biometrics/subjects/{id}"))
            .await
    }

    // ------------------------------------------------------------ gateway aggregation
    pub async fn modalities(&self) -> Result<Vec<Capabilities>> {
        self.json(Method::GET, "/v1/biometrics/modalities", None)
            .await
    }

    pub async fn subject_templates(&self, subject_id: &str) -> Result<SubjectTemplates> {
        self.json(
            Method::GET,
            &format!("/v1/biometrics/subjects/{subject_id}/templates"),
            None,
        )
        .await
    }

    /// One modality service, e.g. `client.modality(modality::IRIS)`.
    pub fn modality(&self, slug: &str) -> ModalityClient {
        ModalityClient {
            client: self.clone(),
            prefix: format!("/v1/biometrics/{slug}"),
        }
    }

    // ------------------------------------------------------------ transport
    async fn json<T: DeserializeOwned>(
        &self,
        method: Method,
        path: &str,
        body: Option<serde_json::Value>,
    ) -> Result<T> {
        let mut req = self.http.request(method, format!("{}{}", self.base, path));
        if let Some(b) = body {
            req = req.json(&b);
        }
        self.execute(req).await
    }

    async fn empty(&self, method: Method, path: &str) -> Result<()> {
        self.send(self.http.request(method, format!("{}{}", self.base, path)))
            .await
            .map(|_| ())
    }

    async fn multipart<T: DeserializeOwned>(
        &self,
        path: &str,
        capture: &Capture,
        fields: &[(&str, Option<String>)],
    ) -> Result<T> {
        if capture.images.is_empty() {
            return Err(Error::InvalidCapture("a capture needs at least one image"));
        }
        let mut form = multipart::Form::new();
        if let Some(p) = &capture.position {
            form = form.text("position", p.clone());
        }
        if let Some(s) = &capture.source {
            form = form.text("source", s.clone());
        }
        for (name, value) in fields {
            if let Some(v) = value {
                form = form.text(name.to_string(), v.clone());
            }
        }
        for (i, img) in capture.images.iter().enumerate() {
            let part = multipart::Part::bytes(img.data.clone())
                .file_name(
                    img.file_name
                        .clone()
                        .unwrap_or_else(|| format!("frame-{i}")),
                )
                .mime_str(&img.content_type)?;
            form = form.part("images", part);
        }
        self.execute(
            self.http
                .post(format!("{}{}", self.base, path))
                .multipart(form),
        )
        .await
    }

    async fn execute<T: DeserializeOwned>(&self, req: RequestBuilder) -> Result<T> {
        Ok(self.send(req).await?.json::<T>().await?)
    }

    async fn send(&self, mut req: RequestBuilder) -> Result<Response> {
        req = req.header("Accept", "application/json");
        if let Some(tokens) = self.tokens.as_ref() {
            req = req.bearer_auth(tokens.token(&self.http).await?);
        }
        let resp = req.send().await?;
        if resp.status().is_success() {
            return Ok(resp);
        }
        let status = resp.status().as_u16();
        let retry_after = resp
            .headers()
            .get("Retry-After")
            .and_then(|v| v.to_str().ok())
            .and_then(|v| v.parse::<u64>().ok())
            .map(Duration::from_secs);
        let text = resp.text().await.unwrap_or_default();
        let mut problem: ApiProblem = serde_json::from_str(&text).unwrap_or(ApiProblem {
            status,
            code: String::new(),
            title: String::new(),
            detail: text.chars().take(500).collect(),
            trace_id: None,
            retry_after: None,
        });
        problem.status = status;
        if problem.detail.is_empty() {
            problem.detail = problem.title.clone(); // Nexid puts the message in the title
        }
        problem.retry_after = retry_after;
        if problem.code.is_empty() {
            problem.code = format!("http.{status}");
        }
        Err(Error::Api(problem))
    }
}

/// API of one modality service.
#[derive(Clone)]
pub struct ModalityClient {
    client: Client,
    prefix: String,
}

impl ModalityClient {
    pub async fn capabilities(&self) -> Result<Capabilities> {
        self.client
            .json(Method::GET, &format!("{}/capabilities", self.prefix), None)
            .await
    }

    /// `external_id` registers the subject implicitly in Standalone deployments.
    pub async fn enroll(
        &self,
        subject_id: &str,
        capture: &Capture,
        external_id: Option<&str>,
    ) -> Result<EnrollmentResult> {
        self.client
            .multipart(
                &format!("{}/subjects/{subject_id}/enrollments", self.prefix),
                capture,
                &[("externalId", external_id.map(String::from))],
            )
            .await
    }

    /// 1:1. `NoMatch` and `Rejected` are results, not errors.
    pub async fn verify(&self, subject_id: &str, capture: &Capture) -> Result<VerificationResult> {
        self.client
            .multipart(
                &format!("{}/subjects/{subject_id}/verifications", self.prefix),
                capture,
                &[],
            )
            .await
    }

    pub async fn identify(
        &self,
        capture: &Capture,
        max_candidates: Option<u32>,
    ) -> Result<IdentificationResult> {
        self.client
            .multipart(
                &format!("{}/identifications", self.prefix),
                capture,
                &[("maxCandidates", max_candidates.map(|m| m.to_string()))],
            )
            .await
    }

    pub async fn templates(&self, subject_id: &str) -> Result<Vec<TemplateSummary>> {
        self.client
            .json(
                Method::GET,
                &format!("{}/subjects/{subject_id}/templates", self.prefix),
                None,
            )
            .await
    }

    pub async fn delete_template(&self, subject_id: &str, template_id: &str) -> Result<()> {
        self.client
            .empty(
                Method::DELETE,
                &format!(
                    "{}/subjects/{subject_id}/templates/{template_id}",
                    self.prefix
                ),
            )
            .await
    }

    pub async fn erase_subject(&self, subject_id: &str) -> Result<()> {
        self.client
            .empty(
                Method::DELETE,
                &format!("{}/subjects/{subject_id}", self.prefix),
            )
            .await
    }
}
