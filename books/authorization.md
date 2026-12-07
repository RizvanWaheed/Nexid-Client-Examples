---
title: Authorization Guide
summary: Separate microservices for roles, groups, attributes and relationships, an AuthZEN decision point, and per-organisation access profiles delivering entitlements in tokens, Redis or an API.
kind: book
order: 6
---

# Authorization Guide

Nexid authenticates users and applications; the **authorization services** decide what they may do inside your
applications. They live in `src/Services/Authz.*` as their own microservices, one per access-control model, plus a
policy decision point that combines them. They have their own building blocks, schemas and service tokens and are
coupled to the identity services only through Nexid access tokens.

| Service (Aspire / DNS) | Model | Dev port | Public paths (through the gateway) |
|---|---|---|---|
| `authz-decision` | Policy decision point: AuthZEN 1.0, engine bindings, combining algorithms, decision cache and log | 5301 | `/access/v1`, `/.well-known/authzen-configuration`, `/v1/decision` |
| `authz-rbac` | Role-based: roles and inheritance, scoped and time-bound assignments, separation of duty | 5302 | `/v1/rbac` |
| `authz-groups` | Group-based: static and rule-based groups, nesting, permit/deny grants, directory sync | 5303 | `/v1/groups` |
| `authz-abac` | Attribute-based: policies in NAEL (a CEL-like language), obligations, attribute catalogue | 5304 | `/v1/abac` |
| `authz-rebac` | Relationship-based (Zanzibar): schema DSL, versioned tuples, check / expand / lookup / watch | 5305 | `/v1/rebac` |

```
src/SideCar/
  Authorization/    Nexid.Authz.SharedKernel · Nexid.Authz.Expressions (NAEL) · Nexid.Authz.Application/Infrastructure/Web
  Common/           Nexid.Common.* (shared with identity): CQRS, exceptions, tenant-scoped DbContext, 4 database engines
src/Services/
  Authz.Decision · Authz.Rbac · Authz.Groups · Authz.Abac · Authz.Rebac   (each: Domain, Application, Infrastructure, Api)
src/Sdk/
  Nexid.Authz.Client (AuthZEN client + ASP.NET Core RequireAccess)
tests/Nexid.Authz.Tests
```

## Running the authorization services

They start with the rest of Nexid:

```bash
aspire run --project src/Aspire/Nexid.AppHost                                       # with Nexid tokens
aspire run --project src/Aspire/Nexid.AppHost -- --Nexid:AuthzDevelopmentAuthentication=true   # no token, X-Authz-Tenant header
aspire run --project src/Aspire/Nexid.AppHost -- --Nexid:Authorization=false        # identity only
docker compose up                                                                    # AUTHZ_DEV_AUTH=true for development authentication
```

In Swarm, create the secret `nexid_authz_internal_key` (`openssl rand -base64 48 | docker secret create nexid_authz_internal_key -`)
and build the images `nexid-authz-{decision,rbac,groups,abac,rebac}` from the Dockerfile (target `service`).

**Procedure** (a first decision with a client-credentials token)

1. Create a machine application, open its OAuth 2.0 client and tick `authz.check` and `authz.admin` under
   **Authorization APIs**.
2. Get a token: `curl -u $CLIENT:$SECRET -d grant_type=client_credentials -d "scope=authz.check authz.admin" http://localhost:8080/connect/token`.
3. Create a role and an assignment, a ReBAC schema and a relationship, then decide:

```bash
H=(-H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json"); N=http://localhost:8080
curl "${H[@]}" $N/v1/rbac/roles -d '{"name":"editor","permissions":["document:read","document:write"]}'
curl "${H[@]}" $N/v1/rbac/assignments -d '{"subject":"user:alice","role":"editor","scope":"/org/acme/sales"}'
curl "${H[@]}" -X PUT $N/v1/rebac/schema -d '{"schema":"definition user {}\ndefinition document {\n relation owner: user\n relation viewer: user\n permission view = viewer + owner\n}"}'
curl "${H[@]}" $N/v1/rebac/tuples -d '{"writes":[{"operation":"touch","tuple":"document:q3#owner@user:bob"}]}'
curl "${H[@]}" $N/access/v1/evaluation -d '{"subject":{"type":"user","id":"bob"},"action":{"name":"view"},
  "resource":{"type":"document","id":"q3","properties":{"scope":"/org/acme/sales/q3"}}}'
curl "${H[@]}" $N/v1/decision/explain -d '{ …same body… }'
```

**Verification**: the evaluation answers `{"decision":true,…}` with `reason_admin` naming `rebac=permit`, and the
Aspire dashboard shows the trace across `gateway → authz-decision → authz-rbac/groups/abac/rebac`.

> [!IMPORTANT]
> Only **Permit** allows. NotApplicable (no rule spoke) and Indeterminate (an engine failed, an attribute was missing)
> both deny, in the decision point and in the client SDK.

## Access-control profile of an organisation

Each organisation (tenant) has an **access-control profile** that answers two questions:

1. **Which access-control models does it use?** Any combination of role-based (`rbac`), group-based (`groups`),
   attribute-based (`abac`) and relationship-based (`rebac`). A model that is not enabled is never asked for a
   decision (bindings and default engines naming it are skipped), its management and check APIs answer
   `403 model_disabled`, and new bindings may not name it.
2. **How do applications receive a user's entitlements after authentication?**

| Delivery | What the access token carries | How the application reads it | Freshness |
|---|---|---|---|
| `token` — claims | `authz_roles`, `authz_groups`, `authz_permissions`, `authz_denied`, `authz_attributes`, `authz_rev`, `authz_mode=token` | the claims; no network call | until the token is refreshed |
| `cache` — Redis | `authz_ctx` (the Redis key), `authz_rev`, `authz_mode=cache` | Redis entry `nexid-authz:ent:{tenant}:{subject}`, else the API | entry recomputed as soon as a model publishes a newer revision |
| `api` — separate API (default) | `authz_mode=api` only when the token was meant to carry entitlements | `GET /v1/decision/entitlements/{subject}` (or `/me`), and AuthZEN `/access/v1/evaluation` | always current |

![Entitlement delivery per organisation](../diagrams/svg/authz-entitlement-delivery.svg)

What is delivered is chosen with **content**: `roles` (RBAC, inheritance expanded, `role@scope` below the root),
`groups` (transitive and rule-based), `permissions` (RBAC role permissions and group grants, `type:action@scope`;
group denies in `authz_denied`), and `attributes` (the named ABAC subject attributes only, e.g. `department`,
`clearance`). Relationships (ReBAC) and ABAC policies over a resource are never delivered: they depend on the
resource, so applications still ask the decision point for those.

