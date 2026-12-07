//! Settings from `examples/.env` (written by `python3 examples/seed/seed.py`) under the process environment: a
//! variable set in the environment wins over the file.

use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::OnceLock;

static FILE: OnceLock<HashMap<String, String>> = OnceLock::new();

/// A setting, or exit with a hint to run the seed.
pub fn required(key: &str) -> String {
    optional(key).unwrap_or_else(|| {
        eprintln!("{key} is not set. Run `python3 examples/seed/seed.py` against the running stack, or set it in the environment.");
        std::process::exit(2)
    })
}

/// A setting, or None when it is empty.
pub fn optional(key: &str) -> Option<String> {
    if let Ok(v) = std::env::var(key) {
        if !v.is_empty() {
            return Some(v);
        }
    }
    FILE.get_or_init(load).get(key).filter(|v| !v.is_empty()).cloned()
}

/// A setting, or `fallback`.
pub fn or(key: &str, fallback: &str) -> String {
    optional(key).unwrap_or_else(|| fallback.to_owned())
}

/// A comma-separated setting.
pub fn list(key: &str) -> Vec<String> {
    optional(key)
        .unwrap_or_default()
        .split(',')
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .map(str::to_owned)
        .collect()
}

/// Finds examples/.env from the working directory upwards (the examples run from the repository, examples/ or
/// examples/rust).
fn load() -> HashMap<String, String> {
    let mut dir: Option<PathBuf> = std::env::current_dir().ok();
    while let Some(d) = dir {
        for candidate in [d.join(".env"), d.join("examples").join(".env")] {
            if let Some(values) = parse(&candidate) {
                return values;
            }
        }
        dir = d.parent().map(Path::to_path_buf);
    }
    HashMap::new()
}

/// KEY=value lines (# comments, optional quotes); only the examples' file (it holds NEXID_ISSUER).
fn parse(path: &Path) -> Option<HashMap<String, String>> {
    let text = std::fs::read_to_string(path).ok()?;
    let mut values = HashMap::new();
    for line in text.lines().map(str::trim) {
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        let Some((key, value)) = line.split_once('=') else { continue };
        let value = value.trim();
        let unquoted = if value.len() >= 2 && (value.starts_with('"') || value.starts_with('\'')) && value.ends_with(&value[..1]) {
            &value[1..value.len() - 1]
        } else {
            value
        };
        values.insert(key.trim().to_owned(), unquoted.to_owned());
    }
    values.contains_key("NEXID_ISSUER").then_some(values)
}
