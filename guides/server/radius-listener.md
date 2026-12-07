---
title: Configuring the RADIUS listener
summary: Learn how to run the RADIUS server for VPN, Wi-Fi and network devices.
category: Server
order: 11
---

# Configuring the RADIUS listener

The `radius` service authenticates VPN concentrators, wireless controllers and firewalls (NAS devices) against Nexid, including MFA. This guide covers deployment. To configure a NAS, see [RADIUS](../../books/securing-apps.md) in the Securing Applications Guide.

## Deployment

```yaml
radius:
  ports:
    - { target: 1812, published: 1812, protocol: udp, mode: host }
  deploy:
    mode: global
    update_config: { parallelism: 1, order: stop-first, failure_action: rollback }
```

| Key | Default | Description |
|---|---|---|
| `Nexid:Radius:Port` | `1812` | UDP port inside the container |
| `Nexid:Radius:PublicHost`, `PublicPort` | `localhost`, `1812` | Shown to administrators |
| `Nexid:Radius:MaxConcurrency` | `256` | Requests processed at once. Excess datagrams are dropped, and the NAS retransmits |

## Source addresses

Nexid identifies the NAS, and therefore the tenant, the application and the shared secret, **by the source IP address** of each datagram. The most specific matching address or CIDR wins.

```mermaid
flowchart LR
    NAS1["VPN 198.51.100.7"] --> D{Datagram source IP}
    NAS2["Wi-Fi 10.20.0.0/16"] --> D
    D -->|matches a NAS entry| C[Tenant + application + shared secret]
    D -->|no match| X[Dropped silently, logged]
```

Choose one of these topologies:

| Topology | Source IP seen by Nexid | Notes |
|---|---|---|
| NAS sends to the Swarm node IPs or a VIP on the nodes | Real NAS address | Simplest. Configure the NAS with two or three servers for failover |
| NGINX `stream` with `proxy_bind $remote_addr transparent` | Real NAS address | Needs `CAP_NET_ADMIN` on NGINX, and routing that sends replies back through the proxy |
| Plain UDP proxy | Proxy address | Not recommended: every NAS behind the proxy shares one entry and one secret |

## Duplicate and retransmitted requests

A NAS retransmits when it gets no answer within its timeout. Nexid answers duplicates (same source, identifier and authenticator) from a 30-second per-replica cache, without authenticating twice. Access-Challenge state is kept in Redis for 2 minutes, so the second leg of a challenge may land on any replica.

## Security behaviour

* Only PAP is accepted. CHAP, MS-CHAPv2 and EAP need reversible or clear-text passwords, which Nexid never stores.
* Message-Authenticator is required by default (BlastRADIUS, CVE-2024-3596), and responses carry it as their first attribute.
* Each NAS entry has its own shared secret, encrypted at rest. Use at least 32 random characters.
* Status-Server (RFC 5997) is answered, so devices can health-check the server.
* Every authentication is audited as `user.login.succeeded` or `user.login.failed`.

## Verify

```bash
echo "Message-Authenticator=0x00" | radclient -x radius.example.com:1812 status '<shared secret>'
echo "User-Name=alice,User-Password=secret,Message-Authenticator=0x00" | radclient -x radius.example.com:1812 auth '<shared secret>'
```

## Additional resources

* [Using a reverse proxy](reverse-proxy.md)
* [Configuring caching](caching.md)
