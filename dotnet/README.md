# .NET examples

.NET 10 clients of Nexid. They are part of `Nexid.slnx` (folder `/Examples/`), so `dotnet build Nexid.slnx` compiles
them with the server. Every project loads `examples/.env` (written by [`seed/seed.py`](../seed/seed.py)) through
`Nexid.Examples.Shared/DotEnv.cs`; a variable set in your shell wins over the file.

```bash
python3 examples/seed/seed.py                                # once, against the running stack
dotnet run --project examples/dotnet/Nexid.Examples.OrdersApi  # most clients call this API
```

| Project | Port | Protocol / grant | What it shows |
|---|---|---|---|
| `Nexid.Examples.OrdersApi` | 7002 | JWT bearer (offline, JWKS) | `at+jwt` validation, `client_id` allow-list, `RequirePermission` (entitlements), `RequireAccess` and `IAuthzClient` (AuthZEN) with resource properties, obligations (`watermark`) |
| `Nexid.Examples.OidcWebApp` | 7001 | OIDC code + PKCE + secret | cookie session, token refresh before expiry, claims and decoded tokens, API calls, RP-initiated logout, anti-forgery |
| ↳ launch profile `Kerberos` | 7006 | OIDC, Kerberos only | application policy restricted to Kerberos; `amr` checked again in `OnTokenValidated` |
| `Nexid.Examples.BlazorWebApp` | 7003 | OIDC code + PKCE + secret | Blazor Web App (static SSR): `AuthorizeView`, `[Authorize]`, roles, API calls from server-rendered forms |
| `Nexid.Examples.Worker` | — | client credentials | background service, cached machine token, subject `client:{id}` with RBAC role `order_viewer` |
| `Nexid.Examples.DeviceCli` | — | device authorization (RFC 8628) | public Native client, polling with `slow_down`, UserInfo, refresh-token rotation |
| `Nexid.Examples.SamlSp` | 7004 | SAML 2.0 (Sustainsys.Saml2) | SP-initiated and IdP-initiated SSO, metadata loading, RSA-SHA256 minimum, attributes as claims |
| `Nexid.Examples.WsFedRp` | 7005 | WS-Federation | passive sign-in, SAML 2.0 token, WS-\* claim URIs, `wsignout1.0` |
| `Nexid.Examples.LdapClient` | — | LDAPv3 | service-account bind, subtree search, groups, user authentication by bind, filter escaping, StartTLS/LDAPS |
| `Nexid.Examples.RadiusClient` | — | RADIUS PAP | RFC 2865 packets, Message-Authenticator first (BlastRADIUS), response validation, Access-Challenge MFA, Status-Server |
| `Nexid.Examples.ScimClient` | — | SCIM 2.0 | joiner → mover → leaver, enterprise extension, filters, group membership, SCIM errors |
| `Nexid.Examples.AuthzConsole` | — | AuthZEN + management APIs | decision matrix, batch evaluations, `at_least_as_fresh`, ReBAC `lookup-resources`, `explain`, entitlements |
| `Nexid.Examples.McpServer` | 7010 | MCP over Streamable HTTP, `Nexid.AspNetCore.ResourceServer` | RFC 8707 audience binding (`aud` = `http://localhost:7010/mcp`), RFC 9728 metadata and `resource_metadata` on 401, `insufficient_scope` step-up, hosted metadata from Admin → API resources |

## Run

```bash
dotnet run --project examples/dotnet/Nexid.Examples.OidcWebApp                         # http://localhost:7001
dotnet run --project examples/dotnet/Nexid.Examples.McpServer                          # http://localhost:7010/mcp
dotnet run --project examples/dotnet/Nexid.Examples.OidcWebApp --launch-profile Kerberos # http://localhost:7006
dotnet run --project examples/dotnet/Nexid.Examples.BlazorWebApp                       # http://localhost:7003
dotnet run --project examples/dotnet/Nexid.Examples.SamlSp                              # http://localhost:7004
dotnet run --project examples/dotnet/Nexid.Examples.WsFedRp                             # http://localhost:7005
dotnet run --project examples/dotnet/Nexid.Examples.Worker -- --once
dotnet run --project examples/dotnet/Nexid.Examples.DeviceCli
dotnet run --project examples/dotnet/Nexid.Examples.LdapClient -- alice@acme.test "$EXAMPLE_USER_PASSWORD"
dotnet run --project examples/dotnet/Nexid.Examples.RadiusClient -- bob@acme.test "$EXAMPLE_USER_PASSWORD"
dotnet run --project examples/dotnet/Nexid.Examples.RadiusClient -- --status
dotnet run --project examples/dotnet/Nexid.Examples.ScimClient
dotnet run --project examples/dotnet/Nexid.Examples.AuthzConsole
```

