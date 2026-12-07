---
title: Data Model Guide
summary: Schemas, entity-relationship diagrams, data flows and retention of every service.
kind: book
order: 5
---

# Data Model Guide

Nexid uses **one database with one schema per service** on PostgreSQL and SQL Server, or **one schema with a table prefix per service** (`directory_Users`) on Oracle and MySQL. The diagrams use the schema notation. On start-up each service creates its own tables, or migrates them once migrations exist, under a per-service lease in `bus.leases`, so several replicas can start together. No service reads or joins another service's schema. Data that crosses a service boundary travels by internal HTTP queries, or through the shared event log in the `bus` schema.

To configure the database, see [Configuring the database](../guides/server/database.md).

## Physical layout

```mermaid
flowchart TB
    subgraph PG["Database nexid — PostgreSQL · SQL Server · Oracle · MySQL"]
        direction LR
        subgraph Platform
            tenant[(tenant)]
            directory[(directory)]
            appregistry[(appregistry)]
            governance[(governance)]
            audit[(audit)]
            privacy[(privacy)]
        end
        subgraph Auth["Authentication"]
            session[(session)]
            password[(password)]
            totp[(totp)]
            passkey[(passkey)]
            federation[(federation)]
            ldap[(ldap)]
            kerberos[(kerberos)]
        end
        subgraph Proto["Protocols"]
            oauth[(oauth)]
            saml[(saml)]
            wsfed[(wsfed)]
            ldapserver[(ldapserver)]
            radius[(radius)]
            scim[(scim)]
        end
        bus[(bus<br/>events, consumer_offsets, dead_letters, leases)]
    end
    OAUTHSVC[oauth service] -- owns, migrates --> oauth
    OIDCSVC[oidc service] -- reads/writes OpenIddict tables only --> oauth
    ANY[every service] -- INSERT in business transaction --> bus
    ANY -- poll in commit order --> bus
```

Every schema also contains a `data_protection_keys` table: the ASP.NET Data Protection key ring of that service. It encrypts state cookies and the protected secrets: SAML/WS-Fed private keys, RADIUS shared secrets, IdP client secrets and the TOTP seed.

| Schema | Owner | Tables |
|---|---|---|
| `tenant` | tenant | Tenants |
| `directory` | directory | Users, Groups, GroupMemberships, Applications (projection), AppRoles, RoleAssignments |
| `appregistry` | appregistry | Applications |
| `governance` | governance | AccessRequests, AccessReviewCampaigns, AccessReviewItems |
| `audit` | audit | AuditEvents, WebhookSubscriptions, WebhookDeliveries |
| `privacy` | privacy | DataSubjectRequests |
| `session` | session | UserSessions, PendingLogins, UserFactors, ConsumedAssertions |
| `password` | password | PasswordCredentials, VerificationTokens |
| `totp` | totp | TotpEnrollments, RecoveryCodes |
| `passkey` | passkey | WebAuthnCredentials |
| `federation` | federation | ExternalIdentityProviders, ExternalLogins |
| `ldap` | ldap | LdapConnectors |
| `kerberos` | kerberos | Realms |
| `oauth` | oauth (oidc shares) | OpenIddictApplications, OpenIddictAuthorizations, OpenIddictTokens, OpenIddictScopes, Clients |
| `saml` | saml | ServiceProviders, IdentityProviders, ExternalLinks, Participations, LogoutChains, SigningKeys, ConsumedAssertions |
| `wsfed` | wsfed | RelyingParties, Participations, SigningKeys |
| `ldapserver` | ldapserver | Applications, ServiceAccounts |
| `radius` | radius | Clients |
| `scim` | scim | Clients |
| `bus` | shared | events, consumer_offsets, dead_letters, leases |

![Database: schemas and tables](../diagrams/svg/erd-overview.svg)

## Cross-service logical model

The diagram below shows identifiers that are shared between schemas. These are **logical references**: they have no database foreign keys, and events and handlers keep them consistent. Dotted lines cross a schema boundary.

