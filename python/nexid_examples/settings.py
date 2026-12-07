"""examples/.env (written by examples/seed/seed.py) under the process environment, and small OAuth helpers."""
from __future__ import annotations

import base64
import json
import os
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import requests


def _load_env() -> Path | None:
    for directory in [Path.cwd(), *Path.cwd().parents, Path(__file__).resolve().parent, *Path(__file__).resolve().parents]:
        for candidate in (directory / ".env", directory / "examples" / ".env"):
            if candidate.is_file():
                for line in candidate.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, _, value = line.partition("=")
                    os.environ.setdefault(key.strip(), value.strip())  # the environment wins
                return candidate
    return None


ENV_FILE = _load_env()


def required(key: str) -> str:
    value = os.environ.get(key)
    if not value:
        raise SystemExit(f"{key} is not set. Run `python3 examples/seed/seed.py` against the running stack, or set it in the environment.")
    return value


def optional(key: str, default: str | None = None) -> str | None:
    return os.environ.get(key) or default


ISSUER = required("NEXID_ISSUER").rstrip("/")
TENANT = optional("NEXID_TENANT", "acme")
ISSUER_IS_LOCAL = urlparse(ISSUER).hostname in ("localhost", "127.0.0.1", "::1")
ORDERS_API = (optional("ORDERS_API_URL", "http://localhost:7302") or "").rstrip("/")
TIMEOUT = 10

_discovery: dict | None = None


def discovery() -> dict:
    global _discovery
    if _discovery is None:
        response = requests.get(f"{ISSUER}/.well-known/openid-configuration", timeout=TIMEOUT)
        response.raise_for_status()
        _discovery = response.json()
    return _discovery


class OAuthError(Exception):
    def __init__(self, error: str, description: str | None = None):
        super().__init__(f"{error}: {description}" if description else error)
        self.error = error


def token_request(fields: dict[str, str], client_id: str | None = None, client_secret: str | None = None) -> dict:
    """POST to the token endpoint; HTTP Basic client authentication for confidential clients (RFC 6749 §2.3.1)."""
    auth = None
    if client_secret is not None and client_id is not None:
        from urllib.parse import quote_plus
        auth = (quote_plus(client_id), quote_plus(client_secret))
    response = requests.post(discovery()["token_endpoint"], data=fields, auth=auth, timeout=TIMEOUT)
    body = response.json() if response.content else {}
    if not response.ok:
        raise OAuthError(body.get("error", str(response.status_code)), body.get("error_description"))
    return body


class CachedClientCredentials:
    """A client-credentials token reused until a minute before it expires (Nexid issues 15-minute access tokens)."""

    def __init__(self, client_id_key: str, client_secret_key: str, scope: str | None = None):
        self._id, self._secret, self._scope = client_id_key, client_secret_key, scope
        self._token: str | None = None
        self._renew_at = 0.0
        self._lock = threading.Lock()

    def get(self) -> str:
        with self._lock:
            if self._token and time.monotonic() < self._renew_at:
                return self._token
            fields = {"grant_type": "client_credentials"}
            if self._scope:
                fields["scope"] = self._scope
            body = token_request(fields, required(self._id), required(self._secret))
            lifetime = int(body.get("expires_in", 900))
            self._token = body["access_token"]
            self._renew_at = time.monotonic() + max(lifetime - 60, lifetime / 2)
            return self._token


def jwt_payload(token: str) -> dict:
    """The payload of a JWT, for display only: APIs validate the signature."""
    try:
        part = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (IndexError, ValueError):
        return {}


def call_api(token: str, method: str, path: str) -> str:
    try:
        response = requests.request(method, ORDERS_API + path, headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT)
        return f"{method} {path} → {response.status_code}\n{response.text}"
    except requests.RequestException as error:
        return f"{method} {path} → Orders API not reachable at {ORDERS_API} ({type(error).__name__})"
