---
title: Configuring caching
summary: Learn what Nexid caches, and how to run the shared cache on Redis OSS, Valkey or Memcached — self-hosted, or managed on AWS, Azure, Google Cloud or Oracle Cloud.
category: Server
order: 8
---

# Configuring caching

Nexid uses two kinds of cache. The **shared cache** (a distributed cache) holds the short-lived state of multi-step flows
that may continue on a different replica, and the authorization platform's model revisions and entitlement entries. A
**local memory cache** in each replica holds read-mostly data for a few seconds. Neither cache stores anything that must
survive a restart.

The identity services, the authorization services and the .NET authorization SDK use the same configuration for the
shared cache: the `Cache` section. It can be a self-hosted Redis OSS, Valkey or Memcached, or a managed cache on AWS,
Azure, Google Cloud or Oracle Cloud.

## What is cached

| Data | Cache | Lifetime | Owner | Effect of losing it |
|---|---|---|---|---|
| Passkey (WebAuthn) ceremony state | shared | 5 min | passkey | The user restarts the passkey prompt |
| RADIUS Access-Challenge state | shared | 2 min | radius | The VPN client asks for the password again |
| Authorization model revisions (`nexid-authz:rev:*`) | shared | 30 days | authz-* | Republished on the next write; consistency tokens fall back to the database |
| Entitlement entries (`nexid-authz:ent:*`) | shared | the profile's `cacheSeconds` | authz-decision | Recomputed on the next request |
| Session introspection result | memory | 5 s | gateway | One extra call to `session` |
| Session activity | memory | 1 min | session | None |
| Tenant records and settings | memory | 30–60 s | all | None. Changes also invalidate it through the event bus |
| LDAP directory view per application | memory | `Nexid:LdapServer:CacheSeconds` (60 s) | ldapserver | None |
| RADIUS duplicate-request detection | memory | 30 s | radius | None |
| Identity provider discovery documents | memory | 1 h | federation | None |

> [!NOTE]
> Changes to users, groups and policies take effect on the next request, because the policy decision itself is never cached. The exceptions are the LDAP directory view, which can lag by up to `CacheSeconds`, and the 5-second session introspection cache in the gateway.

## Supported caches

Set `Cache:Kind` to one of these values on every service. The kind selects the protocol, the default port, whether TLS is on
by default, and the sign-in methods you can use.

| Cloud | `Cache:Kind` | Protocol | Default port | TLS by default | `Cache:Authentication` |
|---|---|---|---|---|---|
| — | `Memory` (default) | in-process | — | — | — |
| Self-hosted | `Redis` (Redis OSS or Valkey; standalone, Sentinel or cluster) | Redis | 6379 | no | `None`, `Password` |
| Self-hosted | `Memcached` | Memcached | 11211 | no | `None` |
| AWS | `AwsElastiCacheValkey` | Redis | 6379 | yes | `None`, `Password`, `AwsIam` |
| AWS | `AwsElastiCacheRedisOss` | Redis | 6379 | yes | `None`, `Password`, `AwsIam` |
| AWS | `AwsElastiCacheMemcached` | Memcached | 11211 | yes | `None` |
| Azure | `AzureManagedRedis` | Redis | 10000 | yes | `Password` (access key), `EntraId` |
| Azure | `AzureCacheForRedis` (Basic, Standard, Premium) | Redis | 6380 | yes | `Password` (access key), `EntraId` |
| Azure | `AzureCacheForRedisEnterprise` (Enterprise, Enterprise Flash) | Redis | 10000 | yes | `Password` (access key) |
| Google Cloud | `GoogleMemorystoreValkey` | Redis | 6379 | no | `None`, `GoogleIam` |
| Google Cloud | `GoogleMemorystoreRedis` | Redis | 6379 | no | `None`, `Password` (AUTH string) |
| Google Cloud | `GoogleMemorystoreRedisCluster` | Redis | 6379 | no | `None`, `GoogleIam` |
| Google Cloud | `GoogleMemorystoreMemcached` | Memcached | 11211 | not available | `None` |
| Oracle Cloud | `OracleCacheValkey` | Redis | 6379 | yes | `None`, `Password` (ACL user) |
| Oracle Cloud | `OracleCacheRedis` | Redis | 6379 | yes | `None`, `Password` (ACL user) |

