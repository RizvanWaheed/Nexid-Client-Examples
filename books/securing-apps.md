---
title: Securing Applications and Services Guide
summary: Connect web apps, APIs, SaaS, network devices and legacy systems to Nexid.
kind: book
order: 3
---

# Securing Applications and Services Guide

This guide is for engineers who connect applications, APIs, SaaS products, network devices and legacy systems to Nexid. In the examples, `https://id.example.com` is the public origin and `acme` is the tenant slug.

## Planning for securing applications

Nexid speaks the standard protocols, so you normally use the support built into your framework, SaaS product or device. No Nexid-specific library is needed.

**Basic steps**

1. Choose the protocol that the application supports (see [Choosing a protocol](#choosing-a-protocol)).
2. Register the application in the admin console under **Applications**, and complete its **Protocol** tab. See [Managing applications](server-admin.md#managing-applications).
3. Configure the application with the values the console shows: client ID and secret, metadata URL, LDAP base DN, or RADIUS server and secret.
4. Set the sign-in policy and assign roles to the users or groups who should get access.

> [!NOTE]
> The [Protocol endpoints](../reference/protocol-endpoints.md) reference lists every standards endpoint Nexid exposes.

> [!TIP]
> **Runnable client examples** for every protocol below — OIDC web apps, a SPA, APIs, client credentials, device flow,
> SAML, WS-Federation, Kerberos, LDAP, RADIUS, SCIM and Nexid Authorization — in .NET, Node.js/TypeScript, Java/Spring
> Boot, Python and PHP are in [`examples/`](../../examples/README.md). `examples/seed/seed.py` registers everything they need
> on a local stack.

The sign-in experience is the same whatever protocol the application uses:

![Browser sign-in flowchart](../diagrams/svg/signin-flowchart.svg)

## Choosing a protocol

```mermaid
flowchart TD
    Q1{What connects?} -->|browser app you build| Q2{Server-side?}
    Q2 -->|yes| OIDCW[OIDC, Web client<br/>code + PKCE + secret]
    Q2 -->|SPA| OIDCS[OIDC, Single-page<br/>code + PKCE]
    Q2 -->|mobile/desktop/TV/CLI| OIDCN[OIDC, Native<br/>PKCE, device flow]
    Q1 -->|service calling an API| M[OAuth 2.0 Machine<br/>client credentials]
    Q1 -->|SaaS product| Q3{Supports?}
    Q3 -->|SAML| SAML[SAML 2.0 SP]
    Q3 -->|OIDC| OIDCW
    Q1 -->|SharePoint / WIF / ADFS-era| WSF[WS-Federation]
    Q1 -->|legacy app with LDAP auth| LDAP[LDAP server]
    Q1 -->|VPN, Wi-Fi 802.1X, firewall| RAD[RADIUS]
    Q1 -->|HR / Entra / Okta pushing users| SCIM[SCIM 2.0 client]
    Q1 -->|users from AD| Q4{Direction}
    Q4 -->|Nexid reads AD| CON[LDAP connector + sync]
    Q4 -->|domain PCs sign in silently| KRB[Kerberos realm]
    Q1 -->|users from another IdP| FED[Social / OIDC / SAML federation]
```

| Protocol | Register at | Identifier | Secrets |
|---|---|---|---|
| OIDC / OAuth | Admin → Applications → Web / SPA / Native / Machine | `client_id` (`acme-xxxxxxxx`) | client secret (confidential clients), shown once |
| SAML SP | Applications → SAML 2.0 service provider | SP entity id | SP signing/encryption certificates; Nexid signs with the tenant key |
| WS-Federation | Applications → WS-Federation relying party | realm (`wtrealm`) | Nexid signs with the tenant key |
| LDAP | Applications → LDAP application | organisation `o=` | service-account password, shown once |
| RADIUS | Applications → RADIUS | NAS source IP/CIDR | shared secret (yours or generated) |
| SCIM | Admin → SCIM provisioning | client name | bearer token `nxscim_…`, shown once |
| Kerberos | Admin → Windows sign-in | realm | keytab on the server |

## Common concepts

```mermaid
flowchart LR
    REQ[Protocol request] --> APP[App Registry application<br/>protocol, key, enabled]
    APP --> POL{Sign-in policy}
    POL --> LM[Allowed login methods<br/>password, passkey, social, LDAP,<br/>federation, Kerberos]
    POL --> MFA[MFA policy<br/>optional / required / groups]
    POL --> AS[Assignment<br/>everyone / assigned roles only]
    POL --> CL[Claims<br/>standard + mappings]
    CL --> OUT[ID token claims / SAML attributes /<br/>WS-Fed claims / LDAP attributes / RADIUS Filter-Id]
```

**Standard claims** come from the directory:

| Claim | Value | OIDC scope |
|---|---|---|
| `sub` | user id (GUID) | openid |
| `name`, `given_name`, `family_name`, `preferred_username`, `locale` | profile | profile |
| `email`, `email_verified` | profile | email |
| `role` | application roles, direct or through groups | roles |
| `groups` | group names | groups |
| `tenant`, `tenant_id` | tenant slug / id | tenant |
| `sid`, `amr`, `auth_time` | session | always |

**Custom claims** are configured per application (Applications → Claims). The source can be a user attribute, a static value or the group list. Each claim also has a destination: ID token or access token.

`amr` values: `pwd`, `hwk`/`swk` (passkey), `otp`, `mfa`, `fed`, `enterprise`, `saml`, `ldap`, `kerberos`.

**Assignment.** When "Only assigned users" is on, a user needs at least one role on the application, held directly or through a group. Users without one are denied, and the LDAP server does not list them.

## OpenID Connect

| Item | Value |
|---|---|
| Discovery | `https://id.example.com/.well-known/openid-configuration` |
| Authorization | `/connect/authorize` (code flow only, PKCE S256 required for every client) |
| Token | `/connect/token` |
| UserInfo | `/connect/userinfo` |
| End session | `/connect/endsession` |
| JWKS | `/.well-known/jwks` |
| Token lifetimes | code 2 min, access/ID token 15 min, refresh token 14 days (sliding, rotated at each use, and only while the Nexid session is active), device code 10 min |
| Signing | RS256, keys published in JWKS (shared by all replicas, rotated by certificate replacement) |

```mermaid
sequenceDiagram
    participant App as Your app
    participant B as Browser
    participant N as Nexid
    App->>B: redirect /connect/authorize?response_type=code&client_id&redirect_uri&scope&state&nonce&code_challenge&code_challenge_method=S256
    B->>N: sign-in, MFA if the app requires it
    N-->>B: redirect_uri?code&state
    B->>App: code
    App->>N: POST /connect/token grant_type=authorization_code, code, code_verifier, redirect_uri (+ client_secret)
    N-->>App: id_token, access_token, refresh_token (if offline_access)
    App->>N: GET /connect/userinfo (Bearer access_token)
```

**Request parameters supported:**
* `prompt=login` forces re-authentication.
* `prompt=none` returns `login_required` or `interaction_required` instead of showing UI.
* `max_age` forces re-authentication when the last sign-in is older.
* `acr_values=urn:nexid:mfa` (or the PAPE multi-factor URI) requests MFA.

**ASP.NET Core (`Microsoft.AspNetCore.Authentication.OpenIdConnect`):**

```csharp
builder.Services.AddAuthentication(o => { o.DefaultScheme = "cookies"; o.DefaultChallengeScheme = "nexid"; })
    .AddCookie("cookies")
    .AddOpenIdConnect("nexid", o =>
    {
        o.Authority = "https://id.example.com";
        o.ClientId = "acme-3f9k2p1q";
        o.ClientSecret = builder.Configuration["Nexid:ClientSecret"];
        o.ResponseType = "code";
        o.UsePkce = true;
        o.Scope.Add("profile"); o.Scope.Add("email"); o.Scope.Add("roles"); o.Scope.Add("offline_access");
        o.GetClaimsFromUserInfoEndpoint = true;
        o.MapInboundClaims = false;
        o.TokenValidationParameters.NameClaimType = "name";
        o.TokenValidationParameters.RoleClaimType = "role";
        o.SaveTokens = true;
    });
```

**Single-page apps.** A browser app is a *public* client: no secret, authorization code + PKCE, tokens kept in memory.
[Configuring single-page applications](../guides/applications/single-page-apps.md) covers the whole setup for Angular
and React: registration, build-time and run-time configuration, and token expiry. The essentials:

* **No CORS on Nexid.** Nexid's endpoints send no CORS headers, so a SPA on another origin cannot call `/connect/token`,
  `/connect/userinfo` or the discovery document directly. Serve the SPA behind a reverse proxy that forwards a path on
  its own origin to Nexid (for example `/nexid/` → `https://id.example.com/`), and point the library's back-channel
  endpoints there. The authorize and end-session endpoints are redirects and need no CORS. A backend-for-frontend (a
  confidential *Web* client that keeps the tokens server-side) avoids the question entirely.
* **Refresh tokens rotate.** Every refresh returns a new refresh token and the old one stops working, so the SPA must
  run one renewal at a time (`automaticSilentRenew: false` with oidc-client-ts, renewals through one shared promise).
* **Refreshes end with the session.** A refresh is refused (`invalid_grant`) once the user's Nexid session has ended:
  sign-out, revocation, the idle timeout (60 minutes by default; refreshing is not activity) or the absolute lifetime.
  The SPA should keep the page and ask the user to sign in again.

Runnable examples: [Angular](../../examples/angular/README.md) and [React](../../examples/react/README.md), which renew
ahead of expiry, renew before API calls, retry once after a 401 and handle the end of the session. There is also a
framework-free one, [`examples/node/spa`](../../examples/node/spa).

**Angular with oidc-client-ts** (from the Angular example), the client set up behind the proxy described above:

```ts
new UserManager({
  authority: 'https://id.example.com',
  metadata: {
    issuer: 'https://id.example.com',
    authorization_endpoint: 'https://id.example.com/connect/authorize',
    end_session_endpoint: 'https://id.example.com/connect/endsession',
    token_endpoint: `${location.origin}/nexid/connect/token`,
    userinfo_endpoint: `${location.origin}/nexid/connect/userinfo`,
    revocation_endpoint: `${location.origin}/nexid/connect/revoke`,
  },
  client_id: 'acme-7hq2m0zt',
  redirect_uri: `${location.origin}/callback`,
  post_logout_redirect_uri: `${location.origin}/`,
  response_type: 'code',
  scope: 'openid profile email roles offline_access',
  userStore: new WebStorageStateStore({ store: new InMemoryWebStorage() }),
  automaticSilentRenew: false,       // the app renews: one renewal at a time
  accessTokenExpiringNotificationTimeInSeconds: 60,
});
```

**Node / Spring / Python:** use any certified OIDC client with the issuer URL above and PKCE enabled — see the
[`openid-client`](../../examples/node/src/web-express/main.ts), [Spring Security `oauth2Login`](../../examples/java/web-login)
and [Authlib](../../examples/python/web_login.py) examples. Spring Security needs
`OAuth2AuthorizationRequestCustomizers.withPkce()` for confidential clients; `openid-client` and Authlib need PKCE
switched on explicitly as well.

**PHP:** the [PHP web example](../../examples/php/web/index.php) implements the flow in about 250 lines of plain PHP: PKCE
S256, `state` and `nonce` in the server-side session, the code exchanged with HTTP Basic client authentication, and the
ID token validated with [firebase/php-jwt](https://github.com/firebase/php-jwt). php-jwt checks the signature and the
time claims, so `iss`, `aud`, `azp` and `nonce` are checked in [`TokenValidator`](../../examples/php/src/TokenValidator.php).
Framework users can do the same with a certified library such as `jumbojett/openid-connect-php`, `league/oauth2-client`
with an OpenID Connect provider, or Symfony's and Laravel's OIDC packages, as long as PKCE is on.

```php
$verifier = base64url(random_bytes(32));
$_SESSION['pending'] = ['state' => base64url(random_bytes(24)), 'nonce' => base64url(random_bytes(24)), 'verifier' => $verifier];
header('Location: ' . $discovery['authorization_endpoint'] . '?' . http_build_query([
    'response_type' => 'code', 'client_id' => $clientId, 'redirect_uri' => 'https://app.example.com/callback',
    'scope' => 'openid profile email offline_access',
    'state' => $_SESSION['pending']['state'], 'nonce' => $_SESSION['pending']['nonce'],
    'code_challenge' => base64url(hash('sha256', $verifier, true)), 'code_challenge_method' => 'S256',
], '', '&', PHP_QUERY_RFC3986));
```

A server-side web app renews its tokens the same way an SPA does: renew when the access token has less than a minute
left, renew once and retry after a 401, and treat `invalid_grant` as the end of the session. PHP's file session handler
locks the session for each request, so one user's parallel requests never refresh with the same (rotating) refresh
token at once. Keep that guarantee if you move sessions to Redis or a database.

**Logout:** redirect to `/connect/endsession?id_token_hint=…&post_logout_redirect_uri=…`. The URI must be registered. This ends the Nexid session.

**Reference app:** every tenant has a reference SPA at `/reference` for checking settings and inspecting tokens.

## OAuth 2.0

### Client credentials (service to service)

Register a **Machine** application. The scopes a machine client can request are the authorization scopes an
administrator allows on it: `authz.check` (decisions), `authz.read`, `authz.admin` and `authz.entitlements`. Request no
scope to get a token that only identifies the client — that is what a service calling *your* API needs. Nexid has no
custom API scopes or resources yet; your API authorizes the caller by its `client_id` and, for anything finer, through
[Nexid Authorization](#authorizing-requests-in-your-application) with the subject `client:{client_id}`.

```bash
curl -s https://id.example.com/connect/token \
  -u "acme-svc4x8z1:$CLIENT_SECRET" \
  -d grant_type=client_credentials            # add -d scope=authz.check to call the decision point
```

The id and secret in `-u` must be form-encoded first (RFC 6749 §2.3.1); generated values need no encoding.

Access tokens are signed JWTs (`typ: at+jwt`, RFC 9068), not encrypted, so APIs validate them offline. Claims:

| Claim | Client credentials | User tokens (code, refresh, device) |
|---|---|---|
| `sub` | the client id | the user id |
| `client_id` | the client id | the client the user signed in to |
| `tenant`, `tenant_id` | the client's tenant | the user's tenant (with the `tenant` scope) |
| `scope` | granted scopes | granted scopes |
| `aud` | `nexid-authz` only when an `authz.check`/`read`/`admin` scope was granted, otherwise **none** | same |
| `role`, `groups`, `name`, `email` … | — | as released by the application's scopes and claim mappings |
| `authz_mode`, `authz_*` | entitlements, depending on the tenant's access profile and `authz.entitlements` | same |

**Validating access tokens in an API (offline, JWKS).** Because a token meant for your API carries no audience of its
own, check the **token type** and the **calling client** instead of `aud`:

```csharp
builder.Services.AddAuthentication().AddJwtBearer(o =>
{
    o.Authority = "https://id.example.com";
    o.MapInboundClaims = false;                               // keep sub, client_id, role, authz_* as issued
    o.TokenValidationParameters.ValidTypes = ["at+jwt"];      // access tokens only — never accept an ID token
    o.TokenValidationParameters.ValidateAudience = false;     // no API audience in Nexid tokens
});
builder.Services.AddAuthorizationBuilder().SetDefaultPolicy(new AuthorizationPolicyBuilder()
    .RequireAuthenticatedUser()
    .RequireAssertion(c => allowedClients.Contains(c.User.FindFirst("client_id")?.Value ?? ""))
    .Build());
```

The same rule in other stacks: [NestJS + jose](../../examples/node/src/api-nestjs/token-verifier.service.ts),
[Spring resource server](../../examples/java/resource-server/src/main/java/com/nexid/examples/api/SecurityConfig.java)
(Spring Security 7's default validators accept only `typ: JWT`), [FastAPI + PyJWT](../../examples/python/orders_api.py)
(PyJWT does not check `typ`) and [plain PHP + firebase/php-jwt](../../examples/php/src/TokenValidator.php) (php-jwt checks
neither `typ` nor `iss`):

```php
use Firebase\JWT\{JWK, JWT};

$header = json_decode(base64_decode(strtr(explode('.', $token)[0], '-_', '+/')), true);
if (!in_array(strtolower($header['typ'] ?? ''), ['at+jwt', 'application/at+jwt'], true)) {
    throw new UnexpectedValueException('typ must be at+jwt');               // refuses ID tokens
}
JWT::$leeway = 30;
$claims = (array) JWT::decode($token, JWK::parseKeySet($jwks, 'RS256'));  // signature, exp, nbf, iat
if ($claims['iss'] !== $issuer) {
    throw new UnexpectedValueException('wrong issuer');
}
if (!in_array($claims['client_id'] ?? $claims['azp'] ?? null, $allowedClients, true)) {
    throw new UnexpectedValueException('client not allowed');
}
```

Use **introspection** (`POST /connect/introspect`, authenticated with a confidential client) when you need immediate revocation status.

**Revocation:** `POST /connect/revoke token=…`. Nexid also revokes all grants automatically when a user is suspended, deprovisioned or erased. A refresh is rejected when the user's session has ended or the application's policy is no longer met, for example when the user was unassigned or MFA became required.

### Device authorization (RFC 8628)

Enable **Allow device flow** on a Native client. Poll the token endpoint at the returned `interval`; on `slow_down` add
5 seconds (RFC 8628 §3.5); stop on `access_denied` or `expired_token`.

```mermaid
sequenceDiagram
    participant D as Device / CLI
    participant N as Nexid
    participant U as User's phone
    D->>N: POST /connect/device client_id, scope
    N-->>D: device_code, user_code, verification_uri, interval
    D->>D: show "Go to https://id.example.com/device and enter WDJB-MJHT"
    U->>N: /device → enter code → sign in → Allow
    loop every interval
        D->>N: POST /connect/token grant_type=urn:ietf:params:oauth:grant-type:device_code
        N-->>D: authorization_pending … then tokens
    end
```

## SAML 2.0 — Nexid as identity provider

| Item | Value |
|---|---|
| IdP metadata / entity id | `https://id.example.com/saml/acme/metadata` |
| SSO (HTTP-Redirect, HTTP-POST) | `https://id.example.com/saml/acme/sso` |
| IdP-initiated launch | `https://id.example.com/saml/acme/sso/init/{applicationId}` |
| SLO (Redirect, POST) | `https://id.example.com/saml/acme/slo` |
| Signing | RSA-SHA256, exclusive C14N; certificate per tenant (Admin → SAML federation) |
| Encryption | AES-256-CBC + RSA-OAEP with the SP encryption certificate |
| Response binding | HTTP-POST only |

**Set-up:**
1. In Nexid, open Applications → Register → **SAML 2.0 service provider**.
2. On the Protocol tab, **import the SP metadata** (URL or XML), or enter the values by hand:
   * entity id
   * ACS URLs
   * SLO URL
   * SP certificates
3. Choose the NameID format:
   * **E-mail address** (default)
   * **Persistent** (opaque user id)
   * **Transient**
   * **Unspecified**, with a chosen claim
4. Choose the attribute names:
   * **Claim names**: `email`, `given_name`, …
   * **OID URIs**: `urn:oid:0.9.2342.19200300.100.1.3`, … (SAML2int, eduPerson)
   * **WS-\* URIs**: `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress`, … (ADFS-style)
5. At the SP, enter Nexid's metadata URL, or the SSO URL and signing certificate shown on the same page.

Working service providers that do exactly this: [Sustainsys.Saml2](../../examples/dotnet/Nexid.Examples.SamlSp) (.NET),
[node-saml](../../examples/node/src/saml-sp), [Spring Security SAML](../../examples/java/saml-sp),
[python3-saml](../../examples/python/saml_sp.py) and [php-saml](../../examples/php/saml/index.php). Each reads the IdP's
entity id, certificates and SSO URL from the metadata URL, requires a signed Response and Assertion, and checks
`InResponseTo` against the request it sent.

**Attribute mapping:**

| Claim | Basic | OID | WS-* |
|---|---|---|---|
| sub | `sub` | `urn:oid:0.9.2342.19200300.100.1.1` (uid) | `…/claims/nameidentifier` |
| email | `email` | `urn:oid:0.9.2342.19200300.100.1.3` (mail) | `…/claims/emailaddress` |
| name | `name` | `urn:oid:2.16.840.1.113730.3.1.241` (displayName) | `…/claims/name` |
| given_name | `given_name` | `urn:oid:2.5.4.42` | `…/claims/givenname` |
| family_name | `family_name` | `urn:oid:2.5.4.4` | `…/claims/surname` |
| preferred_username | `preferred_username` | eduPersonPrincipalName | `…/claims/upn` |
| role | `role` | eduPersonEntitlement | `http://schemas.microsoft.com/ws/2008/06/identity/claims/role` |
| groups | `groups` | isMemberOf | `http://schemas.xmlsoap.org/claims/Group` |

**AuthnContextClassRef** shows how the user signed in:

| Sign-in | Class |
|---|---|
| MFA | `MobileTwoFactorContract` (or an MFA class the SP requested) |
| Kerberos | `Kerberos` |
| Passkey | `X509` |
| Password | `PasswordProtectedTransport` |

To require MFA, an SP can request one of these classes in `RequestedAuthnContext`:
* `MobileTwoFactorContract`
* `http://schemas.microsoft.com/claims/multipleauthn`
* `https://refeds.org/profile/mfa`
* `urn:nexid:mfa`

**Behaviour:**
* **ACS selection:** the `AssertionConsumerServiceURL` in a request is only used to select a registered URL. An unregistered URL is rejected.
* **ForceAuthn and IsPassive:** `ForceAuthn` forces a fresh login. `IsPassive` returns `NoPassive` when user interaction would be needed.
* **Signed requests:** when "Require signed AuthnRequests" is on, unsigned requests are refused. Logout messages must always be signed if the SP has a certificate.
* **Single Logout:** a LogoutRequest from one SP ends the Nexid session. Nexid then sends LogoutRequests through the browser to every other SP that has an SLO URL, and finally answers the originator with `Success` or `PartialLogout`. Signing out of the Nexid portal uses the same chain.

**Typical SaaS values:**

| SaaS | Entity ID (SP) | NameID | Notes |
|---|---|---|---|
| Salesforce | `https://<domain>.my.salesforce.com` | E-mail | Upload Nexid metadata in Single Sign-On Settings |
| AWS IAM Identity Center | from its metadata | E-mail | Import metadata both ways |
| Atlassian Cloud | from its metadata | E-mail | Attribute profile Basic |
| ServiceNow | `https://<instance>.service-now.com` | E-mail | Import metadata |
| Google Workspace | `google.com` | E-mail | Upload the signing certificate, ACS `https://www.google.com/a/<domain>/acs` |


## WS-Federation

| Item | Value |
|---|---|
| Passive endpoint / issuer | `https://id.example.com/wsfed/acme` |
| Federation metadata | `https://id.example.com/wsfed/acme/FederationMetadata/2007-06/FederationMetadata.xml` |
| Token types | SAML 1.1 (default) or SAML 2.0, RSA-SHA256 |
| Actions | `wsignin1.0` (`wtrealm`, `wreply`, `wctx`, `wfresh`, `wauth`), `wsignout1.0`, `wsignoutcleanup1.0` |

Register a **WS-Federation relying party** and enter:
* the realm, for example `urn:sharepoint:portal`
* the reply URLs, for example `https://portal.example.com/_trust/`
* the NameIdentifier claim

Claims are emitted with WS-\* URIs. `wauth=http://schemas.microsoft.com/claims/multipleauthn` requests MFA. Sign-out notifies every relying party used in the session with `wsignoutcleanup1.0`.

**SharePoint trusted identity token issuer:**

```powershell
$cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2("nexid-acme.cer")
New-SPTrustedRootAuthority -Name "Nexid" -Certificate $cert
$email = New-SPClaimTypeMapping "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress" -IncomingClaimTypeDisplayName "Email" -SameAsIncoming
$role  = New-SPClaimTypeMapping "http://schemas.microsoft.com/ws/2008/06/identity/claims/role" -IncomingClaimTypeDisplayName "Role" -SameAsIncoming
New-SPTrustedIdentityTokenIssuer -Name "Nexid" -Description "Nexid" -Realm "urn:sharepoint:portal" `
  -ImportTrustCertificate $cert -ClaimsMappings $email,$role -SignInUrl "https://id.example.com/wsfed/acme" `
  -IdentifierClaim $email.InputClaimType
```

**OWIN / ASP.NET Core:** `services.AddAuthentication().AddWsFederation(o => { o.MetadataAddress = ".../FederationMetadata.xml"; o.Wtrealm = "urn:myapp"; })`.

## LDAP server

A read-only LDAPv3 directory. Each LDAP application sees **only its own subtree**, containing its assigned users and its released attributes.

```mermaid
flowchart TB
    R["dc=nexid"] --> T["dc=acme"]
    T --> A1["o=vpn"]
    T --> A2["o=wiki"]
    A1 --> SA["cn=svc-vpn<br/>(service account)"]
    A1 --> U["ou=users"]
    A1 --> G["ou=groups"]
    U --> U1["uid=alice<br/>inetOrgPerson"]
    U --> U2["uid=bob"]
    G --> G1["cn=vpn-admins<br/>groupOfNames<br/>member: uid=alice,…"]
```

| Setting | Value |
|---|---|
| Host / ports | `ldap.example.com`, LDAPS **636**, LDAP **389** with StartTLS (TLS required before bind). Local stacks: `localhost:3389` under Aspire, `localhost:389` under Docker Compose, plain binds allowed (`RequireSecureBind=false`) |
| Base DN | `o=vpn,dc=acme,dc=nexid` |
| Bind DN (service) | `cn=svc-vpn,o=vpn,dc=acme,dc=nexid` + generated password |
| User DN | `uid={username},ou=users,o=vpn,dc=acme,dc=nexid` |
| User filter | `(&(objectClass=inetOrgPerson)(uid={username}))` |
| Group filter | `(&(objectClass=groupOfNames)(member={dn}))` or read `memberOf` from the user |
| Attributes | `uid cn sn givenName mail displayName title departmentNumber telephoneNumber preferredLanguage employeeNumber memberOf nexidRole entryUUID` (release per app) |
| Operations | bind (simple), search (all filter types, paged results control 1.2.840.113556.1.4.319), compare, Who-am-I, StartTLS. Add/modify/delete → `unwillingToPerform` |
| MFA | if the application requires MFA, users type password **followed by** their 6-digit code |

```bash
ldapsearch -H ldaps://ldap.example.com -D "cn=svc-vpn,o=vpn,dc=acme,dc=nexid" -W \
  -b "ou=users,o=vpn,dc=acme,dc=nexid" "(uid=alice)" mail memberOf
```

Typical settings for apps such as Jenkins, GitLab, Grafana, Nextcloud and pfSense:

| Setting | Value |
|---|---|
| User search base | `ou=users,o=<app>,dc=<tenant>,dc=nexid` |
| Login attribute | `uid` |
| Group search base | `ou=groups,…` |
| Group membership attribute | `member` |
| User display name | `cn` |
| E-mail | `mail` |

## RADIUS

| Setting | Value |
|---|---|
| Server | `radius.example.com:1812/udp` (authentication only; no accounting on 1813) |
| Methods | PAP. CHAP, MS-CHAPv2 and EAP are refused because Nexid never stores clear-text passwords |
| NAS identification | source IP or CIDR (most specific wins), one NAS entry per address across all tenants |
| Message-Authenticator | required by default (BlastRADIUS, CVE-2024-3596); responses carry it as the first attribute |
| MFA | **Access-Challenge**: password first, then a prompt for the 6-digit code. **Appended code**: `password123456` in one request |
| Reply attributes | `Filter-Id` = each application role (map to VPN group policy or VLAN), `Class` = `nexid:<user id>`, `Reply-Message` on challenge or failure |
| Health | Status-Server (RFC 5997) answered with Access-Accept |

```mermaid
sequenceDiagram
    participant User
    participant VPN as VPN concentrator
    participant R as Nexid RADIUS
    User->>VPN: username + password
    VPN->>R: Access-Request (PAP, Message-Authenticator)
    R-->>VPN: Access-Challenge "Enter the 6-digit code"
    VPN->>User: prompt
    User->>VPN: 123456
    VPN->>R: Access-Request (State, code)
    R-->>VPN: Access-Accept (Filter-Id: vpn-admins)
```

**FortiGate:**

```
config user radius
    edit "nexid"
        set server "radius.example.com"
        set secret <shared secret>
        set auth-type pap
        set require-message-authenticator enable
    next
end
```

**Cisco ASA / FTD:** create an AAA server group with protocol RADIUS, the host and the shared secret. Enable *Message-Authenticator*. Map `Filter-Id`/`Class` to group policies with dynamic access policies.

**Test:** `echo "User-Name=alice,User-Password=secret,Message-Authenticator=0x00" | radclient -x radius.example.com:1812 auth <secret>`,
or the RADIUS client examples (.NET, Node, Java, Python, PHP), which implement PAP, Message-Authenticator and Access-Challenge
in about 150 lines each.


## SCIM 2.0 provisioning

| Item | Value |
|---|---|
| Base URL | `https://id.example.com/scim/v2/acme` |
| Authentication | `Authorization: Bearer nxscim_…` (Admin → SCIM provisioning; the token works only on its tenant's URL) |
| Resources | `Users`, `Groups`, `ServiceProviderConfig`, `ResourceTypes`, `Schemas` |
| Operations | GET (filter, `startIndex`, `count` ≤ 500), POST, PUT, PATCH, DELETE |
| Filters | `eq ne co sw ew pr` joined with `and`, on `userName`, `externalId`, `emails[.value]`, `displayName`, `name.givenName`, `name.familyName`, `active`, `id`; groups: `displayName`, `externalId`, `id` |
| Content type | `application/scim+json`, errors in SCIM error format |

**Entra ID set-up:**
1. In the enterprise application, set Provisioning to Automatic.
2. Set the Tenant URL to the base URL and the Secret Token to the bearer token.
3. Run **Test connection**.
4. Keep the default attribute mappings:

   | Entra attribute | SCIM attribute |
   |---|---|
   | `userPrincipalName` | `userName` |
   | `mail` | `emails[type eq "work"].value` |
   | `objectId` | `externalId` |
   | `accountEnabled` | `active` |
   | `department` | the enterprise extension's `department` |

**Okta:**
1. Set the SCIM connector base URL and choose HTTP Header authentication.
2. Set the unique identifier field to `userName`.
3. Enable Push New Users, Push Profile Updates, Push Groups and Deactivate Users.

**Lifecycle semantics:**

| SCIM call | Nexid effect |
|---|---|
| `POST /Users` | Creates the user (source `Scim`, e-mail trusted). A deprovisioned user with the same userName is **rehired**. |
| `PATCH active=false` | Suspends the user. Sessions and OAuth grants are revoked. |
| `PATCH active=true` | Reactivates the user. |
| `PUT` / `PATCH` attributes | Profile update. A department or title change is recorded as a mover. |
| `DELETE /Users/{id}` | Deprovisions the user: sign-in disabled, entitlements removed, and the user is no longer visible to SCIM or LDAP. Tenant administrators cannot be deleted. |
| `POST/PUT/PATCH /Groups` | Manages groups and membership. Groups synchronised from LDAP stay read-only. |

```bash
curl -s https://id.example.com/scim/v2/acme/Users -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/scim+json" -d '{
  "schemas":["urn:ietf:params:scim:schemas:core:2.0:User","urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"],
  "userName":"alice@example.com","externalId":"E1001","active":true,
  "name":{"givenName":"Alice","familyName":"Smith"},
  "emails":[{"value":"alice@example.com","type":"work","primary":true}],
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User":{"department":"IT"}}'
```


## Audit streaming to SIEM

Admin → SIEM webhooks:
1. Add an HTTPS endpoint.
2. Choose the format: JSON or CEF.
3. Optionally, choose event prefixes, for example `user.login`, `saml.`, `admin.`.

```mermaid
sequenceDiagram
    participant S as any service
    participant A as audit
    participant H as Your SIEM endpoint
    S->>A: AuditRecorded (outbox)
    A->>A: append to hash chain, create deliveries
    A->>H: POST (X-Nexid-Signature: t=unix,v1=HMAC-SHA256, X-Nexid-Event, X-Nexid-Delivery)
    H-->>A: 2xx (else exponential retry)
```

Verify the signature before you trust the body:

The signature is `HMAC-SHA256(secret, "{t}.{body}")`. Reject messages whose timestamp `t` is more than 5 minutes old.

```python
import hmac, hashlib, time
parts = dict(p.split("=", 1) for p in request.headers["X-Nexid-Signature"].split(","))
signed = f'{parts["t"]}.'.encode() + request.body
expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
assert abs(time.time() - int(parts["t"])) < 300 and hmac.compare_digest(expected, parts["v1"])
```

Some useful event types:

| Area | Event types |
|---|---|
| Sign-in | `user.login.succeeded`, `user.login.failed`, `user.login.federated`, `user.login.kerberos`, `ldap.bind.failed` |
| Protocols | `oidc.authorize.denied`, `saml.sso.succeeded`, `saml.sso.denied`, `wsfed.signin.succeeded`, `oauth.token.client_credentials` |
| Provisioning | `scim.user.created`, `scim.user.deleted` |
| Administration | `admin.app.*`, `admin.saml.signing_key_rotated` |

## Authorizing requests in your application

Authentication tells your application *who* the caller is. For *what they may do*, use the authorization services
through the gateway. Two clients are involved:

* **Your API's own Machine client**, allowed `authz.check`, gets a client-credentials token for the decision point
  (and the entitlements API).
* **The user-facing client** requests `authz.entitlements` (the administrator must allow it on that client) when the
  organisation delivers entitlements in tokens; the `authz_*` claims then arrive in the user's access token.

The [Authorization Guide](authorization.md) has the full API; the AuthZEN examples in every stack are listed in
[`examples/`](../../examples/README.md).

| Question | Use | Cost |
|---|---|---|
| Show a menu, gate a feature, check a role or a permission | **entitlements**: `authz_*` claims, the Redis entry, or `GET /v1/decision/entitlements/{subject}` — whatever the organisation's access profile delivers | none (claims) to one call |
| May this user read *this* document, approve *this* invoice? | **decision**: `POST /access/v1/evaluation` (OpenID AuthZEN 1.0) | one call (optionally cached) |

```json
POST /access/v1/evaluation
Authorization: Bearer {client-credentials token with authz.check}
{ "subject":  { "type": "user", "id": "{sub}" },
  "action":   { "name": "read" },
  "resource": { "type": "document", "id": "q3", "properties": { "scope": "/org/acme/sales" } },
  "context":  { "ip": "10.1.2.3" } }
→ { "decision": true, "context": { "obligations": [ { "id": "watermark" } ] } }
```

With .NET, `Nexid.Authz.Client` does both:

```csharp
builder.Services.AddNexidAuthz(builder.Configuration);
app.MapGet("/reports", …).RequirePermission("report:read");            // entitlements, wherever delivered
app.MapGet("/documents/{id}", …).RequireAccess("read", "document");     // decision point, resource id from the route
```

Rules that keep you safe:

* **Fail closed.** Treat errors, timeouts and missing claims as *deny* (the SDK does).
* **Entitlements are point-in-time.** Claims last as long as the token; decisions about a specific resource, and anything
  that must see a revocation immediately, go to `/access/v1/evaluation`.
* **Honour obligations** returned with a permit (watermark, notify, mask …) or refuse the request.
* **Subjects** are `user:{sub}` for user tokens and `client:{client_id}` for client-credentials tokens.

## Limits, errors and troubleshooting

| Limit | Value |
|---|---|
| API rate limit | 600 requests/min per client |
| Sign-in endpoints (`/api/auth/*`, `/saml/*`, `/wsfed/*`) | 30/min per client IP |
| Token endpoints | 300/min per client |
| SCIM page size | 500 |
| LDAP size limit | 5,000 entries (use paging) |
| LDAP failed binds | connection closed after 5 |
| RADIUS duplicate window | 30 s (retransmissions answered from cache) |
| SAML assertion lifetime | 1–60 min (default 5) |

| Symptom | Likely cause | Fix |
|---|---|---|
| OIDC `invalid_request: redirect_uri` | URI not registered exactly | Add the exact URI on the Protocol tab |
| OIDC `access_denied: You are not assigned` | assignment required | Give the user or one of their groups a role on the app |
| Refresh `invalid_grant` | session ended, user suspended or newly required MFA | Sign in again |
| SAML "AuthnRequest signature is missing or invalid" | SP signs with a different certificate, or "Require signed" is on but the SP doesn't sign | Re-import SP metadata or turn the option off |
| SAML "ACS URL is not registered" | ACS differs (http/https, trailing slash) | Register the exact ACS |
| SP says signature invalid | SP pinned an old certificate after rotation | Refresh the SP from Nexid metadata |
| LDAP `confidentialityRequired (13)` | plain bind without TLS | Use LDAPS 636 or StartTLS |
| LDAP `invalidCredentials` for MFA users | code not appended | Type password followed by the code |
| RADIUS no response | NAS IP not registered, wrong secret, or missing Message-Authenticator | Check the source address (Swarm must publish 1812 in host mode), secret and option |
| Kerberos button returns to login with `kerberos_unavailable` | browser did not send a ticket, SPN mismatch, or clock skew | Check `klist`, the browser allow-list, the SPN on the public host name and NTP |
| SCIM 401 | token disabled, expired or used on another tenant URL | Check the tenant in the URL and the token |
| SCIM 400 `invalidFilter` | `or` / `not` used | Use `and` combinations |
