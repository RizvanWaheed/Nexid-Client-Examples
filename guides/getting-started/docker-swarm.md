---
title: Docker Swarm
summary: Get started with Nexid on a Docker Swarm cluster behind NGINX.
category: Getting started
order: 3
---

# Get started with Nexid on Docker Swarm

This guide deploys Nexid on a three-node Docker Swarm cluster, with an external PostgreSQL server and NGINX in front. The result is a minimal production-shaped installation. Harden it afterwards with [Configuring Nexid for production](../server/production.md).

## Before you start

**Prerequisites**

* Three Linux hosts running Docker Engine 24 or later, joined in a Swarm with three managers. The examples use `10.0.10.11`–`13`.
* A database reachable from the nodes, with an empty database `nexid` and an account `nexid` that owns it: PostgreSQL 15+ (default), SQL Server 2019+ / Always On, Oracle 19c+ or MySQL 8.0.16+. For an engine other than PostgreSQL, set `DB_PROVIDER` and `DB_CONNECTION` when you deploy the stack (see [Configuring the database](../server/database.md)).
* An NGINX host (or a Keepalived pair) with a TLS certificate for your public host name, for example `id.example.com`.
* A container registry the nodes can pull from.

## Build and publish the images

```bash
export REGISTRY=registry.example.com/nexid TAG=1.0.0
for s in gateway session password totp passkey federation ldap kerberos appregistry oauth oidc saml wsfed \
         ldapserver radius scim directory tenant governance audit privacy; do
  PUSH=1 ./scripts/build-image.sh "$s" "$TAG"
done
```

See [Running Nexid in containers](../server/containers.md) for what each image contains.

## Create the secrets

```bash
openssl rand -base64 48 | docker secret create nexid_internal_key -
printf '%s' 'DbPassw0rdLettersAndDigitsOnly' | docker secret create nexid_db_password -
export OIDC_CERT_PASSWORD="$(openssl rand -hex 24)"
scripts/generate-signing-cert.sh scripts/out "$OIDC_CERT_PASSWORD"
docker secret create nexid_oidc_signing scripts/out/signing.pfx
docker secret create nexid_ldaps_cert ldap.example.com.pfx      # LDAPS certificate (PKCS#12)
docker secret create nexid_krb5_keytab http.keytab              # see Configuring Kerberos
docker secret create nexid_krb5_conf krb5.conf
```

> [!IMPORTANT]
> Use only letters and digits in the database password. The entrypoint substitutes it into the connection string, so separators like `;` or `=` would break it.

> [!NOTE]
> The stack file declares every secret as external, so all six must exist before you deploy. If you don't use Kerberos yet, create placeholder secrets and add the real keytab later.

## Deploy the stack

**Procedure**

1. Set the variables the stack file reads:

   ```bash
   export REGISTRY TAG \
          PG_HOST=10.0.20.10 PUBLIC_ORIGIN=https://id.example.com BASE_DOMAIN=id.example.com \
          SMTP_HOST=smtp.example.com OIDC_CERT_PASSWORD LDAPS_CERT_PASSWORD='…' \
          LDAP_PUBLIC_HOST=ldap.example.com RADIUS_PUBLIC_HOST=radius.example.com
   ```

2. Deploy:

   ```bash
   docker stack deploy --with-registry-auth -c deploy/docker-stack.yml nexid
   ```

   To deploy only some modules, write a stack with just those services and deploy that file instead (see
   [Deploying only the modules you need](../server/deployment-profiles.md)):

   ```bash
   python3 scripts/select-modules.py oidc,totp,saml,authz-rbac -o deploy/docker-stack.selected.yml
   docker stack deploy --with-registry-auth -c deploy/docker-stack.selected.yml nexid
   ```

3. Watch the services converge:

   ```bash
   docker stack services nexid
   ```

## Put NGINX in front

Install `deploy/nginx.conf` on the NGINX host. Adjust the `upstream nexid_gateway` server list and the certificate paths, then reload NGINX. [Using a reverse proxy](../server/reverse-proxy.md) explains each directive.

## Create the first tenant

On an empty database, the `tenant` service creates the first tenant when `Nexid:Bootstrap:AdminPassword` is set. Add it to the `tenant` service for the first start only:

```bash
docker service update --env-add Nexid__Bootstrap__Slug=acme \
  --env-add Nexid__Bootstrap__AdminEmail=admin@example.com \
  --env-add Nexid__Bootstrap__AdminPassword='a-long-temporary-passphrase' nexid_tenant
# after you have signed in and changed the password:
docker service update --env-rm Nexid__Bootstrap__AdminPassword nexid_tenant
```

## Verify the installation

```bash
curl -fsS https://id.example.com/.well-known/openid-configuration | jq .issuer
curl -fsS https://id.example.com/saml/acme/metadata | head -c 200
```

Then sign in at `https://id.example.com/login?tenant=acme`.

## Next steps

* [Configuring Nexid for production](../server/production.md)
* [Concepts for multi-node deployments](../high-availability/concepts.md)
* [Server Administration Guide](../../books/server-admin.md)

## Authorization services

The stack runs `authz-decision`, `authz-rbac`, `authz-groups`, `authz-abac` and `authz-rebac` (images
`nexid-authz-*`, built from the same Dockerfile with `--target service`). Create their key first:

```bash
openssl rand -base64 48 | docker secret create nexid_authz_internal_key -
```

`oauth` and `tenant` also mount this secret, to request token entitlements and to edit the access profile from the
console. See [Configuring authorization](../server/authorization.md).
