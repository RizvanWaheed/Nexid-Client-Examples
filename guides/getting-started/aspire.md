---
title: Aspire
summary: Run Nexid from source with the Aspire AppHost and its dashboard for logs, traces and metrics.
category: Getting started
order: 2
---

# Get started with Nexid on Aspire

The Aspire AppHost (`src/Aspire/Nexid.AppHost`) runs the whole platform from source on your workstation: one database engine, Redis, the gateway, the 20 identity microservices, the 5 authorization microservices (`authz-*`) and the Angular dev server. Containers come from Docker or Podman; the .NET services run as local processes, so you can set breakpoints in any of them. The Aspire dashboard shows every resource, its console output, structured logs, distributed traces and metrics.

Use [Docker Compose](docker-compose.md) to evaluate the built images, and [Docker Swarm](docker-swarm.md) for production. The AppHost is for development only.

## Prerequisites

* .NET SDK 10.0.404 or a later 10.0.4xx patch (`global.json` rolls forward to the latest installed patch only).
* The Aspire CLI 17 bundle. Install it with `curl -sSL https://aspire.dev/install.sh | bash` (Linux, macOS) or `iex "& { $(irm https://aspire.dev/install.ps1) }"` (Windows). Aspire 17 AppHosts are plain `Microsoft.NET.Sdk` projects and take the dashboard and orchestrator from the CLI bundle.
* Docker Desktop, Docker Engine or Podman.
* Node.js 26 (LTS; 22.22.3+ and 24.15+ also work) and `npm install` in `web/` once, for the Angular dev server.
* Free ports: 8080 (gateway), 4200 (Angular), 3389 (LDAP server), 1812/udp (RADIUS), 5101–5120 (services), 5301–5305 (authorization services).

## Start

```bash
cd web && npm install && cd ..
aspire run --project src/Aspire/Nexid.AppHost
```

The CLI prints the dashboard URL with a login token. When every resource is **Running** and healthy:

| What | Where |
|---|---|
| Sign-in and consoles (Angular dev server, live reload) | http://localhost:4200 |
| Gateway (public entry point, built SPA when present) | http://localhost:8080 |
| Bootstrap organisation | `acme`, administrator `admin@acme.test` |
| Administrator password | the `admin-password` parameter (default `Nexid-Dev-Only-Pa55phrase!`) |
| LDAP server | `ldap://localhost:3389` (plain binds allowed) |
| RADIUS | `localhost:1812/udp` |

`dotnet run --project src/Aspire/Nexid.AppHost` also works when the Aspire CLI bundle is installed, and Visual Studio and VS Code start the AppHost with F5.

The AppHost has two launch profiles. **`http`** is the default (first) profile, so F5 and `dotnet run` work without a trusted
certificate: the dashboard, its OTLP endpoint and the resource service run on plain HTTP on localhost
(`ASPIRE_ALLOW_UNSECURED_TRANSPORT=true`). **`https`** (`dotnet run --launch-profile https`, or pick it in the Visual Studio
toolbar) runs them over TLS and needs a trusted ASP.NET Core development certificate (see Troubleshooting).

## Choose the database engine

The engine is selected with `Nexid:Database` (default `PostgreSql`):

```bash
aspire run --project src/Aspire/Nexid.AppHost -- --Nexid:Database=SqlServer
aspire run --project src/Aspire/Nexid.AppHost -- --Nexid:Database=Oracle
aspire run --project src/Aspire/Nexid.AppHost -- --Nexid:Database=MySql
```

You can also set it in `src/Aspire/Nexid.AppHost/appsettings.json`, in user secrets (`dotnet user-secrets set Nexid:Database Oracle --project src/Aspire/Nexid.AppHost`) or with the `Nexid__Database` environment variable.

| Engine | Container | Database | Notes |
|---|---|---|---|
| PostgreSql | `postgres:17` | `nexid` | Default. |
| SqlServer | Aspire's SQL Server image | `nexid` | Created on first start. |
| Oracle | `gvenzl/oracle-free:23-slim` | `FREEPDB1`, user `nexid` | First start initialises the database (2–4 minutes); services keep retrying for up to 6 minutes. Password: `oracle-password` parameter. |
| MySql | `mysql:8.4` | `nexid` | Started with `utf8mb4` and `log_bin_trust_function_creators=1` for the audit triggers. |