```mermaid
erDiagram
    TENANT ||..o{ USER : "TenantId"
    TENANT ||..o{ REGISTERED_APP : "TenantId"
    TENANT ||..o{ TENANT : "ParentTenantId"
    USER ||..o{ USER_SESSION : "UserId"
    USER ||..o| PASSWORD_CREDENTIAL : "UserId"
    USER ||..o| TOTP_ENROLLMENT : "UserId"
    USER ||..o{ WEBAUTHN_CREDENTIAL : "UserId"
    USER ||..o{ EXTERNAL_LOGIN : "UserId"
    USER ||..o{ SAML_EXTERNAL_LINK : "UserId"
    USER ||..o{ OPENIDDICT_AUTHORIZATION : "Subject"
    USER ||..o{ SAML_PARTICIPATION : "UserId"
    USER ||..o{ ACCESS_REQUEST : "BeneficiaryId"
    USER ||..o{ DATA_SUBJECT_REQUEST : "UserId"
    USER ||..o{ AUDIT_EVENT : "ActorId or TargetId"
    REGISTERED_APP ||..o| OAUTH_CLIENT : "ApplicationId"
    REGISTERED_APP ||..o| SAML_SERVICE_PROVIDER : "ApplicationId"
    REGISTERED_APP ||..o| WSFED_RELYING_PARTY : "ApplicationId"
    REGISTERED_APP ||..o| LDAP_APPLICATION : "ApplicationId"
    REGISTERED_APP ||..o{ RADIUS_CLIENT : "ApplicationId"
    REGISTERED_APP ||..|| APPLICATION_REF : "projection"
    APPLICATION_REF ||--o{ APP_ROLE : "ApplicationId"
    USER_SESSION ||..o{ SAML_PARTICIPATION : "SessionId"
    USER_SESSION ||..o{ WSFED_PARTICIPATION : "SessionId"
    LDAP_CONNECTOR ||..o{ USER : "SourceConnectorId"
    SCIM_CLIENT ||..o{ USER : "SourceConnectorId"
    SAML_IDENTITY_PROVIDER ||..o{ USER : "SourceConnectorId (JIT)"
```

| Shared identifier | Created by | Referenced by | Kept consistent by |
|---|---|---|---|
| `TenantId` | tenant | every tenant-owned row | `ServiceDbContext` filter and write guard. `TenantChanged` events. |
| `UserId` | directory | session, password, totp, passkey, federation, oauth, saml, wsfed, governance, privacy, audit | `UserStatusChanged`, `UserErased`, `MfaResetRequested` |
| `ApplicationId` | appregistry | directory (`Applications`, `AppRoles`), oauth, saml, wsfed, ldapserver, radius | `ApplicationChanged`, `ApplicationDeleted` |
| `SessionId` | session | oauth (`sid` claim), saml/wsfed participations | Session revoke, SLO, housekeeping |
| Protocol key | protocol service | appregistry `Applications.ProtocolKey` | `POST internal/applications/{id}/protocol-key` with a unique check |

![Logical data model across services](../diagrams/svg/erd-logical.svg)

## Platform schemas

### tenant

```mermaid
erDiagram
    TENANTS {
        uuid Id PK
        string Slug UK "lower-case, URL-safe"
        string Name
        uuid ParentTenantId FK "self, hierarchy"
        string Plan "Free, Pro, Enterprise (children inherit root)"
        string Status "Active, Suspended"
        jsonb Branding "logo, colours, texts"
        jsonb PasswordPolicy
        jsonb SessionPolicy "lifetime, idle, MFA"
        jsonb Registration "self sign-up, domains"
        jsonb Localization "default language, offered languages (1.2)"
        timestamptz CreatedAt
    }
    TENANTS ||--o{ TENANTS : "parent of"
```

### directory

```mermaid
erDiagram
    USERS {
        uuid Id PK
        uuid TenantId
        string UserName
        string NormalizedUserName "UK with TenantId"
        string Email
        string NormalizedEmail "UK with TenantId, nullable"
        bool EmailConfirmed
        string PhoneNumber
        string DisplayName
        string GivenName
        string FamilyName
        string Department
        string JobTitle
        string Locale
        uuid ManagerId FK
        string Status "Active, Suspended, Deprovisioned, PendingVerification"
        string Source "Local, Ldap, External, Scim"
        uuid SourceConnectorId "LDAP connector, IdP or SCIM client"
        string ExternalId
        string AdminRole "None, Auditor, TenantAdmin"
        timestamptz CreatedAt
        timestamptz LastLoginAt
        timestamptz StatusChangedAt
        timestamptz TermsAcceptedAt
        bool Pseudonymized "set by erasure"
    }
    GROUPS {
        uuid Id PK
        uuid TenantId
        string Name "UK with TenantId"
        string Description
        string Source
        uuid SourceConnectorId
        string ExternalId
        bool Requestable
        uuid OwnerUserId FK
        timestamptz CreatedAt
    }
    GROUP_MEMBERSHIPS {
        uuid GroupId PK,FK
        uuid UserId PK,FK
        uuid TenantId
        timestamptz AddedAt
        timestamptz ExpiresAt "time-bound access"
        string Source "Direct, AccessRequest, Directory"
        uuid AccessRequestId
    }
    APPLICATIONS {
        uuid Id PK "= appregistry Applications.Id"
        uuid TenantId
        string DisplayName
        uuid OwnerUserId
        bool Enabled
    }
    APP_ROLES {
        uuid Id PK
        uuid TenantId
        uuid ApplicationId FK
        string Name "UK with ApplicationId"
        string Description
        bool Requestable
        int MaxDurationDays
        bool Privileged
    }
    ROLE_ASSIGNMENTS {
        uuid Id PK
        uuid TenantId
        uuid AppRoleId FK
        uuid UserId FK "either user"
        uuid GroupId FK "or group"
        string Source
        uuid GrantedBy
        timestamptz GrantedAt
        timestamptz ExpiresAt
        uuid AccessRequestId
    }
    USERS ||--o{ GROUP_MEMBERSHIPS : "member"
    GROUPS ||--o{ GROUP_MEMBERSHIPS : "contains"
    USERS |o--o{ USERS : "manager of"
    USERS |o--o{ GROUPS : "owns"
    APPLICATIONS ||--o{ APP_ROLES : "defines"
    APP_ROLES ||--o{ ROLE_ASSIGNMENTS : "granted as"
    USERS |o--o{ ROLE_ASSIGNMENTS : "direct"
    GROUPS |o--o{ ROLE_ASSIGNMENTS : "via group"
```

