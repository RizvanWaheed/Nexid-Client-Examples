//! The small HTML pages of the Rust web examples.

use axum::http::{HeaderValue, StatusCode, header};
use axum::response::{IntoResponse, Response};
use serde_json::Value;

/// Escapes text for HTML.
pub fn e(text: impl AsRef<str>) -> String {
    text.as_ref()
        .replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
        .replace('\'', "&#39;")
}

/// A page; `body` is trusted HTML built with [`e`] and [`claims`].
pub fn page(status: StatusCode, title: &str, body: &str) -> Response {
    let html = format!(
        r#"<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{}</title><style>
body{{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#1f2933}}
button{{font:inherit;padding:.35rem .8rem;margin:.15rem;border:1px solid #9aa5b1;border-radius:.3rem;background:#f5f7fa;cursor:pointer}}
pre{{background:#f5f7fa;padding:.8rem;overflow:auto;border-radius:.3rem}}
table{{border-collapse:collapse}}td,th{{border:1px solid #d9e2ec;padding:.25rem .5rem;text-align:left;vertical-align:top}}
.note{{background:#fff8e1;border:1px solid #f0c36d;padding:.6rem;border-radius:.3rem}}
</style></head><body>{body}</body></html>"#,
        e(title)
    );
    let mut response = (status, html).into_response();
    let headers = response.headers_mut();
    headers.insert(header::CONTENT_TYPE, HeaderValue::from_static("text/html; charset=utf-8"));
    headers.insert(
        header::CONTENT_SECURITY_POLICY,
        HeaderValue::from_static("default-src 'none'; style-src 'unsafe-inline'; form-action 'self'"),
    );
    response
}

/// A two-column table of claims, sorted by name.
pub fn claims(claims: &Value) -> String {
    let Some(map) = claims.as_object() else { return String::new() };
    let mut names: Vec<&String> = map.keys().collect();
    names.sort();
    let rows: String = names
        .into_iter()
        .map(|n| {
            let v = match &map[n] {
                Value::String(s) => s.clone(),
                other => other.to_string(),
            };
            format!("<tr><th>{}</th><td>{}</td></tr>", e(n), e(v))
        })
        .collect();
    format!("<table>{rows}</table>")
}
