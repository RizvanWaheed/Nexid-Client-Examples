---
title: Behaviour
summary: Sequence diagrams of the main protocol flows and state machines of the main entities.
kind: diagram
order: 6
---

# Behaviour diagrams

## Sequence: OpenID Connect authorization code with PKCE

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client app
    box rgb(255,244,229) Edge
        participant G as gateway + SPA
    end
    box rgb(241,234,251) Protocol
        participant O as oidc
        participant T as oauth
    end
    box rgb(231,241,250) Core
        participant S as session
        participant A as appregistry
    end
    participant P as password
    C->>U: redirect to /connect/authorize (code_challenge S256, state, nonce)
    U->>G: GET /connect/authorize
    G->>O: forward (no session)
    O-->>U: 302 /login?returnUrl=…
    U->>G: POST /api/auth/password/verify
    G->>P: verify (policy, lockout, HIBP)
    P-->>G: factor assertion (pwd)
    G->>S: POST /api/session/establish
    S-->>U: Set-Cookie nexid_session
    U->>G: GET /connect/authorize (with cookie)
    G->>O: forward + context token
    O->>A: decide(app, user, amr)
    A-->>O: Allow + claims, roles
    O-->>U: 302 redirect_uri?code=…&state=…
    U->>C: code
    C->>T: POST /connect/token (code, code_verifier, client auth)
    T->>T: verify PKCE, redeem code once
    T-->>C: id_token, access_token, refresh_token
```

## Sequence: SAML SP-initiated single sign-on

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant SP as Service provider
    participant SA as saml
    participant S as session
    participant A as appregistry
    participant D as directory
    SP->>U: AuthnRequest (HTTP-Redirect, signed if required)
    U->>SA: GET /saml/{tenant}/sso?SAMLRequest=…
    SA->>SA: find SP by Issuer, check ACS URL and signature
    alt no session
        SA-->>U: 302 login (pending request protected)
        U->>S: sign in, session cookie
        U->>SA: resume SSO
    end
    SA->>A: decide(app, user, amr)
    A-->>SA: Allow
    SA->>D: claims data (attributes, groups)
    SA->>SA: build assertion, sign (and encrypt) with tenant key
    SA->>SA: record SamlParticipation (for Single Logout)
    SA-->>U: auto-POST form to ACS
    U->>SP: SAMLResponse + RelayState
```

## Sequence: RADIUS with Access-Challenge MFA

```mermaid
sequenceDiagram
    autonumber
    participant N as NAS (VPN)
    participant R as radius
    participant P as password
    participant A as appregistry
    participant X as Redis
    participant T as totp
    N->>R: Access-Request (User-Name, User-Password, Message-Authenticator)
    R->>R: NAS lookup by source IP, verify authenticator
    R->>P: verify password
    P-->>R: ok
    R->>A: decide(app, user, amr=pwd)
    A-->>R: MfaRequired
    R->>X: store challenge state (2 min)
    R-->>N: Access-Challenge (State, Reply-Message)
    N->>R: Access-Request (State, User-Password = 6-digit code)
    R->>X: load and delete state
    R->>T: verify code
    T-->>R: ok
    R-->>N: Access-Accept (Filter-Id = roles)
```

## State machine: user lifecycle

```mermaid
stateDiagram-v2
    direction LR
    [*] --> PendingVerification: self-registration
    [*] --> Active: admin, JIT, LDAP, SCIM
    PendingVerification --> Active: e-mail confirmed
    Active --> Suspended: suspend
    Suspended --> Active: reactivate
    Active --> Deprovisioned: deprovision / missing in LDAP / SCIM delete
    Suspended --> Deprovisioned: deprovision
    Deprovisioned --> [*]: DSAR erasure (row kept, Pseudonymized = true)
```

## State machine: browser session

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Pending: first factor verified (PendingLogin)
    Pending --> Active: established (no second factor needed)
    Pending --> Active: second factor verified (amr += mfa)
    Pending --> [*]: abandoned (pending expiry)
    Active --> Active: request (LastSeenAt refreshed)
    Active --> SteppedUp: step-up for an application
    SteppedUp --> Active
    Active --> Expired: idle timeout or absolute lifetime
    Active --> Revoked: sign-out, admin revoke, suspension, password change
    Expired --> [*]
    Revoked --> [*]
```

## State machine: access request

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Pending
    Pending --> Approved: approver accepts
    Pending --> Rejected: approver declines
    Pending --> Cancelled: requester cancels or user deprovisioned
    Approved --> [*]: entitlement granted (optional expiry)
    Rejected --> [*]
    Cancelled --> [*]
    note right of Pending: Expired exists in AccessRequestStatus,\nbut nothing sets it yet
```

## State machine: data-subject request (LGPD)

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Received: self-service or recorded by admin
    Received --> InProgress: start
    InProgress --> Completed: export delivered / erasure done
    InProgress --> Rejected: reject with reason
    Received --> Rejected
    Completed --> [*]
    Rejected --> [*]
    note right of Received: due 15 days after receipt
```

## State machine: SIEM webhook delivery

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Pending: audit event matches subscription prefixes
    Pending --> Succeeded: 2xx
    Pending --> Pending: error, retry after 10 s × 2^(n-1), max 1 h
    Pending --> Failed: 12 attempts, or subscription disabled
    Failed --> Pending: admin retry
    Succeeded --> [*]: purged after WebhookDeliveryDays
```

## State machine: access review item

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Pending: campaign opened
    Pending --> Keep: reviewer keeps
    Pending --> Revoke: reviewer revokes
    Keep --> [*]: campaign closed
    Revoke --> [*]: campaign closed, entitlement removed
    Pending --> [*]: campaign closed (revoked if revoke-undecided is on)
```
