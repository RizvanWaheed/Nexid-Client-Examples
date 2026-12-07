---
title: Configuring the database
summary: Learn how to run Nexid on PostgreSQL, SQL Server, Oracle or MySQL.
category: Server
order: 7
---

# Configuring the database

Nexid stores all durable state in **one relational database**. The 20 services keep their tables apart, and they share the `bus` tables that hold the event log, the consumer positions and the distributed leases. The engine is selected with one setting, `Database:Provider`, and the same build runs on all four supported engines. This guide covers choosing and connecting an engine, the privileges Nexid needs, what happens at start-up, read replicas and the differences between engines. The [Data Model Guide](../../books/data-model.md) describes every table.

## Supported databases

| `Database:Provider` | Engine | EF Core provider | How services are separated |
|---|---|---|---|
| `PostgreSql` (default) | PostgreSQL 15, 16, 17 | Npgsql.EntityFrameworkCore.PostgreSQL | One schema per service (`directory.Users`) |
| `SqlServer` | SQL Server 2019, 2022, Azure SQL, Always On availability groups | Microsoft.EntityFrameworkCore.SqlServer | One schema per service (`[directory].[Users]`) |
| `Oracle` | Oracle Database 19c, 21c, 23ai | Oracle.EntityFrameworkCore | Table prefix in one schema (`"directory_Users"`) |
| `MySql` | MySQL 8.0.16 or later, 8.4 LTS (InnoDB, utf8mb4) | MySql.EntityFrameworkCore | Table prefix in one database (`` `directory_Users` ``) |

> [!NOTE]
> Oracle and MySQL treat a schema as a user or a database. Instead of asking for 21 users or databases, Nexid keeps all services in one schema and prefixes every table with the service name. PostgreSQL and SQL Server use real schemas. All services of one deployment must use the **same engine and the same database**, because they share the bus tables.

## Selecting the engine

Set the provider and the connection string on every service (environment variables shown):

```bash
Database__Provider=SqlServer
ConnectionStrings__Nexid="Server=tcp:sql.internal,1433;Database=nexid;User Id=nexid;Password=__FROM_FILE__;Encrypt=True"
```

| Setting | Default | Meaning |
|---|---|---|
| `Database:Provider` | `PostgreSql` | `PostgreSql`, `SqlServer`, `Oracle` or `MySql` |
| `Database:ConnectionStringName` | `Nexid` | Primary (read-write) connection string under `ConnectionStrings` |
| `Database:ReadConnectionStringName` | `NexidRead` | Optional read-replica connection string used by query handlers |
| `Database:EnableRetryOnFailure` | `false` | Retry transient errors (failover, deadlock victim, connection reset). Nexid's own transactions run inside the execution strategy, so this is safe. Recommended for Always On and managed databases |
| `Database:MaxRetryCount` / `MaxRetryDelaySeconds` | 6 / 30 | Retry policy |
| `Database:CommandTimeoutSeconds` | provider default | Command timeout |
| `Database:MigrationsAssembly` | none | Assembly with the service's migrations for this engine, for example `Nexid.{Service}.Migrations.{Provider}` |
| `Database:CreateDatabaseIfMissing` | `false` | Create the database itself on first start (development only) |
| `Database:EnableSensitiveDataLogging` | `false` | Log SQL parameter values (development only) |

### Connection strings

| Engine | Example |
|---|---|
| PostgreSQL | `Host=pg.internal;Port=5432;Database=nexid;Username=nexid;Password=__FROM_FILE__;SSL Mode=Require;Maximum Pool Size=50` |
| SQL Server | `Server=tcp:sql.internal,1433;Database=nexid;User Id=nexid;Password=__FROM_FILE__;Encrypt=True;Max Pool Size=50` |
| SQL Server Always On | `Server=tcp:ag-listener.internal,1433;Database=nexid;User Id=nexid;Password=__FROM_FILE__;MultiSubnetFailover=True;Encrypt=True` |
| Oracle | `User Id=nexid;Password=__FROM_FILE__;Data Source=ora.internal:1521/NEXIDPDB;Max Pool Size=50` |
| MySQL | `Server=mysql.internal;Port=3306;Database=nexid;Uid=nexid;Pwd=__FROM_FILE__;SslMode=Required;Maximum Pool Size=50` |

