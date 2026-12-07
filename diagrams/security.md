---
title: Security
summary: Threat model with trust boundaries, STRIDE analysis (including the authorization services), key hierarchy and security requirements traceability.
kind: diagram
order: 7
---

# Security diagrams

## Threat model

![Threat model · trust boundaries and STRIDE](svg/threat-model.svg)

## STRIDE per component

| Component | S | T | R | I | D | E |
|---|---|---|---|---|---|---|
| gateway | session cookie + CSRF, context token minted only here | — | audit IP and user agent | security headers | rate limits per route | `/internal` blocked, tenant from session |
| password | lockout, breached-password check | PBKDF2 hashes | login audit | constant-time verify | lockout per user | — |
| oidc / oauth | PKCE, client authentication | signed and encrypted tokens | token audit | short-lived access tokens | — | scopes and policy decision |
| saml / wsfed | signed AuthnRequests, Issuer and ACS check | XML-DSig, replay cache | participation log | encrypted assertions | — | policy decision |
| ldapserver | secure bind required | read-only directory | bind audit | per-application subtree | max connections, size limit | service accounts per application |
| radius | per-NAS secret, Message-Authenticator | authenticator check | auth audit | PAP inside RADIUS secret | concurrency cap, duplicate cache | NAS bound to one application |
| audit | — | hash chain per tenant | append-only | role-based read | — | Auditor read-only |
| authz-decision | Nexid tokens (aud `nexid-authz`), service tokens inside | revisioned writes, change log | decision log, change log | entitlements only as the profile allows; explain needs `authz.read` | rate limit `check`, bounded log queue | scopes `authz.check` / `read` / `admin`; fail closed |
| authz engines | same | schema and tuple validation | change log per model | tenant query filters, model gate | check limits (ReBAC depth 50, 10 000 lookups; NAEL step and regex budgets) | `/internal` only with the authorization service key |

## Authorization trust boundaries

![Authorization · trust boundaries](svg/authz-trust-boundaries.svg)

## Key hierarchy

![Key and token hierarchy](svg/key-hierarchy.svg)

## Security requirements traceability

```mermaid
requirementDiagram
    requirement mfa_enforcement {
        id: "SEC-1"
        text: "Applications can require a second factor for all or selected users"
        risk: high
        verifymethod: test
    }
    requirement tenant_isolation {
        id: "SEC-2"
        text: "No request can read or change another tenant's data"
        risk: high
        verifymethod: test
    }
    requirement tamper_evident_audit {
        id: "SEC-3"
        text: "Changes to the audit history are detectable"
        risk: medium
        verifymethod: demonstration
    }
    requirement internal_api_isolation {
        id: "SEC-4"
        text: "Service-to-service routes are unreachable from outside"
        risk: high
        verifymethod: inspection
    }
    element pdp {
        type: component
        docref: "appregistry PolicyDecisionPoint"
    }
    element tenant_filter {
        type: component
        docref: "ServiceDbContext global query filter"
    }
    element hash_chain {
        type: component
        docref: "audit hash chain and verify endpoint"
    }
    element path_guard {
        type: component
        docref: "NGINX internal block and InternalPathGuardMiddleware"
    }
    pdp - satisfies -> mfa_enforcement
    tenant_filter - satisfies -> tenant_isolation
    hash_chain - satisfies -> tamper_evident_audit
    path_guard - satisfies -> internal_api_isolation
```
