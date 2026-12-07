---
title: Engineering
summary: Capability map, recommended branching and release flow, and the RADIUS packet layout.
kind: diagram
order: 8
---

# Engineering diagrams

## Capability map

```mermaid
mindmap
  root((Nexid))
    Single sign-on
      OpenID Connect
      OAuth 2.0
        client credentials
        device flow
      SAML 2.0 IdP and SP
      WS-Federation
    Authentication
      Password policy and HIBP
      Authenticator app
      Passkeys
      Social and enterprise IdPs
      LDAP and Active Directory
      Kerberos
    Legacy and network
      LDAPv3 directory
      RADIUS with MFA
    Lifecycle
      SCIM 2.0
      LDAP synchronisation
      Just-in-time accounts
    Governance
      Access requests
      Access reviews
      Compliance reports
    Compliance
      Hash-chained audit
      SIEM webhooks
      LGPD requests
    Platform
      Multi-tenant
      Child tenants
      Plans and licences
```

## Branching and release flow

This is the recommended workflow: trunk-based development with short-lived feature branches, a release branch for each minor version, and patch releases cherry-picked from `main`.

```mermaid
gitGraph
    commit id: "init"
    branch feature/saml-slo
    commit id: "SLO chain"
    commit id: "tests"
    checkout main
    merge feature/saml-slo
    commit id: "baseline migrations"
    branch release/1.0
    commit id: "1.0.0" tag: "v1.0.0"
    checkout main
    branch feature/radius-eap
    commit id: "spike"
    checkout main
    commit id: "fix: lockout" type: HIGHLIGHT
    checkout release/1.0
    cherry-pick id: "fix: lockout"
    commit id: "1.0.1" tag: "v1.0.1"
    checkout main
    merge feature/radius-eap
    branch release/1.1
    commit id: "1.1.0" tag: "v1.1.0"
```

## RADIUS packet layout

The layout from RFC 2865, as parsed by the `radius` service.

```mermaid
packet-beta
  0-7: "Code"
  8-15: "Identifier"
  16-31: "Length"
  32-159: "Request / Response Authenticator (16 bytes)"
  160-167: "Attr Type"
  168-175: "Attr Length"
  176-255: "Attribute value … (repeated; Message-Authenticator = type 80)"
```
