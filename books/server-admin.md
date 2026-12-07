---
title: Server Administration Guide
summary: Manage tenants, users, applications, identity sources, policies, governance and audit.
kind: book
order: 2
---

# Server Administration Guide

This guide is for tenant administrators and helpdesk staff. It explains the concepts behind Nexid and walks through every page of the admin console. It also includes the account console that end users see. Installing and operating the server is covered by the [server guides](../guides/server/configuration.md). Connecting applications is covered by the [Securing Applications and Services Guide](securing-apps.md).

## Planning for Nexid

### Core concepts and terms

```mermaid
flowchart LR
    T[Tenant] --> U[Users]
    T --> G[Groups]
    T --> A[Applications]
    T --> IS[Identity sources]
    A --> R[Roles]
    G -- members --> U
    R -- assigned to --> G
    R -- assigned to --> U
    A --> P[Sign-in policy]
    IS -- authenticate or provision --> U
    U -- sign in --> S[Session]
    S -- per request --> PDP{Policy decision}
    P --> PDP
    PDP -->|allow, MFA required, deny| A
```

| Term | Meaning |
|---|---|
| **Tenant** | An organisation. It has its own users, groups, applications, keys, settings and audit log, and is identified by a slug such as `acme`. Tenants can have child tenants |
| **User** | A person who signs in. Each user has a source (`Local`, `Ldap`, `External` or `Scim`) and a status (`Active`, `Suspended`, `Deprovisioned` or `PendingVerification`) |
| **Group** | A set of users. Groups carry application roles, and memberships can expire |
| **Application** | Anything users sign in to. Each application uses one protocol: OIDC, OAuth, SAML, WS-Federation, LDAP or RADIUS |
| **Role** | A permission defined by an application, such as `viewer` or `admin`. It is delivered to the application in tokens, assertions or attributes |
| **Assignment** | A role given to a user or a group, directly, through an approved access request, or from a directory |
| **Identity source** | Somewhere identities come from or are verified: social and OIDC providers, SAML IdPs, LDAP/Active Directory, Kerberos and SCIM clients |
| **Sign-in policy** | Per-application rules: allowed sign-in methods, MFA, whether only assigned users may sign in, and whether the application is enabled |
| **Policy decision** | The check Nexid runs whenever a user enters an application through any protocol. The outcome is *allow*, *MFA required*, *re-authenticate* or *deny* |
| **Session** | The browser session created at sign-in. It records how the user authenticated (`amr`: `pwd`, `otp`, `hwk`, `fed`, `kerberos` …) |

![Use-case diagram](../diagrams/svg/use-cases.svg)

### Plans

A tenant's plan determines which features it can use.

| Plan | Active identities | Child tenants | LDAP connectors, Kerberos | Federation (social, OIDC, SAML IdPs) | SIEM webhooks |
|---|---|---|---|---|---|
| Free | 5 | 0 | — | — | — |
| Pro | 1 000 | 10 | ✓ | ✓ | — |
| Enterprise | unlimited | unlimited | ✓ | ✓ | ✓ |

## Using the admin console

### Opening the console

Sign in as a tenant administrator and open `https://id.example.com/admin`. The console is grouped as follows:

```mermaid
flowchart LR
    ADM["/admin"] --> OV[Overview]
    ADM --> DIR[Directory]
    ADM --> ACC[Access]
    ADM --> GOV[Governance]
    ADM --> COM[Compliance]
    ADM --> ORG[Organisation]
    OV --> D[Dashboard]
    DIR --> U[Users] & G[Groups]
    ACC --> AP[Applications] & SO[Social & OIDC federation] & SA[SAML federation] & LD[LDAP / Active Directory] & KR["Windows sign-in (Kerberos)"] & SC[SCIM provisioning] & SS[Sessions]
    GOV --> AR[Access requests] & RV[Access reviews] & RP[Compliance reports]
    COM --> AU[Audit log] & SI[SIEM webhooks] & PR["DSAR (LGPD)"]
    ORG --> ST[Settings & branding]
```

### Administering a child tenant

