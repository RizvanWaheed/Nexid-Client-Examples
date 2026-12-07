# Nexid example · React SPA (token expiry)

A browser single-page app on React 19 and Vite that signs in with Nexid as a **public client**: authorization code +
PKCE, no secret. It handles every way an access token runs out, with the same rules as the
[Angular example](../angular/README.md). The token log on the page shows each step as it happens.

| | |
|---|---|
| Port | http://localhost:7503 (`npm run dev`) |
| Nexid client | the seeded **Examples · Orders SPA** (type *Single page*, refresh tokens allowed) |
| Library | [oidc-client-ts](https://github.com/authts/oidc-client-ts) 3, no React wrapper |
| Configuration | build time: `import.meta.env.VITE_*`, filled by `vite.config.ts` from `examples/.env` |
| API | any of the five Orders APIs of `examples/` (`ORDERS_API_URL`, default the Node API on :7102) |

## Run

```bash
# Nexid and the seed (repository root)
aspire run --project src/Aspire/Nexid.AppHost      # or: docker compose up -d
python3 examples/seed/seed.py                       # registers http://localhost:7503/callback

# An Orders API (any one), then the SPA
cd examples/node && npm install && npm run build && npm run api
cd examples/react && npm install && npm run dev     # http://localhost:7503
```

## How token expiry is handled

The logic sits in `src/auth/authClient.ts`, a plain store that components read with `useSyncExternalStore`
(`useAuth()`). It does not depend on component lifecycles, and StrictMode's double effects do not run it twice.

| Situation | What the app does | Where |
|---|---|---|
| Access token about to expire (60 s before `exp`) | Renews it with the refresh token in the background | `accessTokenExpiring` event, plus a 1-second check that also runs after sleep and when the tab becomes visible |
| API call with a token that has < 60 s left | Renews first, then sends the request | `apiFetch()` → `auth.accessToken()` |
| API answers 401 anyway | Renews once and repeats the request; a second 401 is returned | `apiFetch()` |
| Several requests need a new token at the same time | One refresh request; the others wait for it | `auth.renew()` (single flight) |
| Nexid refuses the refresh token (`invalid_grant`) | Drops the tokens, shows *Your sign-in session has ended*, offers to sign in again and return to the same page | `endSession()`, `SessionBanner` |
| Network error while renewing | Keeps the current token while it is valid, retries after 15 s | `refresh()` / `tick()` |
| Page reload | Tokens were only in memory: signs in again at once (no prompt while the Nexid session lives) | `init()` |
| Sign out | Revokes the refresh token, then RP-initiated logout at Nexid | `signOut()` |

`automaticSilentRenew` is off because Nexid rotates refresh tokens. If the library renewed on its own timer while
`apiFetch` also renewed, the two requests would race with the same refresh token. If you use `react-oidc-context`
instead, set `automaticSilentRenew: false` there too, and send every renewal through one shared promise.

## Try it

* **Renewal ahead of expiry.** Wait until the countdown is under one minute.
* **Renewal before a call.** Click *Expire access token now*, then call the API from the Orders page.
* **End of session.** In the admin console, open *Sessions* and click *Revoke* next to your session. Then
  click *Renew now*.
* **Faster timing.** Set `SPA_RENEW_BEFORE_SECONDS=840` in `examples/.env` and run `npm run dev` again. A 15-minute
  token is then renewed about a minute after sign-in.

## Configuration

The app reads `import.meta.env` (typed in `src/vite-env.d.ts`); Vite compiles the values into the bundle at build
time, so build once per environment. Only variables starting with `VITE_` reach the browser. Never give a secret such a
name. In your own app, put them in `.env` / `.env.production` or the CI environment ([`.env.example`](.env.example)).
Here `vite.config.ts` maps them from `examples/.env`:

| Variable | From `examples/.env` | Default |
|---|---|---|
| `VITE_NEXID_ISSUER` | `NEXID_ISSUER` | — |
| `VITE_NEXID_CLIENT_ID` | `NEXID_SPA_CLIENT_ID` | — |
| `VITE_NEXID_SCOPE` | — | `openid profile email roles groups offline_access` |
| `VITE_API_URL` | `ORDERS_API_URL` | `http://localhost:7102` |
| `VITE_NEXID_PROXY_PATH` | — | `/nexid` |
| `VITE_RENEW_BEFORE_SECONDS` | `SPA_RENEW_BEFORE_SECONDS` | `60` |

To deploy one build to several environments, load a `config.json` at start-up instead, as the Angular example does.

## Production

Serve the built `dist/` with a fallback to `index.html`, and forward `/nexid/` to the issuer on the same origin (Nexid
sends no CORS headers). The NGINX block in the [Angular README](../angular/README.md#production) applies as is.
Register `https://app.example.com/callback` and `https://app.example.com/` on the application in Nexid, and allow the
SPA's origin in your API's CORS policy.

## Files

| File | Role |
|---|---|
| `src/auth/authClient.ts` | OIDC client, single-flight renewal, expiry timers, end of session, sign-out |
| `src/auth/useAuth.ts`, `AuthProvider.tsx` | React binding; start-up before the first render |
| `src/api/apiFetch.ts` | Token on API requests, renew before sending, one retry after 401 |
| `src/components/` | Countdown (`TokenPanel`), token log, *session ended* banner |
| `vite.config.ts` | Build-time values and the dev proxy |