> [!IMPORTANT]
> Entitlements are coarse-grained and point-in-time. Use them for menus, feature switches and role/permission
> checks; use `/access/v1/evaluation` for decisions about a particular resource, and for anything that must reflect a
> revocation immediately.

**Configure it** in the console (**Settings → Access control**), or with the API:

```json
PUT /v1/decision/profile                     (authz.admin; the console uses PUT /api/admin/tenant/authorization)
{
  "enabledModels": ["rbac", "groups", "abac"],
  "delivery": "token",
  "content": ["roles", "groups", "permissions", "attributes"],
  "attributes": ["department", "clearance"],
  "allTokens": false,
  "includeInIdToken": false,
  "maxTokenBytes": 4096,
  "cacheSeconds": 3600,
  "version": 3
}
```

| Setting | Meaning |
|---|---|
| `allTokens` | `true`: every token of the organisation. `false` (default): only clients allowed and requesting the scope `authz.entitlements` (tick it on the client under **Authorization APIs**). |
| `includeInIdToken` | Also put the claims (or the cache reference) in the ID token. |
| `maxTokenBytes` | Token delivery: when the entitlement claims are larger (256–16 384 bytes of JSON), the token gets `authz_overage=true` and the cache reference instead, like the groups overage of other identity providers. |
| `cacheSeconds` | Lifetime of the Redis entry (60–86 400; match the access-token lifetime). |
| `version` | Optimistic concurrency; the response's `warnings` list bindings that name disabled models. |

### How entitlements are produced

![Token issuance with entitlements](../diagrams/svg/authz-token-issuance.svg)

```mermaid
sequenceDiagram
  autonumber
  participant C as Client
  participant T as Nexid token endpoint (oauth)
  participant D as authz-decision
  participant G as authz-groups
  participant R as authz-rbac
  participant A as authz-abac
  participant X as Redis
  C->>T: code / refresh / client_credentials
  T->>D: /internal/v1/token-entitlements (subject, client, scopes)
  D->>D: profile: delivery, content, enabled models
  alt delivery = api, or scope authz.entitlements absent and allTokens = false
    D-->>T: apply = false
  else
    D->>G: /internal/v1/entitlements → groups, grant permissions
    par
      D->>R: roles and permissions (with the groups)
      D->>A: the named attributes
    end
    D->>D: merge · size check (token → cache on overage)
    opt cache delivery or overage
      D->>X: SET ent:{tenant}:{subject} (cacheSeconds)
    end
    D-->>T: claims (authz_*)
  end
  T-->>C: access token
```

* The token endpoint waits at most `Nexid:Authorization:TimeoutMilliseconds` (1 500). If the authorization services
  do not answer, the token is issued with `authz_mode=api` and no entitlements, so applications ask instead.
  Sign-in never fails because of authorization, and a missing claim never grants anything.
* If any enabled model fails, no partial entitlements are returned or cached: a missing deny list could grant too much.
* Every committed write of a model publishes its revision to `nexid-authz:rev:{tenant}:{model}`. A cache entry
  computed at an older revision is stale: the API recomputes it, the SDK falls back to the API.
* Entitlements are recomputed at every issuance, so refreshing a token picks up changes.

### Reading entitlements in an application

```csharp
builder.Services.AddNexidAuthz(builder.Configuration);   // "NexidAuthz": { BaseAddress, TokenEndpoint, ClientId, ClientSecret, Redis }

app.MapGet("/reports", …).RequirePermission("report:read");                       // coarse: from the token, Redis or the API
app.MapGet("/documents/{id}", …).RequireAccess("read", "document");                // fine-grained: the decision point

var e = await entitlements.GetAsync(User);    // IEntitlementsProvider
if (e.HasRole("approver", "/org/acme/finance") && e.Attribute("clearance") == "3") …
```

`IEntitlementsProvider` follows `authz_mode`: token claims, the cache entry (when `NexidAuthz:Cache` — the platform's
shared-cache settings, Redis OSS, Valkey or Memcached — or the `NexidAuthz:Redis` shorthand is set and the entry is
current), or the API with the application's own `authz.check` token. When nothing can be obtained it returns an empty set
(every check false). Other stacks read the same claims, the cache entry (on Redis the hash's `data` field, on Memcached the
item itself; JSON either way), or call the API.

### Configuration of the bridge

| Key | Service | Meaning |
|---|---|---|
| `Nexid:Authorization:SigningKey` (or `Authz:Internal:SigningKey`) | oauth, tenant | the authorization services' internal key (Swarm secret `nexid_authz_internal_key`); without it, outside Development, the bridge is off |
| `Nexid:Authorization:DecisionAddress` | oauth, tenant | default `services:authz-decision:http:0` (Aspire), then `http://authz-decision:8080` |
| `Nexid:Authorization:Enabled` | oauth, tenant | `false` disconnects Nexid from the authorization services |
| `Nexid:Authorization:TimeoutMilliseconds` | oauth | budget at token issuance (1 500) |

## Architecture of the authorization services

![Access-control models](../diagrams/svg/authz-access-models.svg)

### Services and responsibilities

Each access-control model is an independent microservice with its own schema, API, cache and revision counter. The
**decision** service is the only one applications need to call: it routes each request to the engines bound to the
resource type and combines their answers.

```mermaid
flowchart TB
  subgraph Clients
    PEP[Application PEP<br/>Nexid.Authz.Client]
    ADM[Admin console / CI]
  end
  GW[Nexid gateway<br/>YARP · rate limits · /internal guard]
  subgraph PDP[Decision point]
    DEC[decision<br/>AuthZEN · bindings · combining<br/>cache · decision log]
  end
  subgraph Engines
    RBAC[rbac<br/>roles · scopes · SoD]
    GRP[groups<br/>static/dynamic · nesting · grants]
    ABAC[abac<br/>NAEL policies · obligations]
    REBAC[rebac<br/>schema · tuples · check/lookup]
  end
  PEP --> GW
  ADM --> GW
  GW --> DEC & RBAC & GRP & ABAC & REBAC
  DEC -- internal token --> RBAC & GRP & ABAC & REBAC
  DEC -- facts --> GRP
  RBAC -- facts: groups --> GRP
  ABAC -- facts: groups/roles --> GRP & RBAC
```

| Surface | Path | Who | Policy |
|---|---|---|---|
| Decision (AuthZEN) | `/access/v1/*` | enforcement points | `authz.check` (or admin, or an internal service) |
| Engine checks | `/v1/{model}/check`, `/v1/rebac/{expand,lookup-*}` | enforcement points, tools | `authz.check` |
| Management | `/v1/{model}/**` | administrators | GET `authz.read`; writes `authz.admin` |
| Explain | `/v1/decision/explain` | administrators, auditors | `authz.read` |
| Internal | `/internal/v1/**` | other authorization services only | HS256 internal token (`svc` claim, `Authz:Internal:SigningKey`); blocked by the gateway |