If your tenant has child tenants, a **Managing** selector appears at the top of the console. Choose a child tenant there to administer it. A banner then reminds you that your changes apply to the child organisation.

## Managing users

### Creating users

Users are created in five ways:

| Way | Source | When |
|---|---|---|
| **Users → New user** | `Local` | An invitation e-mail lets the user set a password |
| Self-registration | `Local` | If registration is enabled. The user starts as `PendingVerification` until they confirm their e-mail |
| Just-in-time | `External` or `Ldap` | First sign-in through an identity provider or LDAP connector with provisioning enabled |
| LDAP synchronisation | `Ldap` | Scheduled sync of an LDAP connector |
| SCIM | `Scim` | Pushed by HR, Entra ID, Okta or another SCIM client |

**Procedure: create a user**

1. Open **Users** and click **New user**.
2. Enter the e-mail and, optionally, the display name, given and family name, department and job title.
3. Choose whether to send an invitation.
4. Click **Create user**.

### User lifecycle

```mermaid
stateDiagram-v2
    [*] --> PendingVerification: self-registration
    [*] --> Active: created by an administrator, JIT, LDAP or SCIM
    PendingVerification --> Active: e-mail confirmed
    Active --> Suspended: Suspend (reason)
    Suspended --> Active: Reactivate
    Active --> Deprovisioned: Deprovision, missing from LDAP, SCIM delete
    Suspended --> Deprovisioned: Deprovision
    Deprovisioned --> [*]: erasure (DSAR)
```

| Action | Effect |
|---|---|
| **Suspend** | Blocks sign-in everywhere. Browser sessions and OAuth refresh tokens are revoked at once. Every protocol refuses the user on the next policy decision |
| **Reactivate** | Allows sign-in again |
| **Deprovision** | Leaver. Same as suspend, plus the user disappears from LDAP and SCIM views and pending access requests are cancelled |

You cannot suspend or deprovision yourself.

![Joiner · mover · leaver (identity lifecycle)](../diagrams/svg/provisioning-jml.svg)

### Helpdesk actions

| Action | Where | Effect |
|---|---|---|
| Send reset e-mail | User → **Security** | E-mails a single-use password reset link |
| Unlock | User → **Security → Lockout** | Clears a lockout after failed attempts |
| Reset MFA | User → **Reset MFA** | Removes the authenticator app and all passkeys. The user enrols again at the next sign-in that needs MFA |
| Revoke sessions | User → **Revoke sessions** | Signs the user out of every browser |
| View entitlements | User → **Access** | Groups and roles, with where each came from and when it expires |

## Managing groups

* Create groups under **Groups**, and add members with an optional expiry date. Expired memberships are removed automatically.
* Assign application roles to a group. All members inherit them, which is easier to maintain than per-user assignments.
* Mark a group as **requestable** so users can ask to join it from the account console.
* Groups that come from an LDAP connector or a SCIM client are managed at their source. Changes made in Nexid are overwritten by the next sync.

## Managing applications

### Registering an application

```mermaid
flowchart TD
    A[Register application] --> N[Name + type]
    N --> T{Type}
    T -->|Web / SPA / Native| O[OIDC: redirect URIs → client id, secret shown once]
    T -->|Machine| M[OAuth client credentials → client id, secret shown once]
    T -->|SAML| S[Protocol tab: import SP metadata, NameID, attributes,<br/>give the SP Nexid's metadata URL]
    T -->|WS-Federation| W[Protocol tab: realm, reply URLs, token type]
    T -->|LDAP| L[Protocol tab: o= name, released attributes,<br/>create a service account]
    T -->|RADIUS| R[Protocol tab: add NAS clients by IP, shared secret, MFA mode]
    O & M & S & W & L & R --> P[Sign-in policy, roles, assignment]
```

An application shows **"protocol not configured"** until its Protocol tab is saved. For the values each type needs, see the [Securing Applications and Services Guide](securing-apps.md).

**Procedure**

1. Open **Applications** and click **Register application**.
2. Enter a name and choose the type.
3. Save, then open the **Protocol** tab and complete the protocol settings. The application can't be used until this tab is saved.
4. Set the **Sign-in policy**, define **Roles** and add **Assignments**.


