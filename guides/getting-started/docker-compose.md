---
title: Docker Compose
summary: Get started with Nexid on a workstation using Docker Compose.
category: Getting started
order: 1
---

# Get started with Nexid on Docker Compose

This guide starts the complete platform on one machine: the gateway, the 20 microservices, a database (PostgreSQL by default; SQL Server, Oracle or MySQL with `--env-file deploy/db/<engine>.env`) and Redis. It then walks you through signing in to the admin console and securing your first application. It takes about ten minutes.

> [!WARNING]
> The Compose stack runs every service with `ASPNETCORE_ENVIRONMENT=Development`. That setting enables development signing certificates and a built-in internal key, so it is for evaluation and development only. For servers, follow [Get started on Docker Swarm](docker-swarm.md).

## Before you start

**Prerequisites**

* Docker Engine 24 or later with the Compose plugin, and at least 8 GB of memory available to Docker.
* Free ports `8080/tcp`, `389/tcp` and `1812/udp` on the host.
* The Nexid repository checked out.

## Start Nexid

**Procedure**

1. Optionally, choose the password of the first administrator. If you skip this step, the development default `Nexid-Dev-Only-Pa55phrase!` is used.

   ```bash
   export NEXID_ADMIN_PASSWORD='choose-a-long-passphrase'
   ```

2. Build and start the stack from the repository root:

   ```bash
   docker compose up --build -d
   ```

   The first build compiles every service and the Angular application, which takes a few minutes. On an empty database the `tenant` service creates the first tenant, `acme`, together with its administrator.

3. Wait until the gateway reports ready:

   ```bash
   curl -fsS http://localhost:8080/health/ready && echo ready
   ```

To start only some modules, for example OpenID Connect with an authenticator app, list them with the database engine:
`COMPOSE_PROFILES=postgres,oidc,totp docker compose up --build -d`. The core services always start. See
[Deploying only the modules you need](../server/deployment-profiles.md).

**Verification**

* `docker compose ps` lists every service as `running`.
* `http://localhost:8080/.well-known/openid-configuration` returns the OpenID Connect discovery document.

## Log in to the admin console

**Procedure**

1. Open `http://localhost:8080/login?tenant=acme`.
2. Sign in as `admin@acme.test` with the password from the previous section.
3. Open `http://localhost:8080/admin`.

The console is organised into the same areas as the [Server Administration Guide](../../books/server-admin.md): Directory, Access, Governance, Compliance and Organisation.

> [!TIP]
> Turn on the authenticator app for the administrator now, under **Account → Security**. Then experiment with the MFA settings on an application.

## Secure your first application

Every tenant comes with a **Reference App**, an OpenID Connect client that the onboarding process registers for you. Use it to watch a complete authorization-code flow with PKCE.

**Procedure**

1. Open `http://localhost:8080/reference` and click **Sign in**.
2. Approve the sign-in. The page shows the ID token claims and the access token that Nexid issued.
3. In the admin console, open **Applications → Reference App → Sign-in policy**, set **MFA** to **Required** and sign in again. Nexid now asks for the second factor.

## Try the other protocols

| Protocol | Try it |
|---|---|
| SAML 2.0 IdP metadata | `http://localhost:8080/saml/acme/metadata` |
| WS-Federation metadata | `http://localhost:8080/wsfed/acme/FederationMetadata/2007-06/FederationMetadata.xml` |
| SCIM 2.0 | `http://localhost:8080/scim/v2/acme/ServiceProviderConfig` (needs a bearer token from **SCIM provisioning**) |
| LDAP | Register an application of type LDAP, create a service account, then run `ldapsearch -H ldap://localhost -x -D "cn=svc,o=vpn,dc=acme,dc=nexid" -W -b "o=vpn,dc=acme,dc=nexid"` |
| RADIUS | Register an application of type RADIUS, add `127.0.0.1` as a NAS client, then run `radtest alice 'password' localhost 0 'shared-secret'` |

## Work on the code

```bash
docker compose up --build saml oidc      # rebuild and restart selected services
cd web && npm start                      # Angular dev server on :4200, proxied to the gateway
docker compose logs -f gateway session   # follow logs
docker compose down -v                   # stop and delete the database volume
```

## Authorization services

`docker compose up` also builds and starts `authz-decision`, `authz-rbac`, `authz-groups`, `authz-abac` and `authz-rebac`
on the same database and Redis. To run fewer, use profiles: `COMPOSE_PROFILES=postgres,…,authz-rbac` starts RBAC and the
decision point; `authz` starts all five. They are public through the gateway (`/access/v1`, `/v1/decision`, `/v1/rbac`,
`/v1/groups`, `/v1/abac`, `/v1/rebac`). By default they require Nexid access tokens; `AUTHZ_DEV_AUTH=true docker compose up`
lets you call them without a token (tenant in `X-Authz-Tenant`). `AUTHZ_INTERNAL_KEY` sets their shared key (both sides
fall back to a development key when it is empty). See [Configuring authorization](../server/authorization.md).

## Next steps

* [Securing Applications and Services Guide](../../books/securing-apps.md): connect your own applications.
* [Server Administration Guide](../../books/server-admin.md): users, groups, identity sources and policies.
* [Server Developer Guide](../../books/server-developer.md): how the services are built.