Containers and their volumes (`nexid-pgdata`, `nexid-mssqldata`, `nexid-oradata`, `nexid-mysqldata`) are persistent: they keep running and keep their data when you stop the AppHost. To start from an empty database, stop the AppHost, remove the container and delete the volume, for example `docker volume rm nexid-pgdata`.

## What the AppHost configures

```mermaid
flowchart LR
    subgraph Containers
        DB[(Database<br/>PostgreSQL · SQL Server · Oracle · MySQL)]
        R[(Redis)]
    end
    subgraph Processes
        W[web<br/>ng serve :4200] --> G[gateway :8080]
        G --> S[20 services<br/>:5101–5120]
        S <--> S
    end
    S --> DB
    S --> R
    G --> R
    D{{Aspire dashboard}} -. OTLP .- G
    D -. OTLP .- S
```

| Setting | Value |
|---|---|
| `ConnectionStrings:Nexid` | the selected engine's database, from `WithReference(…, connectionName: "Nexid")` |
| `ConnectionStrings:Redis` | the Redis container |
| `Database:Provider`, `Database:CreateDatabaseIfMissing`, `Database:StartupConnectAttempts` | the engine, `true`, 60–180 |
| `services:<name>:http:0` | the address of every other service; `ServiceClientRegistration.BaseAddress` reads it after an explicit `Services:<name>` |
| `Nexid:PublicOrigin` | `http://localhost:8080` |
| `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_SERVICE_NAME` | the dashboard; every service exports logs, traces and metrics |
| Passkey, LDAP server, RADIUS, Tenant bootstrap | the same values as `docker-compose.yml` |

Start order: the database and Redis first, `oidc` after `oauth` (OAuth creates the shared token store), the gateway after every service, and the Angular dev server after the gateway. Health is taken from `/health/ready`.

Every service runs in `Development`, with the built-in internal signing key and secret-protection key. Never point the AppHost at production data.

### Telemetry

`AddNexidCore` registers OpenTelemetry for the gateway and every service: ASP.NET Core and HttpClient traces and metrics, runtime, Kestrel and EF Core metrics, Npgsql traces, and logs with scopes. Export is over OTLP and is enabled only when `OTEL_EXPORTER_OTLP_ENDPOINT` is set. Aspire sets it to the dashboard; in Compose or Swarm, set it to an OpenTelemetry Collector to get the same data in your own backend. Health and OpenAPI requests are not traced.

### Windows sign-in (Kerberos)

The Kerberos service starts without a keytab, and Windows sign-in then reports that it is not available. To test SPNEGO, export a keytab for `HTTP/localhost@YOUR.REALM`, configure `krb5.conf`, and point the AppHost at the keytab:

```bash
dotnet user-secrets set Nexid:KerberosKeytab /path/to/http.keytab --project src/Aspire/Nexid.AppHost
```

## Options

