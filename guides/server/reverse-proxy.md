---
title: Using a reverse proxy
summary: Learn how to run Nexid behind NGINX and Keepalived.
category: Server
order: 5
---

# Using a reverse proxy

Nexid is designed to run behind a TLS-terminating reverse proxy. The repository ships a complete NGINX configuration, `deploy/nginx.conf`. This guide explains what it does and what you must keep if you use a different proxy.

## Request path

```mermaid
sequenceDiagram
    participant C as Client
    participant N as NGINX
    participant G as Gateway (any node)
    participant S as Service (VIP of Swarm service)
    C->>N: TLS 1.2/1.3, HTTP/2
    N->>N: block /internal/, set X-Forwarded-For/Proto, limit body size
    N->>G: HTTP/1.1 keep-alive to node:8080 (round robin, max_fails=3)
    G->>S: http://{service}:8080 via Swarm DNS VIP (IPVS)
    S-->>G: response
    G-->>N: + security headers (HSTS, CSP unless the service sent one)
    N-->>C: response
```

Behind the gateway, every public route prefix belongs to exactly one service:

![Gateway routing map](../../diagrams/svg/gateway-routes.svg)

## Required proxy behaviour

| Requirement | Why | NGINX |
|---|---|---|
| Terminate TLS 1.2+ | Nexid serves plain HTTP on `8080` inside the cluster | `ssl_protocols TLSv1.2 TLSv1.3` |
| Block `/internal/` | Service-to-service routes must never be reachable from outside | `location ^~ /internal/ { return 404; }` |
| Clear `X-Nexid-Context` | The gateway issues this internal token. A client must not be able to inject one | `proxy_set_header X-Nexid-Context "";` |
| Forward host and scheme | Tenant subdomains, redirects and metadata URLs depend on them | `X-Forwarded-Host`, `X-Forwarded-Proto`, `Host` |
| Forward the client address, one hop | Audit, rate limits and lockout use the client IP. The gateway trusts exactly one proxy | `X-Forwarded-For $remote_addr` |
| Limit request bodies | Protects the services from oversized payloads | `client_max_body_size 2m` |
| Restrict the health endpoint | Readiness details are for the infrastructure only | `allow 10.0.0.0/8; deny all;` |
| HTTP keep-alive to the gateway | Lower latency, fewer connections | `proxy_http_version 1.1`, `keepalive 64` |

> [!WARNING]
> If you chain proxies (for example a CDN in front of NGINX), make sure the last proxy before the gateway overwrites `X-Forwarded-For` with the real client address. The gateway trusts only one hop.

## The NGINX configuration

```nginx
upstream nexid_gateway {
    least_conn;
    server 10.0.10.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.10.12:8080 max_fails=3 fail_timeout=10s;
    server 10.0.10.13:8080 max_fails=3 fail_timeout=10s;
    keepalive 64;
}
server {
    listen 443 ssl;
    http2 on;
    server_name id.example.com *.id.example.com;
    ssl_certificate     /etc/nginx/tls/id.example.com.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/id.example.com.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains" always;
    client_max_body_size 2m;
    location ^~ /internal/ { return 404; }
    location / {
        proxy_pass http://nexid_gateway;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Nexid-Context "";
        proxy_read_timeout 100s;
    }
    location = /health/ready { proxy_pass http://nexid_gateway; access_log off; allow 10.0.0.0/8; deny all; }
}
server { listen 80; server_name id.example.com *.id.example.com; return 301 https://$host$request_uri; }
```

The upstream list holds the node addresses, because the gateway runs as a global service published in host mode on every node.

## LDAP and RADIUS through the proxy

LDAP (389/636) and RADIUS (1812/udp) are not HTTP. Either publish them directly on the Swarm nodes, or forward them with the NGINX `stream` module:

```nginx
stream {
    upstream ldaps  { server 10.0.10.11:636; server 10.0.10.12:636; server 10.0.10.13:636; }
    upstream radius { server 10.0.10.11:1812; server 10.0.10.12:1812; server 10.0.10.13:1812; }
    server { listen 636;  proxy_pass ldaps; }
    server { listen 1812 udp; proxy_pass radius; proxy_bind $remote_addr transparent; proxy_responses 1; }
}
```

> [!IMPORTANT]
> Nexid identifies each RADIUS client (NAS) by its source IP address. Without `proxy_bind … transparent`, every request appears to come from the proxy. See [Configuring the RADIUS listener](radius-listener.md).

## Keepalived

Run two NGINX hosts that share a virtual IP. The higher-priority host is MASTER, and the virtual IP moves to the BACKUP in one to three seconds if NGINX or the host fails.

```conf
vrrp_script chk_nginx { script "/usr/bin/pgrep -x nginx"; interval 2; fall 2; rise 2; }
vrrp_instance NEXID {
    state MASTER            # BACKUP on lb-2
    interface eth0
    virtual_router_id 51
    priority 150            # 100 on lb-2
    advert_int 1
    authentication { auth_type PASS; auth_pass change-me; }
    virtual_ipaddress { 203.0.113.10/24 }
    track_script { chk_nginx }
}
```

## Additional resources

* [Configuring TLS](tls.md)
* [Concepts for multi-node deployments](../high-availability/concepts.md)
