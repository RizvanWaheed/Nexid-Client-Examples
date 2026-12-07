"""Nexid example · OIDC web login with Flask + Authlib (http://localhost:7301).

Authorization code + PKCE (S256), confidential client "Examples · Orders web", ID token validated (signature, issuer,
audience, nonce), refresh token, RP-initiated logout. Tokens stay on the server (in memory): the session cookie only
carries a random id.

    python web_login.py
"""
from __future__ import annotations

import html
import json
import os
import secrets
import time
from urllib.parse import urlencode

from nexid_examples import settings

if settings.ISSUER_IS_LOCAL:
    os.environ.setdefault("AUTHLIB_INSECURE_TRANSPORT", "1")  # plain HTTP only for the loopback development stack

from authlib.integrations.flask_client import OAuth  # noqa: E402
from flask import Flask, abort, redirect, request, session, url_for  # noqa: E402

PORT = 7301
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_NAME="nexid-example-python", SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=not settings.ISSUER_IS_LOCAL)

oauth = OAuth(app)
nexid = oauth.register(
    "nexid",
    client_id=settings.required("NEXID_WEB_CLIENT_ID"),
    client_secret=settings.required("NEXID_WEB_CLIENT_SECRET"),
    server_metadata_url=f"{settings.ISSUER}/.well-known/openid-configuration",
    client_kwargs={
        "scope": "openid profile email roles groups offline_access authz.entitlements",
        "code_challenge_method": "S256",                    # Nexid requires PKCE from every client
        "token_endpoint_auth_method": "client_secret_basic",
    },
)

# Server-side token store: {session id: token}. Use Redis or a database in production.
TOKENS: dict[str, dict] = {}


def page(title: str, body: str) -> str:
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>body{{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem}}
th{{text-align:left;padding-right:1rem;vertical-align:top}}pre{{background:#f4f6f8;padding:.8rem;overflow:auto}}
button{{margin:0 .3rem .3rem 0}}</style></head><body>{body}</body></html>"""


def claims_table(claims: dict) -> str:
    rows = "".join(f"<tr><th>{html.escape(k)}</th><td>{html.escape(json.dumps(v) if not isinstance(v, str) else v)}</td></tr>"
                   for k, v in sorted(claims.items()))
    return f"<table>{rows}</table>"


def fresh_token() -> dict | None:
    """The user's tokens, refreshed a minute before the access token expires (refresh tokens rotate)."""
    sid = session.get("sid")
    token = TOKENS.get(sid) if sid else None
    if not token:
        return None
    if token.get("expires_at", 0) - 60 < time.time() and token.get("refresh_token"):
        try:
            renewed = nexid.fetch_access_token(grant_type="refresh_token", refresh_token=token["refresh_token"])
        except Exception:  # noqa: BLE001 - refresh token expired or revoked: sign in again
            TOKENS.pop(sid, None)
            return None
        token = {**token, **renewed}
        TOKENS[sid] = token
    return token


def signed_in(token: dict, result: str | None = None) -> str:
    user = token.get("userinfo") or {}
    csrf = session["csrf"]
    buttons = "".join(
        f'<form method="post" action="/call" style="display:inline"><input type="hidden" name="csrf" value="{csrf}">'
        f'<input type="hidden" name="method" value="{m}"><input type="hidden" name="path" value="{p}"><button>{label}</button></form>'
        for m, p, label in [("GET", "/me", "GET /me"), ("GET", "/orders", "GET /orders"),
                            ("POST", "/orders/o-1001/approve", "Approve o-1001"), ("POST", "/orders/o-1002/approve", "Approve o-1002"),
                            ("GET", "/orders/o-1001/export", "Export o-1001")])
    return page("Nexid · signed in", f"""<h1>Signed in as {html.escape(str(user.get('name') or user.get('sub')))}</h1>
<p>{buttons}</p>
<form method="post" action="/logout"><input type="hidden" name="csrf" value="{csrf}"><button>Sign out</button></form>
{f'<pre>{html.escape(result)}</pre>' if result else ''}
<h3>ID token claims</h3>{claims_table(user)}
<h3>Access token claims</h3>{claims_table(settings.jwt_payload(token.get('access_token', '')))}""")


@app.get("/")
def home():
    token = fresh_token()
    if token:
        return signed_in(token)
    return page("Nexid · Flask example", """<h1>Nexid example · Flask + Authlib OIDC login</h1>
<p>Authorization code + PKCE, confidential client, refresh token, RP-initiated logout.</p>
<p><a href="/login"><button>Sign in with Nexid</button></a></p>""")


@app.get("/login")
def login():
    return nexid.authorize_redirect(url_for("callback", _external=True))  # state, nonce and PKCE kept in the session


@app.get("/callback")
def callback():
    token = nexid.authorize_access_token()  # checks state, exchanges the code with the verifier, validates the ID token
    session.clear()                          # new session after sign-in (fixation)
    session["sid"] = secrets.token_urlsafe(32)
    session["csrf"] = secrets.token_urlsafe(32)
    TOKENS[session["sid"]] = token
    return redirect("/")


def check_csrf() -> None:
    if not secrets.compare_digest(request.form.get("csrf", ""), session.get("csrf", "-")):
        abort(400, "CSRF token mismatch")


@app.post("/call")
def call():
    check_csrf()
    token = fresh_token()
    if not token:
        return redirect("/")
    path, method = request.form.get("path", "/"), request.form.get("method", "GET")
    if not path.startswith("/") or "//" in path or method not in ("GET", "POST"):
        abort(400)
    return signed_in(token, settings.call_api(token["access_token"], method, path))


@app.post("/logout")
def logout():
    check_csrf()
    token = TOKENS.pop(session.get("sid", ""), None)
    session.clear()
    end_session = nexid.load_server_metadata().get("end_session_endpoint")
    if not end_session or not token:
        return redirect("/")
    return redirect(f"{end_session}?" + urlencode({
        "id_token_hint": token.get("id_token", ""),
        "post_logout_redirect_uri": f"http://localhost:{PORT}/",
        "client_id": settings.required("NEXID_WEB_CLIENT_ID"),
    }))


if __name__ == "__main__":
    app.run(host="localhost", port=PORT)