### Application tabs

| Tab | Contents |
|---|---|
| Overview | Name, owner, enabled flag, protocol, and the protocol key (client ID, entity ID, realm, LDAP `o=` name) |
| Protocol | Protocol-specific settings: redirect URIs and secrets (OIDC/OAuth), SP metadata, NameID and attributes (SAML), realm and reply URLs (WS-Fed), released attributes and service accounts (LDAP), NAS clients and MFA mode (RADIUS) |
| Sign-in policy | Allowed methods, MFA, assignment requirement |
| Claims | Custom claims from user attributes, static values, group names or app roles |
| Roles | Roles of this application, and whether each is requestable, privileged or time-limited |
| Assignments | Users and groups that hold each role |

### The Reference App

Every tenant has a **Reference App**, an OIDC client created during onboarding. It shows the tokens of a real sign-in at `/reference`. You can disable it, but not delete it.

## Sign-in policy, MFA and claims

| Setting | Effect |
|---|---|
| Allowed sign-in methods | Password, passkey, social, LDAP, enterprise federation (OIDC/SAML), Windows (Kerberos). Users who signed in another way are asked to sign in again |
| MFA | **Optional** · **Required** · **Required for groups**. Users without a second factor are asked to step up or enrol |
| Only assigned users | Users need a role on the application, directly or through a group |
| Enabled | Disabling blocks every protocol for this application at once |
| Claims | Custom claims from user attributes, static values or groups, sent in the ID token or access token. SAML and WS-Fed receive the claims marked *ID token* as attributes |

The same policy applies whatever protocol the application uses. For example, a VPN on RADIUS and a SaaS app on SAML both enforce "Required for group *Finance*".

### Sign-in methods

| Method in the policy | Satisfied by | `amr` |
|---|---|---|
| Password | Nexid password | `pwd` |
| Passkey | WebAuthn passkey or security key | `hwk` |
| Social login | Google, Microsoft, Apple, GitHub | `fed` |
| Enterprise federation (OIDC/SAML) | Enterprise OIDC providers and SAML IdPs | `fed` |
| LDAP / AD | Password checked against an LDAP connector | `pwd`, `ldap` |
| Windows (Kerberos) | Kerberos ticket | `kerberos` |

When a second factor completes, `mfa` is added together with the factor's own value (`otp` for the authenticator app, `hwk` for a passkey). If a user's session was established with a method the application doesn't allow, the user is asked to sign in again with an allowed method.

### How the decision is made

Every protocol asks the same policy decision point, in this order:

![Policy decision flowchart](../diagrams/svg/policy-decision.svg)

## Roles and assignments

1. On the application's **Roles** tab, create roles such as `viewer`, `editor` and `admin`. You can mark a role as:
   * **Requestable**: users can ask for it.
   * **Privileged**: shown in reports.
   You can also set a maximum duration.
2. Assign roles to groups (recommended) or to individual users.
3. Roles reach the application in these forms:

| Protocol | How roles are delivered |
|---|---|
| OIDC / OAuth | `role` claim |
| SAML / WS-Fed | role attribute |
| LDAP | `nexidRole` attribute, plus `memberOf` for groups |
| RADIUS | `Filter-Id` |

## Access control (authorization services)

Application roles (above) say what a user is allowed to receive in a token. The **authorization services** answer the
finer question applications ask after sign-in: *may this user do this action on this resource?* They provide role-based,
group-based, attribute-based and relationship-based access control as separate services, combined by a decision point
(see the [Authorization Guide](authorization.md)). Two places in the console configure them.

**Settings → Access control** — the organisation's access profile:

| Setting | Effect |
|---|---|
| Access-control models | Which of role-based (RBAC), group-based, attribute-based (ABAC) and relationship-based (ReBAC) the organisation uses. A disabled model is never asked for a decision, and its APIs refuse requests (`403 model_disabled`). |
| Entitlements after authentication | **In the token (claims)**: roles, groups, permissions and attributes as `authz_*` claims. **In Redis (cache)**: written at sign-in, the token carries only a reference. **Separate API after authentication** (default): nothing in the token. |
| Delivered content | Roles, groups, permissions, and the attribute names to deliver (e.g. `department`). |
| Every token / ID token | Deliver for every token of the organisation, or only for clients that request `authz.entitlements`; also in the ID token. |
| Size limit and cache lifetime | Above the size limit the token falls back to the cache reference (`authz_overage`). Match the cache lifetime to the access-token lifetime. |

