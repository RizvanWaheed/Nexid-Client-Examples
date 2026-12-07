# Nexid client examples

Runnable clients of every protocol Nexid speaks, in five stacks, all against the local development stack and all
pointed at the same seeded tenant. Each stack has its own README with run commands and notes.

| | .NET 10 | Node.js / TypeScript | Java 21 / Spring Boot 4.1 | Python 3.12 | PHP 8.3 |
|---|---|---|---|---|---|
| **OIDC web app** (code + PKCE, confidential, refresh, logout) | [OidcWebApp](dotnet/Nexid.Examples.OidcWebApp) · [BlazorWebApp](dotnet/Nexid.Examples.BlazorWebApp) | [web-express](node/src/web-express) | [web-login](java/web-login) | [web_login.py](python/web_login.py) | [web](php/web/index.php) |
| **SPA** (code + PKCE, public) | — | [spa](node/spa) (oidc-client-ts) · [Angular](angular) · [React](react) | — | — | — |
| **API / resource server** (JWT + AuthZEN) | [OrdersApi](dotnet/Nexid.Examples.OrdersApi) | [api-nestjs](node/src/api-nestjs) | [resource-server](java/resource-server) | [orders_api.py](python/orders_api.py) | [api](php/api/index.php) |
| **Client credentials** | [Worker](dotnet/Nexid.Examples.Worker) | [client-credentials.ts](node/src/clients/client-credentials.ts) | `cli client-credentials` | [client_credentials.py](python/client_credentials.py) | [client-credentials.php](php/bin/client-credentials.php) |
| **Device flow** (RFC 8628) | [DeviceCli](dotnet/Nexid.Examples.DeviceCli) | [device.ts](node/src/clients/device.ts) | `cli device` | [device.py](python/device.py) | [device.php](php/bin/device.php) |
| **SAML 2.0 SP** | [SamlSp](dotnet/Nexid.Examples.SamlSp) (Sustainsys) | [saml-sp](node/src/saml-sp) (node-saml) | [saml-sp](java/saml-sp) (Spring Security) | [saml_sp.py](python/saml_sp.py) (python3-saml) | [saml](php/saml/index.php) (php-saml) |
| **WS-Federation RP** | [WsFedRp](dotnet/Nexid.Examples.WsFedRp) | — | — | — | — |
| **Kerberos / Windows sign-in** (via OIDC) | OidcWebApp, profile `Kerberos` | — | — | — | — |
| **LDAP** | [LdapClient](dotnet/Nexid.Examples.LdapClient) | [ldap.ts](node/src/clients/ldap.ts) (ldapts) | `cli ldap` (JNDI) | [ldap_client.py](python/ldap_client.py) (ldap3) | [ldap.php](php/bin/ldap.php) (ext-ldap) |
| **RADIUS** | [RadiusClient](dotnet/Nexid.Examples.RadiusClient) | [radius.ts](node/src/clients/radius.ts) | `cli radius` | [radius_client.py](python/radius_client.py) | [radius.php](php/bin/radius.php) |
| **SCIM 2.0** | [ScimClient](dotnet/Nexid.Examples.ScimClient) | [scim.ts](node/src/clients/scim.ts) | `cli scim` | [scim_client.py](python/scim_client.py) | [scim.php](php/bin/scim.php) |
| **Authorization** (AuthZEN, RBAC, ABAC, ReBAC, explain) | [AuthzConsole](dotnet/Nexid.Examples.AuthzConsole) (SDK) | [authz.ts](node/src/clients/authz.ts) | `cli authz` | [authz_client.py](python/authz_client.py) | [authz.php](php/bin/authz.php) |

Ports: .NET 70xx, Node 71xx, Java 72xx, Python 73xx, PHP 76xx (web 01, API 02, SPA/Blazor 03, SAML 04); the Angular
and React SPAs use 7403 and 7503. Every web client and every SPA can call any of the five Orders APIs (`ORDERS_API_URL`),
which share one contract.