| Setting | Default | Effect |
|---|---|---|
| `Nexid:Database` | `PostgreSql` | Database engine. |
| `Nexid:WebDevServer` | `true` | Run `npm run start` in `web/`. Set `false` to use only the gateway (build the SPA into the gateway's `wwwroot`). |
| `Nexid:GatewayPort` | `8080` | Host port of the gateway. The Angular proxy (`web/proxy.conf.json`) and the WebAuthn origins assume 8080. |
| `Nexid:KerberosKeytab` | none | `KRB5_KTNAME` for the Kerberos service. |
| `Nexid:Modules` | `*` | Optional modules to run, for example `oidc,totp,saml,authz-rbac` (`core` for none). The core always runs; required modules are added; every service gets the same list. See [Deploying only the modules you need](../server/deployment-profiles.md). |
| `Parameters:admin-password` | `Nexid-Dev-Only-Pa55phrase!` | Password of the bootstrap administrator. |
| `Parameters:oracle-password` | `nexid-local-only` | Oracle `SYSTEM` and `nexid` passwords. |

## Troubleshooting

* **A service is Unhealthy or exited.** Open its console log in the dashboard. *Database not reachable yet (n/m)* during the first Oracle start is expected.
* **Port 8080, 4200, 3389 or 1812 is in use.** Stop the Compose stack (`docker compose down`) or change `Nexid:GatewayPort`.
* **`AddDotnetProject` or a package is not found.** All `Aspire.*` packages in `Directory.Packages.props` must have the same version as the Aspire CLI bundle (17.0.0). Run `aspire update` after upgrading the CLI.
* **The dashboard logs `Error #n connecting to the resource service … The remote certificate is invalid because of errors in
  the certificate chain: UntrustedRoot`.** The AppHost was started with the `https` profile and the ASP.NET Core development
  certificate is not trusted on this machine. Either start the `http` profile (the default), or trust the certificate once and
  restart Visual Studio / the terminal:

  ```
  dotnet dev-certs https --clean
  dotnet dev-certs https --trust
  dotnet dev-certs https --check --trust
  ```

  On Windows accept the security prompt that adds the certificate to *Trusted Root Certification Authorities*. On Linux,
  `--trust` covers .NET-to-.NET calls only on distributions it supports; otherwise use the `http` profile.
* **Passkeys fail on :4200.** Use the same origin throughout a ceremony; both `http://localhost:8080` and `http://localhost:4200` are allowed origins.

## Authorization services

The AppHost also starts `authz-decision`, `authz-rbac`, `authz-groups`, `authz-abac` and `authz-rebac` (ports 5301–5305),
connected to the same database and Redis, with Nexid as their token issuer. `oauth` and `tenant` reference
`authz-decision` for token entitlements and the **Settings → Access control** tab.

| Option | Effect |
|---|---|
| `--Nexid:Authorization=false` | identity only: the authz services are not started, and `oauth` and `tenant` get `Nexid__Authorization__Enabled=false`, so tokens carry no `authz_*` claims and the console hides the access profile |
| `--Nexid:AuthzDevelopmentAuthentication=true` | call the authorization APIs without a token, tenant in `X-Authz-Tenant` |

See [Configuring authorization](../server/authorization.md).

In Development the identity bridge and the authorization services sign and validate service tokens with the same built-in
key, so nothing has to be configured. The gateway references the authorization services but does not wait for them: sign-in
works while they are still starting.

## Verify the orchestration without running it

`scripts/verify-orchestration.py` checks the AppHost, `docker-compose.yml` and `deploy/docker-stack.yml` against the code
with Python only (no .NET SDK, Docker or network):

```
python3 scripts/verify-orchestration.py --verbose
```

| Check | Rule |
|---|---|
| resources | every `AddDotnetProject` path is an existing ASP.NET Core project; the names are exactly `ServiceNames.All` + `ServiceNames.Authorization` |
| ports | launch ports are unique and clear of 8080, 4200, 3389, 1812 and the dashboard ports |
| settings | every `WithEnvironment("A__B__C")` maps to an options class with `Section = "A:B"` and property `C`, in the target's platform |
| calls | every service a project calls (internal clients, engine and fact clients, the identity → authorization bridge, gateway routes) is referenced, so its address is injected |
| data | each platform gets the connection strings it reads (`Nexid` or `Authz`, and `Redis`) |
| health | the probed `/health/ready` path is mapped by the service defaults |
| waits | the `WaitFor` graph has no cycle |
| keys | identical development service-token keys and audience; the authz services trust the gateway origin; with `Nexid:Authorization=false` every bridge caller is disconnected |
| compose | Compose and Swarm run the same services, with environment keys that map to settings and existing `PROJECT` build arguments |

It exits with 1 on any problem, so it can run in CI before the build. `tests/Nexid.Tests/Hosting/AspireAppHostTestsHosting.cs`
enforces the same rules from C# where it can.

## Additional resources

* [Configuring the database](../server/database.md)
* [Configuring languages](../server/localization.md)
* [Docker Compose](docker-compose.md)