`__FROM_FILE__` is replaced with the `nexid_db_password` Docker secret by the Swarm entrypoint, in both `ConnectionStrings__Nexid` and `ConnectionStrings__NexidRead`.

### Local evaluation

The Compose stack ships one preset per engine:

```bash
docker compose up                                         # PostgreSQL 17 (default, from .env)
docker compose --env-file deploy/db/sqlserver.env up      # SQL Server 2022 Developer
docker compose --env-file deploy/db/oracle.env up         # Oracle Database 23ai Free
docker compose --env-file deploy/db/mysql.env up          # MySQL 8.4 LTS
```

Each preset sets `COMPOSE_PROFILES`, so only the selected database container starts. Compose 2.20 or later is required.

## Privileges

At start-up each service creates its own tables (or applies its migrations). The account therefore needs DDL rights in the target database. Afterwards you can reduce them to data access plus `CREATE TRIGGER`, which the Audit service re-applies at every start.

```sql
-- PostgreSQL
CREATE ROLE nexid LOGIN PASSWORD '…';
CREATE DATABASE nexid OWNER nexid;

-- SQL Server
CREATE LOGIN nexid WITH PASSWORD = '…';
CREATE DATABASE nexid;
ALTER DATABASE nexid SET READ_COMMITTED_SNAPSHOT ON;   -- recommended: readers never wait for writers
USE nexid; CREATE USER nexid FOR LOGIN nexid; ALTER ROLE db_owner ADD MEMBER nexid;

-- Oracle (in the pluggable database)
CREATE USER nexid IDENTIFIED BY "…" QUOTA UNLIMITED ON USERS;
GRANT CREATE SESSION, CREATE TABLE, CREATE TRIGGER, CREATE SEQUENCE TO nexid;

-- MySQL (server started with --log-bin-trust-function-creators=1 when binary logging is on)
CREATE DATABASE nexid CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER 'nexid'@'%' IDENTIFIED BY '…';
GRANT ALL PRIVILEGES ON nexid.* TO 'nexid'@'%';
```

## What happens at start-up

```mermaid
sequenceDiagram
    participant S as Service replica
    participant DB as Database
    S->>DB: connect (retry up to 30 times, 2 s apart), create the database if CreateDatabaseIfMissing
    S->>DB: bus tables exist? If not, create them with the provider DDL
    S->>DB: acquire lease nexid.schema.<service> (bus.leases, conditional UPDATE)
    alt migrations for this provider
        S->>DB: apply pending migrations
    else no migrations yet
        S->>DB: any of the service's tables present?
        S->>DB: none: create every table from the model, then functional indexes (Oracle, MySQL)
        S->>DB: all: add model columns the tables lack, as nullable columns (additive upgrade)
    end
    S->>DB: hardening DDL (Audit: append-only trigger on AuditEvents)
    S->>DB: release the lease
```

Several replicas, and several services, can start at the same time: the lease lets one replica per service create its tables, and concurrent creation of the bus tables is detected and ignored.

When every table of a service exists, the service compares the model with the catalog (`INFORMATION_SCHEMA.COLUMNS`, `information_schema.columns` or `user_tab_columns`) and adds each missing column with `ALTER TABLE … ADD <column> <type> NULL`. Releases only ever add optional columns, and the code reads a missing value as the default. 1.2.0 uses this for the tenant `Localization` document (see [Configuring languages](localization.md)).

> [!WARNING]
> Without migrations, existing columns are never altered or dropped, and only nullable columns are added. Before you upgrade to a version that changes existing columns, create baseline migrations per provider as described in the [Upgrading Guide](../../books/upgrading.md). The start-up account needs `ALTER` on the service tables for the additive upgrade.

## How Nexid stays portable

Everything Nexid needs from the database is expressed through EF Core LINQ, which each provider translates, plus a small dialect for the few places that need raw SQL:

