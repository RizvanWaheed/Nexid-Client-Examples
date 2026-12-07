---
title: Configuring Nexid for production
summary: Learn how to make Nexid ready for production.
category: Server
order: 2
---

# Configuring Nexid for production

A Nexid installation exposed to users and networks must be hardened. This guide lists what production needs and links to the guide for each item.

## Production checklist

| Area | Requirement | Guide |
|---|---|---|
| Mode | `ASPNETCORE_ENVIRONMENT=Production` on every service | [Configuring Nexid](configuration.md) |
| Public origin | `Nexid:PublicOrigin` is the HTTPS origin users see | [Hostname](hostname.md) |
| TLS | TLS 1.2+ at NGINX, LDAPS certificate from your CA | [TLS](tls.md) |
| Reverse proxy | `/internal/` blocked, forwarded headers set, `X-Nexid-Context` cleared | [Reverse proxy](reverse-proxy.md) |
| Token keys | Production signing certificate, the same on every `oidc` and `oauth` replica | [Keys and secrets](keys-and-secrets.md) |
| Internal key | 256-bit or larger random key in a Docker secret or Kubernetes secret | [Keys and secrets](keys-and-secrets.md) |
| Database | Dedicated account, TLS to the database, `Database:EnableRetryOnFailure`, point-in-time backups, optional read replica (`ConnectionStrings:NexidRead`) | [Database](database.md), [Backup](../high-availability/backup-restore.md) |
| Schema migrations | Baseline EF Core migrations created before the first upgrade | [Upgrading Guide](../../books/upgrading.md) |
| Sign-up | `Nexid:AllowPublicSignup=false` unless you run a public multi-tenant service | [All configuration](../../reference/all-configuration.md) |
| Bootstrap | Remove `Nexid:Bootstrap:AdminPassword` after the first start | [Docker Swarm](../getting-started/docker-swarm.md), [Kubernetes](../getting-started/kubernetes.md) |
| E-mail | SMTP relay configured, so invitations and password resets work | [All configuration](../../reference/all-configuration.md) |
| High availability | At least two replicas per service, three Swarm managers (or the chart's autoscalers and disruption budgets on Kubernetes), database standby (PostgreSQL streaming replica, Always On availability group, Data Guard or MySQL replica) | [Concepts](../high-availability/concepts.md) |
| Monitoring | Health checks, event-lag and dead-letter alerts, SIEM webhooks | [Observability](observability.md) |

> [!IMPORTANT]
> No service ships EF Core migrations yet. On an empty database each service creates its schema from the model. Create a baseline migration for every service before you deploy a version that changes a schema. The [Upgrading Guide](../../books/upgrading.md) describes the procedure.

## Threat model

The hardening items below come from this threat model. Each numbered flow crosses a trust boundary, and each row lists the STRIDE threats and their mitigations.

![Threat model · trust boundaries and STRIDE](../../diagrams/svg/threat-model.svg)

## Hardening checklist

- [ ] TLS 1.2+ only at NGINX. HSTS preload. OCSP stapling.
- [ ] `/internal/` returns 404 at NGINX.
- [ ] Only 443, 389/636 and 1812 are reachable from client networks. 8080 is reachable only from the LB subnet.
- [ ] Overlay network is encrypted. Swarm autolock is on, and the manager unlock key is in the vault.
- [ ] `Nexid:LdapServer:RequireSecureBind=true`. LDAPS certificate is from the corporate CA.
- [ ] Every RADIUS client requires Message-Authenticator, and every NAS has its own long shared secret.
- [ ] Production signing certificates are configured. Development certificates never run outside Development.
- [ ] The database role per environment has least privilege. Backups are encrypted.
- [ ] Containers run as the non-root `$APP_UID` with a read-only root filesystem where possible.
- [ ] SIEM receives `user.login.failed`, `admin.*`, `*.denied` and `scim.*` events.

## Next steps

* [Concepts for multi-node deployments](../high-availability/concepts.md)
* [Operational runbooks](../operations/runbooks.md)