A user is **assigned** to an application when they hold at least one unexpired role on it, either directly or through a group. The App Registry decision point and the LDAP server's directory view both use this rule.

### appregistry

```mermaid
erDiagram
    APPLICATIONS {
        uuid Id PK
        uuid TenantId
        string DisplayName
        string Description
        string LogoUrl
        string Protocol "Oidc, OAuth, Saml, WsFederation, Radius, Ldap"
        string ProtocolKey "client_id, entity id, realm, o=, radius key"
        uuid OwnerUserId
        string MfaPolicy "Optional, Required, RequiredForGroups"
        jsonb MfaGroupIds
        int AllowedLoginMethods "flags Password=1 Passkey=2 Social=4 Ldap=8 Federation=16 Kerberos=32"
        bool RequireAssignment
        jsonb ClaimMappings "type, source, value, scope, destinations"
        bool IsReferenceApp
        bool Enabled
        timestamptz CreatedAt
    }
```

Unique index `(TenantId, Protocol, ProtocolKey)` (filtered on non-null keys). The OAuth service also enforces that `client_id` is globally unique in `oauth.Clients`.

### governance

```mermaid
erDiagram
    ACCESS_REQUESTS {
        uuid Id PK
        uuid TenantId
        uuid RequesterId
        uuid BeneficiaryId
        uuid AppRoleId "role or"
        uuid GroupId "group"
        string TargetLabel
        bool Privileged
        uuid ApproverUserId
        text Justification
        int DurationDays
        string Status "Pending, Approved, Rejected, Cancelled, Expired"
        timestamptz CreatedAt
        uuid DecidedBy
        timestamptz DecidedAt
        text DecisionComment
    }
    ACCESS_REVIEW_CAMPAIGNS {
        uuid Id PK
        uuid TenantId
        string Name
        uuid ApplicationId "scope app or"
        uuid GroupId "group"
        uuid ReviewerId
        uuid CreatedBy
        timestamptz DueAt
        string Status "Open, Closed"
        bool RevokeUndecided
        timestamptz ClosedAt
    }
    ACCESS_REVIEW_ITEMS {
        uuid Id PK
        uuid TenantId
        uuid CampaignId FK
        uuid UserId
        uuid RoleAssignmentId
        uuid GroupId
        string EntitlementLabel
        string Decision "Pending, Keep, Revoke"
        timestamptz DecidedAt
        text Comment
    }
    ACCESS_REVIEW_CAMPAIGNS ||--o{ ACCESS_REVIEW_ITEMS : "contains"
```

### audit

```mermaid
erDiagram
    AUDIT_EVENTS {
        uuid Id PK
        uuid TenantId
        bigint Sequence "UK with TenantId, gap-free per tenant"
        timestamptz Timestamp
        bigint SourceEventId UK "bus.events.id, idempotency"
        string Service
        string EventType "user.login.succeeded, saml.sso.succeeded…"
        string Outcome
        string ActorType
        string ActorId
        string TargetType
        string TargetId
        string IpAddress
        string UserAgent
        string CorrelationId
        uuid SessionId
        jsonb Data
        string PreviousHash "hash of Sequence-1"
        string Hash "SHA-256 over canonical row and PreviousHash"
    }
    WEBHOOK_SUBSCRIPTIONS {
        uuid Id PK
        uuid TenantId
        string Name
        string Url "HTTPS, SSRF-checked"
        string SecretProtected "HMAC key"
        string Format "Json, Cef"
        jsonb EventPrefixes
        bool Enabled
    }
    WEBHOOK_DELIVERIES {
        uuid Id PK
        uuid TenantId
        uuid SubscriptionId FK
        uuid AuditEventId FK
        string Status "Pending, Succeeded, Failed"
        int Attempts
        timestamptz NextAttemptAt
        timestamptz LockedUntil
        int LastStatusCode
        text LastError
        timestamptz DeliveredAt
    }
    WEBHOOK_SUBSCRIPTIONS ||--o{ WEBHOOK_DELIVERIES : "delivers"
    AUDIT_EVENTS ||--o{ WEBHOOK_DELIVERIES : "sent as"
```

