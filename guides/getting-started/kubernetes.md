---
title: Kubernetes
summary: Deploy Nexid on Kubernetes with the Helm chart or with Kustomize. You choose the modules, and the deployment adds an ingress, network policies, autoscaling and disruption budgets, and an optional in-cluster Redis.
category: Getting started
order: 4
---

# Get started with Nexid on Kubernetes

Nexid comes with two ways to deploy on Kubernetes. Both are built from the same module catalogue and produce the same
objects:

| | Helm chart | Kustomize |
|---|---|---|
| Where | `deploy/helm/nexid` | `deploy/k8s` (`base`, `components/<module>`, `overlays`) |
| Choosing modules | `modules: [oidc, totp, authz-rbac]` in your values | an overlay listing the module components, written by `scripts/select-modules.py --kustomize` |
| Settings | `values.yaml` | the overlay's `configMapGenerator` and `images` |
| Upgrades and rollbacks | `helm upgrade` / `helm rollback` | `kubectl apply -k`, with your Git history |

Choose one. Either way, you deploy only the modules you need: the core always runs, and every other module is your
choice. See [Deploying only the modules you need](../server/deployment-profiles.md).

## What gets deployed

For each deployed service:

| Object | Purpose |
|---|---|
| Deployment | Non-root containers with a read-only root filesystem, no service-account token and the `RuntimeDefault` seccomp profile. Pods are spread across nodes. Startup, liveness and readiness probes use `/health/live` and `/health/ready`. |
| Service | `ClusterIP` on port 8080, named after the service (`session`, `authz-decision`). The services call each other at `http://<name>:8080`, so the names are not prefixed: install **one Nexid per namespace**. |
| HorizontalPodAutoscaler | Scales on CPU (default 2 to 6 replicas at 70 %). It needs the metrics server. |
| PodDisruptionBudget | Keeps at least one replica during node drains. |

Shared objects:

| Object | Purpose |
|---|---|
| ConfigMaps | `nexid-config` (identity services and gateway), `nexid-authz-config` (authorization services) and `nexid-modules`, which holds `Nexid__Modules` for every service |
| Ingress | `nexid`, which routes to the gateway for the host of the public origin, plus `*.<base domain>` for subdomain tenants |
| `ldapserver-public`, `radius-public` | `LoadBalancer` services for LDAP 389/636 and RADIUS 1812/udp, when those modules are deployed. They use `externalTrafficPolicy: Local` because clients are identified by their address. |
| NetworkPolicies | Deny all inbound traffic, then allow traffic between Nexid pods, from the ingress controller to the gateway, and from clients to the LDAP and RADIUS listeners |
| Redis | One replica without persistence, for evaluation. Use a managed cache in production. |

The database is **not** deployed in the cluster. Nexid connects to the PostgreSQL, SQL Server (including Always On),
Oracle or MySQL server you provide, as it does on Swarm.

## Before you start

* Kubernetes 1.27 or later.
* An ingress controller. The defaults assume ingress-nginx in the `ingress-nginx` namespace.
* A network plugin that enforces NetworkPolicies, such as Calico or Cilium.
* The metrics server, for the autoscalers.
* A load balancer implementation for the LDAP and RADIUS services, if you deploy them: a cloud provider, or MetalLB on
  bare metal.
* A database server, and an empty database named `nexid`. See [Configuring the database](../server/database.md).
* The Nexid images in your registry, named `<registry>/nexid-<service>:<tag>`. The `Dockerfile` header explains how to
  build them. The Kerberos image is built with `--target kerberos`.
* `kubectl`, and Helm 3.14 or later if you use the chart.

## Create the namespace and secrets

The secrets are created outside Helm and Kustomize, so they never appear in a release history or in Git:

```bash
kubectl create namespace nexid

# Internal service tokens (identity and authorization) and the database connection string (password included).
kubectl -n nexid create secret generic nexid-secrets \
  --from-literal=internal-key="$(openssl rand -base64 48)" \
  --from-literal=authz-internal-key="$(openssl rand -base64 48)" \
  --from-literal=db-connection='Host=db.example.internal;Database=nexid;Username=nexid;Password=…'
#  optional: --from-literal=db-read-connection='…;ApplicationIntent=ReadOnly'   (Always On secondary or read replica)

# TLS certificate for the ingress (the public host and, for subdomain tenants, *.id.example.com).
kubectl -n nexid create secret tls nexid-tls --cert=tls.crt --key=tls.key
```