Sign in as `alice@acme.test`, `bob@acme.test` or `carol@acme.test` with `EXAMPLE_USER_PASSWORD` (see `examples/.env`).

## What to expect

| Call | alice (finance, approver) | bob (sales) | carol (sales, contractor) |
|---|---|---|---|
| `GET /orders` (permission `order:read`) | 200 | 200 | 200 |
| `POST /orders/o-1001/approve` (finance, 2 500) | 200 | 403 | 403 |
| `POST /orders/o-1002/approve` (finance, 25 000) | 403 — above her limit (ABAC) | 403 | 403 |
| `POST /orders/o-1003/approve` (sales, 800) | 403 — other department | 403 — no approver role | 403 |
| `GET /orders/o-1001/export` | 200 with `# Confidential` watermark | 403 | 403 — group grant `deny order:export` |
| `GET /orders/o-1001/actions` (AuthZEN batch, for UIs) | read ✔ approve ✔ export ✔ (`watermark`) | read ✔ only | read ✔ only |
| `GET /documents/q3-forecast` (ReBAC `view`) | 200 (owner) | 403 | 403 |

## Registering an MCP client (RFC 7591)

The seed opens the MCP server to self-registered clients and writes an initial access token to `examples/.env`
(`NEXID_REGISTRATION_TOKEN`). Register a client the way an MCP client does:

```bash
curl -s -X POST "http://localhost:8080/connect/register?tenant=acme" \
  -H "Authorization: Bearer $NEXID_REGISTRATION_TOKEN" -H "Content-Type: application/json" \
  -d '{"client_name":"My MCP client","redirect_uris":["http://127.0.0.1:33418/callback"],
       "token_endpoint_auth_method":"none","scope":"openid mcp:tools"}'
```

The answer holds the `client_id`, and a `registration_access_token` for `GET`/`PUT`/`DELETE` on
`registration_client_uri` (RFC 7592). The client then signs a user in with PKCE and `resource=http://localhost:7010/mcp`;
the user sees the consent screen. Client ID metadata documents are accepted too, from public https hosts.

## Asking a user for approval (CIBA)

The seed allows agent approvals for the organisation and for the MCP server's client (`NEXID_MCP_CLIENT_ID`). Ask a
user, then poll for the tokens:

```bash
curl -s -u "$NEXID_MCP_CLIENT_ID:$NEXID_MCP_CLIENT_SECRET" http://localhost:8080/connect/ciba \
  -d scope=openid -d login_hint=alice@acme.test -d "binding_message=Example 42"
# → {"auth_req_id":"nxc_…","expires_in":300,"interval":5}; the user approves in My Account › Agent approvals,
#   or on the phone running `npm run push -- watch` (examples/node)
curl -s -u "$NEXID_MCP_CLIENT_ID:$NEXID_MCP_CLIENT_SECRET" http://localhost:8080/connect/token \
  -d grant_type=urn:openid:params:grant-type:ciba -d auth_req_id=nxc_…
```

## Notes

* **Plain HTTP** is used for the local stack only: `RequireHttpsMetadata` is relaxed when `NEXID_ISSUER` is a loopback
  URL. Browsers accept the `Secure`, `SameSite=None` correlation cookies of the OIDC, SAML and WS-Federation handlers
  on `http://localhost`; use HTTPS everywhere else.
* **Access tokens have no audience** unless an `authz.*` scope was requested, so the API restricts its callers with
  `ORDERS_API_ALLOWED_CLIENTS` (`client_id` / `azp`) and accepts only `typ: at+jwt`.
* **CORS**: the Orders API allows `http://localhost:7103`, `:7403` and `:7503`, the browser SPAs of `examples/node/spa`, `examples/angular` and `examples/react`
  (`ORDERS_API_CORS_ORIGINS` to change).
* **`Nexid.Authz.Client`** is referenced as a project here; in your own solution use the NuGet package.
* **SAML Single Logout** needs an SP signing certificate registered in Nexid; the SAML example signs out locally.
* **LDAP** uses `Novell.Directory.Ldap.NETStandard` (managed, no native `libldap`). Set `LDAP_STARTTLS=true` against
  a listener that requires TLS, or use an `ldaps://` URL.
* **RADIUS**: the example's source address must be registered as a NAS. The seed registers `127.0.0.1` (Aspire) and
  `172.16.0.0/12` (Docker Compose bridge); change it with `NEXID_RADIUS_NAS`. With MFA, answer the challenge
  interactively or set `RADIUS_OTP`.
* **Kerberos** needs a realm and keytab in Nexid (Admin → Windows sign-in), a domain-joined machine and a browser
  allowed to send Negotiate to the Nexid host; see the [Kerberos guide](../../docs/guides/server/kerberos.md).
