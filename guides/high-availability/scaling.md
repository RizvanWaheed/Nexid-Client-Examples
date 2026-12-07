---
title: Scaling and capacity
summary: Learn which services sit on hot paths and how to size them.
category: High availability
order: 3
---

# Scaling and capacity

Most requests touch only a few services. Scale those first, and watch the database, which every service shares.

## Hot paths

```mermaid
flowchart LR
    REQ[Every browser request] --> GW[gateway] --> SES["session: introspect<br/>(5 s gateway cache)"]
    PROT[Every protocol hop:<br/>OIDC, SAML, WS-Fed, LDAP bind, RADIUS] --> AR["appregistry: decide"] --> DIR["directory: entitlements"]
    TOK[Token requests] --> OA["oauth"] --> PG[(PostgreSQL)]
    LDAP[LDAP searches] --> LS["ldapserver<br/>(directory view cache)"]
```

## Scaling guidance

| Hot path | Scale by | Signal |
|---|---|---|
| Cookie introspection (every request) | `session` replicas, gateway 5 s cache | p95 of `/internal/sessions/introspect` |
| Policy decisions (every protocol hop) | `appregistry` + `directory` replicas | p95 of `decide` |
| Token endpoint | `oauth` replicas | requests/s, DB CPU |
| LDAP searches | ldapserver nodes; raise `CacheSeconds` for large directories | connections, search latency |
| RADIUS | radius per node; `MaxConcurrency` | dropped datagrams (NAS retransmits) |
| Audit / webhooks | `audit` replicas (delivery locking is safe) | `WebhookDeliveries` backlog |
| Event lag | consumer workers per service | the gap between `bus.events` max `seq` and `consumer_offsets.last_seq` |
| Authorization decisions | `authz-decision` and the bound engines (stateless, any number of replicas); decision cache (`cacheSeconds`) for hot repeated questions | `authz.check.duration` p95, engine Indeterminate rate |
| ReBAC checks and lookups | `authz-rebac` replicas; `AuthzRead` read replica | `authz.check.duration{engine=rebac}`, DB CPU |
| Token entitlements | `authz-decision`, `authz-rbac`, `authz-groups` (one call each per token issuance) | token endpoint p95 |

```sql
-- event-bus lag per consumer
-- PostgreSQL / SQL Server (schema bus); on Oracle and MySQL the tables are bus_events, bus_consumer_offsets, bus_dead_letters
SELECT o.consumer, (SELECT max(seq) FROM bus.events) - o.last_seq AS events_behind, o.updated_at
FROM bus.consumer_offsets o ORDER BY events_behind DESC;
SELECT consumer, type, count(*) FROM bus.dead_letters GROUP BY 1, 2;
```

## Database

* Every replica keeps its own connection pool. Keep `replicas × Maximum Pool Size` below `max_connections`, or use PgBouncer in transaction mode.
* The largest tables are `audit.AuditEvents`, `bus.events`, `session.UserSessions` and `oauth.OpenIddictTokens`. See [Configuring the database](../server/database.md).

## Additional resources

* [Logging, monitoring and alerts](../server/observability.md)
