---
title: Server Developer Guide
summary: Architecture, runtime flows, conventions and extension points of the Nexid services.
kind: book
order: 4
---

# Server Developer Guide

This guide is for developers who work on Nexid itself. It explains how the platform is built: the system context, the containers, the layering inside each service, the main runtime flows and the conventions every change must follow. The data model is described in the [Data Model Guide](data-model.md). The service APIs are listed in the [Internal service API](../reference/internal-api.md) reference.

## System context

![C4 Level 1 · System context](../diagrams/svg/c4-context.svg)

## Containers

![C4 Level 2 · Container diagram](../diagrams/svg/c4-container.svg)

Calls between services are synchronous HTTP **queries** on `/internal/*` (service token, 5-second timeout, retries) or asynchronous **events** through the shared outbox (`bus.events`). No service reads another service's tables.

## Service interactions

### Bounded contexts

![Bounded-context map (DDD)](../diagrams/svg/context-map.svg)

### Synchronous dependencies

This graph is generated from the typed service clients each service uses (`docs/tools/gen_diagrams.py`). `directory` and `appregistry` have the most callers, so scale them first.

![Synchronous service dependencies](../diagrams/svg/service-dependencies.svg)

### Event catalogue

![Event catalogue matrix](../diagrams/svg/event-matrix.svg)

### Transactional outbox

![Transactional outbox and commit-ordered consumption](../diagrams/svg/outbox-pattern.svg)

### Onboarding saga

![Tenant onboarding saga (orchestration)](../diagrams/svg/saga-onboarding.svg)

### Gateway routing

![Gateway routing map](../diagrams/svg/gateway-routes.svg)

## Clean Architecture inside a service

![Clean Architecture of a Nexid service](../diagrams/svg/clean-architecture.svg)

![C4 Level 3 · Components of the saml service](../diagrams/svg/c4-component-saml.svg)

Every service is four projects. References only point inward; `tests/Nexid.Tests/Architecture/LayerRulesTestsArchitecture.cs` fails the build otherwise.

```mermaid
flowchart LR
    subgraph Service["Nexid.Protocol.Saml (example)"]
        direction LR
        API["Api<br/>Program, Endpoints/Surface/Resource/Action,<br/>HTTP adapters (SamlHttp,<br/>SamlMessageProtector)"]
        INF["Infrastructure<br/>SamlDbContext, SamlCodec,<br/>CertificateFactory,<br/>MetadataFetcher, workers"]
        APP["Application<br/>SamlSsoInteractor, SamlLogoutInteractor,<br/>SamlFederationInteractor, admin services,<br/>ports: ISamlCodec, ICertificateFactory, ISamlDbContext"]
        DOM["Domain<br/>SamlServiceProvider, SamlIdentityProvider,<br/>AcsEndpoint, SamlAuthnContexts,<br/>SamlProtocolException"]
    end
    SK[Nexid.Auth.SharedKernel<br/>on Nexid.Common.SharedKernel]
    BBA[Nexid.Auth.Application<br/>ports, contracts, events<br/>on Nexid.Common.Application]
    BBI[Nexid.Auth.Infrastructure<br/>adapters, persistence, bus<br/>on Nexid.Common.Infrastructure]
    BBW[Nexid.Auth.Web<br/>CurrentUser, endpoint groups<br/>on Nexid.Common.Web]
    CORE[Nexid.Protocols.Saml.Core<br/>shared protocol library]

    API --> INF --> APP --> DOM --> SK
    APP --> BBA --> SK
    INF --> BBI --> BBA
    INF --> CORE
    API --> BBW --> BBI
```

| Layer | Allowed references | Typical content | Forbidden |
|---|---|---|---|
| Domain | SharedKernel | Entities, value objects, invariants (`Validate()`), protocol rules | EF Core, ASP.NET, HTTP, crypto libraries |
| Application | own Domain, Nexid.Auth.Application | Commands, queries and their handlers (`Features/`), interactors/services, ports, contracts, event handlers | ASP.NET Core, concrete adapters |
| Infrastructure | own Application, Nexid.Auth.Infrastructure, `Protocol.Shared/*` | `DbContext`, codecs (XML, BER, RADIUS), external clients, hosted workers | Endpoint mapping |
| Api | own Infrastructure, Nexid.Auth.Web | `Program`, minimal-API endpoints that bind HTTP and dispatch, controllers, cookie/state protectors | Business rules, DbContext access |

Ports are interfaces in Application, implemented in Infrastructure and registered in `Program.cs`:

```mermaid
classDiagram
    direction LR
    class SamlSsoInteractor {
        +AuthnRequestAsync(tenant, urls, envelope, receivedAt, session)
        +IdpInitiatedAsync(tenant, urls, appId, relayState, session)
    }
    class ISamlCodec {
        <<interface>>
        +ReadAuthnRequest(envelope)
        +VerifySignature(envelope, certs)
        +WriteResponse(model, key)
        +ReadResponse(envelope, expectations, key)
    }
    class ISamlDbContext {
        <<interface>>
        +ServiceProviders
        +Participations
        +SigningKeys
    }
    class IAppRegistryClient {
        <<interface>>
        +DecideAsync(appId, request)
    }
    class SamlCodec
    class SamlDbContext
    class AppRegistryClient
    SamlSsoInteractor --> ISamlCodec
    SamlSsoInteractor --> ISamlDbContext
    SamlSsoInteractor --> IAppRegistryClient
    SamlCodec ..|> ISamlCodec
    SamlDbContext ..|> ISamlDbContext
    AppRegistryClient ..|> IAppRegistryClient
```

## CQRS: commands, queries and handlers

Every HTTP endpoint is a thin adapter: it binds the request, sends **one command or query** through `IDispatcherCqrs`, and maps the result to HTTP. The use case lives in a handler in the Application layer (or in Infrastructure when it needs an infrastructure SDK such as Fido2 or OpenIddict).

```mermaid
flowchart LR
    HTTP[HTTP request] --> EP["Endpoint<br/>Api/Endpoints/Admin/Users/CreateUsers.cs<br/>binds body, route, query"]
    EP -->|"SendAsync(new CreateCommandUsers(input))"| D[IDispatcherCqrs]
    D --> B1[LoggingBehaviorCqrs<br/>trace span, timing] --> B2[ValidationBehaviorCqrs<br/>IRequestValidatorCqrs] --> H
    H["CreateCommandHandlerUsers<br/>Application/Features/Admin/Users/"] -->|primary DbContext| DBW[(Primary)]
    EP2["Endpoint<br/>Admin/Users/QueryUsers.cs"] -->|"QueryAsync(new ListQueryUsers(...))"| D2[IDispatcherCqrs] --> QH["ListQueryHandlerUsers<br/>[FromKeyedServices(DataSourcesCqrs.Read)]"] -->|no-tracking context| DBR[(Read replica or primary)]
    H --> O[OutcomeCqrs / typed result]
    O --> EP
```

