---
title: Managing keys and secrets
summary: Learn which keys Nexid uses, where they are stored and how to rotate them.
category: Server
order: 9
---

# Managing keys and secrets

Nexid uses several independent keys. Some are infrastructure secrets that you provide as Docker secrets. Others are managed by Nexid inside the database. This guide lists all of them and explains how to rotate each one.

## Key inventory

| Secret / key | Used by | Storage | Rotation |
|---|---|---|---|
| `nexid_internal_key` (≥ 256-bit) | all | Docker secret | Coordinated restart (tokens live 2 min) |
| `nexid_db_password` | all | Docker secret | DB role password change + secret update |
| `nexid_oidc_signing` (PKCS#12, RSA) | oidc, oauth | Docker secret | Replace the secret and redeploy `oidc` and `oauth` together. One certificate is active at a time, so tokens signed by the old key stop validating after the switch |
| `nexid_ldaps_cert` (PKCS#12) | ldapserver | Docker secret | Replace secret, rolling update |
| `nexid_krb5_keytab`, `nexid_krb5_conf` | kerberos | Docker secret | New keytab (kvno) when the service account password changes |
| Public TLS certificate | NGINX | file / ACME | Automatic renewal |
| SAML / WS-Fed tenant signing keys | saml, wsfed | DB, private key encrypted with Data Protection | Automatic 30 days before expiry, or manual from the admin console |
| Data Protection key rings | each service | `data_protection_keys` in its schema | Automatic, every 90 days |
| OAuth client secrets, LDAP service-account passwords, SCIM tokens | oauth, ldapserver, scim | hashed | Rotated by administrators |
| RADIUS shared secrets, IdP client secrets, LDAP connector bind password | radius, federation, ldap | Data Protection | Administrators |

```bash
openssl rand -base64 48 | docker secret create nexid_internal_key -
scripts/generate-signing-cert.sh scripts/out "$OIDC_CERT_PASSWORD" && docker secret create nexid_oidc_signing scripts/out/signing.pfx
docker secret create nexid_ldaps_cert ldap.example.com.pfx
docker secret create nexid_krb5_keytab http.keytab
docker secret create nexid_krb5_conf krb5.conf
```

## How the keys are used

![Key and token hierarchy](../../diagrams/svg/key-hierarchy.svg)

## Rotate the token signing certificate

Relying parties download the JWKS from `/.well-known/jwks` and cache it. Most refresh it automatically when they see an unknown key ID.

**Procedure**

1. Generate a new certificate:

   ```bash
   scripts/generate-signing-cert.sh ./certs-2027 "$NEW_PASSWORD"
   docker secret create nexid_oidc_signing_2027 certs-2027/signing.pfx
   ```

2. Update the `oidc` and `oauth` services to use the new secret, and redeploy them as a rolling update:

   ```bash
   docker service update --secret-rm nexid_oidc_signing \
     --secret-add source=nexid_oidc_signing_2027,target=nexid_oidc_signing \
     --env-add Nexid__Signing__SigningCertificatePassword="$NEW_PASSWORD" nexid_oidc
   ```

   Run the same command for `nexid_oauth`.

3. Tokens that the old key issued are no longer verifiable once the old key leaves the JWKS. Do the switch during a quiet period, or wait until access tokens expire.

> [!NOTE]
> `Nexid:Signing` holds one signing certificate. A zero-downtime rotation would publish the next key in the JWKS before it starts signing, but that needs an additional certificate setting, which Nexid does not have yet. Until it does, rotate during a quiet period.

## Rotate the internal key

Context tokens live 2 minutes and service tokens are minted per call. Update the secret on all services together:

```bash
openssl rand -base64 48 | docker secret create nexid_internal_key_v2 -
for s in $(docker stack services nexid --format '{{.Name}}'); do
  docker service update --secret-rm nexid_internal_key --secret-add source=nexid_internal_key_v2,target=nexid_internal_key "$s" &
done; wait
```

Until every replica is updated, calls between old and new replicas fail with `401`. Schedule a short maintenance window.

## Rotate a tenant's SAML signing key

Tenant administrators can rotate it in the admin console under **SAML federation → Rotate now**, or with `POST /api/admin/saml/signing-key/rotate`. The previous key stays in the metadata, so service providers that refresh metadata keep working. Service providers that pin certificates must be updated.

## Additional resources

* [Configuring TLS](tls.md)
* [Operational runbooks](../operations/runbooks.md)
