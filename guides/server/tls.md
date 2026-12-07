---
title: Configuring TLS
summary: Learn how to secure every listener with TLS.
category: Server
order: 6
---

# Configuring TLS

Nexid exposes three kinds of listeners: HTTPS, LDAP and RADIUS. This guide shows where TLS terminates for each one, and which certificates you need.

## Where TLS terminates

```mermaid
flowchart LR
    B[Browsers, apps, SCIM clients] -- "HTTPS (public certificate)" --> N[NGINX]
    N -- "HTTP on the LB subnet" --> G[gateway :8080]
    G -- "HTTP on the encrypted overlay" --> S[services]
    L[LDAP clients] -- "LDAPS 636 or StartTLS on 389<br/>(nexid_ldaps_cert)" --> LS[ldapserver]
    NAS[VPN, Wi-Fi, firewalls] -- "RADIUS 1812/udp<br/>shared secret + Message-Authenticator" --> R[radius]
    S -- "TLS (sslmode=require)" --> PG[(PostgreSQL)]
```

| Listener | Certificate | Configured in |
|---|---|---|
| HTTPS 443 | Public certificate for `id.example.com` (and `*.id.example.com` for subdomain tenants) | NGINX |
| LDAPS 636 / StartTLS 389 | Certificate for the LDAP host name, as a PKCS#12 file | `Nexid:LdapServer:CertificatePath`, secret `nexid_ldaps_cert` |
| Service-to-service | None. The Swarm overlay network is encrypted (IPsec) | `driver_opts: encrypted: "true"` on the `backend` network |
| PostgreSQL | Server certificate on PostgreSQL | `SSL Mode=Require` in `ConnectionStrings:Nexid` |
| RADIUS | Not TLS. Protected by the per-NAS shared secret and the Message-Authenticator attribute | Admin console |

> [!NOTE]
> The token-signing certificate (`nexid_oidc_signing`) is not a TLS certificate. It signs tokens and can be self-signed. See [Managing keys and secrets](keys-and-secrets.md).

## Configure the LDAPS certificate

**Prerequisites**

* A certificate whose subject alternative name is the host name LDAP clients use, for example `ldap.example.com`. Your clients must trust its issuing CA.

**Procedure**

1. Package the certificate and key as PKCS#12:

   ```bash
   openssl pkcs12 -export -in ldap.crt -inkey ldap.key -certfile ca-chain.crt -out ldap.pfx -passout pass:"$LDAPS_CERT_PASSWORD"
   ```

2. Create the secret and deploy:

   ```bash
   docker secret create nexid_ldaps_cert ldap.pfx
   docker stack deploy -c deploy/docker-stack.yml nexid
   ```

   The stack mounts the secret at `/run/secrets/nexid_ldaps_cert`, and sets `Nexid__LdapServer__CertificatePath` and `Nexid__LdapServer__CertificatePassword`.

**Verification**

```bash
openssl s_client -connect ldap.example.com:636 -servername ldap.example.com </dev/null | openssl x509 -noout -subject -dates
ldapsearch -H ldap://ldap.example.com -ZZ -x -D "cn=svc,o=vpn,dc=acme,dc=nexid" -W -b "o=vpn,dc=acme,dc=nexid" -s base
```

With `Nexid:LdapServer:RequireSecureBind=true` (the default), a simple bind without TLS is refused with `confidentialityRequired`.

## Encrypt database connections

Add `SSL Mode=Require` (or `VerifyFull` with `Root Certificate=/path/ca.crt`) to the connection string:

```bash
ConnectionStrings__Nexid="Host=pg.internal;Database=nexid;Username=nexid;Password=__FROM_FILE__;SSL Mode=VerifyFull;Root Certificate=/run/secrets/pg_ca"
```

## Additional resources

* [Using a reverse proxy](reverse-proxy.md)
* [Configuring the LDAP listener](ldap-listener.md)