```mermaid
flowchart LR
    E1["Event n-1<br/>Hash = H(n-1)"] --> E2["Event n<br/>PreviousHash = H(n-1)<br/>Hash = SHA256(canonical(n) + H(n-1))"] --> E3["Event n+1<br/>PreviousHash = H(n)"]
    V[Verify endpoint] -. recomputes chain per tenant .-> E1 & E2 & E3
```

### privacy

```mermaid
erDiagram
    DATA_SUBJECT_REQUESTS {
        uuid Id PK
        uuid TenantId
        uuid UserId
        string SubjectEmail
        string Type "Access, Rectification, Erasure, Portability"
        string Status "Received, InProgress, Completed, Rejected"
        text Details
        string Channel
        timestamptz ReceivedAt
        timestamptz DueAt "LGPD deadline"
        timestamptz CompletedAt
        uuid HandledBy
        text ResolutionNotes
        jsonb ExportJson "fan-out result"
        timestamptz ErasureRequestedAt
    }
```

## Authentication schemas

```mermaid
erDiagram
    USER_SESSIONS {
        uuid Id PK "sid"
        uuid TenantId
        uuid UserId
        string TokenHash UK "SHA-256 of cookie value"
        string UserName
        string DisplayName
        string AdminRole
        timestamptz CreatedAt
        timestamptz LastSeenAt
        timestamptz AuthTime
        timestamptz ExpiresAt
        bool Persistent
        string IpAddress
        string UserAgent
        string DeviceLabel
        jsonb AuthMethods "amr"
        timestamptz RevokedAt
        string RevokedBy
        string RevokedReason
    }
    PENDING_LOGINS {
        uuid Id PK
        uuid TenantId
        uuid UserId
        jsonb AuthMethods
        bool Remember
        uuid StepUpSessionId
        timestamptz ExpiresAt "5 min"
    }
    USER_FACTORS {
        uuid UserId PK
        string Method PK "totp, passkey"
        uuid TenantId
        timestamptz EnrolledAt
    }
    CONSUMED_ASSERTIONS {
        string TokenId PK "jti"
        timestamptz ExpiresAt
    }
    USER_SESSIONS ||--o{ PENDING_LOGINS : "step-up of"
```

```mermaid
erDiagram
    PASSWORD_CREDENTIALS {
        uuid UserId PK
        uuid TenantId
        string Hash "ASP.NET Core Identity PasswordHasher (PBKDF2)"
        timestamptz ChangedAt
        int FailedAttempts
        timestamptz LockoutEnd
    }
    VERIFICATION_TOKENS {
        uuid Id PK
        uuid TenantId
        uuid UserId
        string Purpose "PasswordReset, EmailConfirmation, Invitation"
        string TokenHash
        timestamptz ExpiresAt
        timestamptz UsedAt
    }
    TOTP_ENROLLMENTS {
        uuid UserId PK
        uuid TenantId
        string SecretProtected "Data Protection"
        bool Enabled
        bigint LastUsedStep "replay protection"
        int FailedAttempts
        timestamptz LockedUntil
    }
    RECOVERY_CODES {
        uuid Id PK
        uuid TenantId
        uuid UserId
        string CodeHash
        timestamptz UsedAt
    }
    WEBAUTHN_CREDENTIALS {
        uuid Id PK
        uuid TenantId
        uuid UserId
        bytea CredentialId "UK with TenantId"
        bytea PublicKey
        bytea UserHandle
        bigint SignCount
        uuid AaGuid
        string AttestationFormat
        jsonb Transports
        bool IsBackupEligible
        bool IsBackedUp
        string Nickname
        timestamptz LastUsedAt
    }
    TOTP_ENROLLMENTS ||--o{ RECOVERY_CODES : "UserId"
```

```mermaid
erDiagram
    EXTERNAL_IDENTITY_PROVIDERS {
        uuid Id PK
        uuid TenantId
        string Kind "Google, Microsoft, Apple, GitHub, Oidc"
        string DisplayName
        string ClientId
        string ClientSecretProtected
        string Scopes
        string Authority
        string AppleTeamId
        string AppleKeyId
        string ApplePrivateKeyProtected
        bool Enabled
        bool AutoProvision
        bool AutoLinkByVerifiedEmail
        uuid DefaultGroupId
    }
    EXTERNAL_LOGINS {
        uuid Id PK
        uuid TenantId
        uuid ProviderId FK
        string Subject "UK with ProviderId"
        uuid UserId
        string Email
        timestamptz LastUsedAt
    }
    LDAP_CONNECTORS {
        uuid Id PK
        uuid TenantId
        string Name
        string Host
        int Port
        bool UseSsl
        bool IsActiveDirectory
        string BindDn
        string BindPasswordProtected
        string BaseDn
        string UserFilter
        string LoginAttribute
        jsonb AttributeMap
        bool JitProvisioning
        bool SyncGroups
        bool DeprovisionMissing
        int SyncIntervalMinutes
        timestamptz LastSyncAt
        bool LastSyncSucceeded
    }
    KERBEROS_REALMS {
        uuid Id PK
        uuid TenantId
        string Realm UK "global: realm maps to one tenant"
        string UserMapping "PrincipalAsEmail, NameAsUserName, NameWithEmailDomain"
        string EmailDomain
        bool Enabled
    }
    EXTERNAL_IDENTITY_PROVIDERS ||--o{ EXTERNAL_LOGINS : "links"
```