### Inside a service (Clean Architecture + CQRS)

```mermaid
flowchart LR
  subgraph Api
    EP[Endpoints/…/Action.cs<br/>one endpoint per file]
  end
  subgraph Application
    CMD[Commands + handlers<br/>write in a revision transaction]
    QRY[Queries + handlers<br/>read context / replica]
    ENG[Engine service<br/>snapshot per revision]
  end
  subgraph Domain
    MOD[Entities + evaluators<br/>pure, no I/O]
  end
  subgraph Infrastructure
    DB[ServiceDbContext<br/>4 providers]
    CL[HTTP clients<br/>resilience + internal token]
    BG[Background workers<br/>leases]
  end
  EP -->|IDispatcherCqrs| CMD & QRY
  CMD & QRY & ENG --> MOD
  Infrastructure -. implements ports .-> Application
```

* **Domain** references only `SharedKernel` (and `Expressions` for ABAC/Groups). Evaluators are pure functions:
  `RbacEvaluator`, `GroupGraph`, `AbacEvaluator`, the ReBAC `Checker`/`Expander`, `BindingResolver`.
* **Application** holds use cases and ports (`I…DbContext`, `IEngineClientAbstractions`, `ISubjectFactsClientContracts`, `IDecisionLogAbstractions`).
* **Infrastructure** implements ports: EF Core on PostgreSQL/SQL Server/Oracle/MySQL through `ISqlDialectProviders` and
  `PortableModelPersistence`, HTTP clients, hosted workers (ReBAC history GC, decision-log writer). Architecture tests enforce
  the dependency rules.

### Request flow of a decision

```mermaid
sequenceDiagram
  autonumber
  participant PEP as Application (PEP)
  participant D as decision
  participant G as groups
  participant E as bound engines
  PEP->>D: POST /access/v1/evaluation {subject, action, resource, context}
  D->>D: bindings @ config revision → engines + algorithm
  alt cache enabled and hit
    D-->>PEP: cached Permit/Deny
  else
    opt rbac or abac bound and no facts in request
      D->>G: /internal/v1/facts/groups (once)
    end
    par each engine
      D->>E: /internal/v1/check (facts, consistency)
      E-->>D: Permit | Deny | NotApplicable | Indeterminate (+ obligations)
    end
    D->>D: combine (binding algorithm); only Permit allows
    D-)D: enqueue decision record (async, bounded)
    D-->>PEP: {decision, context{reason_admin, binding, obligations}}
  end
```

Failures never allow: a timed-out or failing engine is **Indeterminate**; NotApplicable and Indeterminate both end in
`decision:false`. Engines that need facts they cannot obtain also answer Indeterminate rather than guessing.

### Revisions and consistency

Every service keeps a per-tenant **revision**, incremented inside the same transaction as any write and recorded in
a change log (`GET /v1/{model}/changes`). Writes return `{"revision": n}`. Reads compile a snapshot per revision
(roles graph, group graph, compiled policies, ReBAC schema) and cache it.

| Consistency | Behaviour |
|---|---|
| `minimize_latency` (default) | revision cached for `Authz:Engine:RevisionCacheMilliseconds` (1 s) |
| `at_least_as_fresh` + `atLeastRevision` | answers 412 if the engine (or its replica) has not reached the revision |
| `fully_consistent` | reads the current revision, bypasses the decision cache |

ReBAC tuples are **MVCC**: each row carries `CreatedRevision`/`DeletedRevision`, so checks read a consistent
snapshot and `GET /v1/rebac/tuples?atRevision=` reads history. Old versions are collected after
`Authz:Rebac:HistoryRetentionDays` (7).

### Data model

The authorization services use **Nexid's database** with their own schemas (`authz_decision`, `authz_rbac`,
`authz_groups`, `authz_abac`, `authz_rebac`; table prefixes on Oracle/MySQL) and their own lease table (`authz_meta`).
They never read identity schemas, and identity services never read theirs. Every table is keyed by `TenantId` and
filtered by a global query filter; cross-tenant writes are blocked.

```mermaid
erDiagram
  TENANT_REVISION { uuid TenantId PK  bigint Revision }
  CHANGE_RECORD { uuid Id PK  uuid TenantId  bigint Revision  string Kind  string Summary  string Actor  datetime At }
  ROLE { uuid Id PK  uuid TenantId  string Name UK  json Permissions  json Inherits  string AssignableScope }
  ROLE_ASSIGNMENT { uuid Id PK  uuid TenantId  string Subject  string Role  string Scope  datetime ExpiresAt }
  SOD_CONSTRAINT { uuid Id PK  uuid TenantId  string Name  json Roles  int MaxRoles }
  GROUP { uuid Id PK  uuid TenantId  string Name UK  string Kind  string Rule  string Source  string ExternalId }
  MEMBERSHIP { uuid Id PK  uuid TenantId  string Group  string Member  datetime ExpiresAt }
  GROUP_GRANT { uuid Id PK  uuid TenantId  string Group  string Permission  string Scope  string Effect }
  POLICY { uuid Id PK  uuid TenantId  string Name UK  int Priority  json ResourceTypes  json Actions  string Condition  json Rules }
  ATTRIBUTE_DEFINITION { uuid Id PK  uuid TenantId  string Category  string Name  string Type }
  ATTRIBUTE_RECORD { uuid Id PK  uuid TenantId  string Key UK  json Attributes }
  SCHEMA_VERSION { uuid TenantId PK  int Version PK  text Text  bigint Revision }
  RELATION_TUPLE { bigint Id PK  uuid TenantId  string ObjectType  string ObjectId  string Relation  string SubjectType  string SubjectId  string SubjectRelation  bigint CreatedRevision  bigint DeletedRevision  bool Live }
  ENGINE_BINDING { uuid Id PK  uuid TenantId  string Name UK  string ResourceType  string Action  json Engines  string Algorithm }
  DECISION_SETTINGS { uuid TenantId PK  json DefaultEngines  string DefaultAlgorithm  string Logging  int CacheSeconds }
  ACCESS_PROFILE { uuid TenantId PK  json EnabledModels  string Delivery  json Content  json Attributes  bool AllTokens  int MaxTokenBytes  int CacheSeconds  int Version }
  DECISION_RECORD { uuid Id PK  uuid TenantId  datetime At  string Subject  string Action  string Resource  bool Allowed  string Effect  string Engines }
  ROLE ||--o{ ROLE_ASSIGNMENT : "assigned as"
  ROLE }o--o{ ROLE : inherits
  GROUP ||--o{ MEMBERSHIP : has
  GROUP ||--o{ GROUP_GRANT : "is granted"
  SCHEMA_VERSION ||--o{ RELATION_TUPLE : "validates"
  TENANT_REVISION ||--o{ CHANGE_RECORD : logs
```

