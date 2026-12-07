---
title: Upgrading Guide
summary: Upgrade Nexid safely: versioning, database migrations, event compatibility and rolling updates.
kind: book
order: 7
---

# Upgrading Guide

This guide explains how Nexid versions are numbered, what can change between versions, and how to upgrade a running installation without downtime. Read the release notes of every version between your current one and the target before you start.

## Versioning policy

Nexid uses semantic versioning for the platform as a whole. All services in a release share one version and one image tag.

| Change | Example | What it means for you |
|---|---|---|
| Patch `1.0.x` | Bug and security fixes | Rolling update. No schema changes, or only additive ones |
| Minor `1.x.0` | New features, new endpoints, new event types | Rolling update. Additive, backward-compatible schema changes |
| Major `x.0.0` | Removed endpoints or settings, incompatible events or schemas | Planned upgrade following that version's chapter in this guide |

Public contracts are kept stable within a major version:
* the protocol endpoints
* the Administration and Account REST APIs
* configuration keys
* audit event types

The internal service API and the `bus` event payloads are internal. They can change in any version, but always in a way that lets old and new replicas run side by side during a rolling update.

## Before you upgrade

**Procedure**

1. Read the release notes and the upgrade chapter for every version you skip.
2. Take a database backup and confirm it restores (see [Backup and disaster recovery](../guides/high-availability/backup-restore.md)).
3. Check that the event bus is healthy, with no growing lag and no new dead letters (see [Logging, monitoring and alerts](../guides/server/observability.md)).
4. Build and push the images of the new version under a new tag. Never reuse a tag.
5. Upgrade a staging installation first, with production-like data.

## Rolling upgrade

```mermaid
sequenceDiagram
    participant Op as Operator
    participant SW as Docker Swarm
    participant PG as PostgreSQL
    Op->>SW: export TAG=1.1.0 and docker stack deploy
    loop each service, one task at a time
        SW->>SW: start the new task (start-first)
        SW->>PG: the new task applies its pending migrations (schema lease)
        SW->>SW: stop an old task
    end
    Note over SW,PG: old and new tasks share the database and the event bus during the update
    Op->>Op: verify, then watch errors and event lag for 30 minutes
```

```bash
export TAG=1.1.0
docker stack deploy --with-registry-auth -c deploy/docker-stack.yml nexid
watch docker stack services nexid
```

Swarm rolls back a service automatically if its new tasks fail to start (`failure_action: rollback`). To roll back by hand:

```bash
docker service rollback nexid_saml
```

> [!WARNING]
> A rollback restores the old images, but not the database. Because migrations within a major version are additive only, old images keep working against the newer schema. Never roll back across a major version without restoring the database.

## Database migrations

### Current state

Nexid 1.0 ships **without** EF Core migrations. On an empty database each service creates its tables from the model, under a lease in `bus.leases`. Once a service's schema exists, it is never changed automatically. This is fine for a first installation, but before the first version that changes a model, each service needs a **baseline migration**.

```mermaid
flowchart TD
    S[Service starts] --> M{Migrations in the assembly?}
    M -->|no| E{Schema exists?}
    E -->|no| C[Create the schema from the model]
    E -->|yes| N[Leave the schema as it is]
    M -->|yes| A[Apply pending migrations<br/>EF __ef_migrations in the service schema]
```

### Creating the baseline migrations

Do this once, on the version that is currently deployed, before any model changes.

**Procedure**