## Protocol schemas

### oauth (shared by the oauth and oidc services)

```mermaid
erDiagram
    OPENIDDICT_APPLICATIONS {
        uuid Id PK
        string ClientId UK
        string ClientSecret "hashed by OpenIddict"
        string ClientType "confidential, public"
        string ConsentType
        string DisplayName
        jsonb Permissions "endpoints, grant types, scopes"
        jsonb RedirectUris
        jsonb PostLogoutRedirectUris
        jsonb Requirements "PKCE"
    }
    OPENIDDICT_AUTHORIZATIONS {
        uuid Id PK
        uuid ApplicationId FK
        string Subject "Nexid user id"
        string Status "valid, revoked"
        string Type "permanent, ad-hoc"
        jsonb Scopes
        timestamptz CreationDate
    }
    OPENIDDICT_TOKENS {
        uuid Id PK
        uuid ApplicationId FK
        uuid AuthorizationId FK
        string Subject
        string Type "authorization_code, refresh_token, device_code, user_code"
        string Status "valid, redeemed, revoked, inactive"
        string ReferenceId
        text Payload
        timestamptz ExpirationDate
        timestamptz RedemptionDate
    }
    OPENIDDICT_SCOPES {
        uuid Id PK
        string Name UK
        jsonb Resources
    }
    CLIENTS {
        uuid Id PK
        uuid TenantId
        uuid ApplicationId UK "App Registry id"
        string ClientId UK
        string Kind "Web, SinglePage, Native, Machine"
        string OpenIddictApplicationId FK
        timestamptz CreatedAt
    }
    CLIENTS ||--|| OPENIDDICT_APPLICATIONS : "registration"
    OPENIDDICT_APPLICATIONS ||--o{ OPENIDDICT_AUTHORIZATIONS : "grants"
    OPENIDDICT_APPLICATIONS ||--o{ OPENIDDICT_TOKENS : "issued to"
    OPENIDDICT_AUTHORIZATIONS ||--o{ OPENIDDICT_TOKENS : "contains"
```

Access and identity tokens are self-contained JWTs and are not stored. The store holds only authorization codes, refresh tokens, device codes and user codes. `TokenPruningWorker` removes expired and revoked rows every hour.

### saml

```mermaid
erDiagram
    SERVICE_PROVIDERS {
        uuid Id PK
        uuid TenantId
        uuid ApplicationId UK
        string EntityId "UK with TenantId"
        jsonb AssertionConsumerServices "url, index, isDefault, binding"
        string SingleLogoutUrl
        string SingleLogoutBinding
        jsonb SigningCertificates "PEM"
        string EncryptionCertificate
        bool RequireSignedRequests
        bool SignResponse
        bool SignAssertion
        bool EncryptAssertion
        string NameIdFormat
        string NameIdClaim
        string AttributeProfile "Basic, Oid, Microsoft"
        int AssertionLifetimeMinutes
        bool AllowIdpInitiated
        string DefaultRelayState
    }
    IDENTITY_PROVIDERS {
        uuid Id PK
        uuid TenantId
        string DisplayName
        string EntityId "UK with TenantId"
        string SingleSignOnUrl
        string SingleSignOnBinding
        jsonb SigningCertificates
        bool SignAuthnRequests
        bool RequireSignedAssertions
        string RequestedNameIdFormat
        jsonb AttributeMap
        bool AutoProvision
        bool AutoLinkByEmail
        uuid DefaultGroupId
        bool ShowOnLoginPage
        bool Enabled
        int ClockSkewSeconds
    }
    EXTERNAL_LINKS {
        uuid Id PK
        uuid TenantId
        uuid IdentityProviderId FK
        string NameId "UK with IdentityProviderId"
        uuid UserId
        string Email
        timestamptz LastUsedAt
    }
    PARTICIPATIONS {
        uuid Id PK
        uuid TenantId
        uuid SessionId "Nexid session"
        uuid UserId
        uuid ServiceProviderId FK
        string NameId
        string NameIdFormat
        string SessionIndex
        timestamptz CreatedAt
    }
    LOGOUT_CHAINS {
        uuid Id PK "RelayState"
        uuid TenantId
        uuid OriginServiceProviderId FK
        string OriginRequestId
        string OriginRelayState
        string ReturnUrl
        jsonb Pending "participation ids"
        string CurrentRequestId
        bool Partial
        timestamptz ExpiresAt
    }
    SIGNING_KEYS {
        uuid Id PK
        uuid TenantId "UK where IsActive"
        text CertificatePem
        text ProtectedPrivateKey "Data Protection"
        timestamptz NotAfter
        bool IsActive
    }
    CONSUMED_ASSERTIONS {
        string Key PK "issuer + assertion id"
        timestamptz ExpiresAt
    }
    IDENTITY_PROVIDERS ||--o{ EXTERNAL_LINKS : "links users"
    SERVICE_PROVIDERS ||--o{ PARTICIPATIONS : "received assertion"
    SERVICE_PROVIDERS |o--o{ LOGOUT_CHAINS : "originated"
```