Cluster mode is detected by the client from the endpoint. This covers ElastiCache cluster mode, the Azure OSS cluster
policy, Azure Premium clustering and Memorystore for Redis Cluster. For Memcached, Nexid spreads keys over the nodes with
consistent hashing (Ketama). ElastiCache for Memcached and Memorystore for Memcached publish their nodes on a
configuration endpoint, and Nexid reads the node list there (`config get cluster`) every 60 seconds.

The services check the settings at start-up. An invalid combination, such as `AwsIam` on an Azure cache, TLS on
Memorystore for Memcached, or a password on Memorystore for Valkey, stops the service with a message that names the setting.

## Settings

| Setting | Default | Description |
|---|---|---|
| `Cache:Kind` | `Memory` | Where the cache runs (table above) |
| `Cache:Endpoints:0..n` | — | `host:port` of the primary, configuration or discovery endpoint. The port defaults to the kind's port |
| `Cache:UseTls` | the kind's default | In-transit encryption (TLS 1.2 or 1.3) |
| `Cache:CaCertificatePath` | — | PEM or DER file of the CA that signed the server certificate, when it is not publicly trusted (Memorystore server CA, a private CA) |
| `Cache:TlsServerName` | the endpoint host | The name to validate on the server certificate |
| `Cache:Authentication` | `Password` when `Cache:Password` is set, otherwise `None` | `None`, `Password`, `AwsIam`, `EntraId` or `GoogleIam` |
| `Cache:User` | — | ACL user (Redis 6+, Valkey, OCI Cache), or the IAM-enabled ElastiCache user ID |
| `Cache:Password` | — | Password, AUTH string or access key. Keep it in a secret store, not in `appsettings.json` |
| `Cache:AwsIam:CacheName`, `Region`, `Serverless` | —, `AWS_REGION`, `false` | The ElastiCache replication group or serverless cache name, its Region, and whether it is serverless |
| `Cache:EntraId:ManagedIdentityClientId` | — | Client ID of a user-assigned managed identity; empty uses the default Azure credential chain |
| `Cache:Memcached:AutoDiscovery` | `true` for ElastiCache and Memorystore | Treat the single endpoint as a configuration endpoint |
| `Cache:Memcached:DiscoveryIntervalSeconds` | `60` | How often the node list is read again |
| `Cache:Memcached:MaxConnectionsPerNode` | `16` | Pooled connections per node |
| `Cache:Database` | — | Logical database (standalone Redis only) |
| `Cache:Configuration` | — | Redis kinds only: a full StackExchange.Redis configuration string, applied first, which the other settings override |
| `Cache:ConnectTimeoutMilliseconds`, `Cache:OperationTimeoutMilliseconds` | `5000` | Timeouts |

Without a `Cache` section, `ConnectionStrings:Redis` still selects a self-hosted Redis, as in earlier versions. The
Aspire AppHost uses this to pass its Redis container to the services.

## Examples

**Self-hosted Redis or Valkey** (Docker Compose and Swarm use this):

```bash
Cache__Kind=Redis
Cache__Endpoints__0=redis:6379
# with ACLs and TLS:
Cache__User=nexid
Cache__Password=__FROM_SECRET__
Cache__UseTls=true
Cache__CaCertificatePath=/run/secrets/redis_ca.pem
```

**Amazon ElastiCache for Valkey with IAM.** Create an ElastiCache user with `--authentication-mode Type=iam`, add it to the
cache's user group, and allow `elasticache:Connect` on the cache and the user for the services' IAM role. Use the same
role for ECS tasks, EKS Pod Identity or IRSA, or an EC2 instance profile. Nexid signs a token (SigV4, valid 15 minutes)
for each new connection and renews it every 10 minutes.

```bash
Cache__Kind=AwsElastiCacheValkey
Cache__Endpoints__0=master.nexid.abc123.euw1.cache.amazonaws.com:6379
Cache__Authentication=AwsIam
Cache__User=nexid-services
Cache__AwsIam__CacheName=nexid
Cache__AwsIam__Region=eu-west-1
# Serverless: Cache__AwsIam__Serverless=true and the serverless endpoint
```

