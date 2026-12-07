---
title: Deploying only the modules you need
summary: Choose the sign-in methods, protocols and access-control models an installation runs with Nexid:Modules — the same list for Aspire, Docker Compose and Docker Swarm — and what happens to the features of the modules you leave out.
category: Server
order: 3
---

# Deploying only the modules you need

Nexid is a set of services, and you deploy only the ones you use. An installation that only needs OpenID Connect sign-in
with an authenticator app runs ten services, not twenty-seven. You can add a module later, for example SAML for a new
application or ABAC for a new policy, without changing the ones that are already running.

You choose the modules with one setting, `Nexid:Modules`. The same list is used by every way of running Nexid:

* The Aspire AppHost starts only those services.
* Docker Compose uses one profile per module.
* For Docker Swarm, `scripts/select-modules.py` writes a stack file that contains only those services.
* On Kubernetes, the Helm chart takes the list as `modules`, and Kustomize uses one component per module.

Every service gets the same list. A call to a module that is not deployed fails at once with no network round trip.
The gateway answers its paths with a clear `404`, and the console hides its pages.

## The core

These seven modules always run. They hold the tenant, its users and applications, and the sign-in session:

| Module | What it does |
|---|---|
| `gateway` | Public entry point, admin console and account pages |
| `session` | Sessions and sign-in orchestration |
| `directory` | Users, groups, application roles |
| `tenant` | Tenants, settings, branding |
| `appregistry` | Applications and their sign-in policy |
| `password` | Passwords, user creation, tenant bootstrap |
| `audit` | Audit log and SIEM webhooks |

The shared cache (Redis, Valkey or Memcached) and the database are always needed too.

## Optional modules

### Authentication: how users prove who they are

