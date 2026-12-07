# Nexid examples · Python

Python 3.12+ clients of Nexid. They read `examples/.env`, written by `python3 examples/seed/seed.py`.

| Script | Protocol / grant | Port | Library |
|---|---|---|---|
| `web_login.py` | OIDC authorization code + PKCE (confidential), ID token validation, refresh, RP-initiated logout | 7301 | Flask + Authlib |
| `orders_api.py` | Orders API: JWT `at+jwt` validated offline, `client_id` check, AuthZEN decisions, entitlements, CORS | 7302 | FastAPI + PyJWT |
| `saml_sp.py` | SAML 2.0 SP: AuthnRequest (redirect), signed Response (POST), InResponseTo, SP metadata | 7304 | Flask + python3-saml |
| `client_credentials.py` | OAuth client credentials (Machine client) | — | requests |
| `device.py` | Device authorization grant (RFC 8628), public Native client | — | requests |
| `ldap_client.py` | LDAPv3 paged search, user bind, RFC 4515 escaping, optional StartTLS | — | ldap3 |
| `radius_client.py` | RADIUS PAP with Message-Authenticator, Access-Challenge (MFA), Status-Server | — | standard library |
| `scim_client.py` | SCIM 2.0 joiner → mover → leaver, groups, PATCH, filter | — | requests |
| `authz_client.py` | AuthZEN batch evaluations, consistency, ReBAC lookup, explain | — | requests |

## Run

```bash
python3 examples/seed/seed.py                 # once the stack runs
cd examples/python
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt               # python3-saml needs libxmlsec1 (apt install libxmlsec1-dev pkg-config)

python orders_api.py                          # :7302
python web_login.py                           # http://localhost:7301
python saml_sp.py                             # http://localhost:7304
python client_credentials.py
python device.py
python ldap_client.py alice@acme.test 'Examples-Pa55phrase!'
python radius_client.py alice@acme.test 'Examples-Pa55phrase!'
python scim_client.py
python authz_client.py
```

The clients call the FastAPI Orders API on 7302 by default; `ORDERS_API_URL=http://localhost:7002` targets the .NET API.

## Notes

* **Plain HTTP** only for a loopback issuer: `web_login.py` sets `AUTHLIB_INSECURE_TRANSPORT` only then, and the session
  cookie is `Secure` for every other issuer.
* **Tokens stay on the server** in `web_login.py` (an in-memory store keyed by a random session id). Flask's default
  session is a signed — not encrypted — cookie, and tokens do not belong in it.
* **`typ` `at+jwt`** is checked before the signature in `orders_api.py`; PyJWT does not check `typ` itself.
* **Audience**: user access tokens carry no `aud` unless an `authz.*` scope was requested, so the API validates
  `client_id`/`azp` against `ORDERS_API_ALLOWED_CLIENTS`.
* **SAML Single Logout** needs an SP signing certificate registered in Nexid; the example signs out locally.