Key indexes: `RELATION_TUPLE (TenantId, ObjectType, ObjectId, Relation, CreatedRevision)` for checks, the subject
index for reverse lookups, revision indexes for the watch feed, and a **partial unique index on live rows** (one live
version per relationship). `DECISION_RECORD` is indexed by time, subject and resource.

### Deployment

```mermaid
flowchart LR
  LB[Load balancer / NGINX + Keepalived] --> GW1[Nexid gateway · one per node]
  GW1 --> DEC1[decision ×N] & ENG[rbac · groups · abac · rebac ×N]
  DEC1 & ENG --> PRI[(Primary DB)]
  DEC1 & ENG -. AuthzRead .-> REP[(Read replica / AG secondary)]
  DEC1 --> R[(Redis)]
  ALL[All services] -. OTLP .-> OTEL[OpenTelemetry collector]
```

* Stateless services scale horizontally; background work (history GC, log retention, schema initialisation) runs on
  one replica at a time through database leases.
* `ConnectionStrings:AuthzRead` sends query handlers and snapshot reads to a replica (e.g. an Always On readable
  secondary); `at_least_as_fresh` protects read-your-writes across replica lag.
* `Authz:Internal:SigningKey` (≥ 32 bytes, Swarm secret `nexid_authz_internal_key`) signs tokens between the
  authorization services; it is separate from Nexid's internal key. `Authz:Authentication:Authority` is Nexid's public
  origin; `Authz:Authentication:BackchannelAddress` (`http://gateway:8080`) lets containers fetch discovery and JWKS
  over the overlay network while tokens are still validated against the public issuer.
* Health: `/health/live` (process) and `/health/ready` (database). Telemetry: traces `Nexid.Authz*`, metrics
  `authz.checks`, `authz.check.duration`, `authz.cache`, `authz.decision_log.dropped`.

## Decision point (PDP)

`decision` implements the **OpenID AuthZEN Authorization API 1.0** and is the single entry point for enforcement
points. It never stores permissions itself: it decides which engines speak for a request, asks them in parallel and
combines their effects.

![Decision pipeline](../diagrams/svg/authz-decision-pipeline.svg)

### AuthZEN API

| Method | Path | |
|---|---|---|
| POST | `/access/v1/evaluation` | one decision |
| POST | `/access/v1/evaluations` | many decisions; top-level `subject`/`action`/`resource`/`context` are defaults for each entry |
| GET | `/.well-known/authzen-configuration` | PDP metadata (anonymous) |

```json
POST /access/v1/evaluations
{
  "subject": { "type": "user", "id": "alice" },
  "action":  { "name": "read" },
  "context": { "ip": "10.1.2.3" },
  "evaluations": [
    { "resource": { "type": "document", "id": "q3" } },
    { "resource": { "type": "document", "id": "q4" }, "action": { "name": "delete" } }
  ],
  "options": { "evaluations_semantic": "deny_on_first_deny" }
}
```

`evaluations_semantic`: `execute_all` (default), `deny_on_first_deny`, `permit_on_first_permit` (the response stops
after the first such decision). An invalid entry answers `decision:false` with `context.error` instead of failing the
batch. Nexid extension: `options.consistency` (`{"mode":"at_least_as_fresh","atLeastRevision":42}`).

Response context: `id` (trace id), `reason_admin.en`, `binding`, `obligations` (from the engines whose effect equals
the final decision — e.g. ABAC obligations such as `watermark` or `notify_owner`).

### Bindings

A binding says which engines decide a resource type and/or action, in which order, with which algorithm. The most
specific binding wins: *type + action* → *type* → *action* → the tenant default (settings).

```json
POST /v1/decision/bindings
{ "name": "documents", "resourceType": "document", "engines": ["rebac", "abac"], "algorithm": "deny_overrides" }

POST /v1/decision/bindings
{ "name": "payments", "resourceType": "payment", "action": "approve", "engines": ["rbac", "abac"], "algorithm": "unanimous" }

GET /v1/decision/bindings/resolve?resourceType=payment&action=approve
```

| Algorithm | Result |
|---|---|
| `deny_overrides` (default) | any Deny → Deny; else any Indeterminate → Indeterminate; else any Permit → Permit |
| `permit_overrides` | any Permit → Permit; else Indeterminate; else Deny |
| `first_applicable` | first effect that is not NotApplicable, in engine order |
| `unanimous` | Permit only if every engine permits |
| `deny_unless_permit` | Permit if any Permit, otherwise Deny |
| `permit_unless_deny` | Deny if any Deny, otherwise Permit — use with care: an unavailable engine then allows |

The final answer is `decision: true` **only** for Permit.

### Settings, cache and decision log

```json
PUT /v1/decision/settings
{ "defaultEngines": ["abac","rbac","groups","rebac"], "defaultAlgorithm": "deny_overrides",
  "logging": "denies", "cacheSeconds": 0, "logRetentionDays": 30 }
```

* **Cache** (`cacheSeconds`, 0–300, default 0 = off): Permit/Deny results in Redis, keyed by tenant, configuration
  revision and a hash of the whole request. Engine data changes are bounded by the TTL, so keep it short; requests
  with `at_least_as_fresh`/`fully_consistent` or `explain` bypass it. Indeterminate results are never cached.
* **Decision log** (`off` | `denies` | `all`): written asynchronously in batches from a bounded queue (10 000); if the
  database falls behind, records are dropped and counted (`authz.decision_log.dropped`), never the decision itself.
  `GET /v1/decision/decisions?subject=user:alice&allowed=false&from=…` (newest first); `resource=document:*` matches
  a type.
* **Explain**: `POST /v1/decision/explain` with an evaluation body returns the binding, algorithm, resolved facts and
  every engine's decision with its trace.

`Authz:Decision:EngineTimeoutMilliseconds` (1500) bounds each engine attempt (one retry on transient errors);
`Authz:Decision:PublicBaseUrl` sets the URL advertised in the metadata.

## RBAC — role-based access control

* **Roles** carry permissions `type:action` (`document:read`, `document:*`, `*:read`, `*:*`) and may **inherit** other
  roles (cycles rejected). `assignableScope` limits where a role may be assigned.
* **Assignments** bind a subject (`user:…`, `client:…`, `group:…`) to a role at a **scope** (`/`, `/org/acme`,
  `/org/acme/project/42`), optionally until `expiresAt`. A scope covers itself and everything below it.
* **Separation of duty**: a constraint lists roles of which a subject may hold at most `maxRoles` in overlapping
  scopes; assignments that would violate it are refused (409), and `/v1/rbac/sod/violations` reports existing ones.

