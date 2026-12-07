---
title: Running Nexid in containers
summary: Learn how the container images are built and run.
category: Server
order: 3
---

# Running Nexid in containers

Nexid ships as one image per service, all built from a single multi-stage `Dockerfile`. This guide explains the image layout, how to build images, and the release pipeline.

## Image layout

```mermaid
flowchart LR
    subgraph Build["Dockerfile stages"]
        WEB["web: node:26-alpine<br/>npm run build"]
        SDK["build: dotnet/sdk:10.0.404<br/>dotnet publish PROJECT"]
    end
    subgraph Targets
        RT["runtime<br/>aspnet:10.0.15, port 8080,<br/>swarm-entrypoint.sh, non-root"]
        SVC["service<br/>runtime + published service"]
        GW["gateway<br/>runtime + gateway + Angular wwwroot"]
        KRB["kerberos<br/>runtime + MIT krb5 GSSAPI + service"]
    end
    RT --> SVC & GW & KRB
    SDK --> SVC & GW & KRB
    WEB --> GW
```

| Target | Used by | Contents |
|---|---|---|
| `service` | every microservice | The ASP.NET Core 10 runtime and the published service. Listens on `8080` and runs as the non-root `$APP_UID` user |
| `gateway` | gateway | The published gateway (YARP), plus the compiled Angular application in `wwwroot` |
| `kerberos` | kerberos | The published service, plus `libgssapi-krb5-2` and `libkrb5-3`. The keytab and `krb5.conf` are mounted at run time |

Every image has the same base, `runtime`. Its default entrypoint starts `dotnet $APP_DLL`. The image also contains `/app/swarm-entrypoint.sh`. The Swarm stack uses that script as the entrypoint, so Docker secrets are loaded before the service starts.

Two build arguments select the service: `PROJECT` (the `.csproj` of its Api project) and `APP_DLL` (its entry assembly).

## Building images

`scripts/build-image.sh` maps a service name to its project and target:

```bash
./scripts/build-image.sh saml 1.0.0                                  # → nexid/nexid-saml:1.0.0
REGISTRY=registry.example.com/nexid PUSH=1 ./scripts/build-image.sh gateway 1.0.0
```

It runs the equivalent of:

```bash
docker build --build-arg PROJECT=src/Services/Protocol.Saml/Nexid.Protocol.Saml.Api/Nexid.Protocol.Saml.Api.csproj \
             --build-arg APP_DLL=Nexid.Protocol.Saml.Api.dll --target service -t nexid/nexid-saml:1.0.0 .
```

The base images are pinned by build arguments, kept in step with `global.json` and `Directory.Packages.props`:

| Argument | Default | Image |
|---|---|---|
| `DOTNET_SDK_VERSION` | `10.0.404` | `mcr.microsoft.com/dotnet/sdk` (build stage) |
| `DOTNET_RUNTIME_VERSION` | `10.0.15` | `mcr.microsoft.com/dotnet/aspnet` (every runtime image) |
| `NODE_VERSION` | `26` | `node:<version>-alpine` (Angular build) |

On a .NET patch Tuesday, raise `DOTNET_RUNTIME_VERSION`, `DOTNET_SDK_VERSION`, `global.json` and
`NexidRuntimePackageVersion` together; `scripts/verify-orchestration.py` fails when they disagree.

## Release pipeline

![CI/CD pipeline](../../diagrams/svg/cicd-pipeline.svg)

```bash
for s in gateway session password totp passkey federation ldap appregistry oauth oidc saml wsfed ldapserver radius scim directory tenant governance audit privacy; do
  REGISTRY=registry.example.com PUSH=1 ./scripts/build-image.sh "$s" "$TAG"
done
docker stack deploy --with-registry-auth -c deploy/docker-stack.yml nexid
```

Schema changes ship with the service: on start-up each service creates or migrates its own tables under a lease (`bus.leases`). Deploy backward-compatible schema changes first, for example by adding a column before using it.

## Additional resources

* [Get started on Docker Swarm](../getting-started/docker-swarm.md)
* [Get started on Kubernetes](../getting-started/kubernetes.md): Helm chart and Kustomize; the image's default entrypoint is used, and secrets arrive as environment variables and files
* [Deploying Nexid across a Swarm cluster](../high-availability/deploy-swarm.md)
