---
title: Concepts for multi-node deployments
summary: Understand the topology, network and failure behaviour of a highly available installation.
category: High availability
order: 1
---

# Concepts for multi-node deployments

A highly available Nexid installation has three tiers:
* a pair of load balancers sharing a virtual IP
* a Docker Swarm cluster running stateless services
* PostgreSQL with a standby

This guide describes the topology and network, and how the installation behaves when a component fails.

## Topology

![Deployment diagram · Docker Swarm](../../diagrams/svg/deployment-swarm.svg)

> **RADIUS and source addresses.** Nexid identifies a NAS by its source IP. A proxy in the path hides that IP. Use one of these set-ups:
> * Route 1812/udp directly to the Swarm nodes (VIP on the nodes, `mode: host`).
> * Use NGINX `stream` with `proxy_bind $remote_addr transparent`. This needs the nodes to route return traffic back via the LB.
> * Register the LB address as the NAS client. This is not recommended, because every device behind it then shares one secret and policy.

## Network and ports

![Network zones and allowed flows](../../diagrams/svg/network-zones.svg)

| Port | Protocol | Exposed at | Purpose |
|---|---|---|---|
| 443 | TCP | NGINX | Browser, OIDC/OAuth, SAML, WS-Fed, SCIM, admin |
| 80 | TCP | NGINX | Redirect to 443, ACME |
| 8080 | TCP | Swarm node (host mode), gateway | NGINX upstream |
| 389 / 636 | TCP | Swarm node (host mode), ldapserver 3389 / 3636 | LDAP with StartTLS / LDAPS |
| 1812 | UDP | Swarm node (host mode), radius | RADIUS authentication |
| 8080 | TCP | overlay only | Every microservice (never published) |
| 6379 | TCP | overlay only | Redis |
| 5432 | TCP | DB network | PostgreSQL |
| 2377, 7946, 4789 | TCP/UDP | between nodes | Swarm management, gossip, VXLAN |

**Outbound** traffic must be allowed to these destinations:
* SMTP relay (587)
* AD/LDAP (636)
* partner IdPs, the HIBP API (`api.pwnedpasswords.com`) and SIEM endpoints (443)
* SAML metadata URLs (443; only when importing by URL)

## Internal traffic

```mermaid
flowchart LR
    A[service A] -- "HTTP /internal/* + service token<br/>timeout 5 s, retry x2, circuit breaker" --> B[service B]
    A -- INSERT bus.events in same TX --> PG[(Database)]
    PG -- poll in commit order --> C[service C consumers]
```

Services never share memory or files. All coordination goes through the database: the event log, and leases in `bus.leases` for the sequencer, the consumers and singleton work (portable to every supported engine). That's why every service except the host-mode listeners can run any number of replicas.

## Failure behaviour

![High availability and failover](../../diagrams/svg/ha-failover.svg)

| Component | Failure | Behaviour |
|---|---|---|
| NGINX node | down | VRRP moves the VIP in about 1–3 s |
| Swarm node | down | NGINX marks the upstream failed. Replicated services are rescheduled. Host-mode services keep running on the other nodes |
| Service replica | crash | Swarm restarts it. Requests retry on another replica through the gateway and service clients |
| Manager quorum | 1 of 3 lost | No impact. 2 of 3 lost means no new scheduling, but running tasks continue |
| Database primary | down | Failover to the standby or availability-group secondary. Services reconnect (`Database:EnableRetryOnFailure`). Event consumers resume from `bus.consumer_offsets`; expired leases are taken over |
| Redis | down | In-flight passkey ceremonies (5 min) and RADIUS challenges (2 min) must be restarted. Sessions and tokens are not affected |

All services are stateless apart from PostgreSQL. Their Data Protection key rings live in each service's schema, so every replica can decrypt state written by any other.

## Next steps

* [Deploying Nexid across a Swarm cluster](deploy-swarm.md)
* [Scaling and capacity](scaling.md)
