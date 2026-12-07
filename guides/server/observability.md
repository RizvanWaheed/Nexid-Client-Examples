---
title: Logging, monitoring and alerts
summary: Learn how to collect logs, watch the event bus and alert on problems.
category: Server
order: 14
---

# Logging, monitoring and alerts

Nexid produces three streams of operational information: application logs, the audit log, and the state of the event bus. This guide shows how to collect each one and what to alert on.

## Overview

```mermaid
flowchart LR
    S[services] -- console logs stdout --> D[Docker log driver] --> L[Loki / ELK]
    S -- /health/live, /health/ready --> NG[NGINX and external monitoring]
    S -. planned: OpenTelemetry traces/metrics .-> O[OTel collector] --> PM[Prometheus / Tempo / Grafana]
    A[audit service] -- webhooks JSON/CEF --> SIEM
```

| Item | Detail |
|---|---|
| Logs | Structured console logs per service, collected by the Docker log driver. Audit events record the IP, user agent and session id |
| Tracing (to add) | Not instrumented yet. Add OpenTelemetry (`AddNexidServiceDefaults` is the single place to add it), with W3C `traceparent` propagated by the service clients |
| Health | `/health/live` (process). `/health/ready` (database connectivity; the gateway has no dependencies). NGINX allows `/health/ready` from 10.0.0.0/8 only |
| Alerts | 5xx rate, sign-in failure spikes (`user.login.failed`), dead letters > 0, event lag > 1 min, signing-certificate expiry < 30 days, LDAP/RADIUS listener down, DB replication lag |

## Application logs

Services write to standard output with the ASP.NET Core console logger. To get one JSON object per line, which suits Loki or Elasticsearch, set:

```bash
Logging__Console__FormatterName=json
Logging__LogLevel__Default=Information
Logging__LogLevel__Microsoft.AspNetCore=Warning
```

Then use a Docker log driver or a collector (Promtail, Fluent Bit) on each node.

## Audit log

The audit log is the security record: every sign-in, administrative change, protocol event and provisioning call. It lives in the database and is hash-chained per tenant. Stream it to your SIEM with **SIEM webhooks** (JSON or CEF). See [Auditing and events](../../books/server-admin.md) in the Server Administration Guide.

## Event bus health

Services exchange events through `bus.events`. A consumer that falls behind delays effects such as session revocation after a suspension.

```sql
-- event-bus lag per consumer
-- PostgreSQL / SQL Server (schema bus); on Oracle and MySQL the tables are bus_events, bus_consumer_offsets, bus_dead_letters
SELECT o.consumer, (SELECT max(seq) FROM bus.events) - o.last_seq AS events_behind, o.updated_at
FROM bus.consumer_offsets o ORDER BY events_behind DESC;
-- events that failed processing
SELECT consumer, type, count(*) FROM bus.dead_letters GROUP BY 1, 2;
```

## Recommended alerts

| Alert | Condition | Severity |
|---|---|---|
| Service not ready | `/health/ready` not `200` for 1 min | critical |
| Error rate | 5xx above 1 % at NGINX for 5 min | critical |
| Event lag | any consumer more than 1 000 events or 1 min behind | warning |
| Dead letters | `bus.dead_letters` count increases | warning |
| Sign-in failure spike | `user.login.failed` rate 5× baseline | warning (possible password spraying) |
| Webhook backlog | pending deliveries older than 15 min | warning |
| Certificate expiry | public TLS, LDAPS or signing certificate expires in under 30 days | warning |
| Database replication | standby lag over 30 s | warning |
| LDAP / RADIUS | TCP 636 or Status-Server check fails on a node | critical |

## Additional resources

* [Enabling health checks](health.md)
* [Scaling and capacity](../high-availability/scaling.md)