```json
POST /v1/rbac/roles        { "name": "viewer", "permissions": ["document:read"] }
POST /v1/rbac/roles        { "name": "editor", "permissions": ["document:write"], "inherits": ["viewer"] }
POST /v1/rbac/assignments  { "subject": "group:finance", "role": "editor", "scope": "/org/acme/finance" }
POST /v1/rbac/sod          { "name": "pay_vs_approve", "roles": ["payment_creator", "payment_approver"], "maxRoles": 1 }
```

**Evaluation.** The resource scope is `resource.properties.scope` or `/{type}/{id}`. The subject's own assignments and
those of its groups (facts from the Groups service, or from the request) apply when active and covering the scope.
RBAC answers **Permit** or **NotApplicable** — it never denies; combine it with Groups deny grants or ABAC for
negative rules. If group facts are unavailable and no direct assignment permits, it answers Indeterminate.

Other reads: `GET /v1/rbac/subjects/{subject}/access?scope=` (effective roles and permissions),
`GET /v1/rbac/roles?permission=document:write`, `POST /v1/rbac/check` with `"explain": true`.

## Groups — group-based access control

* **Static groups** have explicit members: users, clients or other groups (`group:…`) — nesting is transitive up to
  32 levels, cycles are rejected. Memberships may expire.
* **Dynamic groups** have a **rule** over the subject's attributes in NAEL, e.g.
  `subject.department == 'sales' && subject.region in ['emea', 'apac']`. A rule that cannot be evaluated (missing
  attribute) means *not a member*.
* **Grants** give a group `permit` or `deny` on `type:action` at a scope. Deny overrides permit.
* **Sync** (`POST /v1/groups/sync`) upserts groups and replaces their members from an identity source (Nexid, LDAP,
  SCIM); `prune: true` deletes groups of that source that are no longer present.
* `Authz:Groups:TrustClaimedGroups` lets groups in the token (`subject.properties.groups`) count as memberships.

```json
POST /v1/groups                    { "name": "finance" }
POST /v1/groups                    { "name": "emea_sales", "kind": "dynamic", "rule": "subject.region == 'emea' && subject.department == 'sales'" }
POST /v1/groups/finance/members    { "member": "user:bob" }
POST /v1/groups/staff/members      { "member": "group:finance" }
POST /v1/groups/staff/grants       { "permission": "wiki:read" }
POST /v1/groups/contractors/grants { "permission": "wiki:*", "effect": "deny" }
GET  /v1/groups/subjects/user:bob/groups      → finance (direct), staff (via finance)
```

The Groups service is also the **source of group facts** for RBAC, ABAC and the decision point
(`/internal/v1/facts/groups`), so a subject's groups are computed once per decision.

## ABAC — attribute-based access control

A **policy** targets resource types and actions, has an optional condition and a list of **rules**. Each rule has an
effect (`permit`/`deny`), a condition and optional **obligations** (instructions for the enforcement point). Rule
effects combine with the policy's algorithm; policies combine with the tenant algorithm (`PUT /v1/abac/settings`).

```json
POST /v1/abac/policies
{
  "name": "documents_by_department",
  "resourceTypes": ["document"], "actions": ["read", "write"],
  "rules": [
    { "id": "same_department", "effect": "permit", "condition": "subject.department == resource.department" },
    { "id": "office_hours_for_secret", "effect": "deny",
      "condition": "resource.classification == 'secret' && (hour(now(), 'Europe/Berlin') < 8 || hour(now(), 'Europe/Berlin') >= 18)" },
    { "id": "external_watermark", "effect": "permit",
      "condition": "!ipInRange(context.ip, '10.0.0.0/8')",
      "obligations": [ { "id": "watermark", "arguments": { "text": "Confidential" } } ] }
  ]
}
```

### NAEL — Nexid Authorization Expression Language

CEL-like, side-effect free, bounded (8 KB source, 100 000 steps, regex with a non-backtracking engine and 50 ms
timeout).

| Variables | `subject`, `resource`, `action`, `context`, `env` |
|---|---|
| Subject | request properties + stored attributes (`PUT /v1/abac/attributes/user:alice`) + `subject.groups`, `subject.roles` (fetched only when referenced) |
| Operators | `== != < <= > >= && \|\| ! in + - * / % ?:`, member access, indexing, list literals |
| Functions | `has coalesce size contains containsAny containsAll startsWith endsWith matches lower upper trim split string number now timestamp duration hour dayOfWeek date ipInRange min max` |

**Errors are not false.** Reading a missing attribute is an error; a rule that errors yields **Indeterminate**, which
the decision point turns into a deny — never a silent permit. `&&`/`||` absorb an error when the other side already
decides (`false && x` is false). Use `has(resource.classification)` or `coalesce(...)` for optional attributes.

Tools: `POST /v1/abac/policies/validate` (compile only), `POST /v1/abac/policies/test` (evaluate a request with a
trace, optionally against an unsaved policy), `GET /v1/abac/attributes/definitions` (catalogue, where each attribute
is used, and attributes used but not declared).

## ReBAC — relationship-based access control (Zanzibar)

### Schema

```
definition user {}

definition group {
    relation member: user | group#member
}

definition folder {
    relation parent: folder
    relation viewer: user | group#member | user:*
    permission view = viewer + parent->view
}

definition document {
    relation parent: folder
    relation owner: user
    relation editor: user | group#member
    relation viewer: user | group#member
    relation banned: user
    permission edit = owner + editor
    permission view = (viewer + edit + parent->view) - banned
}
```

Operators: `+` union, `&` intersection, `-` exclusion, `->` arrow (follow a relation, then evaluate a permission on
its targets), `nil`. Precedence (tightest first): `->`, `&`, `+`, `-`. `user:*` allows a public wildcard.
`PUT /v1/rebac/schema` writes a new version; it is refused (409 `schema_incompatible`) if live relationships would no
longer fit — `POST /v1/rebac/schema/validate` lists them first.

### Relationships

```json
POST /v1/rebac/tuples
{ "writes": [
    { "operation": "touch",  "tuple": "document:q3#parent@folder:finance" },
    { "operation": "create", "tuple": "folder:finance#viewer@group:finance#member" },
    { "operation": "touch",  "tuple": "document:q3#viewer@user:carol", "expiresAt": "2026-12-31T00:00:00Z" },
    { "operation": "delete", "tuple": "document:q3#banned@user:dave" } ],
  "preconditions": [ { "operation": "must_exist", "filter": { "objectType": "folder", "objectId": "finance" } } ] }
→ { "revision": 128 }
```