1. Install the EF Core tools: `dotnet tool install --global dotnet-ef`. The service's Api project must reference `Microsoft.EntityFrameworkCore.Design`. Some already do. For the others, add `<PackageReference Include="Microsoft.EntityFrameworkCore.Design" PrivateAssets="all" />`. The version comes from `Directory.Packages.props`.
2. Migrations are SQL-specific, so keep **one migrations project per engine you deploy** (for example `Nexid.Directory.Migrations.SqlServer`, a class library that references the service's Infrastructure project and `Microsoft.EntityFrameworkCore.Design`). Reference it from the service's Api project and set `Database:MigrationsAssembly=Nexid.{Service}.Migrations.{Provider}`. For a single-engine deployment you can instead keep the migrations in the Infrastructure project. Add the baseline migration with the provider selected:

   ```bash
   dotnet ef migrations add Baseline \
     --project src/Services/Directory/Nexid.Directory.Infrastructure \
     --startup-project src/Services/Directory/Nexid.Directory.Api \
     --output-dir Persistence/Migrations \
     -- --Database:Provider=SqlServer --Database:MigrationsAssembly=Nexid.Directory.Migrations.SqlServer
   ```

   Repeat for every service with a schema, and for every engine you support (`--project` pointing at that engine's migrations project). The engine-specific functional indexes (Oracle, MySQL) and the audit triggers are created by the initializer, not by migrations.

3. Existing installations already have these tables, so mark the baseline as applied instead of running it. The history table is `__ef_migrations` in the service schema (PostgreSQL, SQL Server) or `<service>___ef_migrations` (Oracle, MySQL):

   ```sql
   -- PostgreSQL
   CREATE TABLE IF NOT EXISTS directory."__ef_migrations" ("MigrationId" varchar(150) PRIMARY KEY, "ProductVersion" varchar(32) NOT NULL);
   INSERT INTO directory."__ef_migrations" VALUES ('<timestamp>_Baseline', '10.0.12') ON CONFLICT DO NOTHING;
   ```

   Use the migration ID that `dotnet ef migrations list` prints, and the service's own schema.

4. Release this as a patch version. From then on, every model change ships as a normal migration.

### Writing compatible migrations

During a rolling update, old and new code run against the same schema. Use the expand-and-contract pattern:

| Step | Release | Example |
|---|---|---|
| Expand | N | Add the new nullable column or table. New code writes both the old and new shape |
| Migrate data | N (background) or N+1 | Back-fill the new column |
| Switch | N+1 | Read from the new shape only |
| Contract | N+2 | Drop the old column |

Never rename or drop a column, or add a `NOT NULL` column without a default, in the same release that stops using the old one.

## Upgrading to 1.4: authorization services

Nexid 1.4 adds the authorization services (`authz-decision`, `authz-rbac`, `authz-groups`, `authz-abac`, `authz-rebac`).
Nothing changes for existing tokens and applications until an organisation configures them.

1. Create the authorization key: `openssl rand -base64 48 | docker secret create nexid_authz_internal_key -`.
2. Build and push the five images (`--target service`, `PROJECT=src/Services/Authz.<Model>/Nexid.Authz.<Model>.Api/…`).
3. Deploy the new stack file: it adds the five services and mounts the key on `oauth` and `tenant`. Each service creates
   its schema (`authz_*`) at first start under a lease; no existing table changes.
4. The OAuth service registers the scopes `authz.check`, `authz.read`, `authz.admin` (audience `nexid-authz`) and
   `authz.entitlements` at start-up.
5. Organisations start with every model enabled and entitlement delivery **api** (nothing added to tokens).

To stay identity-only, leave the `authz-*` services out and set `Nexid__Authorization__Enabled=false` on `oauth` and
`tenant` (or simply do not mount the key: outside Development the bridge stays off without it).

## Upgrading to 1.1: event log and leases

Nexid 1.1 orders the event log with a sequencer instead of PostgreSQL transaction ids, so it runs on every supported engine. Existing PostgreSQL installations convert the `bus` tables once, with all services stopped (`docker service scale` to 0, or `docker compose stop`):

```sql
BEGIN;
-- 1. number every existing event in commit order
ALTER TABLE bus.events ADD COLUMN seq bigint;
WITH o AS (SELECT id, row_number() OVER (ORDER BY tx_id, id) AS n FROM bus.events)
UPDATE bus.events e SET seq = o.n FROM o WHERE e.id = o.id;
-- 2. translate each consumer position (tx_id, id) into a sequence number
ALTER TABLE bus.consumer_offsets ADD COLUMN last_seq bigint NOT NULL DEFAULT 0;
UPDATE bus.consumer_offsets c
   SET last_seq = COALESCE((SELECT max(e.seq) FROM bus.events e WHERE (e.tx_id, e.id) <= (c.last_tx::xid8, c.last_id)), 0);
ALTER TABLE bus.consumer_offsets DROP COLUMN last_tx, DROP COLUMN last_id;
-- 3. new indexes, drop the transaction-id column
DROP INDEX IF EXISTS bus.ix_events_tx_id;
ALTER TABLE bus.events DROP COLUMN tx_id;
CREATE UNIQUE INDEX ux_events_seq ON bus.events (seq);
CREATE INDEX ix_events_type_seq ON bus.events (type, seq);
CREATE INDEX ix_events_occurred_at ON bus.events (occurred_at);
CREATE INDEX IF NOT EXISTS ix_dead_letters_failed_at ON bus.dead_letters (failed_at);
-- 4. leases replace advisory locks
CREATE TABLE bus.leases (name varchar(200) PRIMARY KEY, owner varchar(200) NOT NULL, expires_at timestamptz NOT NULL);
COMMIT;
```

Then start the services. The audit service adds its new append-only trigger next to the old one; you can drop the old trigger and function (`trg_audit_no_update_delete`, `trg_audit_no_truncate`, `audit.nexid_audit_immutable`) afterwards.

Moving an existing installation **to another engine** is a data migration: export each service's tables and the audit chain with your ETL tool of choice into a fresh database created by 1.1 on the target engine, with the services stopped. The bus tables do not need to be copied once all consumers have caught up.

## Event compatibility

Services exchange events through `bus.events`, and a consumer may read events written by an older or newer version.

* Add properties only. Consumers must ignore unknown properties and tolerate missing ones (`System.Text.Json` does both by default).
* Never change the meaning or type of an existing property. Publish a new event type instead.
* Keep handling a retired event type for one minor version, so events still in the log are processed.
* Events are kept for `Nexid:Retention:BusEventDays`, 14 by default. A service that stays offline longer than that misses events. Upgrade within the retention window.

## Keys and configuration

* Keep every Docker secret and the token signing certificate. A new signing certificate invalidates issued tokens, so rotate it separately (see [Managing keys and secrets](../guides/server/keys-and-secrets.md)).
* Compare the [All configuration](../reference/all-configuration.md) reference of both versions. New settings have safe defaults. Renamed settings are listed in the release notes and keep their old name for one minor version.

## Upgrading to 1.0

1.0 is the first release, so there is nothing to migrate. For a new installation, follow [Get started on Docker Swarm](../guides/getting-started/docker-swarm.md), then create the baseline migrations described above before you upgrade to 1.0.1.
