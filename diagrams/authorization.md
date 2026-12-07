---
title: Authorization
summary: Authorization microservices: models, service calls, Clean Architecture, decision pipeline and sequence, entitlement delivery and token issuance, ReBAC evaluation, trust boundaries, ERDs and deployment.
kind: diagram
order: 9
---

# Authorization diagrams

The authorization services in `src/Services/Authz.*` — one microservice per access-control model and an AuthZEN decision
point — are described in the [Authorization Guide](../books/authorization.md). Diagrams marked *(generated)* are derived
from the source code by `docs/tools/gen_diagrams.py`.

## Access-control models

What each service stores and what it can answer. Only the decision point is called by applications.

![Access-control models](svg/authz-access-models.svg)

## Containers

The authorization services within the Nexid container landscape (C4 level 2): reached through the gateway, issuing no
tokens of their own, sharing the database (schemas `authz_*`) and Redis.

![C4 container diagram](svg/c4-container.svg)

## Service calls *(generated)*

![Authorization service calls](svg/authz-dependencies.svg)

## Inside a service

![Authorization services · Clean Architecture](svg/authz-clean-architecture.svg)

## Decision pipeline

![Decision pipeline](svg/authz-decision-pipeline.svg)

## Decision sequence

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

## Combining engine effects

```mermaid
flowchart TD
  R[Request] --> B{Binding?<br/>type+action → type → action → default}
  B --> E[Ask bound engines in parallel]
  E --> C{Algorithm}
  C -->|deny_overrides| D1[Deny if any Deny · else Indeterminate · else Permit · else NotApplicable]
  C -->|permit_overrides| D2[Permit if any Permit · else Indeterminate · else Deny]
  C -->|first_applicable| D3[First effect that is not NotApplicable]
  C -->|unanimous| D4[Permit only if all permit]
  C -->|deny_unless_permit / permit_unless_deny| D5[Never NotApplicable]
  D1 & D2 & D3 & D4 & D5 --> F{Effect = Permit?}
  F -->|yes| A[decision: true + obligations]
  F -->|no| X[decision: false]
```

## Decision state (one request)

```mermaid
stateDiagram-v2
  [*] --> Resolving: binding at config revision
  Resolving --> Cached: cache hit (Permit/Deny)
  Resolving --> Facts: rbac/abac bound
  Resolving --> Asking
  Facts --> Asking
  Asking --> Combining: all engines answered or timed out (Indeterminate)
  Combining --> Permit
  Combining --> Deny: Deny · NotApplicable · Indeterminate
  Permit --> Logged: logging = all
  Deny --> Logged: logging = denies | all
  Cached --> [*]
  Permit --> [*]
  Logged --> [*]
  Deny --> [*]
```

## ReBAC check

![ReBAC check · evaluation tree](svg/authz-rebac-check.svg)

## Entitlement delivery per organisation

Each organisation's access profile chooses the models it uses and how entitlements reach applications: claims in the
token, a Redis entry named by the token, or a separate API call after authentication.

![Entitlement delivery per organisation](svg/authz-entitlement-delivery.svg)

## Token issuance with entitlements

![Token issuance with entitlements](svg/authz-token-issuance.svg)

## Trust boundaries

![Authorization · trust boundaries](svg/authz-trust-boundaries.svg)

## Data model *(generated)*

One schema per service; see [Database](database.md#authorization) for every ERD.

![Schema authz_decision](svg/erd-authz_decision.svg)

![Schema authz_rebac](svg/erd-authz_rebac.svg)

## Deployment

Two replicas of each authorization service, spread over the Swarm nodes; secrets include `nexid_authz_internal_key`.

![Deployment diagram · Docker Swarm](svg/deployment-swarm.svg)

![Key and token hierarchy](svg/key-hierarchy.svg)