Up to 1 000 writes per call, atomically; `create` fails if the relationship exists, `touch` upserts, `delete` is
idempotent. `POST /v1/rebac/tuples/delete` deletes by filter. `GET /v1/rebac/tuples?objectType=document&objectId=q3`
reads (optionally `atRevision=`); `GET /v1/rebac/tuples/changes?after=128` is the watch feed (a revision is never
split across pages).

![ReBAC check · evaluation tree](../diagrams/svg/authz-rebac-check.svg)

### Queries

| | |
|---|---|
| `POST /v1/rebac/check` | `{"resource":"document:q3","permission":"view","subject":"user:bob","consistency":{"mode":"at_least_as_fresh","atLeastRevision":128},"explain":true}` → `allowed`, `path`, `trace` |
| `POST /v1/rebac/expand` | the userset tree of `resource#permission` |
| `POST /v1/rebac/lookup-resources` | documents bob can view (`cursor`/`truncated` paging; up to 5 000 candidates scanned per call) |
| `POST /v1/rebac/lookup-subjects` | users who can view a document (`user:*` appears when public) |

Contextual tuples (`contextualTuples` on check, or `context.tuples` through the decision point) add relationships for
one request only. Checks are bounded (depth 50, 10 000 lookups) and cycle-safe; a check that cannot be decided within
the bounds is Indeterminate (409 `check_limit` on the native API). Through the decision point the action name is the
permission and the resource type/id the object; a type or permission absent from the schema is NotApplicable.

## Integration with Nexid identity and the client SDK

![Authorization · trust boundaries](../diagrams/svg/authz-trust-boundaries.svg)

### Tokens and tenants

Nexid Authorization trusts access tokens issued by Nexid (OIDC/OAuth service):

1. The OAuth 2.0 service registers the scopes `authz.check`, `authz.read` and `authz.admin` at start-up with the
   resource **`nexid-authz`**, so any access token granted one of them carries that audience.
2. Allow a client to request them: **Administration → Applications → (application) → OpenID Connect / OAuth 2.0 →
   Authorization APIs**, or `PUT /api/admin/apps/{appId}/oauth` with `"authorizationScopes": ["authz.check"]`.
   Clients get none of these scopes unless an administrator grants them.
3. Every authorization service has `Authz:Authentication:Authority` = Nexid's public origin (set by the AppHost,
   Compose and the Swarm stack). Tokens carry `tenant_id` (the organisation); every read and write is confined to it.

| Caller | Grant | Scope |
|---|---|---|
| Application backend (PEP) | client credentials | `authz.check` |
| Admin console / CI | authorization code / client credentials | `authz.admin` or `authz.read` |
| Authz services among themselves | internal HS256 token (`Authz:Internal:SigningKey`) | — |

Subjects are `user:{sub}` for user tokens and `client:{client_id}` for client-credentials tokens — the same strings
used in role assignments, group members and ReBAC tuples.

### Keeping groups in step with the directory

Push the directory's groups and memberships with `POST /v1/groups/sync` (`"source":"nexid"`, `"prune":true` for a
full sync), e.g. from a scheduled job using a client with `authz.admin`. Alternatively enable
`Authz:Groups:TrustClaimedGroups` so the `groups` claim forwarded as `subject.properties.groups` counts as membership.

### Client SDK — `Nexid.Authz.Client`

```csharp
// Program.cs
builder.Services.AddNexidAuthz(builder.Configuration);
// appsettings.json
// "NexidAuthz": { "BaseAddress": "https://id.example.com", "TokenEndpoint": "https://id.example.com/connect/token",
//                 "ClientId": "billing-api", "ClientSecret": "…", "DecisionCacheDuration": "00:00:02" }

// Minimal APIs: the route value "id" is the resource id
app.MapGet("/documents/{id}", (string id) => …).RequireAuthorization().RequireAccess("read", "document");
app.MapDelete("/documents/{id}", (string id) => …).RequireAccess("delete", "document");

// MVC / policies
builder.Services.AddAuthorization(o => o.AddPolicy("CanApprove", p => p.AddRequirements(new AccessRequirementAspNetCore("approve", "invoice"))));

// Imperative
if (!await authz.IsAllowedAsync(SubjectModel.User(userId), "export", new ResourceModel("report", reportId))) return Results.Forbid();

// Obligations returned with the decision
var obligations = HttpContext.GetAccessDecision()?.Context?.Obligations;
```

The client **fails closed**: network errors, timeouts and non-2xx answers yield `decision:false`. The subject is built
from the caller's token (`sub` → `user:`, client-credentials → `client:`, with `tenant_id` and `groups` as
properties). Pass `Options = new EvaluationOptionsModel(Consistency: ConsistencyModel.AtLeastAsFresh(revision))` after a
write to read your own write. `RequirePermission` and `RequireAccess` are in the namespace
`Nexid.Authz.Client.AspNetCore`; `IEntitlementsProvider` reads the caller's entitlements wherever the access profile
delivers them (token claims, the Redis entry or the entitlements API).

### Other languages

Any AuthZEN 1.0 client works against `/access/v1/evaluation(s)`; discovery is at
`/.well-known/authzen-configuration`. The [client examples](../../examples/README.md) call the decision point, the
entitlements API, ReBAC lookups and explain from Node.js (`fetch`), Java (`RestClient`, `java.net.http`) and Python
(`requests`), and show the same rules as the SDK: a client-credentials token with `authz.check`, `user:`/`client:`
subjects, fail closed, and obligations honoured or refused. A worked example
([`Nexid.Examples.AuthzConsole`](../../examples/dotnet/Nexid.Examples.AuthzConsole)) prints the decision matrix of
the seeded tenant.

## API reference

The complete reference with request and response schemas is generated from the source: [Authorization REST API](../reference/authorization-rest-api.md). Diagrams: [Authorization diagrams](../diagrams/authorization.md).

All management and check APIs are tenant-scoped: the tenant is the `tenant_id` claim of the Nexid token (or `X-Authz-Tenant` for internal calls and development mode). Errors are RFC 9457 problem details with a `code` (`not_found`, `conflict`, `version_conflict`, `precondition_failed`, `validation`, `insufficient_scope`, `tenant_required`, …). Writes return `{"revision": n}` (a consistency token) or the written resource.

| Scope | Grants |
|---|---|
| `authz.check` | AuthZEN evaluation and engine checks |
| `authz.read` | GET on management APIs, explain |
| `authz.admin` (or role `authz-admin`) | everything, including writes |

Internal APIs (`/internal/v1/**`) accept only service tokens and are not routed by the gateway. Each service also serves its OpenAPI document at `/openapi/v1.json` (inside the network).

### Decision point

