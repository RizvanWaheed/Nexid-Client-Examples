//! The issuer, its discovery document, the token endpoint, client credentials and the Orders API.

use std::sync::{LazyLock, Mutex};
use std::time::{Duration, Instant};

use base64::engine::general_purpose::{STANDARD, URL_SAFE_NO_PAD};
use base64::Engine;
use serde::Deserialize;
use serde_json::Value;
use sha2::{Digest, Sha256};

use crate::env;

/// The HTTP client of every example: a timeout, TLS verification left on.
pub static HTTP: LazyLock<reqwest::Client> = LazyLock::new(|| {
    reqwest::Client::builder()
        .timeout(Duration::from_secs(10))
        .user_agent("nexid-examples-rust")
        .build()
        .expect("HTTP client")
});

pub type Error = Box<dyn std::error::Error + Send + Sync>;
pub type Result<T> = std::result::Result<T, Error>;

/// The public origin of Nexid (NEXID_ISSUER), without a trailing slash.
pub fn issuer() -> String {
    env::required("NEXID_ISSUER").trim_end_matches('/').to_owned()
}

/// Plain HTTP is accepted only for a loopback issuer (the local development stack).
pub fn issuer_is_local() -> bool {
    url::Url::parse(&issuer())
        .ok()
        .and_then(|u| u.host().map(|h| h.to_owned()))
        .is_some_and(|host| match host {
            url::Host::Domain(d) => d == "localhost",
            url::Host::Ipv4(ip) => ip.is_loopback(),
            url::Host::Ipv6(ip) => ip.is_loopback(),
        })
}

/// The Orders API the clients call (ORDERS_API_URL, default the Rust API on 7802).
pub fn orders_api() -> String {
    env::or("ORDERS_API_URL", "http://localhost:7802").trim_end_matches('/').to_owned()
}

/// The part of /.well-known/openid-configuration the examples use.
#[derive(Clone, Debug, Deserialize)]
pub struct Discovery {
    pub issuer: String,
    pub authorization_endpoint: String,
    pub token_endpoint: String,
    pub userinfo_endpoint: Option<String>,
    pub end_session_endpoint: Option<String>,
    pub revocation_endpoint: Option<String>,
    pub device_authorization_endpoint: Option<String>,
    pub jwks_uri: String,
}

static DISCOVERY: Mutex<Option<(Discovery, Instant)>> = Mutex::new(None);

/// The discovery document, cached for 10 minutes.
pub async fn discovery() -> Result<Discovery> {
    if let Some((d, at)) = DISCOVERY.lock().unwrap().as_ref() {
        if at.elapsed() < Duration::from_secs(600) {
            return Ok(d.clone());
        }
    }
    let url = format!("{}/.well-known/openid-configuration", issuer());
    let response = HTTP
        .get(&url)
        .send()
        .await
        .map_err(|e| format!("Discovery failed: {e}. Is Nexid running at {}?", issuer()))?;
    if !response.status().is_success() {
        return Err(format!("Discovery failed: HTTP {}. Is Nexid running at {}?", response.status(), issuer()).into());
    }
    let d: Discovery = response.json().await?;
    *DISCOVERY.lock().unwrap() = Some((d.clone(), Instant::now()));
    Ok(d)
}

/// A token endpoint response.
#[derive(Clone, Debug, Deserialize)]
pub struct Tokens {
    pub access_token: String,
    #[serde(default)]
    pub expires_in: Option<u64>,
    #[serde(default)]
    pub refresh_token: Option<String>,
    #[serde(default)]
    pub id_token: Option<String>,
    #[serde(default)]
    pub scope: Option<String>,
}

/// An error response of the token endpoint (RFC 6749 §5.2).
#[derive(Debug, Deserialize)]
pub struct OAuthError {
    pub error: String,
    #[serde(default)]
    pub error_description: Option<String>,
}

impl std::fmt::Display for OAuthError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match &self.error_description {
            Some(d) => write!(f, "{}: {d}", self.error),
            None => write!(f, "{}", self.error),
        }
    }
}

impl std::error::Error for OAuthError {}