Some modules need secrets of their own:

| Module | Secret | Keys |
|---|---|---|
| `oauth`, `oidc` | `nexid-oidc-signing` | `signing.pfx`, `password` (optional). Create the certificate with `scripts/generate-signing-cert.sh`. |
| `ldapserver` | `nexid-ldaps-cert` | `tls.pfx`, `password` (optional) |
| `kerberos` | `nexid-kerberos` | `http.keytab`, `krb5.conf` |

```bash
kubectl -n nexid create secret generic nexid-oidc-signing --from-file=signing.pfx=scripts/out/signing.pfx --from-literal=password='…'
kubectl -n nexid create secret generic nexid-ldaps-cert --from-file=tls.pfx=ldaps.pfx --from-literal=password='…'
kubectl -n nexid create secret generic nexid-kerberos --from-file=http.keytab --from-file=krb5.conf
```

The connection string goes into the secret whole, password included, because Kubernetes passes secrets to the services
as environment variables. Swarm's `__FROM_FILE__` placeholder is not used here.

## Deploy with Helm

1. Write a values file. This example deploys OpenID Connect, MFA with an authenticator app, SAML and RBAC:

   ```yaml
   # nexid-values.yaml
   modules: [oidc, totp, saml, authz-rbac]
   image:
     registry: registry.example.com
     tag: "1.5.0"
   publicOrigin: https://id.example.com
   baseDomain: id.example.com
   smtp:
     host: smtp.example.com
   database:
     provider: PostgreSql          # SqlServer, Oracle or MySql
   cache:
     redis:
       enabled: false              # production: a managed cache
     settings:
       Kind: Redis
       Endpoints__0: "nexid-cache.example.internal:6380"
       UseTls: "true"
   services:
     gateway:
       hpa: { maxReplicas: 10 }
   ```

2. Install:

   ```bash
   helm upgrade --install nexid deploy/helm/nexid -n nexid -f nexid-values.yaml
   ```

   The chart adds what a module requires: `oidc` brings `oauth`, and `authz-rbac` brings `authz-decision`. A name that
   is not a module fails the install, and the error lists the valid names. The notes printed after the install show
   the resolved list and the secrets that the deployed modules need.

3. To add or remove a module later, change `modules` and run the same command again. Helm creates or deletes the
   module's objects and rolls the other services so they get the new `Nexid__Modules`.

Main values:

| Value | Default | Effect |
|---|---|---|
| `modules` | `["*"]` | Optional modules, as a list or a comma-separated string. `*` means every module; `core` means none. |
| `image.registry`, `image.tag` | `registry.example.com`, chart `appVersion` | Images are `<registry>/nexid-<service>:<tag>`. |
| `publicOrigin`, `baseDomain` | `https://id.example.com`, `id.example.com` | Issuer, links, passkey relying party and ingress hosts. |
| `secrets.existingSecret` | `nexid-secrets` | The secret described above. `secrets.create=true` builds it from values, for evaluation only. |
| `cache.redis.enabled`, `cache.settings` | `true`, `{}` | In-cluster Redis, or the `Cache__*` settings of a managed cache. See [Configuring caching](../server/caching.md). |
| `ingress.*` | nginx, TLS from `nexid-tls`, wildcard host | Ingress class, annotations and certificate. |
| `networkPolicy.*` | enabled | Ingress-controller namespace, and the networks allowed to reach LDAP and RADIUS. |
| `ldapServer.*`, `radius.*` | `LoadBalancer`, `Local` | Public host names and the type, IP and annotations of their services. |
| `defaults.*` | 2 replicas, autoscaler 2–6, disruption budget 1 | Resources, autoscaling, disruption budget, node selector, tolerations, affinity and extra environment for every service. |
| `services.<name>.*` | — | The same keys for a single service. |
| `extraConfig`, `authzExtraConfig` | `{}` | Extra settings for every identity or every authorization service, as `Section__Key: value`. |

