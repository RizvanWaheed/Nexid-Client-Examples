---
title: Infrastructure
summary: Deployment, network zones, high availability, disaster recovery, CI/CD and key distribution.
kind: diagram
order: 3
---

# Infrastructure diagrams

## Deployment

A UML deployment view of the production stack.

![Deployment diagram · Docker Swarm](svg/deployment-swarm.svg)

## Cloud architecture view

The same topology drawn with infrastructure icons.

```mermaid
architecture-beta
    group edge(internet)[Edge]
    group swarm(cloud)[Docker Swarm]
    group data(database)[Data tier]

    service users(internet)[Users and devices]
    service lb(server)[NGINX and Keepalived] in edge
    service gw(server)[Gateway global] in swarm
    service svc(server)[21 identity services] in swarm
    service authz(server)[5 authorization services] in swarm
    service lst(server)[LDAP and RADIUS listeners] in swarm
    service cache(disk)[Redis] in swarm
    service pg(database)[Database primary] in data
    service standby(database)[Database standby or AG secondary] in data

    users:R --> L:lb
    lb:R --> L:gw
    lb:B --> T:lst
    gw:R --> L:svc
    svc:B --> T:cache
    svc:R --> L:pg
    gw:B --> T:authz
    authz:R --> L:pg
    pg:B --> T:standby
```

## Network zones

Which flows cross which boundary, on which port.

![Network zones and allowed flows](svg/network-zones.svg)

## High availability

![High availability and failover](svg/ha-failover.svg)

## Disaster recovery

![Backup and disaster recovery](svg/dr-backup.svg)

## CI/CD pipeline

![CI/CD pipeline](svg/cicd-pipeline.svg)

## Keys and secrets

![Key and token hierarchy](svg/key-hierarchy.svg)