| Concern | How it works on every engine |
|---|---|
| Event log ordering | Producers insert into `bus.events` with `seq = NULL` in their business transaction. A single sequencer (lease `bus.sequencer` + unique index on `seq`) numbers committed rows; consumers read `seq > offset`. A slow transaction can never be skipped |
| Singleton work | Leases in `bus.leases`: a conditional `UPDATE … WHERE owner = me OR expires_at < now`, or an `INSERT` whose primary key settles races (event sequencer, consumers, LDAP sync, audit retention, schema creation) |
| Work queues | Webhook deliveries are claimed one by one with a conditional `UPDATE` of `LockedUntil` |
| Audit hash chain | Unique `(TenantId, Sequence)`; a concurrent append fails on commit and is retried against the new head |
| Case-insensitive search | `LOWER(column) LIKE LOWER(pattern)` |
| Partial unique indexes | Filtered indexes on PostgreSQL and SQL Server; functional unique indexes on Oracle and MySQL, created after the tables |
| JSON documents and lists | Native JSON mapping where available; a JSON text column with a value converter on MySQL (and for lists on Oracle) |
| Long text | `text` / `nvarchar(max)` / `longtext`; on Oracle, payload-like columns are `NCLOB` instead of the default `NVARCHAR2(2000)` |
| Index key limits | Indexed strings get an index-safe length (SQL Server and Oracle 450, MySQL 255); on MySQL, long identifier columns are stored as ASCII (`ascii_bin`) so keys stay under 3072 bytes |
| Time stamps | `timestamptz`, `datetimeoffset`, `TIMESTAMP WITH TIME ZONE`; UTC `DATETIME(6)` on MySQL |
| Audit immutability | Append-only trigger: PL/pgSQL, T-SQL `INSTEAD OF`, PL/SQL, MySQL `SIGNAL` |

The test suite builds every service model for every engine and generates its DDL (`Persistence/ProviderModelTests`), so an unsupported mapping fails in CI rather than at deployment.

## Read replicas (CQRS read side)

Every HTTP endpoint dispatches a command or a query. Query handlers resolve the service's DbContext with `[FromKeyedServices(DataSources.Read)]`. When `ConnectionStrings:NexidRead` is set, that context is a no-tracking context on the replica; otherwise it is the primary context.

```bash
# SQL Server Always On: queries go to a readable secondary through the listener
ConnectionStrings__Nexid="Server=tcp:ag-listener,1433;Database=nexid;…;MultiSubnetFailover=True"
ConnectionStrings__NexidRead="Server=tcp:ag-listener,1433;Database=nexid;…;MultiSubnetFailover=True;ApplicationIntent=ReadOnly"

# PostgreSQL: a hot standby (or a pooler pointing at the standbys)
ConnectionStrings__NexidRead="Host=pg-standby.internal;Database=nexid;Username=nexid;Password=__FROM_FILE__;Target Session Attributes=prefer-standby"
```

| Topic | Guidance |
|---|---|
| Replication lag | Queries may briefly lag behind commands. The admin UI tolerates this; integrations that read their own writes should use the command's response |
| What stays on the primary | Commands, event consumers, the sequencer, leases, start-up DDL, and services called by query handlers (they use the primary context) |
| Always On | Configure read-only routing on the availability group. `ApplicationIntent=ReadOnly` requests it |

## Engine notes

* **SQL Server:** turn on `READ_COMMITTED_SNAPSHOT`, otherwise the sequencer waits on uncommitted outbox rows. TRUNCATE cannot be trapped by a trigger, so deny `ALTER` on `audit.AuditEvents` to the application login after the first start. Indexes on columns longer than 850 characters (SAML entity IDs) are created with a size warning; values that long are rejected on insert.
* **Oracle:** an empty string is stored as NULL, so a required (NOT NULL) text column rejects `""`. Extensions must not rely on `""` being distinct from NULL. Identifiers longer than 30 bytes need `COMPATIBLE` 12.2 or later.
* **MySQL:** binary logging requires `log_bin_trust_function_creators=1` for the audit triggers. Comparisons on ASCII identifier columns are case-sensitive (`ascii_bin`), which matches PostgreSQL.
* **PostgreSQL:** unchanged from earlier releases, apart from the bus tables (see the [Upgrading Guide](../../books/upgrading.md)).

## Operations

* **Backups:** one database holds everything, so one consistent backup covers all services: `pg_basebackup` + WAL archiving, SQL Server full + log backups (or the availability group's), RMAN, or MySQL binlog-based PITR.
* **Moving a service to its own database:** possible, but every service must still reach the shared bus tables. Keep the bus on the shared database.
* **Sizing:** the busiest tables are the audit events, `bus.events`, the user sessions and the OAuth tokens. Partition the audit events by month at very high volume.

## Additional resources

* [Data Model Guide](../../books/data-model.md)
* [Server Developer Guide: CQRS and persistence](../../books/server-developer.md)
* [Backup and disaster recovery](../high-availability/backup-restore.md)
