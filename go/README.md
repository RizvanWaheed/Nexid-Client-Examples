# Nexid examples · Go

Go 1.24 clients of Nexid. Most of the code uses only the standard library. Three well-known packages do the parts
that should not be written by hand:

* [coreos/go-oidc](https://github.com/coreos/go-oidc) validates JWTs.
* [crewjam/saml](https://github.com/crewjam/saml) is the SAML service provider.
* [go-ldap/ldap](https://github.com/go-ldap/ldap) is the LDAP client.

The examples read `examples/.env`, which `python3 examples/seed/seed.py` writes.

| Command | Protocol / grant | Port | Library |
|---|---|---|---|
| `go run ./cmd/web` | OIDC authorization code + PKCE (confidential client). Validates the ID token, keeps tokens in a server-side session, renews them before expiry, retries once after a 401, ends the session, revokes the refresh token and does RP-initiated logout. | 7701 | net/http + go-oidc |
| `go run ./cmd/api` | Orders API. Validates `at+jwt` JWTs offline, checks `client_id`, asks AuthZEN for decisions (also batched, `GET /orders/{id}/actions`), reads entitlements, honours obligations, answers CORS. | 7702 | net/http + go-oidc |
| `go run ./cmd/saml` | SAML 2.0 SP: AuthnRequest by redirect, signed Response by POST, `InResponseTo` check, SP metadata. | 7704 | crewjam/saml |
| `go run ./cmd/client-credentials` | OAuth client credentials (Machine client). The token is cached until a minute before it expires. | — | standard library |
| `go run ./cmd/device` | Device authorization grant (RFC 8628) with the public Native client, including refresh-token rotation. | — | standard library |
| `go run ./cmd/ldap` | LDAPv3 paged search (RFC 2696), user bind, RFC 4515 escaping, optional StartTLS. | — | go-ldap |
| `go run ./cmd/radius` | RADIUS PAP with Message-Authenticator, Access-Challenge (MFA) and Status-Server. | — | standard library |
| `go run ./cmd/scim` | SCIM 2.0 joiner → mover → leaver, with groups, PATCH and filters. | — | standard library |
| `go run ./cmd/authz` | AuthZEN batch evaluations, consistency, ReBAC lookup and explain. | — | standard library |

## Run

You need Go 1.24 or later.

```bash
python3 examples/seed/seed.py                 # once the stack runs
cd examples/go
go mod tidy                                   # resolves the three modules and writes go.sum

go run ./cmd/api                              # http://localhost:7702
go run ./cmd/web                              # http://localhost:7701
go run ./cmd/saml                             # http://localhost:7704
go run ./cmd/client-credentials
go run ./cmd/device
go run ./cmd/ldap alice@acme.test 'Examples-Pa55phrase!'
go run ./cmd/radius alice@acme.test 'Examples-Pa55phrase!'
go run ./cmd/scim
go run ./cmd/authz
```

The clients call the Go Orders API on 7702 by default. To target another stack's API, set `ORDERS_API_URL`, for
example `ORDERS_API_URL=http://localhost:7002` for the .NET API. The other web clients, SPAs and mobile apps can call
this one.

## Notes

* **Plain HTTP** is accepted only for a loopback issuer. Session cookies are `Secure` for every other issuer, and TLS
  certificates are always verified.
* **Tokens stay on the server.** The web app keeps them in an in-memory session map, and the cookie holds only a random
  id. Use Redis or a database when you run more than one instance.
* **One refresh at a time.** Nexid rotates refresh tokens, so two parallel refreshes with the same token make the
  second one fail. Each session is locked for the length of a request, so a user's requests never refresh in parallel.
* **Token type.** `internal/accesstoken` checks that the JOSE `typ` header is `at+jwt`, because go-oidc does not. An ID
  token is never accepted as an access token. User access tokens carry no `aud`, so the API checks
  `client_id`/`azp` against `ORDERS_API_ALLOWED_CLIENTS`.
* **SAML.** The seed registers no SP certificate, and Nexid does not require signed AuthnRequests. crewjam/saml still
  needs a key pair to write its metadata, so the example generates one at start and signs nothing with it. Single
  Logout needs a registered SP certificate, so the example signs out locally.
* **Approvals** are kept in memory. Restart the API to reset them.
