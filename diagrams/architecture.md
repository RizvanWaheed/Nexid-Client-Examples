---
title: Architecture
summary: C4 model (context, container, component, code), Clean Architecture layering and the layered platform view.
kind: diagram
order: 1
---

# Architecture diagrams

These diagrams follow the [C4 model](https://c4model.com): each level zooms into one element of the level above.

## C4 Level 1: system context

Who uses Nexid, and which external systems it depends on or serves.

![C4 Level 1 · System context](svg/c4-context.svg)

## C4 Level 2: containers

The deployable units. Each container is a separate image and Swarm service, and they share one database (PostgreSQL, SQL Server, Oracle or MySQL) with one schema or table prefix each.

![C4 Level 2 · Container diagram](svg/c4-container.svg)

## C4 Level 3: components of a service

The `saml` service as a representative example. Every service has the same four assemblies.

![C4 Level 3 · Components of the saml service](svg/c4-component-saml.svg)

## C4 Level 4: code

The core classes of the SAML SSO use case. The interactor depends only on ports. Infrastructure adapters implement those ports.

```mermaid
classDiagram
    direction LR
    class SamlSsoInteractor {
        +AuthnRequestAsync(tenant, urls, envelope, receivedAt, session) SsoOutcome
        +IdpInitiatedAsync(tenant, urls, applicationId, relayState, session) SsoOutcome
    }
    class ISamlCodec {
        <<interface>>
        +ReadAuthnRequest(SamlEnvelope) SamlAuthnRequest
        +WriteResponse(SamlResponseModel, SamlKeyMaterial) SamlOutbound
        +ReadResponse(SamlEnvelope, SamlResponseExpectations, SamlKeyMaterial) SamlAssertionResult
        +ReadMetadata(xml, identityProvider) SamlMetadataInfo
    }
    class ISamlDbContext {
        <<interface>>
        ServiceProviders
        Participations
        SigningKeys
    }
    class IAppRegistryClient {
        <<interface>>
        +DecideAsync(applicationId, request) AppPolicyDecision
    }
    class SamlServiceProvider {
        +EntityId string
        +AssertionConsumerServices List~AcsEndpoint~
        +NameIdFormat NameIdFormat
        +SignResponse bool
        +SignAssertion bool
        +EncryptAssertion bool
        +AllowIdpInitiated bool
    }
    class SamlParticipation {
        +SessionId Guid
        +UserId Guid
        +ServiceProviderId Guid
        +NameId string
        +SessionIndex string
    }
    class SsoOutcome {
        +Kind SsoOutcomeKind
    }
    class SamlCodec
    class SamlDbContext
    SamlSsoInteractor --> ISamlCodec
    SamlSsoInteractor --> ISamlDbContext
    SamlSsoInteractor --> IAppRegistryClient
    SamlSsoInteractor ..> SsoOutcome : returns
    SamlSsoInteractor ..> SamlServiceProvider : reads
    SamlSsoInteractor ..> SamlParticipation : records for SLO
    SamlServiceProvider "1" --> "*" SamlParticipation
    SamlCodec ..|> ISamlCodec
    SamlDbContext ..|> ISamlDbContext
```

## Clean Architecture

The dependency rule inside every service. `tests/Nexid.Tests/Architecture/LayerRulesTestsArchitecture.cs` fails the build if a project references outwards.

![Clean Architecture of a Nexid service](svg/clean-architecture.svg)

### CQRS request pipeline

Every endpoint binds HTTP and dispatches one command or query. Behaviours wrap every handler; query handlers read through the read-side context (replica when `ConnectionStrings:NexidRead` is set).

![CQRS inside a service](svg/cqrs-pipeline.svg)

### Database providers

One EF Core model per service, adapted to PostgreSQL, SQL Server, Oracle or MySQL by `PortableModelPersistence` and `ISqlDialectProviders`.

![Database providers](svg/database-providers.svg)

## Authorization services: Clean Architecture

The five authorization services follow the same layering with their own building blocks; no project in `src/Services/Authz.*` references an identity project.

![Authorization services · Clean Architecture](svg/authz-clean-architecture.svg)

## Layered platform view

```mermaid
block-beta
  columns 4
  clients["Browsers · applications · NAS · LDAP clients · SCIM clients"]:4
  space:4
  lb["NGINX + Keepalived (TLS, stream proxy)"]:4
  gw["gateway (YARP, context token, CSRF, rate limits)"]:2 spa["Console SPA (Angular 22)"]:1 listeners["ldapserver · radius (host ports)"]:1
  proto["Protocol services<br/>oidc · oauth · saml · wsfed · scim"]:2 auth["Authentication methods<br/>password · totp · passkey · federation · ldap · kerberos"]:2
  core["Identity core<br/>session · appregistry · directory · tenant"]:2 gov["Governance and compliance<br/>governance · audit · privacy"]:2
  authz["Authorization<br/>authz-decision · authz-rbac · authz-groups · authz-abac · authz-rebac"]:4
  pg[("Database (PostgreSQL · SQL Server · Oracle · MySQL): schema or prefix per service (identity + authz_*) + bus outbox")]:3 redis[("Redis")]:1
  clients --> lb
  lb --> gw
```