| Method | Path | Description | Source |
|---|---|---|---|
| GET | `/.well-known/authzen-configuration` | PDP metadata (anonymous, not tenant-specific) | `Metadata/AuthZenConfigurationMetadata.cs` |
| POST | `/access/v1/evaluation` | Access evaluation | `AuthZen/EvaluationAuthZen.cs` |
| POST | `/access/v1/evaluations` | Access evaluations (batch) | `AuthZen/EvaluationsAuthZen.cs` |
| GET | `/v1/decision/bindings` | All bindings | `Management/Bindings/ListBindings.cs` |
| POST | `/v1/decision/bindings` | Bind engines to a resource type or action | `Management/Bindings/CreateBindings.cs` |
| GET | `/v1/decision/bindings/resolve` | The binding a request would use | `Management/Bindings/ResolveBindings.cs` |
| DELETE | `/v1/decision/bindings/{id}` | Delete a binding | `Management/Bindings/DeleteBindings.cs` |
| GET | `/v1/decision/bindings/{id}` | One binding | `Management/Bindings/GetBindings.cs` |
| PUT | `/v1/decision/bindings/{id}` | Replace a binding | `Management/Bindings/UpdateBindings.cs` |
| GET | `/v1/decision/changes` | Configuration changes after a revision | `Management/History/ChangesHistory.cs` |
| GET | `/v1/decision/decisions` | Decision log, newest first | `Management/Decisions/ListDecisions.cs` |
| GET | `/v1/decision/decisions/{id}` | One logged decision | `Management/Decisions/GetDecisions.cs` |
| GET | `/v1/decision/entitlements/me` | The caller's entitlements | `Entitlements/MineEntitlements.cs` |
| GET | `/v1/decision/entitlements/{subject}` | A subject's roles, groups, permissions and attributes | `Entitlements/GetEntitlements.cs` |
| POST | `/v1/decision/explain` | Explain a decision engine by engine | `Management/ExplainManagement.cs` |
| GET | `/v1/decision/profile` | The tenant's access-control profile | `Management/Profile/GetProfile.cs` |
| PUT | `/v1/decision/profile` | Enabled models and entitlement delivery (api, token, cache) | `Management/Profile/UpdateProfile.cs` |
| GET | `/v1/decision/revision` | Current revision | `Management/History/RevisionHistory.cs` |
| GET | `/v1/decision/settings` | Decision settings | `Management/Settings/GetSettings.cs` |
| PUT | `/v1/decision/settings` | Default engines, algorithm, log and cache | `Management/Settings/UpdateSettings.cs` |
| GET | `/internal/v1/profile` | Enabled models for the engines | `Internal/ProfileInternal.cs` |
| PUT | `/internal/v1/profile` | Replace the access profile from the Nexid console | `Internal/UpdateProfileInternal.cs` |
| GET | `/internal/v1/profile/details` | The full access profile, for the Nexid console | `Internal/ProfileDetailsInternal.cs` |
| POST | `/internal/v1/token-entitlements` | Claims for a token Nexid is issuing | `Internal/TokenEntitlementsInternal.cs` |

### RBAC

| Method | Path | Description | Source |
|---|---|---|---|
| GET | `/v1/rbac/assignments` | List role assignments by subject, role or covering scope | `Management/Assignments/ListAssignments.cs` |
| POST | `/v1/rbac/assignments` | Assign a role to a user, client or group at a scope | `Management/Assignments/CreateAssignments.cs` |
| DELETE | `/v1/rbac/assignments/{id}` | Revoke a role assignment | `Management/Assignments/DeleteAssignments.cs` |
| GET | `/v1/rbac/changes` | Configuration changes after a revision | `Management/History/ChangesHistory.cs` |
| POST | `/v1/rbac/check` | Evaluate a request with RBAC only (set explain for a trace) | `Check/EvaluateCheck.cs` |
| GET | `/v1/rbac/revision` | Current revision | `Management/History/RevisionHistory.cs` |
| GET | `/v1/rbac/roles` | List roles, optionally those granting a permission | `Management/Roles/ListRoles.cs` |
| POST | `/v1/rbac/roles` | Create a role | `Management/Roles/CreateRoles.cs` |
| DELETE | `/v1/rbac/roles/{name}` | Delete a role (force=true also revokes its assignments) | `Management/Roles/DeleteRoles.cs` |
| GET | `/v1/rbac/roles/{name}` | Get a role | `Management/Roles/GetRoles.cs` |
| PUT | `/v1/rbac/roles/{name}` | Replace a role's permissions, inheritance and description | `Management/Roles/UpdateRoles.cs` |
| GET | `/v1/rbac/sod` | List separation-of-duty constraints | `Management/Sod/ListSod.cs` |
| POST | `/v1/rbac/sod` | Create a separation-of-duty constraint | `Management/Sod/CreateSod.cs` |
| GET | `/v1/rbac/sod/violations` | Assignments that break a separation-of-duty constraint | `Management/Sod/ViolationsSod.cs` |
| DELETE | `/v1/rbac/sod/{id}` | Delete a separation-of-duty constraint | `Management/Sod/DeleteSod.cs` |
| GET | `/v1/rbac/subjects/{subject}/access` | Roles and permissions of a subject at a scope | `Management/Subjects/AccessSubjects.cs` |
| POST | `/internal/v1/check` | Engine check for the decision point | `Internal/CheckInternal.cs` |
| POST | `/internal/v1/check/batch` | Engine batch check for the decision point | `Internal/BatchCheckInternal.cs` |
| POST | `/internal/v1/entitlements` | Roles and permissions of a subject for tokens and caches | `Internal/EntitlementsInternal.cs` |
| POST | `/internal/v1/facts/roles` | Roles of a subject and its groups | `Internal/RolesOfInternal.cs` |

### Groups

