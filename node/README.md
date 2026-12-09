# Nexid examples · Node.js / TypeScript

Clients of every Nexid protocol, written in TypeScript (ESM, Node ≥ 22.12). They read `examples/.env`, which
`python3 examples/seed/seed.py` writes after registering the clients, users and policies they use.

| Example | Protocol / grant | Port | Library | Run |
|---|---|---|---|---|
| `src/web-express` | OIDC authorization code + PKCE, confidential client, refresh, RP-initiated logout | 7101 | openid-client 6, express-session | `npm run web` |
| `src/api-nestjs` | Resource server: JWT access tokens (`at+jwt`) + AuthZEN decisions + entitlements | 7102 | NestJS 12, jose | `npm run api` |
| `spa/` | OIDC authorization code + PKCE, **public** browser client, silent renew with refresh token | 7103 | oidc-client-ts, Vite | `cd spa && npm run dev` |
| `src/saml-sp` | SAML 2.0 SP: HTTP-Redirect AuthnRequest, signed HTTP-POST Response | 7104 | @node-saml/node-saml 5 | `npm run saml` |
| `src/clients/client-credentials.ts` | OAuth client credentials (Machine client) | — | openid-client | `npm run client-credentials` |
| `src/clients/device.ts` | Device authorization grant (RFC 8628), public Native client | — | openid-client | `npm run device` |
| `src/clients/ldap.ts` | LDAPv3 search with paging, user bind, RFC 4515 escaping, optional StartTLS | — | ldapts | `npm run ldap -- [login] [password]` |
| `src/clients/radius.ts` | RADIUS PAP with Message-Authenticator, Access-Challenge (MFA), Status-Server | — | node:dgram (no library) | `npm run radius -- [login] [password]` / `-- --status` |
| `src/clients/scim.ts` | SCIM 2.0 joiner → mover → leaver, groups, PATCH, filter | — | fetch | `npm run scim [-- --keep]` |
| `src/clients/authz.ts` | AuthZEN batch evaluations, consistency token, ReBAC lookup, explain | — | fetch | `npm run authz` |
| `src/clients/push-authenticator.ts` | Reference phone authenticator for push MFA: device activation (P-256 key), signed polling, approve / deny with number matching | — | node:crypto (no library) | `npm run push -- activate "<link>"` / `-- watch` |

## Run

```bash
# 1. The stack (from the repository root) and the seed
aspire run --project src/Aspire/Nexid.AppHost       # or: docker compose up -d
python3 examples/seed/seed.py

# 2. Build and start
cd examples/node
npm install
npm run build
npm run api          # terminal 1 — Orders API on :7102
npm run web          # terminal 2 — http://localhost:7101
(cd spa && npm install && npm run dev)   # terminal 3 — http://localhost:7103
npm run authz        # any time — the decision matrix
```

Sign in as `alice@acme.test`, `bob@acme.test` or `carol@acme.test` with the password in `EXAMPLE_USER_PASSWORD`
(default `Examples-Pa55phrase!`).

## What to expect

| Call | alice (finance, limit 10 000) | bob (sales) | carol (contractor) | worker (client credentials) |
|---|---|---|---|---|
| `GET /orders` | 200 | 200 | 200 | 200 |
| `POST /orders/o-1001/approve` (finance, 2 500) | 200 | 403 | 403 | 403 |
| `POST /orders/o-1002/approve` (finance, 25 000) | 403 — ABAC limit | 403 | 403 | 403 |
| `GET /orders/o-1001/export` | 200 with `# Confidential` watermark (caller outside 10.0.0.0/8) | 403 | 403 — group deny | 403 |
| `GET /orders/o-1001/actions` | read ✔ approve ✔ export ✔ (watermark) | read ✔ only | read ✔ only | read ✔ only |
| `GET /documents/q3-forecast` | 200 (owner) | 403 | 403 | 403 |
| `GET /documents/price-list` | 403 | 200 (editor) | 403 | 403 |

## Notes

* **Tokens are validated offline** with the JWKS from discovery; `typ` must be `at+jwt` (ID tokens are refused).
  Nexid user access tokens have no `aud` unless an `authz.*` scope was requested, so the API checks `client_id`/`azp`
  against `ORDERS_API_ALLOWED_CLIENTS`.
* **Entitlements** come from the token (`authz_mode=token`, claims `authz_roles`, `authz_groups`, `authz_permissions`,
  `authz_denied`, `authz_attributes`) or from `GET /v1/decision/entitlements/{subject}`. The `cache` mode reads the
  platform's Redis entry in the .NET SDK; this Node API asks the API instead, which is always correct.
* **Fail closed**: an unreachable decision point means deny; an obligation the API does not understand means refuse.
* **Plain HTTP** is accepted only for a loopback issuer (`allowInsecureRequests` in openid-client, `secure: false`
  cookies). Every other issuer must be HTTPS.
* **SAML Single Logout** requires a signing certificate for the SP registered in Nexid; the example signs out locally.
* **The SPA** keeps tokens in memory (never `localStorage`); only public values (issuer, client id, API URL) are
  injected into the bundle by `vite.config.ts`. The Orders APIs allow CORS from `http://localhost:7103`, `:7403`
  and `:7503` (the Node, Angular and React SPAs; `ORDERS_API_CORS_ORIGINS` to change). For token expiry handling see the
  [Angular](../angular/README.md) and [React](../react/README.md) examples.
* **No CORS on Nexid's endpoints.** Nexid does not send CORS headers, so a browser app on another origin cannot call
  `/connect/token` or `/connect/userinfo` directly. The SPA calls them through a same-origin path (`/nexid/*`, proxied
  by Vite in development); authorize and end-session are redirects and go to Nexid directly. In production, serve the
  SPA behind the same reverse proxy (a `/nexid/` location forwarding to Nexid), or use a backend-for-frontend.
* Point the clients at the .NET Orders API with `ORDERS_API_URL=http://localhost:7002`.
