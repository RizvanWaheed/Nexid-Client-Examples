---
title: Enabling health checks
summary: Learn how to use the liveness and readiness endpoints.
category: Server
order: 13
---

# Enabling health checks

Every service, the gateway included, exposes two anonymous health endpoints on its HTTP port.

| Endpoint | Checks | Use for |
|---|---|---|
| `/health/live` | Nothing. Returns `Healthy` while the process serves requests | Restart decisions |
| `/health/ready` | Database connectivity (the `database` check) for services with a schema. The gateway has no dependencies | Load-balancer membership, alerting |

```bash
curl -s http://localhost:8080/health/ready      # Healthy | Degraded | Unhealthy
```

## Through NGINX

NGINX forwards `/health/ready` from internal addresses only:

```nginx
location = /health/ready { proxy_pass http://nexid_gateway; access_log off; allow 10.0.0.0/8; deny all; }
```

This only checks the gateway on whichever node NGINX picks. Probe each service directly on the overlay network, or let your monitoring system call them on each node.

## Container health checks

The runtime image includes neither `curl` nor `wget`. Swarm restarts containers whose process exits, and the stack's `update_config` rolls back failed updates. To have Swarm also act on readiness, add a health check that uses the shell's `/dev/tcp`:

```yaml
x-service: &service
  healthcheck:
    test: ["CMD", "bash", "-c", "exec 3<>/dev/tcp/127.0.0.1/8080 && printf 'GET /health/ready HTTP/1.0\\r\\n\\r\\n' >&3 && grep -q ' 200 ' <&3"]
    interval: 15s
    timeout: 5s
    retries: 3
    start_period: 60s
```

> [!NOTE]
> `start_period` must cover start-up, which on a new database includes creating the schema.

## Additional resources

* [Logging, monitoring and alerts](observability.md)