| Element | Location | Rule |
|---|---|---|
| Endpoint | `Nexid.<Service>.Api/Endpoints/<Surface>/<Resource>/<Action><Resource>.cs` | Binds HTTP, dispatches exactly one request, maps the result. No DbContext, no business rules |
| Command | `Nexid.<Service>.Application/Features/<Surface>/<Resource>/<Action>Command<Resource>.cs` | `sealed record … : ICommandCqrs<TResult>`: changes state, runs on the primary database |
| Query | `…/Features/<Surface>/<Resource>/<Action>Query<Resource>.cs` (`ListQuery<Resource>` for list endpoints) | `sealed record … : IQueryCqrs<TResult>`: reads only |
| Handler | next to its request: `<Action>CommandHandler<Resource>.cs` / `<Action>QueryHandler<Resource>.cs` | `ICommandHandlerCqrs<TCommand, TResult>` / `IQueryHandlerCqrs<TQuery, TResult>`. Exactly one per request (start-up fails on duplicates) |
| Query data source | handler constructor | Inject the persistence port with `[FromKeyedServices(DataSourcesCqrs.Read)]`: a no-tracking context on `ConnectionStrings:NexidRead`, or the primary when no replica is configured |
| Result | `TResult` | A DTO for plain 200 responses, or `OutcomeCqrs` when the status matters (`Created`, `NoContent`, `NotFound`, `Problem(status, code, title)`, `File`, `Csv`, `Redirect`). `OutcomeCqrs` is transport-neutral; the Api maps it with `ToHttpResult()` |
| Validation | optional `IRequestValidatorCqrs<TRequest>` | Failures become a 400 problem before the handler runs |
| Cross-cutting | `IPipelineBehaviorCqrs<TRequest, TResult>` | Registered as open generics; `LoggingBehaviorCqrs` (ActivitySource `Nexid.Cqrs`) and `ValidationBehaviorCqrs` are built in |
| Registration | `builder.Services.AddCqrs(typeof(Program).Assembly)` | Scans the Api assembly and every referenced `Nexid.*` assembly |

Protocol bindings (SAML, WS-Federation, SCIM, Kerberos, external sign-in) keep their HTTP work in the endpoint: reading envelopes and cookies, rendering auto-post forms. The protocol use case is still a command (`SingleSignOnCommandSamlIdp`, `AssertionConsumerServiceCommandSamlSp`, `ScimUsers/PatchCommandScimUsers`…).

Example: the admin "create user" endpoint and its command.

```csharp
// Api/Endpoints/Admin/Users/CreateUsers.cs
group.MapPost("/", (AdminCreateUserRequestContracts input, IDispatcherCqrs dispatcher, CancellationToken ct) =>
    dispatcher.SendAsync(new CreateCommandUsers(input), ct).ToHttpResultAsync());

// Application/Features/Admin/Users/CreateCommandUsers.cs
public sealed record CreateCommandUsers(AdminCreateUserRequestContracts Input) : ICommandCqrs<OutcomeCqrs>;

// Application/Features/Admin/Users/CreateCommandHandlerUsers.cs
public sealed class CreateCommandHandlerUsers(UserService users, IPasswordClientClientContracts passwords) : ICommandHandlerCqrs<CreateCommandUsers, OutcomeCqrs>
{
    public async Task<OutcomeCqrs> HandleAsync(CreateCommandUsers command, CancellationToken ct)
    {
        var user = await users.CreateAsync(/* … */, ct);
        // …
        return OutcomeCqrs.Created($"/api/admin/users/{user.Id}", new CreatedUserResponseContracts(user.Id, passwordError));
    }
}
```

`tests/Nexid.Tests/Architecture/CqrsLayoutTestsArchitecture.cs` enforces the rules: every endpoint dispatches, every request has one handler next to it, handlers do not touch HTTP, and query handlers read through the read side. `Cqrs/DispatcherTestsCqrs.cs` covers routing, behaviour order, validation and missing handlers.

## Persistence: one model, four engines

The engine is selected with `Database:Provider` (`PostgreSql`, `SqlServer`, `Oracle`, `MySql`); see [Configuring the database](../guides/server/database.md). Service code is engine-neutral: LINQ only, plus a small `ISqlDialectProviders` for the raw SQL Nexid still needs (table existence checks, triggers, functional indexes).

```mermaid
flowchart TB
    CFG["Database:Provider<br/>ConnectionStrings:Nexid / NexidRead"] --> ADD["AddServiceDatabase&lt;TContext&gt;<br/>UseNexidDatabase()"]
    ADD --> P1[UseNpgsql]
    ADD --> P2[UseSqlServer]
    ADD --> P3[UseOracle]
    ADD --> P4[UseMySQL]
    CTX["ServiceDbContext<br/>(each service)"] --> PM["PortableModel.Apply<br/>schemas or prefixes · index-safe lengths ·<br/>MySQL key budget · JSON fallbacks · Oracle NCLOB"]
    CTX --> D["ISqlDialect<br/>PostgreSql · SqlServer · Oracle · MySql"]
    D --> INIT["DatabaseInitializer<br/>bus tables · lease · migrate/create ·<br/>functional indexes · hardening"]
```

| When you… | Do this |
|---|---|
| Map an owned value or list as JSON | `e.OwnsJson(x => x.Branding, Dialect)` / `e.OwnsManyJson(x => x.Items, Dialect)`, not `OwnsOne(…, o => o.ToJson())` |
| Need a unique index on a subset of rows | `e.HasUniqueIndexWhere(Dialect, IndexCondition.NotNull(nameof(X.Col)), nameof(X.TenantId), nameof(X.Col))`, not `HasFilter("…")` |
| Need a check constraint | Build its SQL with `Dialect` (`Dialect.Quote(...)`, `HasExactlyOneOf`), never with hard-coded quotes |
| Search case-insensitively | `EF.Functions.Like(x.Name.ToLower(), pattern.ToLower())`; `ILike` is PostgreSQL-only |
| Need a lock, a singleton job or a queue claim | `db.TryAcquireLeaseAsync(name, ttl, time, ct)` (bus.leases) or a conditional `ExecuteUpdateAsync`; no advisory locks, `FOR UPDATE` or `SKIP LOCKED` |
| Open a transaction | Wrap it in `db.Database.CreateExecutionStrategy().ExecuteAsync(...)` so `Database:EnableRetryOnFailure` keeps working |
| Index a string | Give it `HasMaxLength`; otherwise PortableModel caps it (450 on SQL Server/Oracle, 255 on MySQL) |
| Store long text on Oracle | Name it like a payload (`…Payload`, `…Data`, `…Xml`, `…Metadata`, `…Json`…) or give it `HasColumnType` explicitly; Oracle's default string type is `NVARCHAR2(2000)` |
| Add migrations | One migrations assembly per provider (`Nexid.<Service>.Migrations.<Provider>`), selected with `Database:MigrationsAssembly` |

