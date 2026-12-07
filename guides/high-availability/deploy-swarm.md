---
title: Deploying Nexid across a Swarm cluster
summary: Learn how services are placed, published and updated on Docker Swarm.
category: High availability
order: 2
---

# Deploying Nexid across a Swarm cluster

`deploy/docker-stack.yml` describes the production stack. This guide explains how its services are placed and updated, and what to change for larger clusters.

## Services and placement

| Service | Mode | Replicas | Published | Secrets | Notes |
|---|---|---|---|---|---|
| gateway | global | 1 per node | 8080 host | internal key | NGINX upstream list = node IPs |
| ldapserver | global | 1 per node | 389, 636 host | internal key, db, `nexid_ldaps_cert` | |
| radius | global | 1 per node | 1812/udp host | internal key, db | Needs real NAS source IPs |
| oidc, oauth | replicated | 2+ | — | `nexid_oidc_signing` | Same certificate on all replicas |
| kerberos | replicated | 2+ | — | keytab, krb5.conf | Image target `kerberos` |
| session | replicated | 3+ | — | | Hot path (cookie introspection) |
| appregistry | replicated | 2+ | — | | Hot path (decisions) |
| directory | replicated | 2+ | — | | |
| saml, wsfed, scim, password, totp, passkey, federation, ldap, tenant, governance, audit, privacy | replicated | 2 | — | internal key, db | |
| redis | replicated | 1 | — | | Ephemeral cache. Losing it loses only in-flight passkey ceremonies and RADIUS challenges |

```mermaid
flowchart TB
    subgraph Stack["docker stack deploy -c deploy/docker-stack.yml nexid"]
        direction LR
        X1["x-service anchor:<br/>networks [backend], secrets [internal key, db password],<br/>env: ConnectionStrings, PublicOrigin, Smtp,<br/>entrypoint swarm-entrypoint.sh, restart any"]
        X1 --> ALL[all services]
        ALL --> UPD["update_config: parallelism 1, order start-first,<br/>failure_action rollback (stop-first for host-mode ports)"]
    end
```

## Placement constraints

On larger clusters, keep the edge services on nodes that the load balancers can reach, and spread replicas across failure domains:

```bash
docker node update --label-add nexid.edge=true node-1   # repeat for each edge node
docker node update --label-add zone=a node-1             # zone=b, zone=c …
```

```yaml
gateway:
  deploy:
    mode: global
    placement: { constraints: [ "node.labels.nexid.edge == true" ] }
session:
  deploy:
    replicas: 3
    placement: { preferences: [ { spread: node.labels.zone } ] }
```

## Rolling updates

```mermaid
sequenceDiagram
    participant Op as Operator
    participant SW as Swarm
    participant Old as Old task
    participant New as New task
    Op->>SW: docker stack deploy (new TAG)
    loop one task at a time (parallelism 1)
        SW->>New: start new task (start-first)
        New->>New: initialise schema, start listening
        SW->>Old: stop old task
    end
    Note over SW: a task that fails to start → automatic rollback (failure_action: rollback)
    Note over SW: host-mode services (gateway, ldapserver, radius) use stop-first
```

> [!IMPORTANT]
> During a rolling update, old and new versions run side by side. Database and event changes must be backward compatible. See the [Upgrading Guide](../../books/upgrading.md).

## Scaling a service

```bash
docker service scale nexid_session=4 nexid_appregistry=3
```

Global services (gateway, ldapserver, radius) scale by adding nodes. Remember to add a new edge node to the NGINX upstream list.

## Additional resources

* [Concepts for multi-node deployments](concepts.md)
* [Scaling and capacity](scaling.md)
