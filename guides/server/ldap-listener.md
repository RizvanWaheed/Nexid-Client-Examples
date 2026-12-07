---
title: Configuring the LDAP listener
summary: Learn how to run the LDAPv3 server that legacy applications bind to.
category: Server
order: 10
---

# Configuring the LDAP listener

The `ldapserver` service exposes a read-only LDAPv3 directory. Applications that only speak LDAP, such as Jenkins, GitLab or pfSense, bind to it, and each application sees only its assigned users. This guide covers the server side: ports, certificates, limits and publishing. To connect an application, see [LDAP server](../../books/securing-apps.md) in the Securing Applications Guide.

## Ports

| Container port | Published | Protocol | Setting |
|---|---|---|---|
| `3389` | `389` | LDAP with StartTLS | `Nexid:LdapServer:Port` (empty disables it) |
| `3636` | `636` | LDAPS | `Nexid:LdapServer:TlsPort` (needs a certificate) |

The service runs **globally in host mode**, one replica per node, so clients can reach any node directly or through a TCP load balancer:

```yaml
ldapserver:
  ports:
    - { target: 3389, published: 389, protocol: tcp, mode: host }
    - { target: 3636, published: 636, protocol: tcp, mode: host }
  deploy:
    mode: global
    update_config: { parallelism: 1, order: stop-first, failure_action: rollback }
```

> [!NOTE]
> Host-mode ports can't be bound twice on one node, so updates use `order: stop-first`. Each node is briefly unavailable during an update. Clients with a list of servers, or a TCP load balancer, fail over to another node.

## Settings

| Key | Default | Description |
|---|---|---|
| `Nexid:LdapServer:Suffix` | `dc=nexid` | Root of the tree. Tenants are `dc={tenant},{suffix}` and applications are `o={app},dc={tenant},{suffix}` |
| `Nexid:LdapServer:RequireSecureBind` | `true` | Refuse simple binds without TLS (`confidentialityRequired`) |
| `Nexid:LdapServer:CertificatePath`, `CertificatePassword` | — | PKCS#12 certificate for LDAPS and StartTLS |
| `Nexid:LdapServer:PublicHost`, `PublicPort`, `PublicTlsPort` | `localhost`, `389`, `636` | Shown to administrators on the application's LDAP tab |
| `Nexid:LdapServer:MaxConnections` | `2000` | Concurrent connections per replica |
| `Nexid:LdapServer:IdleTimeoutSeconds` | `300` | Close idle connections |
| `Nexid:LdapServer:MaxMessageBytes` | `262144` | Largest request accepted |
| `Nexid:LdapServer:MaxSizeLimit` | `5000` | Maximum entries per search (paged results can go beyond it page by page) |
| `Nexid:LdapServer:CacheSeconds` | `60` | Lifetime of the cached directory view per application |
| `Nexid:LdapServer:MaxFailedBinds` | `5` | Failed binds after which the connection is closed |

## Directory layout

A read-only LDAPv3 directory. Each LDAP application sees **only its own subtree**, containing its assigned users and its released attributes.

```mermaid
flowchart TB
    R["dc=nexid"] --> T["dc=acme"]
    T --> A1["o=vpn"]
    T --> A2["o=wiki"]
    A1 --> SA["cn=svc-vpn<br/>(service account)"]
    A1 --> U["ou=users"]
    A1 --> G["ou=groups"]
    U --> U1["uid=alice<br/>inetOrgPerson"]
    U --> U2["uid=bob"]
    G --> G1["cn=vpn-admins<br/>groupOfNames<br/>member: uid=alice,…"]
```

## Security behaviour

* Service accounts authenticate with generated secrets, stored as PBKDF2 hashes. Rotate them on the application's LDAP tab.
* User binds go through the same policy decision as every other protocol: suspended users, unassigned users and disallowed sign-in methods are refused.
* If the application requires MFA, the user appends the 6-digit code to the password.
* All writes (add, modify, delete, modify DN) return `unwillingToPerform`.
* Successful user binds are audited as `user.login.succeeded` with `method: ldap_bind`, and failed binds as `ldap.bind.failed`.

## Verify

```bash
openssl s_client -connect ldap.example.com:636 </dev/null | head -5
ldapsearch -H ldaps://ldap.example.com -x -D "cn=svc-vpn,o=vpn,dc=acme,dc=nexid" -W -b "o=vpn,dc=acme,dc=nexid" "(uid=alice)"
```

## Additional resources

* [Configuring TLS](tls.md)
* [Using a reverse proxy](reverse-proxy.md)
