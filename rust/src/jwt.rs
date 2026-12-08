//! Offline validation of Nexid JWTs with `jsonwebtoken`: signature against the JWKS (cached, refreshed when an
//! unknown `kid` appears), issuer, expiry (30 s leeway) and the token type. An ID token is never accepted as an
//! access token (RFC 9068: `typ` must be `at+jwt`).

use std::sync::Mutex;
use std::time::{Duration, Instant};

use jsonwebtoken::jwk::JwkSet;
use jsonwebtoken::{decode, decode_header, Algorithm, DecodingKey, Validation};
use serde_json::Value;

use crate::nexid::{self, Result};

/// Algorithms Nexid signs with.
const ALGORITHMS: [Algorithm; 3] = [Algorithm::RS256, Algorithm::PS256, Algorithm::ES256];

static JWKS: Mutex<Option<(JwkSet, Instant)>> = Mutex::new(None);

/// The key for `kid`; the key set is fetched again when it is older than 10 minutes or does not know the kid (key
/// rotation), at most once every 30 seconds for unknown kids.
async fn key(kid: Option<&str>) -> Result<DecodingKey> {
    for attempt in 0..2 {
        let cached = JWKS.lock().unwrap().clone();
        let fresh = cached.as_ref().is_some_and(|(_, at)| at.elapsed() < Duration::from_secs(600));
        if let (true, Some((set, at))) = (fresh, cached.as_ref()) {
            let found = match kid {
                Some(kid) => set.find(kid),
                None => set.keys.first(),
            };
            if let Some(jwk) = found {
                return Ok(DecodingKey::from_jwk(jwk)?);
            }
            if attempt == 1 || at.elapsed() < Duration::from_secs(30) {
                break;
            }
        }
        let d = nexid::discovery().await?;
        let set: JwkSet = nexid::HTTP.get(&d.jwks_uri).send().await?.error_for_status()?.json().await?;
        *JWKS.lock().unwrap() = Some((set, Instant::now()));
    }
    Err(format!("no signing key {}", kid.unwrap_or("(none)")).into())
}

async fn verify(token: &str, audience: Option<&str>) -> Result<Value> {
    let header = decode_header(token)?;
    if !ALGORITHMS.contains(&header.alg) {
        return Err(format!("unsupported alg {:?}", header.alg).into());
    }
    let key = key(header.kid.as_deref()).await?;
    let mut validation = Validation::new(header.alg);
    validation.leeway = 30;
    validation.set_issuer(&[nexid::issuer()]);
    match audience {
        Some(aud) => validation.set_audience(&[aud]),
        None => validation.validate_aud = false, // user access tokens carry no audience: APIs check client_id / azp
    }
    validation.set_required_spec_claims(&["exp", "iat", "sub", "iss"]);
    Ok(decode::<Value>(token, &key, &validation)?.claims)
}

/// An access token (RFC 9068): `typ` must be at+jwt.
pub async fn access_token(token: &str) -> Result<Value> {
    let typ = decode_header(token)?.typ.unwrap_or_default().to_ascii_lowercase();
    if typ != "at+jwt" && typ != "application/at+jwt" {
        return Err("typ must be at+jwt".into());
    }
    verify(token, None).await
}

/// An ID token for this client: issuer, audience, authorized party and nonce (OpenID Connect Core §3.1.3.7).
pub async fn id_token(token: &str, client_id: &str, nonce: &str) -> Result<Value> {
    let claims = verify(token, Some(client_id)).await?;
    if claims["aud"].as_array().is_some_and(|a| a.len() > 1) && claims["azp"].as_str() != Some(client_id) {
        return Err("ID token azp is not this client".into());
    }
    if claims["nonce"].as_str() != Some(nonce) {
        return Err("ID token nonce mismatch".into());
    }
    Ok(claims)
}
