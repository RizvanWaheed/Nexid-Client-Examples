---
title: Backup and disaster recovery
summary: Learn how to back up and restore a Nexid installation.
category: High availability
order: 4
---

# Backup and disaster recovery

Everything that must survive a disaster lives in two places: the database (PostgreSQL, SQL Server, Oracle or MySQL) and the Docker secrets. The services and Redis are disposable.

## What to back up

| Item | Contains | How |
|---|---|---|
| `nexid` database | All data, per-tenant SAML keys, Data Protection key rings, the audit chain, the event log | PostgreSQL: `pg_basebackup` + WAL archiving (pgBackRest, WAL-G). SQL Server: full + log backups (or the availability group). Oracle: RMAN. MySQL: full backup + binlog |
| Docker secrets | Internal key, DB password, token signing certificate, LDAPS certificate, Kerberos keytab | Keep the originals in your vault. Swarm cannot export them |
| Stack definition | `deploy/docker-stack.yml`, environment variables, `nginx.conf`, Keepalived configuration | Version control |
| Redis | Nothing durable | Not backed up |

> [!WARNING]
> Data Protection key rings are stored in each service's schema. A restore that loses them makes encrypted values unreadable: IdP client secrets, RADIUS shared secrets and the LDAP connector password. Always restore the whole database to one point in time.

## Targets and procedure

| Target | Value |
|---|---|
| RPO | ≤ 5 min (WAL archiving) |
| RTO | ≤ 1 h (restore + stack deploy) |
| Backup | `pg_basebackup` daily + continuous WAL to object storage; Docker secrets exported to the vault |
| Restore test | monthly into an isolated stack |

![Backup and disaster recovery](../../diagrams/svg/dr-backup.svg)

Everything that must survive a disaster is in the database or in the Docker secrets: data, keys, Data Protection rings and the event log. Redis does not need backups.

## Restore procedure

**Procedure**

1. Provision the database server and restore the latest full backup, then replay the log (WAL, transaction log, archived redo or binlog) to the target time.
2. Recreate the Docker secrets from your vault, under the same names.
3. Deploy the stack with the same image tag that ran before the incident.
4. Verify:

   ```bash
   curl -fsS https://id.example.com/.well-known/openid-configuration | jq .issuer
   curl -fsS -b "nexid_session=…" https://id.example.com/api/admin/audit/verify   # as an administrator
   ```

5. Check event lag (see [Logging, monitoring and alerts](../server/observability.md)). Consumers resume from `bus.consumer_offsets`.

## Additional resources

* [Configuring the database](../server/database.md)
* [Operational runbooks](../operations/runbooks.md)
