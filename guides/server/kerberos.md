---
title: Configuring Kerberos
summary: Learn how to enable silent Windows sign-in with Kerberos (SPNEGO).
category: Server
order: 12
---

# Configuring Kerberos

With Kerberos, users on domain-joined computers are signed in without typing a password. The browser presents their Windows ticket through SPNEGO (`Authorization: Negotiate`). The `kerberos` service validates the ticket with the MIT Kerberos GSSAPI libraries, using a keytab for the HTTP service principal of your Nexid host.

## Overview

```mermaid
flowchart LR
    DC[Domain controller] -->|"1 setspn / ktpass"| KT["keytab<br/>HTTP/id.example.com@CORP.EXAMPLE.COM"]
    KT -->|"2 Docker secret"| K[kerberos service]
    ADM[Admin] -->|"3 add realm CORP.EXAMPLE.COM"| K
    GPO[GPO / Intune] -->|"4 trust https://id.example.com<br/>for Negotiate"| PC[Domain-joined browser]
    PC -->|"5 Sign in with Windows"| K
```

1. Create a service account and register the SPN. Export a keytab with AES256 enctypes:

   ```powershell
   setspn -S HTTP/id.example.com CORP\svc-nexid
   ktpass /princ HTTP/id.example.com@CORP.EXAMPLE.COM /mapuser CORP\svc-nexid /pass * /crypto AES256-SHA1 /ptype KRB5_NT_PRINCIPAL /out http.keytab
   ```

2. Provide the keytab and `krb5.conf` to the `kerberos` service as Docker secrets `nexid_krb5_keytab` and `nexid_krb5_conf`.
3. In Admin → Windows sign-in, add the realm and choose how users are matched:
   * UPN = e-mail
   * sAMAccountName = user name
   * name + e-mail domain
4. Make sure browsers trust the site for Negotiate:
   * Edge and Chrome: `AuthServerAllowlist`, or the site is in the Intranet zone.
   * Firefox: `network.negotiate-auth.trusted-uris`.
5. Users must already exist in Nexid, for example synced from AD with the LDAP connector. Kerberos counts as a first factor (`amr kerberos`), so per-application MFA still applies.

## Service configuration

The stack mounts the two secrets and points the GSSAPI library at them:

```yaml
kerberos:
  image: ${REGISTRY}/nexid-kerberos:${TAG}      # built with --target kerberos
  secrets:
    - { source: nexid_krb5_keytab, target: http.keytab, mode: 0400 }
    - { source: nexid_krb5_conf, target: krb5.conf }
  environment:
    KRB5_KTNAME: /run/secrets/http.keytab
    KRB5_CONFIG: /run/secrets/krb5.conf
```

A minimal `krb5.conf`:

```ini
[libdefaults]
    default_realm = CORP.EXAMPLE.COM
    dns_lookup_kdc = true
    rdns = false
    permitted_enctypes = aes256-cts-hmac-sha1-96 aes128-cts-hmac-sha1-96
```

> [!IMPORTANT]
> The service principal must match the host name the browser uses: `HTTP/id.example.com`. If tenants use subdomains such as `acme.id.example.com`, register an SPN for each subdomain, or have users start from the main host name.

## Troubleshooting

| Symptom | Cause |
|---|---|
| The browser shows a password prompt instead of signing in | The site is not trusted for Negotiate. Check the browser policy |
| `KRB_AP_ERR_MODIFIED` in the service log | Wrong keytab, or the service account password changed (kvno mismatch). Export a new keytab |
| `Unknown user` after a successful ticket | No Nexid user matches the principal. Check the realm's mapping and that the user exists |
| Works on some PCs only | Clock skew over 5 minutes, or the client got an NTLM token instead of Kerberos (it reached the site by IP or a non-SPN name) |

## Additional resources

* [Server Administration Guide: Windows sign-in](../../books/server-admin.md)
* [Managing keys and secrets](keys-and-secrets.md)