| Method | Path | Description | Source |
|---|---|---|---|
| GET | `/v1/groups` | List groups | `Management/Groups/ListGroups.cs` |
| POST | `/v1/groups` | Create a static or dynamic group | `Management/Groups/CreateGroups.cs` |
| GET | `/v1/groups/changes` | Configuration changes after a revision | `Management/History/ChangesHistory.cs` |
| POST | `/v1/groups/check` | Evaluate a request with group grants only | `Check/EvaluateCheck.cs` |
| GET | `/v1/groups/grants` | List grants by group or matching permission | `Management/Grants/ListGrants.cs` |
| DELETE | `/v1/groups/grants/{id}` | Delete a grant | `Management/Grants/DeleteGrants.cs` |
| GET | `/v1/groups/revision` | Current revision | `Management/History/RevisionHistory.cs` |
| GET | `/v1/groups/subjects/{subject}/groups` | Groups of a subject with membership paths | `Management/Subjects/GroupsSubjects.cs` |
| POST | `/v1/groups/sync` | Upsert groups and replace members from an identity source | `Management/Sync/RunSync.cs` |
| DELETE | `/v1/groups/{name}` | Delete a group with its memberships and grants | `Management/Groups/DeleteGroups.cs` |
| GET | `/v1/groups/{name}` | Get a group | `Management/Groups/GetGroups.cs` |
| PUT | `/v1/groups/{name}` | Update a group's display name, description or rule | `Management/Groups/UpdateGroups.cs` |
| POST | `/v1/groups/{name}/grants` | Permit or deny the group an action at a scope | `Management/Grants/CreateGrants.cs` |
| GET | `/v1/groups/{name}/members` | List direct or transitive members | `Management/Members/ListMembers.cs` |
| POST | `/v1/groups/{name}/members` | Add a member (user, client or nested group) | `Management/Members/AddMembers.cs` |
| PUT | `/v1/groups/{name}/members` | Replace the direct members | `Management/Members/ReplaceMembers.cs` |
| DELETE | `/v1/groups/{name}/members/{member}` | Remove a member | `Management/Members/RemoveMembers.cs` |
| POST | `/internal/v1/check` | Engine check for the decision point | `Internal/CheckInternal.cs` |
| POST | `/internal/v1/check/batch` | Engine batch check | `Internal/BatchCheckInternal.cs` |
| POST | `/internal/v1/entitlements` | Groups and grant permissions of a subject for tokens and caches | `Internal/EntitlementsInternal.cs` |
| POST | `/internal/v1/facts/groups` | Groups of a subject | `Internal/GroupsOfInternal.cs` |

### ABAC

| Method | Path | Description | Source |
|---|---|---|---|
| GET | `/v1/abac/attributes` | List stored attribute records by key prefix | `Management/Attributes/ListAttributes.cs` |
| GET | `/v1/abac/attributes/definitions` | Attribute catalogue with usage | `Management/AttributeDefinitions/ListAttributeDefinitions.cs` |
| POST | `/v1/abac/attributes/definitions` | Document an attribute | `Management/AttributeDefinitions/CreateAttributeDefinitions.cs` |
| DELETE | `/v1/abac/attributes/definitions/{id}` | Remove an attribute definition | `Management/AttributeDefinitions/DeleteAttributeDefinitions.cs` |
| DELETE | `/v1/abac/attributes/{key}` | Delete stored attributes | `Management/Attributes/DeleteAttributes.cs` |
| GET | `/v1/abac/attributes/{key}` | Get stored attributes | `Management/Attributes/GetAttributes.cs` |
| PUT | `/v1/abac/attributes/{key}` | Store attributes of a subject or resource | `Management/Attributes/PutAttributes.cs` |
| GET | `/v1/abac/changes` | Configuration changes after a revision | `Management/History/ChangesHistory.cs` |
| POST | `/v1/abac/check` | Evaluate a request with ABAC policies only | `Check/EvaluateCheck.cs` |
| GET | `/v1/abac/policies` | List policies in evaluation order | `Management/Policies/ListPolicies.cs` |
| POST | `/v1/abac/policies` | Create a policy | `Management/Policies/CreatePolicies.cs` |
| POST | `/v1/abac/policies/test` | Evaluate a request with a trace, optionally with an unsaved policy | `Management/Policies/TestPolicies.cs` |
| POST | `/v1/abac/policies/validate` | Compile a policy without saving it | `Management/Policies/ValidatePolicies.cs` |
| DELETE | `/v1/abac/policies/{name}` | Delete a policy | `Management/Policies/DeletePolicies.cs` |
| GET | `/v1/abac/policies/{name}` | Get a policy | `Management/Policies/GetPolicies.cs` |
| PUT | `/v1/abac/policies/{name}` | Replace a policy | `Management/Policies/UpdatePolicies.cs` |
| GET | `/v1/abac/revision` | Current revision | `Management/History/RevisionHistory.cs` |
| GET | `/v1/abac/settings` | Get the policy combining algorithm | `Management/Settings/GetSettings.cs` |
| PUT | `/v1/abac/settings` | Set the policy combining algorithm | `Management/Settings/UpdateSettings.cs` |
| POST | `/internal/v1/check` | Engine check for the decision point | `Internal/CheckInternal.cs` |
| POST | `/internal/v1/check/batch` | Engine batch check | `Internal/BatchCheckInternal.cs` |
| POST | `/internal/v1/entitlements` | Selected stored attributes of a subject for tokens and caches | `Internal/EntitlementsInternal.cs` |

### ReBAC

| Method | Path | Description | Source |
|---|---|---|---|
| GET | `/v1/rebac/changes` | Configuration changes after a revision | `Management/History/ChangesHistory.cs` |
| POST | `/v1/rebac/check` | Is the subject in resource#permission | `Check/Check.cs` |
| POST | `/v1/rebac/evaluate` | AuthZEN-shaped evaluation with ReBAC only | `Check/EvaluateCheck.cs` |
| POST | `/v1/rebac/expand` | Who is in resource#permission (one level) | `Check/ExpandCheck.cs` |
| POST | `/v1/rebac/lookup-resources` | Resources of a type the subject has the permission on | `Check/LookupResourcesCheck.cs` |
| POST | `/v1/rebac/lookup-subjects` | Subjects of a type that have the permission on a resource | `Check/LookupSubjectsCheck.cs` |
| GET | `/v1/rebac/revision` | Current revision | `Management/History/RevisionHistory.cs` |
| GET | `/v1/rebac/schema` | The schema in force | `Management/Schema/GetSchema.cs` |
| PUT | `/v1/rebac/schema` | Write a new schema version | `Management/Schema/WriteSchema.cs` |
| POST | `/v1/rebac/schema/validate` | Check a schema and the relationships it would invalidate | `Management/Schema/ValidateSchema.cs` |
| GET | `/v1/rebac/schema/versions` | Schema versions | `Management/Schema/VersionsSchema.cs` |
| GET | `/v1/rebac/schema/versions/{version}` | One schema version | `Management/Schema/VersionSchema.cs` |
| GET | `/v1/rebac/tuples` | Read relationships (optionally at a revision) | `Management/Tuples/ReadTuples.cs` |
| POST | `/v1/rebac/tuples` | Write and delete relationships atomically | `Management/Tuples/WriteTuples.cs` |
| GET | `/v1/rebac/tuples/changes` | Relationship changes after a revision (watch) | `Management/Tuples/ChangesTuples.cs` |
| POST | `/v1/rebac/tuples/delete` | Delete relationships matching a filter | `Management/Tuples/DeleteTuples.cs` |
| POST | `/internal/v1/check` | Engine check for the decision point | `Internal/CheckInternal.cs` |
| POST | `/internal/v1/check/batch` | Engine batch check | `Internal/BatchCheckInternal.cs` |

