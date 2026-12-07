# Nexid examples · Rust

Rust clients of Nexid in one Cargo package with nine binaries. Web parts use [axum](https://github.com/tokio-rs/axum)
and HTTP calls use [reqwest](https://github.com/seanmonstar/reqwest). Each protocol uses one established crate:

* [jsonwebtoken](https://github.com/Keats/jsonwebtoken) validates JWTs.
* [ldap3](https://github.com/inejge/ldap3) is the LDAP client.
* [samael](https://github.com/njaremko/samael) is the SAML service provider.

The examples read `examples/.env`, which `python3 examples/seed/seed.py` writes.

| Command | Protocol / grant | Port | Crates |
|---|---|---|---|
| `cargo run --bin web` | OIDC authorization code + PKCE (confidential client). Validates the ID token, keeps tokens in a server-side session, renews them before expiry, retries once after a 401, ends the session, revokes the refresh token and does RP-initiated logout. | 7801 | axum, reqwest, jsonwebtoken |
| `cargo run --bin api` | Orders API. Validates `at+jwt` JWTs offline, checks `client_id`, asks AuthZEN for decisions (also batched, `GET /orders/{id}/actions`), reads entitlements, honours obligations, answers CORS. | 7802 | axum, jsonwebtoken |
| `cargo run --features saml --bin saml` | SAML 2.0 SP: AuthnRequest by redirect, signed Response by POST, `InResponseTo` check, SP metadata. | 7804 | samael (xmlsec) |
| `cargo run --bin client_credentials` | OAuth client credentials (Machine client). The token is cached until a minute before it expires. | — | reqwest |
| `cargo run --bin device` | Device authorization grant (RFC 8628) with the public Native client, including refresh-token rotation. | — | reqwest |
| `cargo run --bin ldap` | LDAPv3 paged search (RFC 2696), user bind, RFC 4515 escaping, optional StartTLS. | — | ldap3 |
| `cargo run --bin radius` | RADIUS PAP with Message-Authenticator, Access-Challenge (MFA) and Status-Server. | — | md-5, hmac |
| `cargo run --bin scim` | SCIM 2.0 joiner → mover → leaver, with groups, PATCH and filters. | — | reqwest |
| `cargo run --bin authz` | AuthZEN batch evaluations, consistency, ReBAC lookup and explain. | — | reqwest |

## Run

You need Rust 1.88 or later (edition 2024).

```bash
python3 examples/seed/seed.py                 # once the stack runs
cd examples/rust

cargo run --bin api                           # http://localhost:7802
cargo run --bin web                           # http://localhost:7801
cargo run --bin client_credentials
cargo run --bin device
cargo run --bin ldap -- alice@acme.test 'Examples-Pa55phrase!'
cargo run --bin radius -- alice@acme.test 'Examples-Pa55phrase!'
cargo run --bin scim
cargo run --bin authz

# SAML needs the xmlsec1 C library for XML signatures:
#   Debian/Ubuntu: apt install libxml2-dev libxmlsec1-dev libxmlsec1-openssl pkg-config clang
#   macOS:         brew install libxmlsec1 pkg-config
cargo run --features saml --bin saml          # http://localhost:7804
```

The clients call the Rust Orders API on 7802 by default. To target another stack's API, set `ORDERS_API_URL`, for
example `ORDERS_API_URL=http://localhost:7002`.

## Notes

* **Plain HTTP** is accepted only for a loopback issuer. Session cookies are `Secure` for every other issuer. reqwest
  verifies TLS with rustls and the platform's roots.
* **Tokens stay on the server.** The web app keeps them in an in-memory session map, and the cookie holds only a random
  id.
* **One refresh at a time.** Each session sits behind a `tokio::sync::Mutex` that is held for the whole request,
  because Nexid rotates refresh tokens.
* **JWT validation** (`src/jwt.rs`):
  * The signature is checked against the JWKS. The key set is fetched again when an unknown `kid` appears, at most
    once every 30 seconds.
  * The issuer and expiry are checked, with 30 seconds of leeway.
  * For access tokens, `typ` must be `at+jwt`.
  * For ID tokens, the audience, `azp` and nonce are checked.
* **SAML is optional** (`--features saml`) so that the other binaries build without the C libraries. Signing out is
  local only.
* **Approvals** are kept in memory. Restart the API to reset them.