**Token expiry in SPAs.** The [Angular](angular/README.md) and [React](react/README.md) examples renew the access
token before it expires, renew before an API call if needed, retry once after a 401, keep to one renewal at a time
(Nexid rotates refresh tokens), and ask the user to sign in again when Nexid ends the session. Their pages show a
countdown and a log of every step.

## Quick start

```bash
# 1. Start Nexid (repository root): either
aspire run --project src/Aspire/Nexid.AppHost
docker compose up -d

# 2. Register clients, users, groups and policies; writes examples/.env (mode 600)
python3 examples/seed/seed.py
#   --url http://localhost:8080 --tenant acme --admin-email … --admin-password …   (defaults: the dev bootstrap admin)
#   --ldap-url ldap://localhost:389     under Docker Compose (Aspire publishes LDAP on 3389)
#   --rotate-secrets                    new client secrets / SCIM token / LDAP and RADIUS secrets
#   --skip-authorization                identity only

# 3. Run any example (see the stack's README)
dotnet run --project examples/dotnet/Nexid.Examples.OrdersApi
dotnet run --project examples/dotnet/Nexid.Examples.OidcWebApp     # http://localhost:7001
(cd examples/angular && npm install && npm start)                   # http://localhost:7403
(cd examples/react && npm install && npm run dev)                   # http://localhost:7503
(cd examples/php && composer install && composer web)               # http://localhost:7601
```

The seed is idempotent: run it again at any time. It keeps the secrets already in `examples/.env` (Nexid shows a secret
only once) and only creates what is missing.

## What the seed creates

* **Users** (password `Examples-Pa55phrase!`): `alice@acme.test` (finance, approval limit 10 000), `bob@acme.test`
  (sales), `carol@acme.test` (sales and contractors); directory groups `finance`, `sales`, `contractors`.
* **Applications**: Orders web (Web), Orders SPA (SinglePage, shared by the
  Node, Angular and React SPAs), Orders CLI (Native, device flow), Windows sign-in (Web,
  Kerberos only), Orders API, Orders worker and Authorization admin (Machine), five SAML SPs (one per stack), a WS-Federation RP, an
  LDAP application with service account `svc-orders`, a RADIUS application with NAS entries, and a SCIM client.
* **Authorization** (Nexid Authorization): access profile with all four models; RBAC roles `order_viewer`,
  `order_approver` (inherits viewer), `report_reader`; group grants (`sales` may read reports, `contractors` may never
  export); ABAC policies `order_approval_limit` and `order_export_watermark` (obligation); a ReBAC schema of folders and
  documents; bindings `orders`, `order-approval`, `documents`, `reports`.

## Expected decisions

| | alice | bob | carol | worker (client) |
|---|---|---|---|---|
| `GET /orders` | ✔ | ✔ | ✔ | ✔ |
| approve `o-1001` (finance, 2 500) | ✔ | ✘ no approver role | ✘ | ✘ |
| approve `o-1002` (finance, 25 000) | ✘ above her limit (ABAC) | ✘ | ✘ | ✘ |
| approve `o-1003` (sales, 800) | ✘ other department | ✘ | ✘ | ✘ |
| export `o-1001` | ✔ + `watermark` outside 10.0.0.0/8 | ✘ | ✘ group deny | ✘ |
| view document `q3-forecast` | ✔ owner | ✘ | ✘ | ✘ |
| view document `price-list` | ✘ | ✔ editor | ✘ | ✘ |

## Security notes for production

* Every example accepts plain HTTP **only** when the issuer is a loopback address; anything else must be HTTPS.
* APIs validate access tokens offline (JWKS), require `typ: at+jwt` and check `client_id`/`azp` — Nexid user access
  tokens have no `aud` unless an `authz.*` scope is requested. See [Securing applications](../docs/books/securing-apps.md).
* Decisions fail closed; obligations that an API does not understand are a refusal.
* `examples/.env` holds secrets: it is git-ignored and written with mode 600. Never ship it.
