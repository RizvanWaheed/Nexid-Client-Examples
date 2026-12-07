---
title: Database and ERD
summary: Schema map, logical model, the event log and a generated crow's-foot ERD for every schema, identity and authorization.
kind: diagram
order: 4
---

# Database diagrams

All per-schema ERDs are *generated* from the EF Core `DbContext` classes and the entity classes:
* column types are shown as mapped on PostgreSQL (the default engine); see [Configuring the database](../guides/server/database.md) for SQL Server, Oracle and MySQL
* `PK`, `FK` and `UK` come from `HasKey`, `HasForeignKey` and `IsUnique()`
* `varchar(n)` comes from `HasMaxLength`

Solid relationship lines are configured foreign keys. Dashed lines are conventional `…Id` references inside a schema.

## Schemas and tables *(generated)*

![Database: schemas and tables](svg/erd-overview.svg)

## Logical model across services

![Logical data model across services](svg/erd-logical.svg)

## Event log: bus

![Schema bus](svg/erd-bus.svg)

## Identity core

### directory

![Schema directory](svg/erd-directory.svg)

### tenant

![Schema tenant](svg/erd-tenant.svg)

### appregistry

![Schema appregistry](svg/erd-appregistry.svg)

### session

![Schema session](svg/erd-session.svg)

## Authentication methods

### password

![Schema password](svg/erd-password.svg)

### totp

![Schema totp](svg/erd-totp.svg)

### passkey

![Schema passkey](svg/erd-passkey.svg)

### federation

![Schema federation](svg/erd-federation.svg)

### ldap

![Schema ldap](svg/erd-ldap.svg)

### kerberos

![Schema kerberos](svg/erd-kerberos.svg)

## Protocol services

### oauth

The OpenIddict tables (applications, authorizations, scopes, tokens) are managed by the library, and are shown as configured in `OAuthDbContextPersistence`.

![Schema oauth](svg/erd-oauth.svg)

### saml

![Schema saml](svg/erd-saml.svg)

### wsfed

![Schema wsfed](svg/erd-wsfed.svg)

### ldapserver

![Schema ldapserver](svg/erd-ldapserver.svg)

### radius

![Schema radius](svg/erd-radius.svg)

### scim

![Schema scim](svg/erd-scim.svg)

## Governance and compliance

### governance

![Schema governance](svg/erd-governance.svg)

### audit

![Schema audit](svg/erd-audit.svg)

### privacy

![Schema privacy](svg/erd-privacy.svg)

## Authorization

Five services in `src/Services/Authz.*`, each with its own schema (`authz_*`; table prefix on Oracle and MySQL) in the same
database. Every schema also has the platform tables `revisions` (per-tenant revision counter) and `changes` (change log), and
the shared `authz_meta.leases` table coordinates background work. Relationship tuples are versioned (MVCC): a deleted
relationship keeps its row with `DeletedRevision` until history retention removes it.

### authz_decision

Bindings, settings, the per-organisation **access profile** and the decision log.

![Schema authz_decision](svg/erd-authz_decision.svg)

### authz_rbac

![Schema authz_rbac](svg/erd-authz_rbac.svg)

### authz_groups

![Schema authz_groups](svg/erd-authz_groups.svg)

### authz_abac

![Schema authz_abac](svg/erd-authz_abac.svg)

### authz_rebac

![Schema authz_rebac](svg/erd-authz_rebac.svg)

