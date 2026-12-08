from __future__ import annotations

import threading
import time
from typing import Iterable, Optional, Protocol

import requests


class TokenProvider(Protocol):
    def token(self) -> str: ...


class StaticTokenProvider:
    def __init__(self, token: str):
        self._token = token

    def token(self) -> str:
        return self._token


class ClientCredentialsTokenProvider:
    """OAuth 2.0 client credentials with caching. Server-to-server only; never embed secrets in apps."""

    def __init__(self, token_url: str, client_id: str, client_secret: str, scopes: Iterable[str] = (),
                 session: Optional[requests.Session] = None):
        self._url, self._id, self._secret, self._scopes = token_url, client_id, client_secret, " ".join(scopes)
        self._session = session or requests.Session()
        self._lock = threading.Lock()
        self._token: Optional[str] = None
        self._expires = 0.0

    def token(self) -> str:
        with self._lock:
            if self._token and self._expires - time.time() > 60:
                return self._token
            form = {"grant_type": "client_credentials", "client_id": self._id, "client_secret": self._secret}
            if self._scopes:
                form["scope"] = self._scopes
            r = self._session.post(self._url, data=form, timeout=30)
            r.raise_for_status()
            body = r.json()
            self._token, self._expires = body["access_token"], time.time() + int(body.get("expires_in", 300))
            return self._token
