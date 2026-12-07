# Nexid example · Angular SPA (token expiry)

A browser single-page app on Angular 22 that signs in with Nexid as a **public client**: authorization code + PKCE,
no secret. It handles every way an access token runs out. The token log on the page shows each step as it happens.

| | |
|---|---|
| Port | http://localhost:7403 (`ng serve`) |
| Nexid client | the seeded **Examples · Orders SPA** (type *Single page*, refresh tokens allowed) |
| Library | [oidc-client-ts](https://github.com/authts/oidc-client-ts) 3 |
| Configuration | run time: `public/config.json`, written by `npm run config` from `examples/.env` |
| API | any of the five Orders APIs of `examples/` (`ORDERS_API_URL`, default the Node API on :7102) |

## Run

```bash
# Nexid and the seed (repository root)
aspire run --project src/Aspire/Nexid.AppHost      # or: docker compose up -d
python3 examples/seed/seed.py                       # registers http://localhost:7403/callback

# An Orders API (any one), then the SPA
cd examples/node && npm install && npm run build && npm run api
cd examples/angular && npm install && npm start     # http://localhost:7403
```

Sign in as `alice@acme.test`, `bob@acme.test` or `carol@acme.test` with the password in `EXAMPLE_USER_PASSWORD`
(default `Examples-Pa55phrase!`).

## How token expiry is handled

| Situation | What the app does | Where |
|---|---|---|
| Access token about to expire (60 s before `exp`) | Renews it with the refresh token in the background | `AuthService`: `accessTokenExpiring` event, plus a 1-second check that also runs after sleep and when the tab becomes visible |
| API call with a token that has < 60 s left | Renews first, then sends the request | `auth.interceptor.ts` → `AuthService.accessToken()` |
| API answers 401 anyway (expired in flight, clock skew) | Renews once and repeats the request; a second 401 is returned | `auth.interceptor.ts` |
| Several requests need a new token at the same time | One refresh request; the others wait for it | `AuthService.renew()` (single flight) |
| Nexid refuses the refresh token (`invalid_grant`) | Drops the tokens, shows *Your sign-in session has ended*, offers to sign in again and return to the same page | `AuthService.endSession()`, `SessionBanner` |
| Network error while renewing | Keeps the current token while it is valid, retries after 15 s | `AuthService.refresh()` / `tick()` |
| Page reload | Tokens were only in memory: signs in again at once (no prompt while the Nexid session lives) | `AuthService.init()` |
| Sign out | Revokes the refresh token, then RP-initiated logout at Nexid | `AuthService.signOut()` |

`automaticSilentRenew` is **off** on purpose. Nexid rotates refresh tokens: every refresh returns a new refresh token
and the old one stops working. If the library renewed on its own timer while the interceptor also renewed, the two
requests would race with the same refresh token. Here every renewal goes through `AuthService.renew()`.

When Nexid refuses a refresh token:

* the user signed out, or an administrator revoked the session;
* the session timed out: 60 minutes without sign-in activity, 12 hours in all, or 14 days with *Keep me signed in*
  (admin console → *Settings* → *Sessions*);
* the account was disabled, or the user lost access to the application;
* the application now requires MFA;
* the refresh token expired (14 days) or had already been used.

Renewing tokens does **not** count as activity for the idle timeout, so an app that is used all day still has to sign
in again after the idle timeout. See *Configuring single-page applications* in the documentation.

## Try it

* **Renewal ahead of expiry.** Wait until the countdown is under one minute.
* **Renewal before a call.** Click *Expire access token now*, then call the API from the Orders page.
* **End of session.** In the admin console, open *Sessions* and click *Revoke* next to your session. Then
  click *Renew now*.
* **Faster timing.** Set `SPA_RENEW_BEFORE_SECONDS=840` in `examples/.env` and run `npm start` again. A 15-minute token
  is then renewed about a minute after sign-in.

## Configuration

`public/config.json` is fetched before the app starts (`provideAppInitializer` in `app.config.ts`), so one build runs
everywhere: each environment serves its own `config.json`. Every value in it is public; none is a secret.

| Key | Example | Meaning |
|---|---|---|
| `issuer` | `https://id.example.com` | Nexid issuer; the ID token's `iss` must match |
| `clientId` | `acme-7hq2m0zt` | Client id of the *Single page* OAuth client |
| `scope` | `openid profile email roles groups offline_access` | `offline_access` is required for a refresh token |
| `apiUrl` | `https://orders.example.com` | Only requests to this URL get the access token |
| `issuerProxyPath` | `/nexid` | Same-origin path forwarded to the issuer, used for token, userinfo and revocation |
| `renewBeforeSeconds` | `60` | Renew when fewer seconds are left |

`public/config.example.json` shows a production file. To compile the values in instead, put them in
`src/environments/environment*.ts` and use `fileReplacements`; the documentation compares the two approaches.

## Production

Nexid sends no CORS headers, so the browser reaches the token, userinfo and revocation endpoints through a path on the
SPA's own origin. In development `proxy.conf.mjs` does this; in production the web server does, for example with NGINX:

```nginx
location / {                       # the SPA: index.html for every route
    root /usr/share/nginx/html;
    try_files $uri $uri/ /index.html;
}
location = /config.json { root /etc/spa; add_header Cache-Control "no-store"; }
location /nexid/ {                 # back-channel to Nexid, same origin as the SPA
    proxy_pass https://id.example.com/;
    proxy_set_header Host id.example.com;
    proxy_ssl_server_name on;
}
```

Register the production redirect URI (`https://app.example.com/callback`) and post-logout URI
(`https://app.example.com/`) on the application in Nexid, and allow the SPA's origin in your API's CORS policy.

## Files

| File | Role |
|---|---|
| `src/app/auth/auth.service.ts` | OIDC client, single-flight renewal, expiry timers, end of session, sign-out |
| `src/app/auth/auth.interceptor.ts` | Token on API requests, renew before sending, one retry after 401 |
| `src/app/auth/auth.guard.ts` | Signs in before protected routes, then returns to the requested URL |
| `src/app/config/app-settings.service.ts` | Loads and checks `config.json` |
| `src/app/token-panel/`, `event-log/`, `session-banner/` | Countdown, token log, *session ended* banner |
| `scripts/write-config.mjs`, `proxy.conf.mjs` | `config.json` and the dev proxy, from `examples/.env` |