**Amazon ElastiCache for Memcached** (configuration endpoint, TLS):

```bash
Cache__Kind=AwsElastiCacheMemcached
Cache__Endpoints__0=nexid.abc123.cfg.euw1.cache.amazonaws.com:11211
```

**Azure Managed Redis with Microsoft Entra ID.** Add the services' managed identity as a Redis user (the cache's
**Authentication → Microsoft Entra Authentication** page). The token is renewed and the open connections are
re-authenticated automatically.

```bash
Cache__Kind=AzureManagedRedis
Cache__Endpoints__0=nexid.westeurope.redis.azure.net:10000
Cache__Authentication=EntraId
Cache__EntraId__ManagedIdentityClientId=00000000-0000-0000-0000-000000000000   # user-assigned identity only
```

**Azure Cache for Redis with an access key:**

```bash
Cache__Kind=AzureCacheForRedis
Cache__Endpoints__0=nexid.redis.cache.windows.net:6380
Cache__Password=__FROM_KEY_VAULT__
```

**Memorystore for Valkey or Redis Cluster with IAM authentication and in-transit encryption.** Grant the services'
service account `roles/memorystore.dbConnectionUser` (Valkey) or `roles/redis.dbConnectionUser` (Redis Cluster).
Download the instance's server CA, and point at the discovery endpoint.

```bash
Cache__Kind=GoogleMemorystoreValkey
Cache__Endpoints__0=10.10.0.3:6379
Cache__Authentication=GoogleIam
Cache__UseTls=true
Cache__CaCertificatePath=/var/run/secrets/memorystore/server-ca.pem
```

**Memorystore for Redis with an AUTH string**, and **Memorystore for Memcached** (discovery endpoint, no TLS):

```bash
Cache__Kind=GoogleMemorystoreRedis
Cache__Endpoints__0=10.10.0.4:6379
Cache__Password=__FROM_SECRET_MANAGER__

Cache__Kind=GoogleMemorystoreMemcached
Cache__Endpoints__0=10.10.0.5:11211
```

**OCI Cache (Valkey or Redis)** with an ACL user:

```bash
Cache__Kind=OracleCacheValkey
Cache__Endpoints__0=amaaaaaa….redis.eu-frankfurt-1.oci.oraclecloud.com:6379
Cache__User=nexid
Cache__Password=__FROM_OCI_VAULT__
```

## Authorization SDK

Applications that use `Nexid.Authz.Client` read entitlement entries straight from the shared cache when the tenant
delivers entitlements by cache (`authz_mode=cache`). Give the SDK the same settings under `NexidAuthz:Cache`
(for example `NexidAuthz__Cache__Kind=AzureManagedRedis`), with a read-only identity where the cache supports one.
Without it, the SDK uses the entitlements API. `NexidAuthz:Redis` (a connection string) remains a shorthand for a
self-hosted Redis.

On a Redis-protocol cache, entries are hashes whose `data` field holds the JSON, under `nexid-authz:` (the format of
`Microsoft.Extensions.Caching.StackExchangeRedis`). On Memcached the JSON is stored as the item itself, under the same key.
Keys that Memcached refuses (longer than 250 bytes, or with spaces) become `{prefix}#sha256:{hex}`.

## Recommendations

* Run the cache without persistence (Redis `--save "" --appendonly no`). The data is ephemeral.
* One primary is enough. With a replica and automatic failover (ElastiCache Multi-AZ, Azure Standard or higher,
  Memorystore Standard tier, OCI Cache clusters, or Redis Sentinel), a failover only interrupts in-flight ceremonies.
* Keep the cache on a private network (the encrypted `backend` overlay, a VPC, a VNet with Private Link, Private Service
  Access, or a private subnet). Never publish its port.
* Prefer cloud identities (`AwsIam`, `EntraId`, `GoogleIam`) to passwords where the cache supports them. They leave no
  secret to rotate.
* A cache outage makes `/health/ready` report the `cache` check as Degraded, not Unhealthy. The services keep serving,
  and only the flows that need the cache fail.

## Additional resources

* [Concepts for multi-node deployments](../high-availability/concepts.md)
* [Authorization services](authorization.md)