Warnings under the form list bindings of the decision point that name a disabled model.

**Applications → (application) → OpenID Connect / OAuth 2.0 → Authorization APIs** — which authorization scopes the
client may request:

| Scope | Lets the client |
|---|---|
| `authz.check` | ask for decisions and read users' entitlements (backends enforcing access) |
| `authz.read` | read roles, groups, policies, relationships, the decision log |
| `authz.admin` | manage them |
| `authz.entitlements` | receive entitlement claims in its tokens when the profile delivers by token or cache |

Every change to the access profile is recorded in the audit log (`admin.tenant.authorization_profile_updated`).

![Entitlement delivery per organisation](../diagrams/svg/authz-entitlement-delivery.svg)

## Authentication

### Password policy

Configure it under **Settings & branding**.

| Setting | Default |
|---|---|
| Minimum length | 12 |
| Require uppercase, lowercase, digit, symbol | off |
| Reject breached passwords (Have I Been Pwned) | on |
| Reject when seen in at least N breaches | 1 |
| Lock after failed attempts | 5 |
| Lockout duration (minutes) | 15 |

> [!NOTE]
> The breached-password check sends only the first five characters of the password's SHA-1 hash (k-anonymity). If the service can't be reached, the password is accepted, unless the server sets `Nexid:HibpFailClosed=true`.

### Authenticator app (TOTP)

Users enrol under **Account → Security → Authenticator app**. Enrolment produces **10 single-use recovery codes**. Codes are RFC 6238 TOTP (SHA-1, 6 digits, 30 seconds), and each code can be used only once.

### Passkeys

Passkeys (WebAuthn) are phishing-resistant and count as a strong factor. A passkey can be the only factor, or the second factor after a password. The server's relying-party ID must match your domain. See [Configuring the hostname](../guides/server/hostname.md).

### Session policy

| Setting | Default |
|---|---|
| Idle timeout (minutes) | 60 |
| Absolute lifetime (hours) | 12 |
| "Remember me" lifetime (days) | 14 |
| Max concurrent sessions per user | 20 (the oldest is closed) |

## Identity brokering

Identity brokering lets users sign in with an account they already have elsewhere. Nexid supports social providers, enterprise OIDC providers and SAML IdPs. This requires the Pro or Enterprise plan.

### Social and OIDC providers

Open **Social & OIDC federation** and add a provider of kind Google, Microsoft, Apple, GitHub or OIDC.

| Setting | Description |
|---|---|
| Client ID and secret | From the provider's app registration. Apple uses a team ID, key ID and private key instead of a secret |
| Authority | OIDC only: the issuer URL, for example `https://login.example.com/realms/corp` |
| Scopes | Default `openid email profile` |
| Auto-provision | Create a user on first sign-in |
| Link by verified e-mail | Attach the provider account to an existing user whose e-mail matches. The provider must mark the e-mail as verified |
| Default group | Group that new users join |

Register `https://id.example.com/api/auth/external/callback` as the redirect URI at the provider.

### SAML identity providers

Use this when users authenticate at ADFS, Entra ID, Okta, Shibboleth or Keycloak.

| Item | Value |
|---|---|
| SP metadata / entity id | `https://id.example.com/saml/acme/sp/metadata` |
| ACS (HTTP-POST) | `https://id.example.com/saml/acme/sp/acs` |
| SLO | `https://id.example.com/saml/acme/slo` |

