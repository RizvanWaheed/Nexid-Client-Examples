---
title: Microservices
summary: Bounded contexts, generated service dependencies (identity and authorization), event topology and catalogue, gateway routing, saga and outbox.
kind: diagram
order: 2
---

# Microservice diagrams

## Bounded-context map

How the domain is cut into services, using Domain-Driven Design relationship patterns.

![Bounded-context map (DDD)](svg/context-map.svg)

## Synchronous dependencies *(generated)*

Who calls whom over `/internal/*`. Each edge is derived from the typed service clients (`IDirectoryClientClientContracts`, `IAppRegistryClientClientContracts` …) that a service's code uses. `directory` and `appregistry` are the hot spots, so they get the most replicas.

![Synchronous service dependencies](svg/service-dependencies.svg)

## Authorization service calls *(generated)*

Calls between the authorization services (`/internal/v1/*`, authorization service tokens) and from Nexid into them: the decision point asks the engines for checks and entitlements, RBAC and ABAC ask Groups (and ABAC asks RBAC) for subject facts, every engine reads the tenant's access profile from the decision point, and Nexid's `oauth` (token entitlements) and `tenant` (access profile in the console) call the decision point.

![Authorization service calls](svg/authz-dependencies.svg)

## Event catalogue *(generated)*

Every integration event, its publishers (P) and its consumers (C).

![Event catalogue matrix](svg/event-matrix.svg)

## Event topology *(generated)*

The same information as a flow: publishers, then `bus.events`, then consumers.

![Event topology](svg/event-topology.svg)

## Gateway routing map *(generated)*

Every public route prefix and the service that owns it, from `Gateway/Routing/ServiceRoutesRouting.cs`.

![Gateway routing map](svg/gateway-routes.svg)

## Transactional outbox

How an event is written atomically with the state change, and consumed exactly in commit order.

![Transactional outbox and commit-ordered consumption](svg/outbox-pattern.svg)

## Saga: tenant onboarding

Creating a tenant spans four services. The orchestrator compensates if any step fails.

![Tenant onboarding saga (orchestration)](svg/saga-onboarding.svg)

## Request through the platform

```mermaid
sequenceDiagram
    autonumber
    box rgb(255,244,229) Edge
        participant B as Browser
        participant N as NGINX
        participant G as gateway
    end
    box rgb(231,241,250) Identity core
        participant S as session
        participant D as directory
    end
    B->>N: GET /api/admin/users (cookie, CSRF header)
    N->>G: proxy, X-Forwarded-*, X-Nexid-Context cleared
    G->>S: POST /internal/sessions/introspect (cached 5 s)
    S-->>G: user, tenant, amr, admin role
    G->>G: mint context token (HS256, 2 min), rate limit, CSRF check
    G->>D: GET /api/admin/users + X-Nexid-Context
    D->>D: validate token, tenant query filter, role check
    D-->>G: 200 page of users
    G-->>B: 200 + security headers
```