| Module | What it adds | Requires |
|---|---|---|
| `totp` | Authenticator apps (TOTP) and recovery codes: MFA (see [MFA](#mfa-needs-totp-or-passkey)) | — |
| `passkey` | Passkeys and security keys (WebAuthn): passwordless sign-in and MFA | — |
| `federation` | Social and OpenID Connect identity providers (Google, Microsoft Entra ID, Okta…) | — |
| `ldap` | Sign-in and synchronisation from LDAP / Active Directory | — |
| `kerberos` | Windows sign-in (Kerberos / SPNEGO) | — |

### Protocols: how applications get the signed-in user

| Module | What it adds | Requires |
|---|---|---|
| `oauth` | OAuth 2.0: tokens, client credentials, device flow, introspection | — |
| `oidc` | OpenID Connect provider | `oauth` |
| `saml` | SAML 2.0 identity provider and SAML federation | — |
| `wsfed` | WS-Federation passive STS | — |
| `ldapserver` | LDAP server for applications | — |
| `radius` | RADIUS server for VPN, Wi-Fi and network devices | — |
| `scim` | SCIM 2.0 provisioning | — |

### Platform

| Module | What it adds | Requires |
|---|---|---|
| `governance` | Access requests, access reviews, compliance reports | — |
| `privacy` | Data-subject requests: export and erasure | — |

### Authorization: who can do what

| Module | What it adds | Requires |
|---|---|---|
| `authz-decision` | Decision point (AuthZEN): combines the models below; needed by every model | — |
| `authz-rbac` | Role-based access control | `authz-decision` |
| `authz-groups` | Groups (static, rule-based), permit/deny grants | `authz-decision` |
| `authz-abac` | Attribute-based access control (NAEL policies) | `authz-decision` |
| `authz-rebac` | Relationship-based access control (Zanzibar) | `authz-decision` |

Deploy only the models you use, for example `authz-rbac` alone, or `authz-rebac` with `authz-abac`. `authz` selects all
five.

## The setting

`Nexid:Modules` (environment variable `Nexid__Modules`) is a list of optional modules. You can separate the names
with commas, semicolons or spaces, or write them as a configuration array:

| Value | Deploys |
|---|---|
| not set, `*` or `all` | every module (the default) |
| `oidc,totp` | the core, `oidc`, `oauth` (required by `oidc`) and `totp` |
| `saml,ldap,authz-rbac` | the core, SAML, LDAP sign-in, RBAC and the decision point |
| `authz` | the core and every authorization module |
| `core` | the core only |

Rules:

* A module brings what it requires, so `oidc` brings `oauth` and every `authz-*` brings `authz-decision`.
* Names are not case-sensitive.
* The database profile names `postgres`, `sqlserver`, `oracle` and `mysql` are ignored, so the Compose profile list
  can be passed as it is. A list of database names alone means the core only, as it does in Compose.
* A name that is not a module, such as a typing mistake, stops the service at start-up and the error lists the valid
  names. Without this check, a misspelled module would be switched off without anyone noticing.
* **Set the same value on every service.** The deployment files below do this for you.

## Aspire

The AppHost reads `Nexid:Modules` from its `appsettings.json` (the default is `"*"`), from user secrets, from the
command line or from the environment:

```bash
aspire run --project src/Aspire/Nexid.AppHost -- --Nexid:Modules=oidc,totp,authz-rbac
```

Only the chosen services appear in the dashboard, and each of them gets `Nexid__Modules`. `Nexid:Authorization=false`
still switches off every authorization service, whatever the list says.

## Docker Compose

Every optional module is a Compose profile with the same name. The core services have no profile, so they always start.
Choose the modules with `COMPOSE_PROFILES`, together with the database engine. Compose passes this variable to the
services as `Nexid__Modules`:

```bash
COMPOSE_PROFILES=postgres,all docker compose up                       # everything (the default in .env)
COMPOSE_PROFILES=postgres,oidc,totp docker compose up                 # OpenID Connect + MFA
COMPOSE_PROFILES=postgres,saml,ldap,authz-rbac docker compose up      # SAML, Active Directory, RBAC
COMPOSE_PROFILES=postgres docker compose up                           # the core only
```

To keep a selection, edit `COMPOSE_PROFILES` in `.env` or in `deploy/db/<engine>.env`.

Each module's profiles also include the modules that require it, so starting `oidc` starts `oauth`, and starting any
`authz-*` model starts `authz-decision`.

> [!IMPORTANT]
> Use `COMPOSE_PROFILES` and not `--profile`. The services learn the list from the variable. With `--profile`,
> they would read the `.env` value (`all`) and expect services that are not running.

`NEXID_MODULES` overrides the value passed to the services, if you ever need it to differ from the profiles.

## Docker Swarm

Swarm stacks have no profiles. `scripts/select-modules.py` writes a copy of `deploy/docker-stack.yml` that keeps only
the chosen modules and sets `Nexid__Modules` on every service:

```bash
python3 scripts/select-modules.py --list                                       # modules and requirements
python3 scripts/select-modules.py oidc,totp,authz-rbac -o deploy/docker-stack.selected.yml
docker stack deploy -c deploy/docker-stack.selected.yml nexid
```

The script reads the module catalogue from the source code, so it always matches the services. It keeps every service
that is not a module, such as `redis`. Its output has the YAML anchors expanded.

To add a module, run the script again with the longer list and deploy the new file. Swarm then starts the new
services and restarts the others with the new list.

To remove a module, also delete its service with `docker service rm nexid_<module>`, because
`docker stack deploy` does not remove services that are missing from the file unless you pass `--prune`.

## Kubernetes

Both packagings in the repository select modules. See [Get started on Kubernetes](../getting-started/kubernetes.md).

* **Helm** (`deploy/helm/nexid`): set `modules: [oidc, totp, authz-rbac]` in your values, or
  `--set modules="{oidc,totp}"`. The chart resolves requirements and `authz` with the same rules as the services, and
  fails on an unknown name. It renders only the chosen services and puts the resolved list in the `nexid-modules`
  ConfigMap, which every pod reads.
* **Kustomize** (`deploy/k8s`): `base/` is the core, and `components/<module>/` adds one module. To write an overlay
  with the right components and the `Nexid__Modules` value, run:

  ```bash
  python3 scripts/select-modules.py oidc,totp,authz-rbac --kustomize deploy/k8s/overlays/production
  kubectl apply -k deploy/k8s/overlays/production
  ```

## Other platforms

On any other platform, deploy only the services you need. Set `Nexid__Modules` to the same list on every Nexid
container, including the gateway and the authorization services.

## What happens to features of modules that are not deployed

| Where | Behaviour |
|---|---|
| Gateway | Paths of the module answer `404` with a problem whose `code` is `module_not_deployed` and whose `module` names it. Without this, the request would wait for an upstream service that does not exist. |
| Calls between services | Fail at once with `503` (`ModuleNotDeployedExceptionDeployment`). There is no request, no token and no retry, and the calling service handles the failure as it handles any unavailable dependency. |
| `GET /api/platform/modules` | Public. Lists every module with `core`, `deployed`, `kind`, `title` and `requires`, plus `everything`. |
| Admin console | Hides the pages of missing modules: identity providers, SAML, LDAP, Kerberos, SCIM, governance pages and DSAR. **Register application** offers only protocols whose module runs. **Settings → Access control** is hidden without `authz-decision`, and lists only the deployed models. |
| Account pages | **Security** shows passkeys, the authenticator app and linked accounts only when `passkey`, `totp` and `federation` run. **Access** shows requests, approvals and reviews only with `governance`; your entitlements are always shown. **Privacy & data** needs `privacy`. |
| Sign-in page | Offers only the methods that run: passkeys with `passkey`; identity providers with `federation`; SAML providers with `saml`; directory sign-in with `ldap`; Windows sign-in with `kerberos`. |
| App registry | Refuses to register an application whose protocol module is not deployed, for example a SAML application without `saml`. |
| Privacy export | Collects data from the deployed services and lists the others under `notDeployed`. |
| Authorization profile | A tenant's effective models are its enabled models that are deployed. The settings API refuses to enable a model that is not deployed, and warns about one that is enabled but missing. |

### MFA needs `totp` or `passkey`

The second factor comes from an authenticator app (`totp`, which also issues recovery codes) or a passkey (`passkey`). A
passkey sign-in counts as MFA on its own. If a tenant or application requires MFA, deploy at least one of the two. If
neither runs, users who must pass MFA cannot finish signing in.

RADIUS and the LDAP server have no browser, so their MFA is a TOTP code. If you use `radius` or `ldapserver` with MFA,
deploy `totp`.

### Groups are optional

Without `authz-groups`, the decision point asks for no group facts. RBAC, ABAC and ReBAC then evaluate direct
assignments only, with no group expansion. This is not an error and causes no delay. Each authorization service logs
this at start-up:

```text
The Groups service is not deployed: subjects have no groups; RBAC and ABAC evaluate direct assignments only.
```

The console shows the same note under **Settings → Access control**. Without `authz-rbac`, subjects have no roles. The
other models still decide.

### Data of a module you remove

Removing a module stops its service. Its tables stay in the database, so if you deploy the module again, its
configuration and data are back. To delete the data, drop the module's schema as described in
[Configuring the database](database.md).

## Checking a deployment

`python3 scripts/verify-orchestration.py` checks that the following agree with each other:

* the module catalogue (`src/SideCar/Common/Nexid.Common.Application/Deployment/ModuleCatalogDeployment.cs`);
* the service names;
* the Compose profiles;
* the stack;
* the AppHost;
* the Kubernetes files that `scripts/gen-k8s.py` generates.

`tests/Nexid.Tests/Deployment` and `tests/Nexid.Authz.Tests/Deployment` test the parsing, the requirements, the
gateway routes, the fail-fast clients and the behaviour without Groups.

On a running installation, call `GET /api/platform/modules` to see what it runs.

## Related pages

* [Configuring Nexid](configuration.md)
* [Running Nexid in containers](containers.md)
* [Configuring authorization](authorization.md)
* [Docker Compose](../getting-started/docker-compose.md), [Docker Swarm](../getting-started/docker-swarm.md), [Aspire](../getting-started/aspire.md)