**Set-up:**
1. Open Admin → SAML federation → **Add identity provider**.
2. Import the IdP metadata.
3. Choose how accounts are matched and created:
   * existing linked accounts only, or
   * **link by e-mail** (only if the IdP's e-mail can be trusted), or
   * **JIT provisioning**, optionally with a default group.
4. At the IdP, create a relying party with Nexid's SP metadata URL. Release the e-mail address, plus given and family name if you want them.

The login page then shows a button for the IdP.

**Security checks on every response:**
* Response and assertion signatures (signed assertions are required by default).
* Signature-wrapping defences: unique IDs and the exact signed element is consumed.
* Destination, Recipient, InResponseTo and Audience.
* Validity window with configurable clock skew.
* One-time use: a replay cache in the database, shared by all replicas.
* Encrypted assertions are decrypted with the tenant key. RSA-OAEP only.

## User federation: LDAP and Active Directory

An LDAP connector lets users sign in with their directory password, and keeps users and groups synchronised.

| Setting | Default | Description |
|---|---|---|
| Host, port, SSL | —, 636, on | Use LDAPS |
| Active Directory | on | Enables AD-specific attributes (`objectGUID`, `sAMAccountName`, `memberOf`) |
| Bind DN and password | — | A read-only service account |
| Base DN | — | Where users are searched |
| User filter | `(&(objectClass=user)(objectCategory=person))` | Which entries are users |
| Login attribute | `sAMAccountName` | What users type as user name |
| Attribute map | `objectGUID`, `sAMAccountName`, `mail`, `displayName`, `givenName`, `sn`, `department`, `title`, `memberOf` | Directory attribute for each user field |
| JIT provisioning | on | Create the user at first successful sign-in |
| Sync group memberships | on | Import groups and memberships |
| Deprovision missing | off | Deprovision users who disappear from the directory |
| Sync interval | 60 minutes | Scheduled synchronisation. **Sync now** runs it at once |

**Procedure**

1. Open **LDAP / Active Directory** and click **Add connector**.
2. Fill in the connection and the bind account, then click **Test connection**.
3. Adjust the filter and the attribute map, then save.
4. Click **Sync now** and check the result shown on the connector.

> [!TIP]
> Only one replica synchronises at a time (a database lease), so the schedule is safe with any number of `ldap` replicas.

## Windows sign-in (Kerberos)

After the server has a keytab (see [Configuring Kerberos](../guides/server/kerberos.md)), add the realm under **Windows sign-in (Kerberos)**, and choose how a principal such as `alice@CORP.EXAMPLE.COM` maps to a Nexid user:

| Mapping | Rule |
|---|---|
| Principal as e-mail | `alice@corp.example.com` is the user's e-mail or UPN |
| Name as user name | `alice` is the Nexid user name. This is typical when users are synced by `sAMAccountName` |
| Name + e-mail domain | `alice@` plus the configured domain is the user's e-mail, for when the realm and the mail domain differ |

The user must already exist. Kerberos counts as a first factor, so applications that require MFA still ask for one.

## SCIM provisioning

SCIM lets an HR system or another identity provider create, update and remove users and groups in Nexid.

**Procedure**

1. Open **SCIM provisioning** and click **Create token**.
2. Copy the bearer token. It is shown once.
3. In the source system, set the SCIM base URL to `https://id.example.com/scim/v2/{tenant}` and paste the token.

Users created by SCIM have the source `Scim`. A SCIM `DELETE`, or setting `active=false`, deprovisions the user. Disable a client to stop it immediately. For per-product instructions, see [SCIM 2.0 provisioning](securing-apps.md).

## Managing sessions

**Sessions** lists the active browser sessions of the tenant, with user, device, IP address, sign-in methods and last activity. Revoke one session, or every session of a user. Users can see and end their own sessions under **Account → Sessions**.

## Governance

### Access requests

```mermaid
stateDiagram-v2
    [*] --> Pending: user requests a role or group, with a reason
    Pending --> Approved: approver accepts
    Pending --> Rejected: approver declines
    Pending --> Cancelled: requester cancels, or the user is deprovisioned
    Approved --> [*]: access granted, optionally for N days
```

* A role or group must be marked **requestable** before users can request it.
* Approvers decide in **Access requests**, or under **Account → Access** if they are not administrators.
* An approval can grant access for a limited number of days. When that period ends, the access is removed automatically.

![Access request · cross-functional flow (swimlanes)](../diagrams/svg/swimlane-access-request.svg)

### Access reviews

An access review asks a reviewer to confirm, item by item, that people should keep their access.

```mermaid
flowchart LR
    C["New campaign<br/>scope: application or group,<br/>reviewer, due date,<br/>revoke undecided on/off"] --> I[Items: one per user and entitlement]
    I --> R{Reviewer decides each item}
    R -->|Keep| K[kept]
    R -->|Revoke| X[access removed when the campaign closes]
    R -->|no decision| U{Revoke undecided?}
    U -->|on| X
    U -->|off| K
    K & X --> CL[Close campaign: results in the audit log]
```

Reviewers who are not administrators decide under **Account → Access**.

### Compliance reports

| Report | Shows |
|---|---|
| Summary | Users by status, MFA coverage, passkey users, privileged users, and users inactive for 90 days |
| Users without MFA | Active users with no second factor enrolled |
| Inactive users | Users who haven't signed in within N days (default 90) |
| Privileged access | Holders of roles marked *privileged* |
| Entitlements | Who has which role in which application, and through what |

Every report except the summary downloads as CSV. Each download is itself audited.

## Auditing and events

### Audit log

* Every sign-in, administrative change, protocol event and provisioning call is recorded with its actor, target, IP address, user agent and outcome.
* The log is hash-chained per tenant. **Verify chain** recomputes the chain and reports the first broken link, if there is one.
* Filter by type, actor, target, outcome, date and free text, and export the result as CSV.

### SIEM webhooks

Stream audit events to Splunk, Sentinel, Elastic or any HTTPS endpoint. Open **SIEM webhooks** and click **Add destination**. This requires the Enterprise plan.

| Setting | Description |
|---|---|
| URL | An HTTPS endpoint |
| Format | `Json`, or `Cef` (ArcSight Common Event Format) |
| Event prefixes | Event-type prefixes to forward, such as `user.login` or `admin.`. Leave empty to forward everything |
| Secret | Signs each request. Rotate it with **Rotate secret** |

Each request carries the header `X-Nexid-Signature: t={unix time},v1={HMAC-SHA256(secret, "{t}.{body}")}`. Failed deliveries are retried with exponential back-off (10 s, 20 s, 40 s … up to 1 h), 12 times. After that the delivery is marked failed, and you can retry it from **Deliveries**. To verify signatures on the receiving side, see [Audit streaming to SIEM](securing-apps.md).

## Privacy and data subject requests

Data-subject requests under the LGPD are tracked in **DSAR (LGPD)**. Users submit requests themselves under **Account → Privacy**. Administrators can also record requests received by other channels.

| Request type | What happens |
|---|---|
| Access | Nexid collects the subject's data from every service into a JSON export |
| Portability | The same export, in a machine-readable format for transfer |
| Rectification | Tracked, and an administrator corrects the data |
| Erasure | Personal data is deleted from every service. Audit entries are pseudonymised, so the hash chain stays valid |

Each request has a due date **15 days** after it is received (LGPD). Requests move from `Received` to `InProgress`, then to `Completed` or `Rejected`.

## Organisation settings

Open **Settings & branding**.

| Section | Settings |
|---|---|
| Organisation | Name, identifier (slug), plan and license usage |
| Branding | Login title and subtitle, logo and favicon URLs (HTTPS), support e-mail, terms and privacy policy URLs, privacy policy version (recorded with consent) |
| Registration | Self-registration on or off, allowed e-mail domains |
| Security policies | Password policy and session policy (see [Authentication](#authentication)) |
| Access control | Authorization models and entitlement delivery (see [Access control](#access-control-authorization-services)) |
| Sub-tenants | Create child tenants with their own administrator. They count against your plan's child-tenant limit |

## Administrator roles

| Role | Can |
|---|---|
| Tenant administrator | Everything in the console |
| Auditor | Read-only access to users, applications, the audit log, reports and governance |
| User | Account pages only. Approvers and reviewers act from *Access* |

To grant a role, open the user and set **Portal role** to *Tenant administrator* or *Auditor*. Keep at least two tenant administrators, so one can reset the other's MFA.

## Using the account console

This chapter is for end users. Share it with your organisation, or link to it from your intranet.

### Signing in

```mermaid
flowchart TD
    S([Open an application]) --> R[Redirected to the Nexid login page<br/>showing the application name]
    R --> M{Choose a method}
    M -->|E-mail / user name + password| P[Password]
    M -->|Passkey| K[Fingerprint, face or security key]
    M -->|Button: Google, Microsoft, company SSO| F[Partner sign-in]
    M -->|Sign in with Windows| W[Automatic on company PCs]
    P & K & F & W --> Q{Second step needed?}
    Q -->|no| OK([Back in the application])
    Q -->|yes| T[Enter authenticator code or use a passkey]
    T --> OK
```

* **Forgot password:** click *Forgot password?*, enter your e-mail and follow the link. The link is valid for a limited time and works once.
* **Locked account:** after several wrong passwords the account is locked for a few minutes. Wait, or reset the password.
* **Remember me:** keeps you signed in on this device for longer. Don't use it on shared computers.
* **New account:** if your organisation allows self-registration, choose *Create account* and confirm your e-mail address.

### Multi-factor authentication

Some applications, or your organisation as a whole, require a second step.

1. Open **Account → Security → Authenticator app → Set up**.
2. Scan the QR code with Microsoft Authenticator, Google Authenticator, 1Password or a similar app.
3. Enter the 6-digit code to confirm.
4. **Save your recovery codes.** Each one works once if you lose your phone.

If an application requires MFA and you haven't set it up, Nexid takes you through set-up during sign-in. Lost every factor? Ask your administrator to *reset MFA*.

### Passkeys

Passkeys replace the password with your device's biometrics or PIN, and they cannot be phished.

1. Open **Account → Security → Passkeys → Add**.
2. Confirm with Windows Hello, Touch ID, Android or a FIDO2 security key.
3. Next time, choose **Sign in with a passkey**.

### Other ways to sign in

| Button or method | What happens |
|---|---|
| Google / Microsoft / Apple / GitHub | You sign in at that provider. The first time, your account may be linked or created automatically |
| Company SSO (SAML) | You sign in at your company's identity provider, for example ADFS, Entra or Okta |
| Sign in with Windows | On a company PC inside the network, you are signed in automatically. If nothing happens, use another method |
| Company LDAP / AD password | Your normal network password works on the Nexid login page |

### Your account

| Page | What you can do |
|---|---|
| Account | View your profile and the applications you can open |
| Security | Change password, manage the authenticator app, recovery codes, passkeys and linked sign-in providers |
| Sessions | See where you are signed in (device, location, time) and sign out other sessions |
| Access | See your groups and roles, request more access, and approve requests if you are an approver or reviewer |
| Privacy | Download your data, or ask for correction or deletion (LGPD) |

**Signing out** of Nexid also signs you out of the SAML and WS-Federation applications you used in that session.

### Requesting access

Open **Account → Access**, choose a requestable group or role, and give a reason. Track the request on the same page, or cancel it while it is pending. If you are an approver or a reviewer, your pending decisions appear here too.

### Privacy requests

Open **Account → Privacy**. You can ask for one of four things:
* a copy of your data
* a portable export
* a correction
* deletion

You'll be told when the request is completed, within the legal deadline. Deletion removes your sign-in methods and personal data from every service. The audit history is kept, but in pseudonymised form.

### Connecting a device

When a TV, console or command-line tool shows a code:
1. Open `https://id.example.com/device` on your phone or computer.
2. Sign in.
3. Type the code exactly as shown.
4. Check the application name and the access it asks for, then click **Allow**. Click **Deny** if you didn't start this.

### VPN, Wi-Fi and legacy applications

Some systems don't open a browser. Use your Nexid user name and password:

| System | If MFA is required |
|---|---|
| VPN / Wi-Fi (RADIUS) | Either you are asked for a code after the password, or you type the password followed immediately by the 6-digit code (`MyPassword123456`). Your administrator will tell you which |
| Legacy applications (LDAP) | Type the password followed by the 6-digit code |

---
