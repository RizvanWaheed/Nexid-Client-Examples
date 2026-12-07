---
title: Configuring Nexid
summary: Understand how to configure and start Nexid.
category: Server
order: 1
---

# Configuring Nexid

Every Nexid service is an ASP.NET Core application and reads standard .NET configuration. This guide explains where configuration comes from, how settings are named, and which settings belong to which service. For the full list of keys, see [All configuration](../../reference/all-configuration.md). For the value every key has when you do not set it, and the file that sets it, see the [Configuration](../../configuration/index.md) tab.

## Configuration sources

Each service reads these sources, in order. Later sources override earlier ones.

1. The default in code: the initializer of the property in its `*Options` class.
2. `appsettings.json` in the image. Only the authorization services ship one; the identity services rely on their defaults in code.
3. `appsettings.{ASPNETCORE_ENVIRONMENT}.json`, if present (`appsettings.Development.json` for `dotnet run`).
4. User secrets, in development only.
5. Environment variables.
6. Command-line arguments.

> [!TIP]
> [Server settings](../../configuration/server.md) lists, for every key, its default in code, the values in `appsettings.json` and `appsettings.Development.json`, and what `docker-compose.yml` and `deploy/docker-stack.yml` set. Values that no setting changes (token lifetimes, retry counts, size limits) are on [Fixed in code](../../configuration/fixed-in-code.md).

In containers, use **environment variables**. Replace each `:` in a key with a double underscore:

| Key | Environment variable |
|---|---|
| `Nexid:PublicOrigin` | `Nexid__PublicOrigin` |
| `Nexid:LdapServer:RequireSecureBind` | `Nexid__LdapServer__RequireSecureBind` |
| `Nexid:WebAuthn:Origins` (a list) | `Nexid__WebAuthn__Origins__0`, `Nexid__WebAuthn__Origins__1` |
| `ConnectionStrings:Nexid` | `ConnectionStrings__Nexid` |

## Shared and service-specific settings

Some settings must be identical on every service. Others apply to a single service.

```mermaid
flowchart LR
    subgraph Shared["Same value on every service"]
        A["ConnectionStrings:Nexid"]
        B["Cache:* (shared cache)"]
        C["Nexid:PublicOrigin, Nexid:BaseDomain"]
        D["Nexid:Internal:SigningKey (secret)"]
        E["Nexid:Smtp:*"]
    end
    subgraph Specific["Service-specific"]
        F["oidc, oauth: Nexid:Signing:*"]
        G["passkey: Nexid:WebAuthn:*"]
        H["ldapserver: Nexid:LdapServer:*"]
        I["radius: Nexid:Radius:*"]
        J["audit: Nexid:Retention:*"]
        K["tenant: Nexid:Bootstrap:*"]
        L["kerberos: KRB5_KTNAME, KRB5_CONFIG"]
    end
```

In `deploy/docker-stack.yml` the shared settings are defined once, in the `x-service` anchor, and every service inherits them. Service-specific settings are added in each service's own `environment` block.

## Secrets

Never put secrets in environment variables that you commit. In Docker Swarm, keep them as Docker secrets, which are mounted as files under `/run/secrets`. The container entrypoint, `scripts/swarm-entrypoint.sh`, loads two of them into configuration before it starts the service:

| Secret file variable | Becomes |
|---|---|
| `NEXID_INTERNAL_KEY_FILE` | `Nexid__Internal__SigningKey` |
| `NEXID_DB_PASSWORD_FILE` | the `__FROM_FILE__` placeholder in `ConnectionStrings__Nexid` |

Certificate secrets (`nexid_oidc_signing`, `nexid_ldaps_cert`) are referenced by their path, for example `Nexid__Signing__SigningCertificatePath=/run/secrets/nexid_oidc_signing`. See [Managing keys and secrets](keys-and-secrets.md).

## Development and production mode

`ASPNETCORE_ENVIRONMENT` selects the mode.

| | `Development` | `Production` (default) |
|---|---|---|
| Token signing | Development certificates from the user certificate store (run one replica of `oidc` and `oauth`) | `Nexid:Signing:SigningCertificatePath` required, or start-up fails |
| Internal key | Built-in development key if none is set | `Nexid:Internal:SigningKey` required, or start-up fails |
| E-mail | Written to the log when `Nexid:Smtp:Host` is empty | Same. Configure an SMTP relay |

> [!WARNING]
> Never run `Development` on a reachable server. Anyone who knows the development internal key can mint service tokens.

## Example

A minimal production configuration for one service, as environment variables:

```bash
ASPNETCORE_ENVIRONMENT=Production
ConnectionStrings__Nexid="Host=pg.internal;Database=nexid;Username=nexid;Password=__FROM_FILE__"
NEXID_DB_PASSWORD_FILE=/run/secrets/nexid_db_password
NEXID_INTERNAL_KEY_FILE=/run/secrets/nexid_internal_key
Cache__Kind=Redis
Cache__Endpoints__0=redis:6379
Nexid__PublicOrigin=https://id.example.com
Nexid__BaseDomain=id.example.com
Nexid__AllowPublicSignup=false
Nexid__Smtp__Host=smtp.example.com
Nexid__Smtp__From=no-reply@example.com
```

## Additional resources

* [All configuration](../../reference/all-configuration.md)
* [Default configuration](../../configuration/index.md): defaults in code and appsettings, and the web console's settings
* [Configuring Nexid for production](production.md)
* [Configuring the hostname and tenant routing](hostname.md)