`tests/Nexid.Tests/Persistence/ProviderModelTestsPersistence.cs` builds every service model for every engine and generates its DDL; `SqlDialectTests.cs` covers naming, quoting, existence queries, functional indexes and triggers.

## Building blocks

The identity building blocks (`Nexid.Auth.*` in `src/SideCar/Authentication`) and the authorization building
blocks (`Nexid.Authz.*` in `src/SideCar/Authorization`) both build on the
platform-neutral `Nexid.Common.*` projects in `src/SideCar/Common`. Code identical on both platforms lives there
once; each platform plugs in what differs (shared tables, default connection strings, lease prefix) through
`DatabasePlatformPersistence`. Common references no platform project, and neither platform references the other.

```mermaid
flowchart TB
    subgraph CM["Nexid.Common.* (src/SideCar/Common)"]
        cm1[SharedKernel: WireNames, NexidExceptionDomain, DomainValidation/NotFound/Conflict/ForbiddenExceptionDomain, ITenantOwnedDomain]
        cm2[Application: IDispatcherCqrs, ICommand/IQuery handlers, pipeline behaviours, OutcomeCqrs, ITenantScopeTenancy]
        cm3[Infrastructure: TenantScopedDbContextPersistence, DatabaseInitializer, AddTenantDatabase,<br/>4 SQL dialects, PortableModel, DatabaseLeases]
        cm4[Web: IEndpointHosting, MapEndpoints, ToHttpResult, ProblemResultsHosting]
    end
    subgraph SK["Nexid.Auth.SharedKernel"]
        sk1[AppProtocol, LoginMethods, IdentitySource, UserStatus, PlanFeature]
        sk2[UnauthorizedExceptionDomain, PlanLimitExceptionDomain, RemoteServiceExceptionDomain]
        sk3[ClaimTypeUris, LocalesDomain]
    end
    subgraph BA["Nexid.Auth.Application"]
        ba1[Client ports: IDirectoryClient, IAppRegistryClient, ISessionClient,<br/>IPasswordClient, ITotpClient, IProvisioningClient, IAuditClient…]
        ba2[Security ports: IAssertionIssuer, ICurrentUser, ISecretProtector,<br/>AssertionPolicy, TokenIssuers, SecretGenerator]
        ba3[Contracts: AppPolicyRequest/Decision, ResolvedClaim, UserDto,<br/>DirectoryView, Provisioning*]
        ba4[Events: UserStatusChanged, UserErased, ApplicationDeleted, TenantChanged…]
        ba5[Tenancy: ITenantContext, ITenantDirectory, TenantInfo]
    end
    subgraph BI["Nexid.Auth.Infrastructure"]
        bi1[ServiceClientBase + typed clients, ServiceTokenHandler]
        bi2[InternalTokenService, AssertionIssuer, SecretProtector]
        bi3[ServiceDbContext: TenantScopedDbContext + bus tables, Data Protection keys]
        bi4[EventPublisher, EventConsumerWorker, BusSchema]
        bi5[AddNexidServiceDefaults: logging, health, data protection, JSON]
    end
    subgraph BW["Nexid.Auth.Web"]
        bw1[CurrentUser from X-Nexid-Context]
        bw2[MapEdgeGroup / MapAdminGroup / MapInternalGroup, ApiResults]
    end
    SK --> BA --> BI --> BW
    CM -.-> SK
    CM -.-> BA
    CM -.-> BI
    CM -.-> BW
```

