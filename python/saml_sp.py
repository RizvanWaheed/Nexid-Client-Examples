"""Nexid example · SAML 2.0 service provider with Flask + python3-saml (http://localhost:7304).

Registered by the seed as "Examples · SAML SP (python)": entity id urn:nexid:examples:saml:python,
ACS http://localhost:7304/saml/acs (HTTP-POST), NameID e-mail, Basic attributes. The IdP's entity id, signing
certificates and SSO endpoint come from Nexid's metadata.

    python saml_sp.py
"""
from __future__ import annotations

import html
import os
import secrets

from flask import Flask, abort, redirect, request, session
from onelogin.saml2.auth import OneLogin_Saml2_Auth
from onelogin.saml2.constants import OneLogin_Saml2_Constants
from onelogin.saml2.idp_metadata_parser import OneLogin_Saml2_IdPMetadataParser

from nexid_examples import settings

PORT = 7304
BASE = f"http://localhost:{PORT}"
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET") or secrets.token_hex(32)
# The ACS receives a POST from Nexid. Locally both run on "localhost" (same site: ports do not count), so a Lax cookie
# comes along; across sites the session cookie must be SameSite=None; Secure or the InResponseTo check has no request id.
app.config.update(SESSION_COOKIE_NAME="nexid-example-python-saml", SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE="None" if not settings.ISSUER_IS_LOCAL else "Lax",
                  SESSION_COOKIE_SECURE=not settings.ISSUER_IS_LOCAL)

idp = OneLogin_Saml2_IdPMetadataParser.parse_remote(settings.required("NEXID_SAML_IDP_METADATA"),
                                                    required_sso_binding=OneLogin_Saml2_Constants.BINDING_HTTP_REDIRECT)
SAML_SETTINGS = OneLogin_Saml2_IdPMetadataParser.merge_settings({
    "strict": True,               # validates destination, audience, recipient, timestamps and signatures
    "debug": False,
    "sp": {
        "entityId": settings.required("NEXID_SAML_SP_ENTITY_ID_PYTHON"),
        "assertionConsumerService": {"url": f"{BASE}/saml/acs", "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"},
        "NameIDFormat": "urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress",
    },
    "security": {
        "wantMessagesSigned": True,      # Nexid signs the Response …
        "wantAssertionsSigned": True,    # … and the Assertion (RSA-SHA256)
        "authnRequestsSigned": False,    # the seed registers no SP certificate
        "rejectDeprecatedAlgorithm": True,
        "allowRepeatAttributeName": True,
    },
}, idp)


def saml_request() -> dict:
    """python3-saml's view of the Flask request. Behind a proxy, use the public scheme, host and port."""
    return {"https": "on" if request.scheme == "https" else "off", "http_host": request.host, "server_port": str(request.environ.get("SERVER_PORT", PORT)),
            "script_name": request.path, "get_data": request.args.copy(), "post_data": request.form.copy()}


def page(title: str, body: str) -> str:
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>body{{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem}}
th{{text-align:left;padding-right:1rem;vertical-align:top}}</style></head><body>{body}</body></html>"""


@app.get("/")
def home():
    user = session.get("saml")
    if not user:
        return page("Nexid · Python SAML SP", """<h1>Nexid example · SAML 2.0 service provider (python3-saml)</h1>
<p>AuthnRequest by HTTP-Redirect; the signed Response is posted to /saml/acs.</p>
<p><a href="/login"><button>Sign in with Nexid (SAML)</button></a> · <a href="/saml/metadata">SP metadata</a></p>""")
    rows = "".join(f"<tr><th>{html.escape(k)}</th><td>{html.escape(', '.join(v))}</td></tr>" for k, v in sorted(user["attributes"].items()))
    return page("Nexid · SAML session", f"""<h1>Signed in with SAML as {html.escape(user['name_id'])}</h1>
<form method="post" action="/logout"><input type="hidden" name="csrf" value="{session['csrf']}"><button>Sign out (local)</button></form>
<p>NameID format {html.escape(user['name_id_format'] or '')}, session index {html.escape(user['session_index'] or '')}</p>
<table>{rows}</table>""")


@app.get("/login")
def login():
    auth = OneLogin_Saml2_Auth(saml_request(), SAML_SETTINGS)
    url = auth.login(return_to=f"{BASE}/")
    session["request_id"] = auth.get_last_request_id()  # InResponseTo check at the ACS
    return redirect(url)


@app.post("/saml/acs")
def acs():
    auth = OneLogin_Saml2_Auth(saml_request(), SAML_SETTINGS)
    auth.process_response(request_id=session.pop("request_id", None))  # None: IdP-initiated responses are accepted
    if auth.get_errors() or not auth.is_authenticated():
        return page("SAML error", f"<h1>SAML response rejected</h1><pre>{html.escape(', '.join(auth.get_errors()))}\n"
                                   f"{html.escape(auth.get_last_error_reason() or '')}</pre><a href='/'>Back</a>"), 400
    session.clear()
    session.update(csrf=secrets.token_urlsafe(32), saml={
        "name_id": auth.get_nameid(), "name_id_format": auth.get_nameid_format(),
        "session_index": auth.get_session_index(), "attributes": auth.get_attributes()})
    return redirect("/")


@app.get("/saml/metadata")
def metadata():
    sp = OneLogin_Saml2_Auth(saml_request(), SAML_SETTINGS).get_settings()
    xml = sp.get_sp_metadata()
    errors = sp.validate_metadata(xml)
    if errors:
        abort(500, ", ".join(errors))
    return xml, 200, {"Content-Type": "application/samlmetadata+xml"}


@app.post("/logout")
def logout():
    # Local sign-out. SAML Single Logout requires an SP signing certificate registered in Nexid.
    if not secrets.compare_digest(request.form.get("csrf", ""), session.get("csrf", "-")):
        abort(400)
    session.clear()
    return redirect("/")


if __name__ == "__main__":
    app.run(host="localhost", port=PORT)
