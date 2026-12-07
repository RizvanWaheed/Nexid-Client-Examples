---
title: Configuring authorization
summary: Run the authorization services, connect them to Nexid, choose access-control models and entitlement delivery per organisation.
category: Server
order: 10
---

# Configuring authorization

Nexid ships five authorization microservices in `src/Services/Authz.*`: a decision point (`authz-decision`) and one service
per access-control model (`authz-rbac`, `authz-groups`, `authz-abac`, `authz-rebac`). They run next to the identity
services, share the database (schemas `authz_*`) and Redis, accept Nexid access tokens, and are reached through the gateway.
This guide covers the server side; the [Authorization Guide](../../books/authorization.md) describes the models and APIs.

![Containers](../../diagrams/svg/c4-container.svg)

## Running them

You deploy only the models you use. `authz-decision` is needed by every model. `authz-rbac`, `authz-groups`,
`authz-abac` and `authz-rebac` are independent of one another. You select them with `Nexid:Modules`, like every other
optional module. The name `authz` selects all five. See [Deploying only the modules you need](deployment-profiles.md).

| Deployment | Only some models | No authorization at all |
|---|---|---|
| Aspire | `--Nexid:Modules=…,authz-rbac` | leave every `authz-*` out of `Nexid:Modules`, or `--Nexid:Authorization=false` |
| Docker Compose | `COMPOSE_PROFILES=postgres,…,authz-rbac` | leave every `authz-*` profile out |
| Docker Swarm | `python3 scripts/select-modules.py …,authz-rbac` | leave every `authz-*` out of the list |
| Kubernetes (Helm) | `modules: [ …, authz-rbac ]` | leave every `authz-*` out of `modules` |
| Kubernetes (Kustomize) | `select-modules.py …,authz-rbac --kustomize <overlay>` | no `authz-*` component |

Without `authz-decision`, the identity services turn their bridge off by themselves (`Nexid:Authorization:Enabled` is
treated as `false`). Tokens then carry no entitlements, and **Settings → Access control** is hidden.

A tenant's **effective** models are the models it has enabled that are also deployed:

* The settings API refuses to enable a model that is not deployed.
* It warns about a model that is enabled but not deployed.
* The decision point never asks a model that is missing.

**Groups are optional.** Without `authz-groups`, subjects have no groups and the other models evaluate direct
assignments only. This causes no error and no delay; each service logs a line at start-up. Without `authz-rbac`, subjects
have no roles.

Each service applies its own schema at start-up under a database lease, like the identity services. Health endpoints are
`/health/live` and `/health/ready`; OpenTelemetry service names are `authz-decision`, `authz-rbac`, ….

## Keys

Two keys are involved and they are **not** interchangeable:

| Key | Who holds it | Signs |
|---|---|---|
| `nexid_internal_key` → `Nexid:Internal:SigningKey` | identity services | Nexid service tokens and the gateway context token |
| `nexid_authz_internal_key` → `Authz:Internal:SigningKey` | the five authorization services, plus `oauth` and `tenant` | authorization service tokens: engines ↔ decision, token entitlements, access profile |

```bash
openssl rand -base64 48 | docker secret create nexid_authz_internal_key -
```

The Swarm entrypoint exports the secret file (`AUTHZ_INTERNAL_KEY_FILE`) as `Authz__Internal__SigningKey`. In Development both
sides fall back to the same development key. Outside Development, `oauth` and `tenant` without the key simply do not
connect to the authorization services (no `authz_*` claims, no **Access control** tab data); the authorization services
refuse to start without it.

## Tokens

The authorization services accept Nexid access tokens with the audience `nexid-authz`:

| Setting | Value |
|---|---|
| `Authz:Authentication:Authority` | Nexid's public origin (`Nexid:PublicOrigin`) |
| `Authz:Authentication:BackchannelAddress` | `http://gateway:8080` in containers: discovery and JWKS are fetched there while tokens are still validated against the public issuer |
| `Authz:Authentication:DevelopmentMode` | Development only: no token, tenant from `X-Authz-Tenant` (`--Nexid:AuthzDevelopmentAuthentication=true` in Aspire, `AUTHZ_DEV_AUTH=true` in Compose) |

The OAuth service registers the scopes `authz.check`, `authz.read`, `authz.admin` with the resource `nexid-authz` at
start-up, and `authz.entitlements` (no audience). Clients get them only when an administrator ticks them under
**Applications → (application) → OpenID Connect / OAuth 2.0 → Authorization APIs**.

## Access profile per organisation

**Settings → Access control** in the admin console (or `PUT /api/admin/tenant/authorization`, which forwards to the
decision point) sets, for the organisation:

* the **models** in use — disabled models are never asked for decisions and their APIs answer `403 model_disabled`;
* the **delivery** of entitlements after authentication — `token` (claims), `cache` (Redis entry named by `authz_ctx`)
  or `api` (separate call, the default);
* the **content** — roles, groups, permissions, named attributes — and token options (every token or only clients
  asking for `authz.entitlements`, ID token, size limit, cache lifetime).

![Entitlement delivery](../../diagrams/svg/authz-entitlement-delivery.svg)

The engines read the profile from the decision point and cache it for 30 seconds (15 minutes of the last copy if the
decision point is unreachable, then `503 profile_unavailable`).

## Shared cache

| Key (instance prefix `nexid-authz:`) | Written by | Lifetime |
|---|---|---|
| `rev:{tenant}:{model}` | every model service after each committed write | 30 days |
| `ent:{tenant}:{subject}` | the decision point (cache delivery, overage, API reads) | the profile's `cacheSeconds` |
| `authz:dec:{tenant}:…` | the decision point's decision cache (when `cacheSeconds` in decision settings > 0) | up to 300 s |

The keys live in the shared cache configured by the `Cache` section: Redis OSS, Valkey or Memcached, self-hosted or managed
on AWS, Azure, Google Cloud or Oracle Cloud (see [Configuring caching](caching.md)). Losing the cache loses nothing
durable: entitlements are recomputed and revisions republished on the next write. Applications reading the cache directly
need read access to it (`NexidAuthz:Cache`, the same settings); otherwise they use the API.

## Token endpoint budget

`Nexid:Authorization:TimeoutMilliseconds` (1 500) bounds the call the token endpoint makes to the decision point. On
timeout or error the token is issued with `authz_mode=api` and no entitlements — sign-in never fails because of
authorization, and a missing claim grants nothing.

## Reference

* [All configuration](../../reference/all-configuration.md): `Authz:*`, `Nexid:Authorization:*`, `ConnectionStrings:Authz`.
* [Authorization REST API](../../reference/authorization-rest-api.md).
* [Runbooks](../operations/runbooks.md#authorization-services).
