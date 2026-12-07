---
title: All configuration
summary: Every configuration key, its default and the services that read it.
kind: reference
---

# All configuration

Nexid uses standard ASP.NET Core configuration. Every key can be set in `appsettings.json`, as an environment variable (replace `:` with `__`, for example `Nexid__LdapServer__Port`), or on the command line. Environment variables override files.

> [!NOTE]
> This reference is generated from the `*Options` classes by `docs/tools/gen_reference.py`. The [Configuration](../configuration/server.md) tab shows, for each key, its default in code, the values in the appsettings files and what the deployment files set.

## Deployed modules

| Key | Default | Read by | Description |
|---|---|---|---|
| `Nexid:Modules` | empty (every module) | all services, gateway, AppHost | The optional modules this installation runs, comma-separated (for example `oidc,totp,saml,authz-rbac`); `*` or `all` for every module. The core (gateway, session, directory, tenant, appregistry, password, audit) always runs, a module brings what it requires (`oidc` → `oauth`, `authz-*` → `authz-decision`) and `authz` selects every authorization module. Database profile names are ignored, so `COMPOSE_PROFILES` can be passed as is; an unknown name stops the service at start-up. Set the same value on every service. On Kubernetes the Helm value `modules` or a Kustomize overlay sets it (ConfigMap `nexid-modules`). See [Deployment profiles](../guides/server/deployment-profiles.md). |

## Connection strings and service addresses