### wsfed, ldapserver, radius, scim

```mermaid
erDiagram
    WSFED_RELYING_PARTIES {
        uuid Id PK
        uuid TenantId
        uuid ApplicationId UK
        string Realm "UK with TenantId"
        jsonb ReplyUrls
        string TokenType "Saml11, Saml20"
        string NameIdClaim
        int TokenLifetimeMinutes
    }
    WSFED_PARTICIPATIONS {
        uuid Id PK
        uuid TenantId
        uuid SessionId
        uuid UserId
        uuid RelyingPartyId FK
        string ReplyUrl
        timestamptz CreatedAt
    }
    WSFED_SIGNING_KEYS {
        uuid Id PK
        uuid TenantId "UK where IsActive"
        text CertificatePem
        text ProtectedPrivateKey
        timestamptz NotAfter
        bool IsActive
    }
    LDAP_APPLICATIONS {
        uuid Id PK
        uuid TenantId
        uuid ApplicationId UK
        string Organization "o= value, UK with TenantId"
        jsonb ReleasedAttributes
        bool UsersCanSearch
    }
    LDAP_SERVICE_ACCOUNTS {
        uuid Id PK
        uuid TenantId
        uuid ApplicationId FK
        string Name "UK with ApplicationId"
        string SecretHash "PBKDF2-SHA256"
        bool Enabled
        timestamptz LastUsedAt
    }
    RADIUS_CLIENTS {
        uuid Id PK
        uuid TenantId
        uuid ApplicationId
        string Name "UK with ApplicationId"
        string Address UK "IP or CIDR, global"
        string ProtectedSecret "Data Protection"
        bool RequireMessageAuthenticator
        string MfaMode "Challenge, AppendedCode"
        bool SendRolesAsFilterId
        bool Enabled
    }
    SCIM_CLIENTS {
        uuid Id PK
        uuid TenantId
        string Name
        string TokenHash UK "SHA-256, global"
        string TokenHint
        bool Enabled
        timestamptz ExpiresAt
        timestamptz LastUsedAt
    }
    WSFED_RELYING_PARTIES ||--o{ WSFED_PARTICIPATIONS : "received token"
    LDAP_APPLICATIONS ||--o{ LDAP_SERVICE_ACCOUNTS : "ApplicationId"
```

## Authorization schemas

The authorization services (`src/Services/Authz.*`) keep their data in five schemas of the same database. Like identity
schemas, every table carries `TenantId` and a global query filter; unlike them, each schema also has `revisions` (one row
per tenant: the revision counter incremented by every write) and `changes` (what changed at which revision, by whom).
`authz_meta.leases` coordinates background work (schema initialisation, ReBAC history collection, decision-log retention).

| Schema | Service | Tables | Notes |
|---|---|---|---|
| `authz_decision` | authz-decision | bindings, settings, profiles, decisions | `profiles`: one row per tenant — enabled models, delivery, content, attributes, limits; `decisions`: decision log with retention |
| `authz_rbac` | authz-rbac | roles, assignments, sod_constraints | roles hold permissions and inherited roles as JSON lists; assignments are scoped (`/org/acme/…`) and may expire |
| `authz_groups` | authz-groups | groups, memberships, grants | static, dynamic (rule) and synced groups; grants permit or deny `type:action` at a scope |
| `authz_abac` | authz-abac | policies, settings, attribute_definitions, attribute_records | rules (with NAEL conditions and obligations) stored as JSON in `policies` |
| `authz_rebac` | authz-rebac | schemas, tuples | `tuples` are MVCC: `CreatedRevision`, `DeletedRevision`, `Live`; a partial unique index allows one live version per relationship |

Entitlements and model revisions live in Redis only (`nexid-authz:ent:*`, `nexid-authz:rev:*`); they are derived data and
are rebuilt on demand.

![Schema authz_decision](../diagrams/svg/erd-authz_decision.svg)

## Event log (bus)

