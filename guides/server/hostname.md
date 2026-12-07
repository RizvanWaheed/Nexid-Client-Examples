---
title: Configuring the hostname and tenant routing
summary: Learn how to configure the public origin and how requests are routed to tenants.
category: Server
order: 4
---

# Configuring the hostname and tenant routing

Nexid is multi-tenant. One installation serves many organisations (tenants), and each tenant is identified by a *slug* such as `acme`. This guide explains the public origin, the optional base domain, and the order in which a request is mapped to a tenant.

## Public origin

`Nexid:PublicOrigin` is the origin that browsers and applications use, for example `https://id.example.com`. Nexid uses it in five places:

* the `issuer` of OpenID Connect and OAuth 2.0 tokens and the discovery document
* SAML and WS-Federation entity IDs and endpoint URLs in metadata
* the SCIM base URL shown to administrators
* links in e-mails (invitations, password reset, confirmation)
* the expected origin of passkey ceremonies, together with `Nexid:WebAuthn:Origins`

> [!IMPORTANT]
> Changing the public origin changes the token issuer and every metadata URL. Applications and partners that pinned the old values stop working until they are updated. Choose the host name before you register applications.

Set the same value on every service.

## Tenant resolution

The gateway resolves the tenant of each request before it forwards the request to a service.

```mermaid
flowchart TD
    R[Request] --> S{Path is /api/admin, /api/account<br/>or /api/session/step-up?}
    S -->|yes| SES[Tenant of the session<br/>cannot be overridden by the request]
    SES --> ACT{Tenant admin sends X-Nexid-Act-As<br/>with a descendant tenant id?}
    ACT -->|yes| CHILD[Act on the child tenant]
    ACT -->|no| HOME[Home tenant]
    S -->|no| H{X-Tenant header?}
    H -->|yes| SLUG[Tenant by slug]
    H -->|no| Q{"?tenant= query parameter?"}
    Q -->|yes| SLUG
    Q -->|no| SUB{Host is a subdomain<br/>of Nexid:BaseDomain?}
    SUB -->|yes| SLUG
    SUB -->|no| OWN{Signed in?}
    OWN -->|yes| HOME2[Tenant of the session]
    OWN -->|no| NONE[No tenant: login page asks for the organisation]
```

Protocol endpoints carry the tenant in the path (`/saml/{tenant}/…`, `/wsfed/{tenant}`, `/scim/v2/{tenant}/…`). OpenID Connect and OAuth requests (`/connect/*`) are resolved from the `client_id`, which is unique across the installation.

## Subdomain routing

With `Nexid:BaseDomain=id.example.com`, a request to `acme.id.example.com` resolves the tenant `acme`.

**Procedure**

1. Create a wildcard DNS record, `*.id.example.com`, pointing to the load-balancer address.
2. Issue a certificate that covers both `id.example.com` and `*.id.example.com`.
3. Add both names to `server_name` in NGINX (the shipped `deploy/nginx.conf` already does).
4. Set `Nexid__BaseDomain=id.example.com` on every service.

> [!NOTE]
> Passkeys are bound to a relying-party ID. Set `Nexid:WebAuthn:RelyingPartyId` to the registrable parent domain, `example.com`, and list every origin in `Nexid:WebAuthn:Origins`. Passkeys then work on all tenant subdomains.

## Delegated administration

A tenant can have child tenants. Administrators of a parent tenant can manage a descendant by sending `X-Nexid-Act-As: {tenantId}` with admin API calls. The admin console does this when you pick a child tenant in the **Managing** selector at the top of the console, which then shows a banner saying you are administering a child tenant. The gateway checks that the target is a descendant of the administrator's home tenant. Changes are written to the child tenant, and the administrator's user is recorded as the actor.

## Additional resources

* [Using a reverse proxy](reverse-proxy.md)
* [Server Administration Guide: tenants](../../books/server-admin.md)