## Request pipeline and trust

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant N as NGINX
    participant G as Gateway
    participant S as session
    participant X as Target service
    B->>N: HTTPS request + nexid.sid cookie
    N->>G: HTTP, X-Forwarded-For/Proto
    G->>G: strip client X-Nexid-Context, block /internal/*
    G->>G: resolve tenant (host, ?tenant, header)
    G->>G: CSRF check (state-changing /api/* needs X-Requested-With)
    G->>G: rate limit (Api 600/min, Auth 30/min, Token 300/min per client)
    G->>S: POST internal/sessions/introspect (5 s per-replica cache)
    S-->>G: user, tenant, sid, amr, auth_time, admin role
    G->>G: mint X-Nexid-Context (HS256, iss nexid:gateway, 2 min)
    G->>X: proxied request + context token
    X->>X: validate token: issuer = gateway, audience, lifetime
    X->>X: ICurrentUser, ITenantContext, tenant query filter
    X-->>B: response (CSP from service kept if set)
```

| Token | Issuer → audience | Lifetime | Used for |
|---|---|---|---|
| Context token (`user` / `anon`) | `nexid:gateway` → services | 2 min | Every edge request |
| Service token | `nexid:{service}` → `nexid:{target}` | 2 min | `/internal/*` calls, carries ambient tenant |
| Factor assertion | `nexid:{factor}` → `nexid:session` | 2 min, single use (`jti`) | Proving one factor to the Session service |
| Pending token | `nexid:session` → factor services | 5 min | Second factor / forced enrolment |
| Session cookie | — (opaque, SHA-256 stored) | policy | Browser session |

## Sign-in and MFA

```mermaid
sequenceDiagram
    autonumber
    participant B as SPA
    participant P as password
    participant S as session
    participant T as totp
    participant D as directory
    B->>P: POST /api/auth/password/verify {login, password}
    P->>D: lookup user (status, source)
    P->>P: verify hash, lockout, HIBP, policy
    P-->>B: assertion (amr pwd, stage First)
    B->>S: POST /api/session/establish {assertion}
    S->>S: AssertionPolicy(issuer=password, amr, stage), consume jti
    S->>S: tenant/user MFA required?
    S-->>B: mfa_required + pending token
    B->>T: POST /api/auth/totp/verify {code, pending}
    T-->>B: assertion (amr otp mfa, stage Second)
    B->>S: POST /api/session/establish {assertion, pending}
    S->>S: create UserSession, store SHA-256(token)
    S-->>B: Set-Cookie nexid.sid (HttpOnly, Secure, SameSite=Lax)
    B->>B: navigate to returnUrl (e.g. /connect/authorize, /saml/acme/sso?resume=…)
```

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> FirstFactor: password / passkey / federation / LDAP / Kerberos assertion
    FirstFactor --> Pending: MFA required
    FirstFactor --> SignedIn: MFA not required
    Pending --> SignedIn: TOTP / recovery / passkey assertion
    Pending --> Enrolling: no factor enrolled and MFA forced
    Enrolling --> SignedIn: enrolment completes
    SignedIn --> StepUp: app requires MFA (PDP mfa_required)
    StepUp --> SignedIn: second factor, token rotated
    SignedIn --> Revoked: logout, SLO, admin, user suspended
    Revoked --> [*]
```

## Policy decision point

Every protocol service delegates the access decision to the App Registry, so one policy applies to OIDC, OAuth, SAML, WS-Fed, LDAP and RADIUS.

```mermaid
flowchart TD
    A[POST internal/applications/id/decide<br/>userId, amr, scopes, mfaRequestedByClient] --> B{App enabled<br/>and configured?}
    B -- no --> X1[denied: app_disabled]
    B -- yes --> C[Directory claims data:<br/>status, profile, groups, roles for app]
    C --> D{User active?}
    D -- no --> X2[denied: account_inactive]
    D -- yes --> E{RequireAssignment and<br/>no role for app?}
    E -- yes --> X3[denied: not_assigned]
    E -- no --> F{amr allowed by<br/>AllowedLoginMethods?}
    F -- no --> L[login_required]
    F -- yes --> G{MFA required?<br/>policy Always / groups / client asks}
    G -- yes and amr lacks mfa --> M[mfa_required]
    G -- no or satisfied --> H[ClaimResolver: standard + mapped claims<br/>with IdToken/AccessToken destinations]
    H --> OK[allow + claims, roles, groups]
```

| Outcome | OIDC | SAML / WS-Fed | LDAP bind | RADIUS |
|---|---|---|---|---|
| `allow` | issue code | post assertion | success | Access-Accept |
| `login_required` | redirect `/login?force=1` (or `login_required` with `prompt=none`) | redirect login (`NoPassive` if passive) | invalidCredentials | Access-Reject |
| `mfa_required` | redirect `/login/mfa` | redirect `/login/mfa` | code appended to password | Access-Challenge or appended code |
| `denied` | `access_denied` | `RequestDenied` status | invalidCredentials | Access-Reject |

## Protocol flows

### OpenID Connect authorization code + PKCE

```mermaid
sequenceDiagram
    autonumber
    participant RP as Relying party
    participant B as Browser
    participant O as oidc
    participant A as appregistry
    participant Q as oauth
    participant DB as oauth schema
    RP->>B: 302 /connect/authorize?client_id&code_challenge&scope=openid…
    B->>O: GET /connect/authorize (via gateway)
    O->>A: GET internal/applications/by-key/Oidc/{client_id}
    alt not signed in / prompt=login / max_age exceeded
        O-->>B: 302 /login?tenant&returnUrl=/connect/authorize…
        Note over B: sign-in (section 6), then back to /connect/authorize
    end
    O->>A: decide(user, amr, scopes)
    A-->>O: allow + claims
    O->>DB: create/reuse permanent authorization, store code
    O-->>B: 302 redirect_uri?code&state
    B->>RP: code
    RP->>Q: POST /connect/token (code, code_verifier, client auth)
    Q->>DB: redeem code
    Q->>A: decide again (fresh claims)
    Q-->>RP: id_token, access_token (JWT), refresh_token
```

### OAuth 2.0 refresh, client credentials, device flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant Q as oauth
    participant S as session
    participant A as appregistry
    C->>Q: grant_type=refresh_token
    Q->>S: is session sid active?
    Q->>A: decide(user, amr) (assignment, MFA, status)
    Q-->>C: new tokens or invalid_grant
    C->>Q: grant_type=client_credentials
    Q-->>C: access token (sub = client_id, tenant claims)
    C->>Q: POST /connect/device
    Q-->>C: device_code, user_code, verification_uri=/connect/verify
    Note over C: user opens /device on a phone, enters code, approves
    loop polling
        C->>Q: grant_type=device_code
        Q-->>C: authorization_pending → tokens
    end
```

### SAML 2.0 SP-initiated SSO (Nexid as IdP)

```mermaid
sequenceDiagram
    autonumber
    participant SP as Service provider
    participant B as Browser
    participant SM as saml
    participant A as appregistry
    SP->>B: AuthnRequest (Redirect or POST binding)
    B->>SM: /saml/{tenant}/sso
    alt POST binding (cross-site, no Lax cookie)
        SM-->>B: 302 /saml/{tenant}/sso?resume=<protected envelope>
        B->>SM: GET with session cookie
    end
    SM->>SM: parse, look up SP by Issuer, verify signature, Destination, IssueInstant
    SM->>SM: resolve registered ACS (never trust the URL in the request)
    alt not signed in / ForceAuthn
        SM-->>B: 302 /login?returnUrl=/saml/…/sso?resume=…&nexid_app=…
    end
    SM->>A: decide(user, amr, mfaRequested from RequestedAuthnContext)
    SM->>SM: NameID, attributes, sign assertion, encrypt (optional), sign response
    SM->>SM: record participation (for SLO)
    SM-->>B: auto-post form (hash-pinned CSP) to ACS
    B->>SP: SAMLResponse + RelayState
```

### SAML Single Logout chain

```mermaid
sequenceDiagram
    autonumber
    participant SP1 as SP A (originator)
    participant B as Browser
    participant SM as saml
    participant SP2 as SP B
    participant S as session
    SP1->>B: LogoutRequest
    B->>SM: /saml/{tenant}/slo
    SM->>SM: verify signature, find participations (NameID, SessionIndex)
    SM->>S: revoke Nexid session
    SM->>SM: create LogoutChain [SP B, …]
    SM-->>B: LogoutRequest to SP B (RelayState = chain id)
    B->>SP2: LogoutRequest
    SP2-->>B: LogoutResponse
    B->>SM: /saml/{tenant}/slo (LogoutResponse)
    SM->>SM: next participant… none left
    SM-->>B: LogoutResponse (Success or PartialLogout) to SP A
```

### SAML as service provider (enterprise IdP sign-in)

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant SM as saml
    participant IDP as Enterprise IdP
    participant D as directory
    participant S as session
    B->>SM: GET /api/auth/saml/{idpId}?tenant&returnUrl
    SM-->>B: challenge cookie (SameSite=None, path /saml/{tenant}/sp) + AuthnRequest
    B->>IDP: AuthnRequest
    IDP-->>B: Response (auto-post)
    B->>SM: POST /saml/{tenant}/sp/acs
    SM->>SM: response/assertion signatures, XSW checks, decrypt, audience, recipient, InResponseTo, time
    SM->>SM: replay cache: insert issuer|assertion id (unique)
    SM->>D: link → e-mail link → JIT create
    SM-->>B: 302 /login/complete with assertion in fragment (amr fed, enterprise, saml)
    B->>S: establish
```

### WS-Federation passive sign-in

```mermaid
sequenceDiagram
    participant RP as RP (SharePoint)
    participant B as Browser
    participant W as wsfed
    participant A as appregistry
    RP->>B: 302 /wsfed/{tenant}?wa=wsignin1.0&wtrealm&wreply&wctx
    B->>W: GET
    W->>W: realm → relying party, wreply must be registered
    W->>A: decide (wauth multipleauthn → MFA)
    W->>W: SAML 1.1 or 2.0 assertion signed, RSTR
    W-->>B: auto-post wa, wresult, wctx → wreply
```

### LDAP server bind and search

```mermaid
sequenceDiagram
    autonumber
    participant APP as LDAP application
    participant L as ldapserver
    participant A as appregistry
    participant P as password
    participant T as totp
    participant D as directory
    APP->>L: TLS (LDAPS or StartTLS)
    APP->>L: Bind cn=svc,o=vpn,dc=acme,dc=nexid
    L->>L: PBKDF2 verify service-account secret
    APP->>L: Search ou=users,o=vpn… (uid=alice)
    L->>D: directory view (cached 60 s, assigned users only if required)
    L-->>APP: SearchResultEntry uid=alice… + Done
    APP->>L: Bind uid=alice,ou=users,o=vpn,… password[+code]
    L->>A: pre-decide(amr pwd)
    alt mfa_required
        L->>L: split last 6 digits
    end
    L->>P: check credentials (lockout, LDAP delegation)
    L->>T: verify code
    L->>A: decide(amr pwd otp mfa)
    L-->>APP: BindResponse success / invalidCredentials
```

### RADIUS with Access-Challenge

```mermaid
sequenceDiagram
    autonumber
    participant N as NAS (VPN)
    participant R as radius
    participant A as appregistry
    participant P as password
    participant T as totp
    participant C as Redis
    N->>R: Access-Request (User-Name, User-Password PAP, Message-Authenticator)
    R->>R: source IP → NAS client, verify Message-Authenticator, decrypt password
    R->>A: pre-decide → mfa_required
    R->>P: check credentials
    R->>C: store challenge state (2 min)
    R-->>N: Access-Challenge (State, Reply-Message)
    N->>R: Access-Request (State, code)
    R->>C: load + delete state
    R->>T: verify code
    R->>A: decide(amr pwd otp mfa)
    R-->>N: Access-Accept (Filter-Id = roles, Class)
```

### Kerberos (SPNEGO)

```mermaid
sequenceDiagram
    participant B as Domain-joined browser
    participant K as kerberos
    participant KDC as Domain controller
    participant D as directory
    B->>K: GET /api/auth/kerberos?tenant&returnUrl
    K-->>B: 401 WWW-Authenticate: Negotiate (+ fallback page)
    B->>KDC: TGS-REQ HTTP/idp.example.com
    KDC-->>B: service ticket
    B->>K: Authorization: Negotiate <token>
    K->>K: GSSAPI accept with keytab → alice@CORP.EXAMPLE.COM
    K->>K: realm → tenant, mapping → login
    K->>D: lookup user
    K-->>B: 302 /login/complete with assertion in fragment (amr kerberos)
```

### SCIM provisioning

```mermaid
sequenceDiagram
    participant E as Entra ID / Okta
    participant SC as scim
    participant D as directory
    E->>SC: GET /scim/v2/acme/Users?filter=userName eq "alice" (Bearer nxscim_…)
    SC->>SC: SHA-256(token) → client, tenant must match URL
    SC->>D: POST internal/provisioning/users/query
    SC-->>E: ListResponse (0 results)
    E->>SC: POST /Users {userName, emails, active}
    SC->>D: create (Source = Scim) or rehire deprovisioned user
    SC-->>E: 201 User + ETag
    E->>SC: PATCH /Users/{id} active=false
    SC->>D: replace → suspend → UserStatusChanged event
```

## Event bus

```mermaid
sequenceDiagram
    autonumber
    participant SVC as Producer (Directory)
    participant DB as Database (any engine)
    participant SEQ as Sequencer (lease holder)
    participant W as Consumer worker (OAuth)
    SVC->>DB: BEGIN
    SVC->>DB: UPDATE directory Users SET Status = Suspended
    SVC->>DB: INSERT bus.events (type UserStatusChanged, seq = NULL)
    SVC->>DB: COMMIT
    loop every second (any replica of any service)
        SEQ->>DB: lease bus.sequencer (conditional UPDATE)
        SEQ->>DB: SELECT events WHERE seq IS NULL ORDER BY id (committed rows only)
        SEQ->>DB: UPDATE seq = max + 1 … (unique index on seq) · COMMIT
    end
    loop every second
        W->>DB: lease bus.consumer:oauth
        W->>DB: SELECT events WHERE seq > offset AND type IN (subscribed) ORDER BY seq
        W->>W: handler (idempotent): revoke grants
        W->>DB: UPDATE consumer_offsets SET last_seq … WHERE last_seq = read position
    end
    Note over W,DB: 8 failures → INSERT bus.dead_letters, offset advances
```

Rules: handlers are idempotent; events carry identifiers, not snapshots of personal data; events are numbered in commit order by the sequencer, so a consumer never skips an event from a long transaction. The same SQL runs on PostgreSQL, SQL Server, Oracle and MySQL.

| Event | Producer | Consumers |
|---|---|---|
| `UserStatusChanged` | directory | session, oauth, governance |
| `MfaResetRequested` | directory | totp, passkey, session |
| `UserErasureRequested` → `UserErased` | privacy → directory | session, password, totp, passkey, federation, oauth, saml, wsfed, governance, audit, privacy |
| `ApplicationChanged` / `ApplicationDeleted` | appregistry | directory, oauth, saml, wsfed, ldapserver, radius |
| `TenantChanged` | tenant | every service (tenant cache) |
| `AuditRecorded` | every service | audit |
| `UserSignedIn`, `FactorEnrolled`/`Removed`, `PasswordChanged`, `SessionsRevocationRequested`, `UserAdminRoleChanged` | session, factors, directory | directory, session |

## Sagas and lifecycle

### Tenant onboarding (orchestrated by the Tenant service)

```mermaid
flowchart LR
    T0[Validate: slug free, licence,<br/>password policy] --> T1[Insert tenant row]
    T1 --> T2[directory: create admin user]
    T2 --> T3[password: set password]
    T3 --> T4[appregistry: create Reference App]
    T4 --> T5[oauth: register SPA client slug-reference]
    T5 --> T6[audit tenant.created,<br/>confirmation or invitation e-mail]
    T2 -. any failure .-> C1[compensate: delete tenant row,<br/>slug is freed, error returned]
    T4 -. any failure .-> C1
    T5 -. any failure .-> C1
```

The bootstrap tenant in `docker compose` is created by `TenantBootstrapWorker`, which retries with back-off until Directory, Password and App Registry are reachable.

### User lifecycle

```mermaid
stateDiagram-v2
    [*] --> Active: created (admin, JIT, SCIM, LDAP sync)
    Active --> Suspended: admin, SCIM active=false, LDAP disabled
    Suspended --> Active: reactivate
    Active --> Deprovisioned: leaver (admin, SCIM DELETE, sync missing)
    Suspended --> Deprovisioned
    Deprovisioned --> Active: rehire (SCIM create same userName)
    Deprovisioned --> Erased: DSAR erasure (pseudonymised)
    [*] --> PendingVerification: self sign-up
    PendingVerification --> Active: e-mail confirmed
    Erased --> [*]
    note right of Suspended: sessions revoked, OAuth grants revoked
    note right of Deprovisioned: entitlements removed, invisible to SCIM/LDAP
```

### Application registration (two steps)

```mermaid
sequenceDiagram
    participant UI as Admin console
    participant A as appregistry
    participant P as protocol service
    UI->>A: POST /api/admin/apps {displayName, protocol}
    A-->>UI: id (not configured, ProtocolKey null)
    UI->>P: POST/PUT /api/admin/apps/{id}/{oauth|saml|wsfed|ldap|radius}
    P->>P: validate, store protocol settings
    P->>A: POST internal/applications/{id}/protocol-key
    A-->>P: ok (unique key check)
    P-->>UI: settings (+ secret once)
```

## Authorization services

The authorization platform is the decision point and one service per access-control model. Its services sit in
`src/Services` beside the identity services, as `Authz.<Model>` (shown under `/Authorization/` in `Nexid.slnx`), and its
.NET SDK in `src/Sdk`. Its
building blocks (`Nexid.Authz.*`) sit in `src/SideCar/Authorization`, next to the identity ones in `src/SideCar/Authentication`, and both build on the
platform-neutral `Nexid.Common.*`. Otherwise the two platforms stay separate: their own building blocks, their own
schemas (`authz_*`), their own service key, and no project reference in either direction (enforced by
`tests/Nexid.Authz.Tests` and `LayerRulesTests`).

![Authorization services · Clean Architecture](../diagrams/svg/authz-clean-architecture.svg)

| Piece | Where | Notes |
|---|---|---|
| Shared kernel | `SideCar/Authorization/Nexid.Authz.SharedKernel` | `Effect`, `CombiningAlgorithm` + `Combining`, `SubjectKey`, exceptions |
| NAEL | `SideCar/Authorization/Nexid.Authz.Expressions` | CEL-like language for ABAC rules and dynamic groups; errors are never `false` |
| CQRS, contracts, revisions | `SideCar/Authorization/Nexid.Authz.Application` | `EngineCheckRequestContracts` / `EngineDecisionContracts`, `EntitlementsRequestContracts` / `EngineEntitlementsContracts`, `SnapshotCachePersistence`, `CacheKeysContracts` |
| Persistence, clients, tokens | `SideCar/Authorization/Nexid.Authz.Infrastructure` | the same four database providers, revision writer (publishes `rev:{tenant}:{model}`), `TenantProfileClient` |
| Web | `SideCar/Authorization/Nexid.Authz.Web` | Nexid JWT + internal + development schemes, policies, `RequireModel` gate |
| Services | `Services/Authz.{Decision,Rbac,Groups,Abac,Rebac}` | Domain · Application · Infrastructure · Api; one endpoint per file under `Endpoints/{Management,Check,Internal}` |
| SDK | `Sdk/Nexid.Authz.Client` | AuthZEN client, `IEntitlementsProvider`, `RequireAccess`, `RequirePermission` |

Every engine implements two internal endpoints the decision point calls: `POST /internal/v1/check` (an
`EngineCheckRequestContracts`, answering Permit, Deny, NotApplicable or Indeterminate) and `POST /internal/v1/entitlements`
(its share of a subject's roles, groups, permissions or attributes). Writes go through `IRevisionWriter.WriteAsync`,
which increments the tenant's revision in the same transaction, records a change, and publishes the revision to Redis
after the commit. Reads compile a snapshot per revision.

**Adding an access-control model** means: a new `src/Services/Authz.<Model>` with the four projects (in the solution
folder `/Authorization/Authz.<Model>/`); a name in
`ServiceNames` (and `Engines`); the two internal endpoints; `RequireModel(ServiceNames.<Model>)` on its management and
check route groups; an entry in `AccessProfile.ContentSources` if it delivers entitlements; the AppHost, Compose and
Swarm entries; and gateway routes in `ServiceRoutesRouting` (Nexid gateway).

The bridge from identity to authorization is `Nexid.Auth.Authorization.AuthorizationPlatformClientAuthorization`
(`src/SideCar/Authentication/Nexid.Auth.Infrastructure`): `oauth` uses it for token entitlements
(`TokenEntitlementsAuthorization` in `Nexid.Protocols.OpenIddict`), `tenant` for the access profile edited in the console.

![Token issuance with entitlements](../diagrams/svg/authz-token-issuance.svg)

## Repository layout and conventions

```
src/SideCar/Common/{Nexid.Common.SharedKernel, Nexid.Common.Application, .Infrastructure, .Web}
src/SideCar/Authentication/{Nexid.Auth.SharedKernel, Nexid.Auth.Application, .Infrastructure, .Web}
src/SideCar/Authorization/{Nexid.Authz.SharedKernel, Nexid.Authz.Expressions, Nexid.Authz.Application, .Infrastructure, .Web}
src/Gateway/Nexid.Gateway
src/Services/<Service>/Nexid.<Service>.{Domain,Application,Infrastructure,Api}
src/Services/Protocol.Shared/{Nexid.Protocols.OpenIddict, Nexid.Protocols.Saml.Core}
src/Services/Authz.<Model>/Nexid.Authz.<Model>.{Domain,Application,Infrastructure,Api}
src/Sdk/Nexid.Authz.Client
tests/Nexid.Tests/<Area>/*Tests.cs
tests/Nexid.Authz.Tests/<Area>/*Tests.cs
web/src/app/{core, shared, features/<area>/[<component>/|models|protocols]}
deploy/, docs/, Dockerfile, docker-compose.yml, Nexid.slnx, Directory.Packages.props
```

| Convention | Rule |
|---|---|
| One type per file | Every C# class/record/enum/interface, and in the web app every class, interface, type alias and exported constant or function (`core/problem-message.ts`, `core/i18n/use-locale.ts`). A private helper used by one declaration stays in its file; one used by several gets its own file. Barrels (`core/models.ts`, `core/i18n/index.ts`, `shared/ui.ts`) only re-export; other modules do not re-export. |
| Angular components | One folder per component, named after it in kebab case, with three files: `features/auth/login-page/login-page.ts` (`templateUrl`, `styleUrl`), `login-page.html` and `login-page.scss` (empty when the component has no styles of its own). No inline `template` or `styles`, and no `style="…"` attributes in templates: component-specific rules go in the component's `.scss` with a named class (`.search-input`, `.user-code`), shared spacing uses the utilities in `styles.scss` (`.mt-sm`, `.mt`, `.mt-lg`, `.mb-sm`, `.mb`, `.my`, `.align-start`); `[style.x]` bindings for computed values stay. The CLI schematics in `angular.json` generate this layout. `scripts/i18n.mjs` extracts messages from both `.ts` and `.html` files. |
| Configuration defaults | A setting's default is the initializer of its `*Options` property. `appsettings.json` is only for a value a service must differ in (the authorization services' `Database:Provider` and `Authz:Authentication:Audience`); `appsettings.Development.json` only for `dotnet run` (localhost addresses, development authentication). A lifetime, interval or limit that operators may need to tune belongs in an options class; one that must not change is a `const` or `static readonly` field with an XML comment, so it appears on [Fixed in code](../configuration/fixed-in-code.md). The web console's settings live in `web/src/environments`; values fixed in its code are exported constants with a `/** */` comment. Rebuild the docs (`python3 docs/tools/build_site.py`) so the [Configuration](../configuration/index.md) tab stays current. |
| Web links | No URL is written in a component, template or service. Base URLs are build configuration in `web/src/environments/environment.ts` (production) and `environment.development.ts` (`ng serve`, swapped in by `fileReplacements`): `apiBaseUrl` and `issuerUrl` (empty = same origin, the default because the gateway serves the console), `i18nBaseUrl`, and the example values shown as input placeholders (`examples.redirectUri` …). Every server path is a named entry of `API` in `core/api-endpoints.ts`, built from those bases — strings for fixed paths, functions for paths with parameters (`API.admin.user(id)`, `API.admin.appRole(appId, roleId)`); callers add query strings. `core/public-endpoints.ts` turns the issuer's endpoints into absolute URLs for display. Router paths (`routerLink`, `router.navigate`) are application structure and stay in `app.routes.ts` and the templates. A non-empty `apiBaseUrl` or `issuerUrl` points the console at another origin, which must then allow it (CORS, and the console's CSP `connect-src`). |
| Web formatting | Prettier (`web/.prettierrc.json`: 120 columns, single quotes, Angular template parser, CSS whitespace sensitivity so formatting never changes rendered spacing) with `web/.editorconfig`. `npm run format` rewrites, `npm run format:check` runs in CI. One element per line, attributes wrapped when a tag exceeds the line, one declaration per line in `.scss`. |
| Namespaces | `Nexid.<Service>.<Layer>[.Folder]` matches the path. |
| Type naming | Every top-level type ends with the name of the folder that contains it: `Nexid.Auth.SharedKernel/Domain/UnauthorizedExceptionDomain.cs`, `Contracts/UserListItemContracts.cs`, `Messaging/Events/UserRegisteredEvents.cs`, `Security/CurrentUserSecurity.cs`. A name that already ends with the folder or its singular is not repeated (`TokenService` in `Services`). Files in a project's root directory and `Program` are exempt; the file has the type's name. Names that leave the process do not change: integration events are published and OpenAPI schemas are named by `WireNames` (`UserRegistered`, `UserListItem`), with `[WireName("…")]` where the namespace is not the folder name (`Nexid.Auth.SharedKernel/Domain`). Enforced by `TypeNamingTestsArchitecture` and `scripts/verify-orchestration.py`. |
| Endpoints | One HTTP endpoint per file, which dispatches one command or query (see CQRS above): `Nexid.<Service>.Api/Endpoints/<Surface>/<Resource>/<Action><Resource>.cs` (e.g. `Admin/Users/CreateUsers.cs`, `Admin/Users/QueryUsers.cs`, `Admin/Groups/DeleteGroups.cs`). The class is `public sealed class <Action><Resource> : IEndpointHosting` in namespace `….Api.Endpoints.<Surface>.<Resource>` and maps exactly one route on its surface group: Admin → `MapAdminGroup`, Account → `MapUserGroup`, Public → `MapEdgeGroup`, Internal → `MapInternalGroup`. Helpers shared by a resource's endpoints live in `Endpoints/<Surface>/<Resource>EndpointSupport<Surface>.cs` (cross-surface helpers in `Endpoints/Common/`). `Program` calls `app.MapEndpoints(typeof(Program).Assembly)`, which discovers every `IEndpointHosting`; no manual registration. `EndpointLayoutTestsArchitecture` enforces the layout. |
| Resource folder names | Must not equal a type or namespace name the endpoint uses (that shadows the type): `TenantSettings` not `Tenant`, `SamlSp` not `SamlServiceProvider`, `AuditLog` not `Audit`. |
| Tenancy | Tenant-owned entities implement `ITenantOwnedDomain` (`Nexid.Common.SharedKernel`); `TenantScopedDbContextPersistence`, the common base of every `ServiceDbContextPersistence`, adds the query filter and rejects cross-tenant writes. Use `IgnoreQueryFilters()` only for global lookups (tokens, realms, NAS addresses, event handlers). |
| Errors | Throw `DomainValidationExceptionDomain` (400), `NotFoundExceptionDomain` (404), `ConflictExceptionDomain` (409); services map them to problem details. Protocol errors use the protocol's own format (OAuth error, SAML status, LDAP result code, SCIM error). |
| Secrets | Never store recoverable secrets in clear: hash (SHA-256 for high-entropy tokens, PBKDF2 for service-account secrets) or protect with `ISecretProtectorSecurity` (Data Protection). Show generated secrets once. |
| Audit | Every security-relevant action enqueues an `AuditEntry` (written with the business change) or calls `RecordAsync`. |
| CQRS | `Features/<Surface>/<Resource>/<Action>Command<Resource>.cs` or `<Action>Query<Resource>.cs` plus `<Action>CommandHandler<Resource>.cs` / `<Action>QueryHandler<Resource>.cs`; queries use the read side; `OutcomeCqrs` instead of `IResult` in handlers. |
| Persistence | Engine-neutral: LINQ, `ISqlDialectProviders`, `OwnsJson`/`HasUniqueIndexWhere`, leases. No provider-specific SQL or APIs in services. |
| Packages | Versions only in `Directory.Packages.props` (central package management). |
| Time | Inject `TimeProvider`; never `DateTime.Now`. |

## Adding a protocol or service

```mermaid
flowchart TD
    S1[Add name to ServiceNames] --> S2[Create 4 projects<br/>Domain → Application → Infrastructure → Api]
    S2 --> S3[Domain: entities implement ITenantOwnedDomain, Validate invariants]
    S3 --> S4[Application: IXDbContext port, use cases,<br/>call IAppRegistryClient.DecideAsync for access]
    S4 --> S5[Infrastructure: XDbContext derives ServiceDbContext, schema name,<br/>protocol codec adapters]
    S5 --> S6["Api: Program with AddNexidServiceDefaults, AddCqrs,<br/>AddServiceDatabase, MapEndpoints(assembly);<br/>one IEndpoint per Endpoints/Surface/Resource/Action.cs,<br/>one command/query + handler per endpoint in Features/"]
    S6 --> S7[Add AppProtocol value if it is a sign-in protocol,<br/>protocol service sets the protocol key]
    S7 --> S8[Gateway: ServiceRoutes entries]
    S8 --> S9[Nexid.slnx, docker-compose.yml, deploy/docker-stack.yml]
    S9 --> S10[Handle ApplicationDeleted / UserErased if it stores data,<br/>add to PersonalDataHolders + privacy export]
    S10 --> S11[Tests: domain rules, codec, routes,<br/>LayerRulesTests runs automatically]