```mermaid
erDiagram
    EVENTS {
        bigint id PK "identity"
        bigint seq UK "commit order, set by the sequencer (NULL until committed and numbered)"
        string type "UserStatusChanged…"
        uuid tenant_id
        text payload "JSON"
        string producer
        timestamptz occurred_at
    }
    CONSUMER_OFFSETS {
        string consumer PK "service name"
        bigint last_seq "last handled seq"
        timestamptz updated_at
    }
    LEASES {
        string name PK "bus.sequencer, bus.consumer:<svc>, nexid.schema.<svc>…"
        string owner "host:pid:instance"
        timestamptz expires_at
    }
    DEAD_LETTERS {
        bigint id PK
        string consumer
        bigint event_id FK
        string type
        text error
        timestamptz failed_at
    }
    EVENTS ||--o{ DEAD_LETTERS : "failed for consumer"
```

```mermaid
flowchart LR
    subgraph TX["Producer transaction"]
        B1[UPDATE business rows] --> B2[INSERT bus.events]
    end
    TX -->|"COMMIT (seq NULL)"| L[(bus.events)]
    S[sequencer<br/>lease bus.sequencer] -->|"number committed rows<br/>seq = max + 1"| L
    L -->|"seq > offset<br/>(no in-flight gaps)"| C1[consumer oauth]
    L --> C2[consumer session]
    L --> C3[consumer audit]
    C1 -->|advance| O[(consumer_offsets)]
    C1 -->|8 failures| D[(dead_letters)]
    R[AuditMaintenanceWorker] -->|delete older than Nexid:Retention| L
```

## Data flows

### Sign-in write path

```mermaid
flowchart LR
    U[Login] --> P[(password.PasswordCredentials<br/>FailedAttempts, LockoutEnd)]
    U --> S[(session.ConsumedAssertions<br/>jti)]
    S --> S2[(session.UserSessions<br/>TokenHash, amr)]
    S2 --> E[(bus.events<br/>UserSignedIn, AuditRecorded)]
    E --> D[(directory.Users.LastLoginAt)]
    E --> A[(audit.AuditEvents<br/>hash chain)]
    A --> W[(audit.WebhookDeliveries)] --> SIEM[SIEM]
```

### SAML SSO write path

```mermaid
flowchart LR
    R[AuthnRequest] --> SP[(saml.ServiceProviders<br/>read)]
    SP --> K[(saml.SigningKeys<br/>read / create)]
    R --> APPS[(appregistry.Applications<br/>via decide)]
    APPS --> DIR[(directory: claims data)]
    K --> PA[(saml.Participations<br/>insert)]
    PA --> EV[(bus.events: AuditRecorded)]
```

### Leaver propagation

```mermaid
flowchart TB
    X[Admin / SCIM DELETE / LDAP sync] --> U[(directory.Users<br/>Status = Deprovisioned)]
    U --> EV[(bus.events: UserStatusChanged)]
    EV --> S[(session.UserSessions<br/>RevokedAt)]
    EV --> O[(oauth.OpenIddictAuthorizations/Tokens<br/>revoked)]
    EV --> G[(governance.AccessRequests<br/>Cancelled)]
    U --> V[LDAP server / SCIM views<br/>no longer list the user]
```

### Erasure (LGPD)

```mermaid
sequenceDiagram
    participant PR as privacy
    participant DI as directory
    participant BUS as bus.events
    participant H as holders (session, password, totp, passkey, federation, oauth, saml, wsfed, governance, audit)
    PR->>BUS: UserErasureRequested
    BUS->>DI: pseudonymise Users row, remove memberships and assignments
    DI->>BUS: UserErased
    BUS->>H: delete personal rows (credentials, links, participations, grants)
    Note over H: audit keeps hash chain, actor/target ids are pseudonymous
    BUS->>PR: UserErased → DSAR Completed
```

## Multi-tenancy and integrity rules

| Rule | Mechanism |
|---|---|
| Tenant isolation on reads | Every `ITenantOwned` entity gets a global query filter on the ambient `TenantId`. |
| Tenant isolation on writes | `ServiceDbContext.SaveChanges` refuses to insert or modify rows of another tenant. |
| Global lookups | Only by unguessable or global keys, using `IgnoreQueryFilters()`: session token hash, SCIM token hash, OAuth client id, Kerberos realm, RADIUS NAS address. |
| Uniqueness | Unique indexes listed in the ERDs, for example `(TenantId, NormalizedUserName)`, `(TenantId, Protocol, ProtocolKey)`, `(TenantId, EntityId)`, global `Realm`, `Address` and `TokenHash`. |
| Concurrency | Unique filtered (or functional) index on the active signing key. Leases in `bus.leases` for schema creation, the sequencer, consumers and singleton workers. Unique `(TenantId, Sequence)` with retry for the audit chain. Conditional UPDATE claims for webhook deliveries. |
| Secrets at rest | SHA-256 for high-entropy tokens. PBKDF2 for passwords and service-account secrets. Data Protection for recoverable secrets. |
| Replay | `session.ConsumedAssertions` (jti), `saml.ConsumedAssertions` (assertion id), `totp.LastUsedStep`, OpenIddict token redemption. |