## Deploy with Kustomize

1. Write an overlay for your modules. The script resolves requirements and sets `Nexid__Modules`, the images and the
   settings to edit:

   ```bash
   python3 scripts/select-modules.py oidc,totp,saml,authz-rbac \
     --kustomize deploy/k8s/overlays/production --registry registry.example.com --tag 1.5.0
   ```

2. Edit `deploy/k8s/overlays/production/kustomization.yaml`. In the `nexid-config` and `nexid-authz-config` generators,
   set the public origin, base domain, database provider, SMTP host and the LDAP and RADIUS host names. If your ingress
   controller runs in another namespace, patch the `nexid-allow-ingress-controller` network policy. For a managed
   cache, set the `Cache__*` keys and delete the `redis` Deployment and Service with a `$patch: delete` patch.

3. Apply:

   ```bash
   kubectl apply -k deploy/k8s/overlays/production
   ```

`overlays/all` deploys every module, and `overlays/example` deploys a smaller set. To add or remove a module, run the
script again (or edit the `components` list and the `Nexid__Modules` value together), then apply. Because the
ConfigMap names carry a content hash, every service restarts with the new list.

> [!NOTE]
> `deploy/k8s/base`, `deploy/k8s/components` and `deploy/helm/nexid/files` are generated by `scripts/gen-k8s.py` from
> the module catalogue. Do not edit them. Change your overlay or your values instead. If a service needs different
> wiring, change the `SERVICES` table in the script and run it again. `scripts/verify-orchestration.py` and the CI job
> `kubernetes` fail when the generated files are out of date.

## Verify the installation

```bash
kubectl -n nexid get pods -l app.kubernetes.io/part-of=nexid      # every pod Running and Ready
curl -fsS https://id.example.com/health/ready && echo ready
curl -fsS https://id.example.com/api/platform/modules              # what this installation runs
curl -fsS https://id.example.com/.well-known/openid-configuration  # with the oidc module
```

On an empty database, the `tenant` service creates the first tenant and its administrator. Set the password with
`extraConfig: { Nexid__Bootstrap__AdminPassword: … }` (Helm) or in `nexid-config` (Kustomize) for the first start
only, then remove it. See [Configuring Nexid for production](../server/production.md).

## How the platforms compare

| Concern | Docker Swarm | Kubernetes |
|---|---|---|
| Choosing modules | `scripts/select-modules.py` writes a stack | `modules` in the Helm values, or a Kustomize overlay |
| Secrets | Docker secrets and `swarm-entrypoint.sh` | Kubernetes secrets as environment variables and files; the image's default entrypoint |
| Public entry | NGINX + Keepalived, gateway on every node (`mode: global`) | Ingress controller and the `gateway` Service; autoscaled |
| LDAP and RADIUS | `mode: host` ports on every node | `LoadBalancer` services with `externalTrafficPolicy: Local` |
| Network isolation | encrypted overlay network | NetworkPolicies; encrypt traffic between nodes with your network plugin or a service mesh if required |
| Database migrations | each service, under a database lease | the same; replicas that start together wait for the lease |

## Troubleshooting

| Symptom | Cause |
|---|---|
| Pods stay in `CreateContainerConfigError` | A secret or key is missing, such as `nexid-secrets/db-connection`, or `nexid-oidc-signing` with `oidc` deployed. |
| The gateway answers 502 through the ingress | The network policy does not match the ingress controller's namespace. Set `networkPolicy.ingressControllerNamespaceSelector`. |
| `404 module_not_deployed` | The module is not in `modules`. That is expected; add it if you need it. |
| Services log "unknown module(s)" and exit | `Nexid__Modules` contains a typing mistake. Helm and the script reject unknown names, so look for a manual edit of `nexid-modules`. |
| RADIUS rejects every client | The NAS address arrives translated. Keep `externalTrafficPolicy: Local` and route UDP 1812 straight to the load balancer. |
| Autoscalers show `<unknown>` | The metrics server is not installed. |

## Next steps

* [Deploying only the modules you need](../server/deployment-profiles.md)
* [Configuring Nexid for production](../server/production.md)
* [Configuring caching](../server/caching.md) and [Configuring the database](../server/database.md)
