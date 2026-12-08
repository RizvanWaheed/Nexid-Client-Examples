use crate::error::{Error, Result};
use serde::Deserialize;
use std::time::{Duration, Instant};
use tokio::sync::Mutex;

/// Source of bearer tokens.
pub enum TokenSource {
    /// A token obtained elsewhere (e.g. a user's token relayed by your backend).
    Static(String),
    /// OAuth 2.0 client credentials with caching. Server-to-server only.
    ClientCredentials(ClientCredentials),
}

pub struct ClientCredentials {
    token_url: String,
    form: Vec<(String, String)>,
    cache: Mutex<Option<(String, Instant)>>,
}

impl ClientCredentials {
    pub fn new(
        token_url: impl Into<String>,
        client_id: impl Into<String>,
        client_secret: impl Into<String>,
        scopes: &[&str],
    ) -> Self {
        let mut form = vec![
            ("grant_type".to_string(), "client_credentials".to_string()),
            ("client_id".to_string(), client_id.into()),
            ("client_secret".to_string(), client_secret.into()),
        ];
        if !scopes.is_empty() {
            form.push(("scope".to_string(), scopes.join(" ")));
        }
        Self {
            token_url: token_url.into(),
            form,
            cache: Mutex::new(None),
        }
    }

    async fn token(&self, http: &reqwest::Client) -> Result<String> {
        let mut cache = self.cache.lock().await;
        if let Some((token, expires)) = cache.as_ref() {
            if expires.saturating_duration_since(Instant::now()) > Duration::from_secs(60) {
                return Ok(token.clone());
            }
        }
        #[derive(Deserialize)]
        struct Body {
            access_token: String,
            expires_in: Option<u64>,
        }
        let resp = http.post(&self.token_url).form(&self.form).send().await?;
        if !resp.status().is_success() {
            return Err(Error::Token(format!(
                "token endpoint returned {}",
                resp.status()
            )));
        }
        let body: Body = resp.json().await?;
        let expires = Instant::now() + Duration::from_secs(body.expires_in.unwrap_or(300));
        *cache = Some((body.access_token.clone(), expires));
        Ok(body.access_token)
    }
}

impl TokenSource {
    pub(crate) async fn token(&self, http: &reqwest::Client) -> Result<String> {
        match self {
            TokenSource::Static(t) => Ok(t.clone()),
            TokenSource::ClientCredentials(c) => c.token(http).await,
        }
    }
}