/// POST to the token endpoint. Confidential clients authenticate with HTTP Basic (client_secret_basic, the id and the
/// secret form-encoded first, RFC 6749 §2.3.1); public clients send client_id in the form instead.
pub async fn token_request(form: &[(&str, &str)], client: Option<(&str, &str)>) -> Result<Tokens> {
    let d = discovery().await?;
    let mut request = HTTP.post(&d.token_endpoint).form(form).header("Accept", "application/json");
    if let Some((id, secret)) = client {
        request = request.header("Authorization", basic_auth(id, secret));
    }
    let response = request.send().await?;
    let status = response.status();
    let body = response.bytes().await?;
    if !status.is_success() {
        let error = serde_json::from_slice::<OAuthError>(&body).unwrap_or(OAuthError {
            error: format!("http_{}", status.as_u16()),
            error_description: None,
        });
        return Err(Box::new(error));
    }
    Ok(serde_json::from_slice(&body)?)
}

/// The client_secret_basic header value.
pub fn basic_auth(id: &str, secret: &str) -> String {
    let encode = |s: &str| url::form_urlencoded::byte_serialize(s.as_bytes()).collect::<String>();
    format!("Basic {}", STANDARD.encode(format!("{}:{}", encode(id), encode(secret))))
}

/// A client-credentials access token reused until a minute before it expires (Nexid issues 15-minute access tokens).
/// One request to Nexid at a time.
pub struct ClientCredentials {
    id_key: &'static str,
    secret_key: &'static str,
    scope: Option<&'static str>,
    cached: tokio::sync::Mutex<Option<(String, Instant)>>,
}

impl ClientCredentials {
    pub const fn new(id_key: &'static str, secret_key: &'static str, scope: Option<&'static str>) -> Self {
        Self {
            id_key,
            secret_key,
            scope,
            cached: tokio::sync::Mutex::const_new(None),
        }
    }

    /// A valid access token, asking Nexid when the cached one is about to expire.
    pub async fn token(&self) -> Result<String> {
        let mut cached = self.cached.lock().await;
        if let Some((token, renew_at)) = cached.as_ref() {
            if Instant::now() < *renew_at {
                return Ok(token.clone());
            }
        }
        let mut form = vec![("grant_type", "client_credentials")];
        if let Some(scope) = self.scope {
            form.push(("scope", scope));
        }
        let (id, secret) = (env::required(self.id_key), env::required(self.secret_key));
        let tokens = token_request(&form, Some((&id, &secret))).await?;
        let lifetime = tokens.expires_in.unwrap_or(900);
        let renew_in = lifetime.saturating_sub(60).max(lifetime / 2);
        *cached = Some((tokens.access_token.clone(), Instant::now() + Duration::from_secs(renew_in)));
        Ok(tokens.access_token)
    }

    /// Drops the cached token, for example after a 401 (key rotation, revoked client).
    pub async fn forget(&self) {
        *self.cached.lock().await = None;
    }
}

/// Calls the Orders API with a bearer token; "METHOD path → status" and the body, for display.
pub async fn call_api(token: &str, method: reqwest::Method, path: &str) -> String {
    let url = format!("{}{path}", orders_api());
    match HTTP.request(method.clone(), &url).bearer_auth(token).send().await {
        Ok(r) => {
            let status = r.status().as_u16();
            format!("{method} {path} → {status}\n{}", r.text().await.unwrap_or_default())
        }
        Err(e) => format!("{method} {path} → Orders API not reachable at {} ({e})", orders_api()),
    }
}

/// The claims of a JWT, for display only: APIs validate the signature (module jwt).
pub fn jwt_payload(token: &str) -> Value {
    token
        .split('.')
        .nth(1)
        .and_then(|p| URL_SAFE_NO_PAD.decode(p).ok())
        .and_then(|b| serde_json::from_slice(&b).ok())
        .unwrap_or(Value::Object(Default::default()))
}

/// `n` random bytes, base64url without padding (state, nonce, PKCE verifier, session ids).
pub fn random_string(n: usize) -> String {
    let bytes: Vec<u8> = (0..n).map(|_| rand::random::<u8>()).collect();
    URL_SAFE_NO_PAD.encode(bytes)
}

/// The S256 code challenge of a verifier (RFC 7636): Nexid requires PKCE from every client.
pub fn pkce_challenge(verifier: &str) -> String {
    URL_SAFE_NO_PAD.encode(Sha256::digest(verifier.as_bytes()))
}

/// Pretty JSON, for display.
pub fn pretty(v: &Value) -> String {
    serde_json::to_string_pretty(v).unwrap_or_default()
}