## Data lifecycle and retention

| Data | Retention | Removed by |
|---|---|---|
| Sessions | until `ExpiresAt` or revoked, plus a grace period | session `SessionCleanupWorker` |
| Pending logins, consumed assertions | minutes | session `SessionCleanupWorker` |
| OAuth codes, refresh and device tokens | expiry + 14 days | oauth `TokenPruningWorker` (hourly) |
| SAML replay cache, logout chains | assertion lifetime or 10 minutes | saml housekeeping (every 15 min) |
| SAML/WS-Fed participations | 31 days | housekeeping workers |
| Verification tokens | single use, expiry | rejected after expiry |
| Audit events | kept forever (the hash chain is never pruned). Erasure pseudonymises personal data in place | — |
| Webhook deliveries | `Nexid:Retention:WebhookDeliveryDays` (30) | audit `AuditMaintenanceWorker` |
| Event log `bus.events` | `Nexid:Retention:BusEventDays` (14) | audit `AuditMaintenanceWorker` |
| Dead letters `bus.dead_letters` | `Nexid:Retention:DeadLetterDays` (90) | audit `AuditMaintenanceWorker` |
| Expired memberships and role assignments | `ExpiresAt` | directory `EntitlementExpiryWorker` |
| Deprovisioned users | until erasure request or policy | privacy DSAR → erasure |

## Operations

* **Backups:** one database, so one consistent backup (PostgreSQL base backup + WAL, SQL Server full + log, RMAN, MySQL binlog PITR) recovers all services together.
* **Moving a service to its own database:** point its `ConnectionStrings:Nexid` at the new server and restore its schema there. The `bus` schema must stay reachable by every service: keep `bus` on the shared server, or put the event log on a dedicated cluster for all services.
* **Sizing:** the busiest tables are `audit.AuditEvents`, `bus.events`, `session.UserSessions` and `oauth.OpenIddictTokens`. Partition `audit.AuditEvents` by month at very high volume.
* **Read replicas:** query handlers read from `ConnectionStrings:NexidRead` when it is set (a hot standby, an Always On readable secondary, a MySQL or Oracle replica). Commands, event workers and leases always use the primary.
* **Engines:** PostgreSQL, SQL Server (including Always On), Oracle and MySQL are supported with the same build. See [Configuring the database](../guides/server/database.md).

## Generated entity-relationship diagrams

These ERDs are generated from the EF Core `DbContext` and entity classes by `docs/tools/gen_diagrams.py`, so they always match the code. `PK`, `FK` and `UK` come from the model configuration. Dashed lines are conventional `…Id` references without a configured relationship.

### bus

![Schema bus](../diagrams/svg/erd-bus.svg)

### directory

![Schema directory](../diagrams/svg/erd-directory.svg)

### tenant

![Schema tenant](../diagrams/svg/erd-tenant.svg)

### appregistry

![Schema appregistry](../diagrams/svg/erd-appregistry.svg)

### session

![Schema session](../diagrams/svg/erd-session.svg)

### password

![Schema password](../diagrams/svg/erd-password.svg)

### totp

![Schema totp](../diagrams/svg/erd-totp.svg)

### passkey

![Schema passkey](../diagrams/svg/erd-passkey.svg)

### federation

![Schema federation](../diagrams/svg/erd-federation.svg)

### ldap

![Schema ldap](../diagrams/svg/erd-ldap.svg)

### kerberos

![Schema kerberos](../diagrams/svg/erd-kerberos.svg)

### oauth

![Schema oauth](../diagrams/svg/erd-oauth.svg)

### saml

![Schema saml](../diagrams/svg/erd-saml.svg)

### wsfed

![Schema wsfed](../diagrams/svg/erd-wsfed.svg)

### ldapserver

![Schema ldapserver](../diagrams/svg/erd-ldapserver.svg)

### radius

![Schema radius](../diagrams/svg/erd-radius.svg)

### scim

![Schema scim](../diagrams/svg/erd-scim.svg)

### governance

![Schema governance](../diagrams/svg/erd-governance.svg)

### audit

![Schema audit](../diagrams/svg/erd-audit.svg)

### privacy

![Schema privacy](../diagrams/svg/erd-privacy.svg)

### authz_decision

![Schema authz_decision](../diagrams/svg/erd-authz_decision.svg)

### authz_rbac

![Schema authz_rbac](../diagrams/svg/erd-authz_rbac.svg)

### authz_groups

![Schema authz_groups](../diagrams/svg/erd-authz_groups.svg)

### authz_abac

![Schema authz_abac](../diagrams/svg/erd-authz_abac.svg)

### authz_rebac

![Schema authz_rebac](../diagrams/svg/erd-authz_rebac.svg)

