# Biometric API clients

Clients and samples for the Nexid biometric API (`/v1/biometrics/**`), one folder per platform. They talk to the Nexid
**gateway** (`http://localhost:8080` in development) with Nexid access tokens and cover the same surface:

| Area | Calls |
|---|---|
| Subjects (`bio-subjects`) | create, get, **list** (search, linked-to-user filter, paging), look up by external id, **update** (rename, suspend, reactivate), set status, delete (erases every template) |
| Any modality (`face`, `fingerprint`, `palm-print`, `iris`, `retina`, `finger-vein`, `palm-vein`, `hand-geometry`, `ear`, `gait`) | capabilities, **enroll**, **verify** (1:1), **identify** (1:N), templates, delete template, erase the subject in that modality |
| Aggregation | every modality's capabilities (`GET /v1/biometrics/modalities`), a subject's templates across modalities |
| Errors | problem details → a typed error with `status`, stable `code`, message (`title`), `retryAfter`; `422` = ask the subject to retake |

These clients integrate *applications* with the biometric services (registering people, enrolling and matching them).
Users' own biometric **sign-in** needs no client code: it is part of the Nexid login, MFA and account pages
(see [docs/guides/server/biometrics.md](../../docs/guides/server/biometrics.md)).

**Setup.** `python3 examples/seed/seed.py` registers the machine client "Examples · Biometrics" with every
`biometrics.*` scope and writes `NEXID_BIOMETRICS_CLIENT_ID` / `_SECRET` to `examples/.env`. Elsewhere, create an OAuth
application of kind *Machine* in the console and tick the scopes under **Biometric API (audience nexid-biometrics)**.
Tokens carry the organisation (`tenant_id`); everything a client does stays inside it.

```bash
export NEXID_URL=http://localhost:8080 NEXID_TOKEN_URL=http://localhost:8080/connect/token
export NEXID_CLIENT_ID=$NEXID_BIOMETRICS_CLIENT_ID NEXID_CLIENT_SECRET=$NEXID_BIOMETRICS_CLIENT_SECRET
```

| Folder | Platform | Stack | Auth in the sample | Verified here |
|---|---|---|---|---|
| [`csharp`](csharp) | .NET 10 | typed `HttpClient` + DI, `System.Text.Json` | client credentials (cached, shared) | not compiled (no .NET SDK) |
| [`java`](java) | Java 17+ | `java.net.http` + Jackson | client credentials | **compiled + run against the mock** |
| [`node`](node) | Node 18+ / browsers | `fetch`, `FormData`, TypeScript | client credentials | **compiled + run against the mock** |
| [`python`](python) | Python 3.10+ | `requests` | client credentials | **run against the mock** |
| [`go`](go) | Go 1.22+ | standard library only | client credentials | **unit tests + run against the mock** |
| [`rust`](rust) | Rust 1.75+ | `reqwest` (rustls) + `serde` + `tokio` | client credentials | parsed and formatted (`rustfmt`); not compiled (no crate access) |
| [`angular`](angular) | Angular 22 | `HttpClient`, functional interceptor, signals | OIDC code + PKCE (`angular-auth-oidc-client`) | parsed; not type-checked (no Angular packages offline) |
| [`react`](react) | React 19 + Vite | `@nexid/biometrics` + hooks + webcam | OIDC code + PKCE (`react-oidc-context`) | uses the Node client (run against the mock); components parsed |
| [`android-kotlin`](android-kotlin) | Android 8+ | Retrofit, coroutines, CameraX, Compose | AppAuth (code + PKCE) | not compiled (no Kotlin/Android SDK) |
| [`android-java`](android-java) | Android 8+ | OkHttp, Gson, `CompletableFuture`, CameraX | AppAuth (code + PKCE) | **API layer compiled and run against the mock** (OkHttp shim) |
| [`ios`](ios) | iOS 16+ | Swift package, `URLSession` async/await, AVFoundation, SwiftUI | AppAuth-iOS / ASWebAuthenticationSession | not compiled (no Swift toolchain) |
| [`react-native`](react-native) | React Native 0.79 | `fetch` + file-part `FormData`, VisionCamera | `react-native-app-auth` (code + PKCE) | **client compiled (strict) and run against the mock** (JSON calls) |
| [`flutter`](flutter) | Flutter 3.22+ | `package:http`, `camera` | `flutter_appauth` (code + PKCE) | not compiled (no Dart SDK) |

## Try any client without the platform

```bash
python3 examples/biometrics/mock-server/mock_server.py --port 8080
NEXID_URL=http://127.0.0.1:8080 NEXID_TOKEN_URL=http://127.0.0.1:8080/connect/token \
NEXID_CLIENT_ID=demo NEXID_CLIENT_SECRET=demo  <run the server-side example>  face.jpg
```

Each server-side example creates a subject, enrolls a face, verifies and identifies it, lists templates,
shows a `subject.not_found` error and deletes the subject.

## Rules every integration follows

1. **Authentication.** Servers use the OAuth 2.0 client-credentials grant and cache the token until a minute before
   it expires. Browsers and mobile apps sign the user in with authorization code + PKCE as a public client.
   **A client secret never ships in an app.** Request only the scopes you need:
   `biometrics.read`, `biometrics.enroll`, `biometrics.verify`, `biometrics.identify`, `biometrics.admin` (which
   includes the others). Tokens with any of them carry the audience `nexid-biometrics`. `read` covers get, list,
   look up, capabilities, modalities and templates; `enroll` creates subjects, enrolls and deletes a template;
   `verify` and `identify` match; `admin` updates, suspends and deletes subjects and erases them per modality. A sample that looks a subject up before
   verifying therefore needs `read` as well as `verify`. The mock server enforces the same rules for the scopes
   requested at its token endpoint.
2. **Captures.** Use `multipart/form-data` with fields `images` (one or more JPEG, PNG, BMP or WebP files, up to
   10 MB each and 32 files), `position` (required for finger, eye, hand and ear modalities) and `source`
   (`Camera`, `Scanner`, `Upload` or `Video`). Read `GET /v1/biometrics/{slug}/capabilities` for allowed
   positions, frame counts, minimum size and quality, and liveness rules. Send 3+ frames for face so liveness can run.
3. **Results versus errors.** `NoMatch` and `Rejected` (with `reasonCode`) are normal 200 results. HTTP errors carry a
   stable `code`: `422` means the capture was rejected (retake), `409` a conflict (e.g.
   `enrollment.duplicate_identity`), `429` rate limiting (honour `Retry-After`), `503` a modality that is unavailable.
4. **Privacy.** Keep frames in memory, send them over TLS only, and don't log or persist them. The platform stores
   encrypted templates, never images.
5. **Timeouts.** Allow at least 60 s; multi-frame matching can take seconds.
6. **Subjects first.** Register the subject (`POST /v1/biometrics/subjects`) before enrolling: modality services
   refuse unknown subjects (`subject.not_found`). The `externalId` field some clients still send with an enrollment
   is ignored.
