---
title: Configuring single-page applications
summary: Register an Angular or React SPA as a public client, configure it at build time or run time, reach Nexid without CORS, and handle access-token expiry, refresh-token rotation and the end of the Nexid session.
category: Applications
order: 1
---

# Configuring single-page applications

A single-page application (SPA) runs entirely in the browser, so it cannot keep a secret. It signs in with Nexid as a
**public client**: OpenID Connect authorization code flow with PKCE, no client secret, and tokens kept in the page's
memory. This guide covers the whole setup for Angular and React, from registering the application to handling every way
a token runs out.

Two runnable examples apply everything below. They share one Nexid client and work against any of the Orders APIs in
`examples/`:

| Example | Framework | Configuration style | Port |
|---|---|---|---|
| [`examples/angular`](../../../examples/angular/README.md) | Angular 22, standalone components, signals, functional interceptor | run time (`config.json`) | 7403 |
| [`examples/react`](../../../examples/react/README.md) | React 19, Vite, `useSyncExternalStore` | build time (`VITE_*`) | 7503 |

Both use [oidc-client-ts](https://github.com/authts/oidc-client-ts). Any certified OpenID Connect library that supports
PKCE and refresh tokens works the same way, for example `angular-auth-oidc-client`, `angular-oauth2-oidc` or
`react-oidc-context`. The rules in [Handling token expiry](#handling-token-expiry) apply whichever library you choose.

## Register the application

**Procedure**

1. In the admin console, open **Applications** and create an application with the **OpenID Connect** protocol.
2. In its OpenID Connect settings, register a client:
   * **Client type:** *Single-page (public)*. Nexid issues no secret and requires PKCE (S256).
   * **Redirect URIs:** the SPA's callback route, exactly as the browser will request it, for example
     `https://app.example.com/callback`. Add `http://localhost:4200/callback` for development if you need it. Nexid
     compares the URI exactly: scheme, host, port and path.
   * **Post-logout redirect URIs:** where Nexid sends the user after sign-out, for example `https://app.example.com/`.
   * **Allow refresh tokens:** on. Without it, the SPA must send the user through the sign-in page again every
     15 minutes.
   * **Authorization APIs:** only if the SPA calls Nexid Authorization directly; most SPAs call their own API.
3. Set the sign-in policy (login methods, MFA) and assign users or groups, as for any application.
4. Note the **Client ID**. It is public: it goes into the SPA's configuration.

The same registration through the admin API (what `examples/seed/seed.py` does):

```http
POST /api/admin/apps/{appId}/oauth
Content-Type: application/json

{
  "kind": "SinglePage",
  "redirectUris": ["https://app.example.com/callback"],
  "postLogoutRedirectUris": ["https://app.example.com/"],
  "allowRefreshTokens": true,
  "allowDeviceFlow": false,
  "authorizationScopes": []
}
```

**Scopes to request:** `openid` (always), `profile`, `email`, `roles`, `groups` as needed, and **`offline_access`** for a
refresh token.

## Token lifetimes and the end of a session

| Item | Lifetime | Set in |
|---|---|---|
| Authorization code | 2 minutes | code ([Fixed in code](../../configuration/fixed-in-code.md#openid-connect-and-oauth-tokens)) |
| Access token | 15 minutes | code |
| ID token | 15 minutes | code |
| Refresh token | 14 days; each refresh returns a new refresh token with a new lifetime | code |
| Nexid sign-in session, idle | 60 minutes without activity | tenant: **Settings → Sessions → Idle timeout** |
| Nexid sign-in session, absolute | 12 hours | tenant: **Settings → Sessions → Absolute lifetime** |
| Session with *Keep me signed in* | 14 days, no idle timeout | tenant: **Settings → Sessions → "Keep me signed in" (days)** |

A refresh token works only while the user's **Nexid session** is active. At every refresh Nexid checks the session and
the user again. It answers `400 invalid_grant` in these cases:

| `error_description` | Cause |
|---|---|
| The sign-in session has ended. | The user signed out, an administrator revoked the session, or it reached its idle or absolute limit |
| The account is no longer active. | The account was disabled or is no longer active |
| You are no longer assigned to this application. | The user lost the application role or group |
| This application now requires multi-factor authentication; sign in again. | The sign-in policy changed |
| (from the token endpoint) | The refresh token expired, was revoked, or was already used |

> [!IMPORTANT]
> Refreshing tokens does **not** count as activity for the idle timeout. Only requests the browser makes to Nexid
> with its session cookie do (sign-in, the account pages, an authorization request). An SPA that is used all day still
> meets `invalid_grant` one idle timeout after the user's last visit to Nexid. Plan for it in one of these ways:
>
> * Handle it, as the examples do: keep the user's page, show *Your sign-in session has ended*, sign in again and
>   return to the same route.
> * Let users choose **Keep me signed in** on the Nexid sign-in page: their session has no idle timeout.
> * Raise the tenant's idle timeout (**Settings → Sessions**). It applies to every application of the tenant.

Roles, groups, profile claims and entitlements are computed again at every refresh, so a change made by an
administrator reaches the SPA within one access-token lifetime.

## Reaching Nexid from the browser

The authorization and end-session endpoints are full-page redirects, so the browser goes to Nexid directly. The
**token**, **userinfo** and **revocation** endpoints are called with `fetch`. Nexid sends **no CORS headers**, so the
browser blocks those calls from another origin. Make them same-origin requests:

```mermaid
flowchart LR
    B[Browser<br/>https://app.example.com] -->|"/ and /callback"| W[Web server<br/>SPA files]
    B -->|"/nexid/connect/token<br/>/nexid/connect/userinfo<br/>/nexid/connect/revoke"| W
    W -->|"proxy_pass<br/>(strips /nexid)"| N[Nexid<br/>https://id.example.com]
    B -.->|"redirect: /connect/authorize<br/>/connect/endsession"| N
    B -->|"Authorization: Bearer<br/>(CORS)"| API[Your API]
```

* **Development.** The dev server proxies the path: `proxy.conf.mjs` for `ng serve`, `server.proxy` in
  `vite.config.ts` for Vite.
* **Production.** The web server that serves the SPA forwards the same path. With NGINX:

  ```nginx
  location /nexid/ {
      proxy_pass https://id.example.com/;    # trailing slash: /nexid/connect/token → /connect/token
      proxy_set_header Host id.example.com;
      proxy_ssl_server_name on;
  }
  ```

* **Library settings.** Give the endpoints explicitly, so the library needs no cross-origin discovery request: the
  front-channel endpoints point at the issuer, the back-channel ones at the proxy. The ID token's `iss` is still checked
  against the issuer.

  ```ts
  metadata: {
    issuer: 'https://id.example.com',
    authorization_endpoint: 'https://id.example.com/connect/authorize',
    end_session_endpoint: 'https://id.example.com/connect/endsession',
    token_endpoint: `${location.origin}/nexid/connect/token`,
    userinfo_endpoint: `${location.origin}/nexid/connect/userinfo`,
    revocation_endpoint: `${location.origin}/nexid/connect/revoke`,
  },
  ```

Alternatives: serve the SPA from the Nexid origin, or use a backend-for-frontend (a *Web* client that keeps the tokens
on the server and gives the browser a cookie).

**Your API** is called across origins with an `Authorization` header, so it must allow the SPA's origin and the
`Authorization` request header in its CORS policy. If the SPA should read `WWW-Authenticate` from a 401, the API must
also list that header in `Access-Control-Expose-Headers`. The examples don't need it: they treat any 401 as a
reason to renew once.

## Configuring the client

The SPA needs only public values. Never put a client secret, an API key or any other secret in a browser bundle or
in `config.json`.

| Setting | Example | Notes |
|---|---|---|
| Issuer (authority) | `https://id.example.com` | Must equal the `iss` of Nexid's tokens: the public origin of Nexid |
| Client ID | `acme-7hq2m0zt` | From the application's OpenID Connect settings |
| Redirect URI | `https://app.example.com/callback` | Registered exactly |
| Post-logout redirect URI | `https://app.example.com/` | Registered exactly |
| Scope | `openid profile email roles groups offline_access` | `offline_access` for the refresh token |
| API URL | `https://orders.example.com` | Attach the access token to requests for this URL only |
| Proxy path | `/nexid` | See [Reaching Nexid from the browser](#reaching-nexid-from-the-browser) |
| Renew ahead | `60` seconds | Renew when the access token has less time left |

There are two ways to supply these values. Both are shown in the examples.

| | Build time | Run time |
|---|---|---|
| How | Values compiled into the bundle | `config.json` fetched before the app starts |
| Angular | `src/environments/environment*.ts` and `fileReplacements` in `angular.json` | `provideAppInitializer` loads `/config.json` ([example](../../../examples/angular/src/app/config/app-settings.service.ts)) |
| React (Vite) | `import.meta.env.VITE_*` from `.env`, `.env.production` or CI ([example](../../../examples/react/src/config/settings.ts)) | `fetch('/config.json')` before `createRoot().render()` |
| One build for every environment | No: rebuild per environment | Yes: each environment serves its own `config.json` |
| Use when | One environment per build pipeline, or simple setups | Promoting the same artifact from test to production, containers |

**Angular, build time:**

```ts
// src/environments/environment.ts (production); environment.development.ts holds the local values
export const environment = {
  issuer: 'https://id.example.com',
  clientId: 'acme-7hq2m0zt',
  apiUrl: 'https://orders.example.com',
};
```

```json
// angular.json → build → configurations → development
"fileReplacements": [{ "replace": "src/environments/environment.ts", "with": "src/environments/environment.development.ts" }]
```

**Angular, run time** (the example):

```ts
provideAppInitializer(() => {
  const settings = inject(AppSettingsService);   // fetches /config.json
  const auth = inject(AuthService);
  return settings.load().then(() => auth.init());
}),
```

**React with Vite, build time** (the example). Only variables starting with `VITE_` reach the bundle; declare them in
`src/vite-env.d.ts` for type checking:

```bash
# .env.production
VITE_NEXID_ISSUER=https://id.example.com
VITE_NEXID_CLIENT_ID=acme-7hq2m0zt
VITE_API_URL=https://orders.example.com
```

**React, run time:**

```tsx
const config = await (await fetch('/config.json', { cache: 'no-store' })).json();
createRoot(document.getElementById('root')!).render(<App config={config} />);
```

Serve `config.json` with `Cache-Control: no-store`, so a new deployment takes effect immediately.

## Handling token expiry

An access token from Nexid lasts 15 minutes. A good SPA never shows an error just because one expired. It renews the
token in time, and it asks the user to sign in again only when Nexid has ended the session.

```mermaid
sequenceDiagram
    participant UI as SPA
    participant A as Auth service
    participant N as Nexid (via /nexid)
    participant API as Your API
    Note over A: 60 s before exp: "access token expiring"
    A->>N: POST /connect/token grant_type=refresh_token
    N-->>A: new access token + new refresh token
    UI->>A: token for an API call
    alt token has more than 60 s left
        A-->>UI: current token
    else about to expire
        A->>N: refresh (one request, callers share it)
        N-->>A: new tokens
        A-->>UI: new token
    end
    UI->>API: GET /orders (Bearer)
    alt 401
        UI->>A: renew once
        A->>N: refresh
        UI->>API: repeat with the new token
    end
    alt Nexid answers invalid_grant
        A-->>UI: session ended: keep the page, offer "Sign in again"
    end
```

**Rules**

1. **Renew ahead of expiry.** Start the refresh about 60 seconds before `exp`. Browsers slow down timers in
   background tabs and stop them during sleep. So check again once a second, and also when the tab becomes visible
   (`visibilitychange`).
2. **Renew before a call if needed.** Before each API request, if the token has less than the margin left, wait for a
   new one.
3. **Run one renewal at a time.** Nexid rotates refresh tokens: every refresh returns a new refresh token and the old
   one stops working. Keep the renewal in a shared promise and let every caller await it. Turn off the library's own
   timer (`automaticSilentRenew: false` in oidc-client-ts and `react-oidc-context`). Otherwise it races with your
   renewals using the same refresh token.
4. **Retry once after a 401.** The token can expire in flight, or the API's clock can be ahead. Renew and repeat the
   request once. If the API refuses the new token too, report the error; don't loop.
5. **Tell a transient failure from the end of the session.** A network error or a `5xx` is transient: keep the
   current token while it lasts and retry. `invalid_grant` is final: drop the tokens and stop retrying.
6. **End the session gracefully.** Keep the user's page and any unsaved input. Show a message and a *Sign in again*
   button that comes back to the same route (pass it in the `state` of the sign-in request).
7. **Keep tokens in memory.** Not in `localStorage` or `sessionStorage`, where any script on the origin could read them.
   After a reload the tokens are gone. Sign in again at once: while the Nexid session lives this is a quick redirect
   without a prompt. The examples keep a non-secret marker in `sessionStorage` to know they should do it.
8. **Sign out properly.** Revoke the refresh token (`/connect/revoke`), then redirect to `/connect/endsession` with
   `id_token_hint` and a registered `post_logout_redirect_uri`. This ends the Nexid session too.

**Angular:** an `HttpInterceptorFn` that applies rules 2 and 4 ([full file](../../../examples/angular/src/app/auth/auth.interceptor.ts)):

```ts
export const authInterceptor: HttpInterceptorFn = (request, next) => {
  const settings = inject(AppSettingsService).value;
  if (!request.url.startsWith(settings.apiUrl + '/')) return next(request);   // token for the API only
  const auth = inject(AuthService);
  const send = (token: string) => next(request.clone({ setHeaders: { Authorization: `Bearer ${token}` } }));

  return from(auth.accessToken()).pipe(                                       // renews first if about to expire
    switchMap(token =>
      send(token).pipe(
        catchError((error: unknown) => {
          if (!(error instanceof HttpErrorResponse) || error.status !== 401) return throwError(() => error);
          return from(auth.renew('the API answered 401')).pipe(switchMap(user => send(user.access_token)));
        }),
      ),
    ),
  );
};
```

**React:** a `fetch` wrapper with the same rules ([full file](../../../examples/react/src/api/apiFetch.ts)):

```ts
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const send = (token: string) => {
    const headers = new Headers(init.headers);
    headers.set('Authorization', `Bearer ${token}`);
    return fetch(settings.apiUrl + path, { ...init, headers });
  };
  const response = await send(await auth.accessToken());   // renews first if about to expire
  if (response.status !== 401) return response;
  const renewed = await auth.renew('the API answered 401'); // one renewal, shared by concurrent callers
  return send(renewed.access_token);
}
```

**Single-flight renewal and the end of the session**, the core of both examples
([Angular](../../../examples/angular/src/app/auth/auth.service.ts), [React](../../../examples/react/src/auth/authClient.ts)):

```ts
renew(reason: string): Promise<User> {
  this.renewing ??= this.refresh(reason).finally(() => (this.renewing = undefined));
  return this.renewing;
}

private async refresh(reason: string): Promise<User> {
  try {
    const user = await this.manager.signinSilent();          // refresh_token grant
    if (!user) throw new Error('No tokens returned.');
    return user;
  } catch (error) {
    if (error instanceof ErrorResponse && error.error === 'invalid_grant') {
      throw this.endSession(error.error_description ?? 'The refresh token was refused.');   // final
    }
    throw error;                                             // transient: the timer retries
  }
}
```

**Testing expiry.** The examples have an *Expire access token now* button, which marks the token as expired so the next
call renews first. To test the end of a session, revoke it in the admin console (**Sessions → Revoke**) and click *Renew
now*. To see the idle timeout quickly, set the tenant's idle timeout to 5 minutes (**Settings → Sessions**), sign in
without *Keep me signed in*, and leave the SPA open.

## Security checklist

* Authorization code + PKCE (S256) only; Nexid does not offer the implicit flow.
* Redirect and post-logout URIs registered exactly, HTTPS outside `localhost`.
* Tokens in memory only; the access token attached to your API's URL only.
* A Content Security Policy that allows scripts from your origin only. Allow `connect-src` for your origin (including
  the `/nexid` proxy) and your API.
* `offline_access` requested only by SPAs that need to stay signed in longer than 15 minutes.
* The API validates every token: signature against Nexid's JWKS, `iss`, `exp`, `typ: at+jwt`, and the caller's
  `client_id` or `azp`. User access tokens have no `aud` unless an `authz.*` scope was requested.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Nexid shows an error about `redirect_uri` | The redirect URI differs from the registered one (port, trailing slash, path) | Register it exactly as the browser requests it |
| Token request blocked by CORS | The SPA calls Nexid's token endpoint from another origin | Use the same-origin proxy path ([above](#reaching-nexid-from-the-browser)) |
| No refresh token in the response | `offline_access` not requested, or *Allow refresh tokens* is off | Request the scope; turn the option on |
| `invalid_grant` a few seconds after a renewal | Two renewals ran in parallel with the same refresh token | One renewal at a time; `automaticSilentRenew: false` |
| *Your sign-in session has ended* after about an hour | The Nexid session reached its idle timeout; refreshing is not activity | See [Token lifetimes](#token-lifetimes-and-the-end-of-a-session) |
| ID token rejected: `iss` mismatch | The configured issuer differs from Nexid's public origin (`Nexid:PublicOrigin`) | Use the exact issuer from `/.well-known/openid-configuration` |
| API call fails with no status (0) | The API's CORS policy does not allow the SPA's origin | Add the origin and the `Authorization` header to the API's CORS policy |
| Signed out on every reload | Expected with in-memory tokens; the restore redirect should make it invisible | Keep the restore step ([rule 7](#handling-token-expiry)) |

## Related pages

* [Securing applications: OpenID Connect](../../books/securing-apps.md#openid-connect)
* [Client examples](../getting-started/client-examples.md)
* [Fixed in code: token lifetimes](../../configuration/fixed-in-code.md#openid-connect-and-oauth-tokens)
* [Web console](../../configuration/web-console.md): how Nexid's own Angular console is configured