```

## Testing

| Suite | Scope |
|---|---|
| `Architecture/LayerRulesTests` | Project-reference rules for every service project, building-block layering, no ASP.NET in inner layers |
| `Architecture/CqrsLayoutTests` | Every endpoint dispatches; one handler per request, next to it; handlers free of HTTP; queries on the read side |
| `Cqrs/DispatcherTests` | Routing, behaviour order, validation, missing handler, `OutcomeCqrs` factories |
| `Persistence/ProviderModelTests`, `SqlDialectTestsPersistence` | Every service model × PostgreSQL/SQL Server/Oracle/MySQL builds and generates DDL within identifier limits; dialect SQL |
| `Architecture/TypeNamingTestsArchitecture` | Every top-level type ends with its folder name (`<Name><Folder>`), files are named after their type |
| `Architecture/EndpointLayoutTestsArchitecture` | One route per endpoint file, folder/namespace/class match `Endpoints/<Surface>/<Resource>/<Action><Resource>`, surface group matches the folder, `Program` uses `MapEndpoints` |
| `Saml/*` | XML-DSig, tampering, untrusted keys, signature wrapping, DTD refusal, redirect signatures, IdP→SP round trip (plain/encrypted), metadata |
| `WsFederation/*` | SAML 1.1/2.0 token signatures, reply allow-list |
| `LdapServer/*` | DN parsing, DIT, filter semantics (three-valued), BER codec, framing |
| `Radius/*` | PAP hiding, Message-Authenticator, Response Authenticator, malformed packets, CIDR |
| `Scim/*` | Filter grammar, query translation, Entra/Okta PATCH, groups, round trip |
| `Kerberos/*`, `OAuth/*`, `AppRegistry/*` | Principal parsing and realm mapping, redirect URI policy, max_age, acr, protocol-key scope, login methods |
| Earlier suites | TOTP RFC 6238 vectors, assertion matrix, internal tokens, audit chain, webhooks/CEF/SSRF, HIBP, LDAP connector, plan limits, slugs, gateway routes |

The test projects use xUnit.net v3 on Microsoft.Testing.Platform (`global.json` → `"test": { "runner": "Microsoft.Testing.Platform" }`),
so they are executables and `dotnet test` takes the solution or project as a named argument. Each test project can also be
run directly (`dotnet run --project tests/Nexid.Tests`).

```bash
dotnet build Nexid.slnx -warnaserror
dotnet test --solution Nexid.slnx                    # all test projects
dotnet test --project tests/Nexid.Tests -- --filter-class "*AspireAppHostTests"
cd web && npm install && npm run build && npm test
```

## Local development

```bash
docker compose up --build            # all services, PostgreSQL, Redis — http://localhost:8080 (tenant acme)
docker compose --env-file deploy/db/sqlserver.env up --build   # same on SQL Server (oracle.env, mysql.env)
docker compose up --build saml oidc  # rebuild selected services
cd web && npm start                  # Angular dev server :4200 proxied to the gateway
psql "host=localhost dbname=nexid user=nexid" -c '\dn'   # one schema per service (expose 5432 in an override file)
```

Useful endpoints: `/.well-known/openid-configuration`, `/saml/acme/metadata`, `/wsfed/acme/FederationMetadata/2007-06/FederationMetadata.xml`, `/scim/v2/acme/ServiceProviderConfig`, `ldapsearch -H ldap://localhost -x -D "cn=svc,o=vpn,dc=acme,dc=nexid" -W -b "o=vpn,dc=acme,dc=nexid"`, `radtest alice 'pw' localhost 0 <secret>`.