| Key | Default | Read by | Description |
|---|---|---|---|
| `ConnectionStrings:Nexid` | — | all services | Primary database connection string for the engine selected by `Database:Provider`. In Swarm the password is injected from the `nexid_db_password` secret (`__FROM_FILE__` placeholder). |
| `ConnectionStrings:NexidRead` | — | all services | Optional read replica used by query handlers (CQRS read side), for example an Always On secondary with `ApplicationIntent=ReadOnly`. |
| `ConnectionStrings:Redis` | — | all services | Legacy shortcut for a self-hosted Redis (`Cache:Kind=Redis`), used only when there is no `Cache` section. Prefer the `Cache` section, which also covers AWS, Azure, Google Cloud, Oracle Cloud and Memcached. |
| `Services:{name}` | `http://{name}:8080` | callers | Overrides the address of another service, for example `Services:directory`. |
| `ConnectionStrings:Authz` | — | authorization services | Database of the authorization services (normally Nexid's database; they use their own `authz_*` schemas). |
| `ConnectionStrings:AuthzRead` | — | authorization services | Optional read replica for their query handlers and snapshot reads. |
| `Services:{model}` (authorization) | `http://authz-{model}:8080` | authorization services | Address of another authorization service, by model name: `decision`, `rbac`, `groups`, `abac`, `rebac`. |

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `ASPNETCORE_ENVIRONMENT` | `Production` | `Development` enables development signing certificates, a development internal key and relaxed checks. Never use it outside a workstation. |
| `NEXID_INTERNAL_KEY_FILE` | — | Path of a file holding the internal token key. `scripts/swarm-entrypoint.sh` exports it as `Nexid__Internal__SigningKey`. |
| `NEXID_DB_PASSWORD_FILE` | — | Path of a file holding the database password, substituted for `__FROM_FILE__` in `ConnectionStrings__Nexid`. |
| `AUTHZ_INTERNAL_KEY_FILE` | — | Path of a file holding the authorization services' internal key; exported as `Authz__Internal__SigningKey` (authorization services, and the `oauth` and `tenant` bridge). |
| `APP_DLL` | set by the image | Entry assembly started by the container entrypoint. |
| `KRB5_KTNAME`, `KRB5_CONFIG` | — | Keytab and `krb5.conf` for the `kerberos` service. |
| `COMPOSE_PROFILES` | `postgres,all` (`.env`) | Docker Compose: the database engine and the modules to start; passed to every service as `Nexid__Modules`. |
| `NEXID_MODULES` | — | Docker Compose and Swarm: overrides the `Nexid__Modules` value (Compose otherwise uses `COMPOSE_PROFILES`). |

## Authz:Authentication

`Authz:Authentication`: how callers authenticate. Production callers present Nexid access tokens (administrators, or applications with client credentials) for the audience `Audience`.

Read by: `all authorization services`. Defined in `src/SideCar/Authorization/Nexid.Authz.Web/Security/AuthzAuthenticationOptionsSecurity.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Authz:Authentication:Authority` | — | string (optional) | Nexid issuer, e.g. `https://id.example.com` (OpenID configuration is read from it). |
| `Authz:Authentication:Audience` | `nexid-authz` | string | Audience the Nexid tokens must carry (register the Authz API in Nexid with this identifier). |
| `Authz:Authentication:BackchannelAddress` | — | string (optional) | Inside Nexid's container network: where to fetch the issuer's discovery document and keys when the public `Authority` (e.g. `http://localhost:8080`) is not reachable from the container, e.g. `http://gateway:8080`. Requests to the authority's host are sent there; tokens are still validated against the public issuer. |
| `Authz:Authentication:RequireHttpsMetadata` | `true` | boolean | Allow http:// authorities (local development only). |
| `Authz:Authentication:DevelopmentMode` | `false` | boolean | Development only (ignored, with an error logged, in other environments): requests without an Authorization header are accepted as an administrator of the tenant named in `X-Authz-Tenant`. Lets you try the API without Nexid. |

## Authz:Decision

`Authz:Decision`.

Read by: `authz-decision`. Defined in `src/Services/Authz.Decision/Nexid.Authz.Decision.Infrastructure/DecisionInfrastructure.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Authz:Decision:EngineTimeoutMilliseconds` | `1500` | integer | Per-attempt timeout of an engine call in milliseconds (default 1500; three attempts at most). |
| `Authz:Decision:PublicBaseUrl` | — | string (optional) | Public base URL advertised in `/.well-known/authzen-configuration` (default: the request's own). |

## Authz:Engine

`Authz:Engine`: freshness of the in-process caches of compiled configuration.

Read by: `all authorization services`. Defined in `src/SideCar/Authorization/Nexid.Authz.Application/Persistence/SnapshotCachePersistence.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Authz:Engine:RevisionCacheMilliseconds` | `1000` | integer | How long a replica trusts the last revision it read (default 1 s). This bounds how stale a `minimize_latency` decision can be across replicas; `at_least_as_fresh` and `fully_consistent` always re-read it. |
| `Authz:Engine:SnapshotMinutes` | `10` | integer | Sliding lifetime of compiled snapshots (roles graph, policies, schema), keyed by revision. |

## Authz:Groups

`Authz:Groups`.

Read by: `authz-groups`. Defined in `src/Services/Authz.Groups/Nexid.Authz.Groups.Application/Services/GroupsOptionsServices.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Authz:Groups:TrustClaimedGroups` | `false` | boolean | Also treat the `groups` property of the subject (e.g. copied from the Nexid token's `groups` claim by the enforcement point) as memberships. Only enable when every caller passes verified token claims. |
| `Authz:Groups:MaxMembersPerWrite` | `10_000` | integer | Upper bound of members in one replace or sync call per group. |

## Authz:Internal

Service-to-service trust (`Authz:Internal`): short-lived HS256 tokens signed with a key shared by the Authz services only. Put the services on a private network as well; the key is the second line of defence.

Read by: `all authorization services`. Defined in `src/SideCar/Authorization/Nexid.Authz.Infrastructure/Security/InternalTokenOptionsSecurity.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Authz:Internal:SigningKey` | — | string (optional) | At least 32 bytes (UTF-8). Required outside Development; a fixed development key is used otherwise. |
| `Authz:Internal:Lifetime` | `TimeSpan.FromMinutes(2)` | string (duration) |  |

## Authz:Rebac

`Authz:Rebac`.

Read by: `authz-rebac`. Defined in `src/Services/Authz.Rebac/Nexid.Authz.Rebac.Infrastructure/TupleHistoryCollector.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Authz:Rebac:HistoryRetentionDays` | `7` | integer | How long deleted relationships are kept for snapshot reads and the change feed (default 7 days). |

## Cache

The shared cache of the identity services, the authorization services and the authorization SDK (configuration section `Cache`). One section describes every supported cache: ` Cache__Kind=AwsElastiCacheValkey Cache__Endpoints__0=master.nexid.abc123.euw1.cache.amazonaws.com:6379 Cache__Authentication=AwsIam Cache__User=nexid-services Cache__AwsIam__CacheName=nexid Cache__AwsIam__Region=eu-west-1 ` Without a `Cache` section, `ConnectionStrings:Redis` still selects a self-hosted Redis (as before 1.5).

Read by: `all authorization services`, `all services`. Defined in `src/SideCar/Common/Nexid.Common.Caching/Configuration/CacheOptionsConfiguration.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Cache:Kind` | `Memory` | one of `Memory`, `Redis`, `Memcached`, `AwsElastiCacheValkey`, `AwsElastiCacheRedisOss`, `AwsElastiCacheMemcached`, `AzureManagedRedis`, `AzureCacheForRedis`, `AzureCacheForRedisEnterprise`, `GoogleMemorystoreValkey`, `GoogleMemorystoreRedis`, `GoogleMemorystoreRedisCluster`, `GoogleMemorystoreMemcached`, `OracleCacheValkey`, `OracleCacheRedis` |  |
| `Cache:Endpoints` | — | array of string | `host:port` of each endpoint: the primary or configuration endpoint, the cluster discovery endpoint, or several nodes. The port defaults to the kind's usual port. |
| `Cache:Configuration` | — | string (optional) | Redis kinds only: a complete StackExchange.Redis configuration string (`host:6380,ssl=true,password=…,abortConnect=false`), applied before the other settings, which override it. |
| `Cache:UseTls` | — | boolean (optional) | TLS (in-transit encryption). Empty: the kind's default (on for every managed cache that offers it). |
| `Cache:CaCertificatePath` | — | string (optional) | PEM or DER file of the CA that signed the cache's server certificate, when it is not publicly trusted (Memorystore server CA, a private CA). Empty: the operating system's trust store. |
| `Cache:TlsServerName` | — | string (optional) | Server name to validate on the certificate, when it differs from the endpoint host. |
| `Cache:Authentication` | — | one of `Default`, `None`, `Password`, `AwsIam`, `EntraId`, `GoogleIam` |  |
| `Cache:User` | — | string (optional) | ACL user (Redis 6+ / Valkey), the IAM-enabled ElastiCache user id, or empty for the default user. |
| `Cache:Password` | — | string (optional) | Password, AUTH string or access key. Keep it in a secret store (environment variable, Key Vault, Secrets Manager, Secret Manager, OCI Vault), not in appsettings. |
| `Cache:AwsIam:CacheName` | — | string (optional) | The replication group or serverless cache name, as in `aws elasticache describe-…`. |
| `Cache:AwsIam:Region` | — | string (optional) | The AWS Region of the cache, for example `eu-west-1`. Empty: `AWS_REGION`. |
| `Cache:AwsIam:Serverless` | `false` | boolean | True for an ElastiCache Serverless cache (the token then names `ResourceType=ServerlessCache`). |
| `Cache:EntraId:ManagedIdentityClientId` | — | string (optional) | Client ID of a user-assigned managed identity. Empty: the default credential chain (system-assigned managed identity, workload identity, environment, or the developer's Azure CLI sign-in). |
| `Cache:Memcached:AutoDiscovery` | — | boolean (optional) | The single endpoint is a configuration (discovery) endpoint: ElastiCache for Memcached and Memorystore for Memcached list their nodes there (`config get cluster`). Default true for those kinds, false for self-hosted Memcached. |
| `Cache:Memcached:DiscoveryIntervalSeconds` | `60` | integer | How often the node list is read again from the discovery endpoint. |
| `Cache:Memcached:MaxConnectionsPerNode` | `16` | integer | Open connections kept per node. |
| `Cache:Database` | — | integer (optional) | Logical database (standalone Redis only; clusters and Memcached have none). |
| `Cache:ConnectTimeoutMilliseconds` | `5000` | integer |  |
| `Cache:OperationTimeoutMilliseconds` | `5000` | integer | Timeout of one cache operation. |

## Database

Configuration section `Database`. All services of one deployment must use the same provider and the same database (or the same server for PostgreSQL / SQL Server schemas), because they share the platform's tables (event bus, leases).

Read by: `all authorization services`, `all services`. Defined in `src/SideCar/Common/Nexid.Common.Infrastructure/Persistence/Providers/DatabaseOptionsProviders.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Database:Provider` | `PostgreSql` | one of `PostgreSql`, `SqlServer`, `Oracle`, `MySql` | PostgreSql (default), SqlServer, Oracle or MySql. |
| `Database:ConnectionStringName` | `"Nexid"` (identity), `"Authz"` (authorization) | string | Name under `ConnectionStrings` of the primary (read-write) database. Default per platform (`ConnectionStringName`): `Nexid` for identity, `Authz` for authorization. |
| `Database:ReadConnectionStringName` | `"NexidRead"` (identity), `"AuthzRead"` (authorization) | string | Optional name under `ConnectionStrings` of a read replica used by query handlers (`[FromKeyedServices(DataSources.Read)]`), for example an Always On readable secondary with `ApplicationIntent=ReadOnly`. When the connection string is absent, queries read the primary. Default per platform: `NexidRead` for identity, `AuthzRead` for authorization. |
| `Database:StartupConnectAttempts` | `30` | integer | Connection attempts at start-up, 2 s apart, before the service gives up (default 30, one minute). Raise it when the database starts with the stack, e.g. Oracle Free in a container (the Aspire AppHost sets 150). |
| `Database:CommandTimeoutSeconds` | — | integer (optional) | Command timeout in seconds (provider default when null). |
| `Database:EnableRetryOnFailure` | `false` | boolean | Retries transient failures (failover, deadlock victim, connection reset). Nexid's own transactions run inside the execution strategy, so this is safe to enable; recommended for SQL Server Always On and managed cloud databases. |
| `Database:MaxRetryCount` | `6` | integer | Maximum retries of one operation when `EnableRetryOnFailure` is on. |
| `Database:MaxRetryDelaySeconds` | `30` | integer | Upper bound of the exponential back-off between retries, in seconds. |
| `Database:MigrationsAssembly` | — | string (optional) | Assembly holding this service's EF Core migrations for the selected provider, e.g. `Nexid.Directory.Migrations.SqlServer`. `{Service}` and `{Provider}` placeholders are expanded. When no migrations are found, the schema is created from the model on first start. |
| `Database:CreateDatabaseIfMissing` | `false` | boolean | Creates the database itself when it does not exist (development; production databases are provisioned by DBAs). |
| `Database:EnableSensitiveDataLogging` | `false` | boolean | Logs SQL parameter values (development only). |

## Nexid

Platform-wide settings shared by every service (section "Nexid").

Read by: `all services`, `oidc, oauth`. Defined in `src/SideCar/Authentication/Nexid.Auth.Application/NexidOptions.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Nexid:PublicOrigin` | `https://localhost:8443` | string | Externally visible origin of the gateway, e.g. https://id.example.com. |
| `Nexid:ProductName` | `Nexid` | string | Product name shown on the login pages, in e-mails and as the TOTP issuer. |
| `Nexid:BaseDomain` | — | string (optional) | Optional parent domain for subdomain tenant routing. |
| `Nexid:AllowPublicSignup` | `true` | boolean | Allows anyone to create a new organisation (tenant) from the sign-up page. Set to `false` for a private installation. |
| `Nexid:HibpFailClosed` | `false` | boolean | When the breached-password check (HIBP) cannot be reached, reject the password instead of accepting it. |
| `Nexid:AllowInsecureWebhooks` | `false` | boolean | Allows `http://` and private-network webhook URLs. Development only. |
| `Nexid:SessionCookieName` | `nexid_session` | string | Name of the session cookie set by the gateway. |

## Nexid:Authorization

`Nexid:Authorization`: how Nexid services call the authorization services (src/Services/Authz.*): the token endpoint for the entitlements delivered with a token, the tenant service for the access profile edited in the console.

Read by: `all services`. Defined in `src/SideCar/Authentication/Nexid.Auth.Infrastructure/Authorization/AuthorizationPlatformOptionsAuthorization.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Nexid:Authorization:Enabled` | `true` | boolean | False disconnects Nexid from the authorization services: no authz_* claims in tokens, no access profile in the console. |
| `Nexid:Authorization:DecisionAddress` | — | string (optional) | Decision service base URL. Default: Aspire's `services:authz-decision:http:0`, then `http://authz-decision:8080`. |
| `Nexid:Authorization:SigningKey` | — | string (optional) | The authorization services' internal signing key (the same value as their `Authz:Internal:SigningKey`, which is also read when this is empty). Outside Development, without a key the bridge is off (identity-only deployments). |
| `Nexid:Authorization:TimeoutMilliseconds` | `1500` | integer | Budget for the call while a token is being issued (default 1500 ms); on timeout the token is issued without entitlements. |

## Nexid:Bootstrap

First tenant created on an empty installation when an admin password is configured (Nexid:Bootstrap).

Read by: `tenant`. Defined in `src/Services/Tenant/Nexid.Tenant.Application/Options/BootstrapOptions.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Nexid:Bootstrap:Slug` | `acme` | string | Slug of the first tenant created on an empty installation. |
| `Nexid:Bootstrap:Name` | `Acme` | string | Display name of the first tenant. |
| `Nexid:Bootstrap:AdminEmail` | `admin@acme.test` | string | E-mail (user name) of the first tenant administrator. |
| `Nexid:Bootstrap:AdminPassword` | — | string (optional) | Password of the first tenant administrator. Bootstrap runs only when this is set and no tenant exists. Remove it after the first start. |
| `Nexid:Bootstrap:Plan` | `Enterprise` | string | Plan of the first tenant (`Free`, `Pro` or `Enterprise`). |

## Nexid:Internal

Read by: `all services`. Defined in `src/SideCar/Authentication/Nexid.Auth.Application/Security/InternalTokenOptionsSecurity.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Nexid:Internal:SigningKey` | — | string (optional) | Base64 key (≥ 256 bit) shared by the services through the secret store. |
| `Nexid:Internal:Service` | `unknown` | string | Logical name of the running service; becomes the token issuer "nexid:{Service}". |

## Nexid:LdapServer

Read by: `ldapserver`. Defined in `src/Services/Protocol.LdapServer/Nexid.Protocol.LdapServer.Infrastructure/Hosting/LdapServerOptionsHosting.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Nexid:LdapServer:Port` | `3389` | integer (optional) | Plain LDAP (StartTLS-capable) port inside the container; null disables it. |
| `Nexid:LdapServer:TlsPort` | `3636` | integer (optional) | LDAPS port inside the container; requires a certificate. |
| `Nexid:LdapServer:PublicHost` | `localhost` | string | Published host name and ports shown to administrators (what clients connect to through NGINX/Swarm). |
| `Nexid:LdapServer:PublicPort` | `389` | integer (optional) | Plain LDAP port shown to administrators (what clients connect to). |
| `Nexid:LdapServer:PublicTlsPort` | `636` | integer (optional) | LDAPS port shown to administrators. |
| `Nexid:LdapServer:CertificatePath` | — | string (optional) | PKCS#12 certificate for LDAPS and StartTLS. Required when `RequireSecureBind` is `true`. |
| `Nexid:LdapServer:CertificatePassword` | — | string (optional) | Password of the LDAPS certificate file. |
| `Nexid:LdapServer:RequireSecureBind` | `true` | boolean | Refuse simple binds that are not protected by TLS (LDAPS or StartTLS). |
| `Nexid:LdapServer:Suffix` | `dc=nexid` | string | Root of the directory tree. Tenants appear as `dc={tenant},{suffix}`. |
| `Nexid:LdapServer:MaxConnections` | `2000` | integer | Maximum concurrent LDAP connections per replica. |
| `Nexid:LdapServer:IdleTimeoutSeconds` | `300` | integer | Idle connections are closed after this many seconds. |
| `Nexid:LdapServer:MaxMessageBytes` | `256 * 1024` | integer | Largest accepted LDAP message. |
| `Nexid:LdapServer:MaxSizeLimit` | `5000` | integer | Upper bound for the number of entries one search returns. |
| `Nexid:LdapServer:CacheSeconds` | `60` | integer | How long a directory view is cached per application. |
| `Nexid:LdapServer:MaxFailedBinds` | `5` | integer | Failed binds after which a connection is closed. |

## Nexid:Radius

Read by: `radius`. Defined in `src/Services/Protocol.Radius/Nexid.Protocol.Radius.Infrastructure/Hosting/RadiusServerOptionsHosting.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Nexid:Radius:Port` | `1812` | integer | UDP port the RADIUS listener binds inside the container. |
| `Nexid:Radius:PublicHost` | `localhost` | string | Host name shown to administrators for NAS configuration. |
| `Nexid:Radius:PublicPort` | `1812` | integer | Port shown to administrators for NAS configuration. |
| `Nexid:Radius:MaxConcurrency` | `256` | integer | Concurrent Access-Requests being processed; excess datagrams are dropped (the NAS retransmits). |

## Nexid:Retention

Retention of operational data (Nexid:Retention). The audit chain itself is never pruned.

Read by: `audit`. Defined in `src/Services/Audit/Nexid.Audit.Application/Options/RetentionOptions.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Nexid:Retention:WebhookDeliveryDays` | `30` | integer | Delivered/abandoned webhook delivery rows. |
| `Nexid:Retention:BusEventDays` | `14` | integer | bus.events rows. A consumer offline longer than this misses events; size it above your longest outage. |
| `Nexid:Retention:DeadLetterDays` | `90` | integer | Days to keep events that failed processing (`bus.dead_letters`). |

## Nexid:Signing

Token signing/encryption certificates (PKCS#12), identical on every OIDC and OAuth replica. Required outside Development.

Read by: `oidc, oauth`. Defined in `src/Services/Protocol.Shared/Nexid.Protocols.OpenIddict/SigningOptions.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Nexid:Signing:SigningCertificatePath` | — | string (optional) | PKCS#12 file with the RSA key that signs ID and access tokens. Required outside Development; identical on every `oidc` and `oauth` replica. |
| `Nexid:Signing:SigningCertificatePassword` | — | string (optional) | Password of the signing certificate file. |
| `Nexid:Signing:EncryptionCertificatePath` | — | string (optional) | PKCS#12 file used to encrypt authorization codes and refresh tokens. Defaults to the signing certificate when not set. |
| `Nexid:Signing:EncryptionCertificatePassword` | — | string (optional) | Password of the encryption certificate file. |

## Nexid:Smtp

Read by: `all services`. Defined in `src/SideCar/Authentication/Nexid.Auth.Infrastructure/Email/SmtpOptionsEmail.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Nexid:Smtp:Host` | — | string (optional) | SMTP relay host. Without it e-mails are written to the log (Development). |
| `Nexid:Smtp:Port` | `587` | integer | SMTP port. |
| `Nexid:Smtp:EnableSsl` | `true` | boolean | Use STARTTLS/TLS to the relay. |
| `Nexid:Smtp:Username` | — | string (optional) | SMTP user name. |
| `Nexid:Smtp:Password` | — | string (optional) | SMTP password. |
| `Nexid:Smtp:From` | `no-reply@localhost` | string | Sender address of every e-mail. |

## Nexid:WebAuthn

Read by: `passkey`. Defined in `src/Services/Auth.Passkey/Nexid.Auth.Passkey.Application/Options/WebAuthnSettingsOptions.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `Nexid:WebAuthn:RelyingPartyId` | `localhost` | string | Registrable domain the passkeys are bound to (e.g. "example.com"). |
| `Nexid:WebAuthn:RelyingPartyName` | `Nexid` | string | Name shown by the authenticator during passkey registration. |
| `Nexid:WebAuthn:Origins` | `"http://localhost:8080", "http://localhost:4200"` | array of string | Every origin (scheme, host and port) the login pages are served from. Passkey ceremonies from other origins are rejected. |

## NexidAuthz

Configuration section `NexidAuthz`.

Read by: `authorization services`. Defined in `src/Sdk/Nexid.Authz.Client/AuthzClientOptions.cs`.

| Key | Default | Type | Description |
|---|---|---|---|
| `NexidAuthz:BaseAddress` | — | string (uri) (optional) | Gateway or decision service URL, e.g. `https://authz.example.com`. |
| `NexidAuthz:TokenEndpoint` | — | string (uri) (optional) | Token endpoint of Nexid for the client-credentials grant (scope `authz.check`). |
| `NexidAuthz:ClientId` | — | string (optional) |  |
| `NexidAuthz:ClientSecret` | — | string (optional) |  |
| `NexidAuthz:Scope` | `authz.check` | string |  |
| `NexidAuthz:Timeout` | `TimeSpan.FromSeconds(2)` | string (duration) | Per-attempt timeout (default 2 s). |
| `NexidAuthz:DecisionCacheDuration` | `TimeSpan.Zero` | string (duration) | Local cache of Permit/Deny answers per identical request (default 0 = off). Keep it short: it delays revocation. |
| `NexidAuthz:Cache:Kind` | `Memory` | one of `Memory`, `Redis`, `Memcached`, `AwsElastiCacheValkey`, `AwsElastiCacheRedisOss`, `AwsElastiCacheMemcached`, `AzureManagedRedis`, `AzureCacheForRedis`, `AzureCacheForRedisEnterprise`, `GoogleMemorystoreValkey`, `GoogleMemorystoreRedis`, `GoogleMemorystoreRedisCluster`, `GoogleMemorystoreMemcached`, `OracleCacheValkey`, `OracleCacheRedis` |  |
| `NexidAuthz:Cache:Endpoints` | — | array of string | `host:port` of each endpoint: the primary or configuration endpoint, the cluster discovery endpoint, or several nodes. The port defaults to the kind's usual port. |
| `NexidAuthz:Cache:Configuration` | — | string (optional) | Redis kinds only: a complete StackExchange.Redis configuration string (`host:6380,ssl=true,password=…,abortConnect=false`), applied before the other settings, which override it. |
| `NexidAuthz:Cache:UseTls` | — | boolean (optional) | TLS (in-transit encryption). Empty: the kind's default (on for every managed cache that offers it). |
| `NexidAuthz:Cache:CaCertificatePath` | — | string (optional) | PEM or DER file of the CA that signed the cache's server certificate, when it is not publicly trusted (Memorystore server CA, a private CA). Empty: the operating system's trust store. |
| `NexidAuthz:Cache:TlsServerName` | — | string (optional) | Server name to validate on the certificate, when it differs from the endpoint host. |
| `NexidAuthz:Cache:Authentication` | — | one of `Default`, `None`, `Password`, `AwsIam`, `EntraId`, `GoogleIam` |  |
| `NexidAuthz:Cache:User` | — | string (optional) | ACL user (Redis 6+ / Valkey), the IAM-enabled ElastiCache user id, or empty for the default user. |
| `NexidAuthz:Cache:Password` | — | string (optional) | Password, AUTH string or access key. Keep it in a secret store (environment variable, Key Vault, Secrets Manager, Secret Manager, OCI Vault), not in appsettings. |
| `NexidAuthz:Cache:AwsIam:CacheName` | — | string (optional) | The replication group or serverless cache name, as in `aws elasticache describe-…`. |
| `NexidAuthz:Cache:AwsIam:Region` | — | string (optional) | The AWS Region of the cache, for example `eu-west-1`. Empty: `AWS_REGION`. |
| `NexidAuthz:Cache:AwsIam:Serverless` | `false` | boolean | True for an ElastiCache Serverless cache (the token then names `ResourceType=ServerlessCache`). |
| `NexidAuthz:Cache:EntraId:ManagedIdentityClientId` | — | string (optional) | Client ID of a user-assigned managed identity. Empty: the default credential chain (system-assigned managed identity, workload identity, environment, or the developer's Azure CLI sign-in). |
| `NexidAuthz:Cache:Memcached:AutoDiscovery` | — | boolean (optional) | The single endpoint is a configuration (discovery) endpoint: ElastiCache for Memcached and Memorystore for Memcached list their nodes there (`config get cluster`). Default true for those kinds, false for self-hosted Memcached. |
| `NexidAuthz:Cache:Memcached:DiscoveryIntervalSeconds` | `60` | integer | How often the node list is read again from the discovery endpoint. |
| `NexidAuthz:Cache:Memcached:MaxConnectionsPerNode` | `16` | integer | Open connections kept per node. |
| `NexidAuthz:Cache:Database` | — | integer (optional) | Logical database (standalone Redis only; clusters and Memcached have none). |
| `NexidAuthz:Cache:ConnectTimeoutMilliseconds` | `5000` | integer |  |
| `NexidAuthz:Cache:OperationTimeoutMilliseconds` | `5000` | integer | Timeout of one cache operation. |
| `NexidAuthz:Redis` | — | string (optional) | Shorthand for a self-hosted Redis: a StackExchange.Redis connection string (used when `Cache` is not set). |
| `NexidAuthz:RedisInstanceName` | `nexid-authz:` | string | Key prefix of the platform's cache entries (default `nexid-authz:`). |
