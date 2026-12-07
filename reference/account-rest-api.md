---
title: Account REST API
summary: Self-service endpoints used by the account console.
kind: reference
---

# Account REST API

The Account REST API backs the account console: profile, credentials, sessions, access requests and privacy requests of the signed-in user.

**Base URL** `https://{host}/api/account`. **Authentication** the user's session cookie. Every call acts on the caller only.

> [!NOTE]
> This reference is generated from the source by `docs/tools/gen_reference.py`. It lists 31 endpoints.

## Overview

| Resource | Methods | Endpoints |
|---|---|---|
| [Access requests](#resource-access-requests) | GET, POST | 3 |
| [approvals](#resource-approvals) | GET, POST | 2 |
| [catalog](#resource-catalog) | GET | 1 |
| [entitlements](#resource-entitlements) | GET | 1 |
| [Linked sign-in providers](#resource-external-logins) | DELETE, GET | 2 |
| [me](#resource-me) | GET, PUT | 2 |
| [MFA (authenticator app)](#resource-mfa) | DELETE, GET, POST | 5 |
| [Passkeys](#resource-passkeys) | DELETE, GET, PATCH, POST | 5 |
| [Password](#resource-password) | GET, POST | 2 |
| [Privacy (DSAR)](#resource-privacy) | GET, POST | 3 |
| [Access reviews](#resource-reviews) | GET, POST | 2 |
| [Sessions](#resource-sessions) | DELETE, GET, POST | 3 |

## Access requests

<a id="resource-access-requests"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/account/access-requests`](#GET--api-account-access-requests) | List my access requests |
| `POST` | [`/api/account/access-requests`](#POST--api-account-access-requests) | Request access |
| `POST` | [`/api/account/access-requests/{id}/cancel`](#POST--api-account-access-requests-id-cancel) | Cancel access request |

### List my access requests

<a id="GET--api-account-access-requests"></a>

```http
GET /api/account/access-requests
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `governance` |

**Response** `200`: array of [MyAccessRequestView](#schema-myaccessrequestviewcontracts)

### Request access

<a id="POST--api-account-access-requests"></a>

```http
POST /api/account/access-requests
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `governance` |

**Request body** `application/json`: [AccessRequestInput](#schema-accessrequestinputcontracts)

**Response** `201`

### Cancel access request

<a id="POST--api-account-access-requests-id-cancel"></a>

```http
POST /api/account/access-requests/{id}/cancel
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `governance` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## approvals

<a id="resource-approvals"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/account/approvals`](#GET--api-account-approvals) | List approvals waiting for me |
| `POST` | [`/api/account/approvals/{id}`](#POST--api-account-approvals-id) | Approve or reject a request |

### List approvals waiting for me

<a id="GET--api-account-approvals"></a>

```http
GET /api/account/approvals
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `governance` |

**Response** `200`: array of [ApprovalView](#schema-approvalviewcontracts)

### Approve or reject a request

<a id="POST--api-account-approvals-id"></a>

```http
POST /api/account/approvals/{id}
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `governance` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [DecisionInput](#schema-decisioninputcontracts)

**Response** `204`

## catalog

<a id="resource-catalog"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/account/catalog`](#GET--api-account-catalog) | List requestable groups and roles |

### List requestable groups and roles

<a id="GET--api-account-catalog"></a>

```http
GET /api/account/catalog
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `directory` |

**Response** `200`

## entitlements

<a id="resource-entitlements"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/account/entitlements`](#GET--api-account-entitlements) | List my groups and roles |

### List my groups and roles

<a id="GET--api-account-entitlements"></a>

```http
GET /api/account/entitlements
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `directory` |

**Response** `200`: array of [EntitlementView](#schema-entitlementviewcontracts)

## Linked sign-in providers

<a id="resource-external-logins"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/account/external-logins`](#GET--api-account-external-logins) | List external logins |
| `DELETE` | [`/api/account/external-logins/{id}`](#DELETE--api-account-external-logins-id) | Delete external login |

### List external logins

<a id="GET--api-account-external-logins"></a>

```http
GET /api/account/external-logins
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `federation` |

**Response** `200`: [LinkedAccountsResponse](#schema-linkedaccountsresponsecontracts)

### Delete external login

<a id="DELETE--api-account-external-logins-id"></a>

```http
DELETE /api/account/external-logins/{id}
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `federation` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## me

<a id="resource-me"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/account/me`](#GET--api-account-me) | Get my profile |
| `PUT` | [`/api/account/me`](#PUT--api-account-me) | Update my profile |

### Get my profile

<a id="GET--api-account-me"></a>

```http
GET /api/account/me
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `directory` |

**Response** `200`: [MeResponse](#schema-meresponsecontracts)

### Update my profile

<a id="PUT--api-account-me"></a>

```http
PUT /api/account/me
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `directory` |

**Request body** `application/json`: [ProfileUpdateRequest](#schema-profileupdaterequestcontracts)

**Response** `204`

## MFA (authenticator app)

<a id="resource-mfa"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/api/account/mfa/recovery-codes`](#POST--api-account-mfa-recovery-codes) | Create recovery code |
| `GET` | [`/api/account/mfa/totp`](#GET--api-account-mfa-totp) | Get authenticator app status |
| `DELETE` | [`/api/account/mfa/totp`](#DELETE--api-account-mfa-totp) | Remove the authenticator app |
| `POST` | [`/api/account/mfa/totp/enable`](#POST--api-account-mfa-totp-enable) | Confirm and enable the authenticator app |
| `POST` | [`/api/account/mfa/totp/setup`](#POST--api-account-mfa-totp-setup) | Start authenticator app set-up |

### Create recovery code

<a id="POST--api-account-mfa-recovery-codes"></a>

```http
POST /api/account/mfa/recovery-codes
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `totp` |

**Response** `200`: [RecoveryCodesResponse](#schema-recoverycodesresponsecontracts)

### Get authenticator app status

<a id="GET--api-account-mfa-totp"></a>

```http
GET /api/account/mfa/totp
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `totp` |

**Response** `200`: [TotpStatusResponse](#schema-totpstatusresponsecontracts)

### Remove the authenticator app

<a id="DELETE--api-account-mfa-totp"></a>

```http
DELETE /api/account/mfa/totp
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `totp` |

**Response** `204`

### Confirm and enable the authenticator app

<a id="POST--api-account-mfa-totp-enable"></a>

```http
POST /api/account/mfa/totp/enable
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `totp` |

**Request body** `application/json`: [EnableTotpRequest](#schema-enabletotprequestcontracts)

**Response** `200`: [EnableTotpResponse](#schema-enabletotpresponsecontracts)

### Start authenticator app set-up

<a id="POST--api-account-mfa-totp-setup"></a>

```http
POST /api/account/mfa/totp/setup
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `totp` |

**Response** `200`: [TotpSetupResponse](#schema-totpsetupresponsecontracts)

## Passkeys

<a id="resource-passkeys"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/account/passkeys`](#GET--api-account-passkeys) | List my passkeys |
| `POST` | [`/api/account/passkeys`](#POST--api-account-passkeys) | Register a passkey |
| `POST` | [`/api/account/passkeys/options`](#POST--api-account-passkeys-options) | Get passkey registration options |
| `PATCH` | [`/api/account/passkeys/{id}`](#PATCH--api-account-passkeys-id) | Rename a passkey |
| `DELETE` | [`/api/account/passkeys/{id}`](#DELETE--api-account-passkeys-id) | Delete passkey |

### List my passkeys

<a id="GET--api-account-passkeys"></a>

```http
GET /api/account/passkeys
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `passkey` |

**Response** `200`: array of [PasskeyView](#schema-passkeyviewcontracts)

### Register a passkey

<a id="POST--api-account-passkeys"></a>

```http
POST /api/account/passkeys
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `passkey` |

**Request body** `application/json`: [RegisterPasskeyRequest](#schema-registerpasskeyrequestcontracts)

**Response** `200`: [RegisterPasskeyResponse](#schema-registerpasskeyresponsecontracts)

### Get passkey registration options

<a id="POST--api-account-passkeys-options"></a>

```http
POST /api/account/passkeys/options
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `passkey` |

**Response** `200`: [CeremonyOptionsResponse](#schema-ceremonyoptionsresponsecontracts)

### Rename a passkey

<a id="PATCH--api-account-passkeys-id"></a>

```http
PATCH /api/account/passkeys/{id}
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `passkey` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [RenamePasskeyRequest](#schema-renamepasskeyrequestcontracts)

**Response** `204`

### Delete passkey

<a id="DELETE--api-account-passkeys-id"></a>

```http
DELETE /api/account/passkeys/{id}
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `passkey` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## Password

<a id="resource-password"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/account/password`](#GET--api-account-password) | Get password status |
| `POST` | [`/api/account/password`](#POST--api-account-password) | Change my password |

### Get password status

<a id="GET--api-account-password"></a>

```http
GET /api/account/password
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `password` |

**Response** `200`: [PasswordStatusResponse](#schema-passwordstatusresponsecontracts)

### Change my password

<a id="POST--api-account-password"></a>

```http
POST /api/account/password
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `password` |

**Request body** `application/json`: [ChangePasswordRequest](#schema-changepasswordrequestcontracts)

**Response** `204`

## Privacy (DSAR)

<a id="resource-privacy"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/account/privacy/export`](#GET--api-account-privacy-export) | Download my data |
| `GET` | [`/api/account/privacy/requests`](#GET--api-account-privacy-requests) | List my privacy requests |
| `POST` | [`/api/account/privacy/requests`](#POST--api-account-privacy-requests) | Submit a privacy request |

### Download my data

<a id="GET--api-account-privacy-export"></a>

```http
GET /api/account/privacy/export
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `privacy` |

**Response** `200`

### List my privacy requests

<a id="GET--api-account-privacy-requests"></a>

```http
GET /api/account/privacy/requests
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `privacy` |

**Response** `200`: array of [MyDsarView](#schema-mydsarviewcontracts)

### Submit a privacy request

<a id="POST--api-account-privacy-requests"></a>

```http
POST /api/account/privacy/requests
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `privacy` |

**Request body** `application/json`: [DsarInput](#schema-dsarinputcontracts)

**Response** `201`

## Access reviews

<a id="resource-reviews"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/account/reviews`](#GET--api-account-reviews) | List review items assigned to me |
| `POST` | [`/api/account/reviews/items/{id}`](#POST--api-account-reviews-items-id) | Decide a review item |

### List review items assigned to me

<a id="GET--api-account-reviews"></a>

```http
GET /api/account/reviews
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `governance` |

**Response** `200`: array of [MyReviewItemView](#schema-myreviewitemviewcontracts)

### Decide a review item

<a id="POST--api-account-reviews-items-id"></a>

```http
POST /api/account/reviews/items/{id}
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `governance` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [ItemDecisionInput](#schema-itemdecisioninputcontracts)

**Response** `204`

## Sessions

<a id="resource-sessions"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/account/sessions`](#GET--api-account-sessions) | List my sessions |
| `POST` | [`/api/account/sessions/revoke-others`](#POST--api-account-sessions-revoke-others) | Sign out all other sessions |
| `DELETE` | [`/api/account/sessions/{id}`](#DELETE--api-account-sessions-id) | Sign out a session |

### List my sessions

<a id="GET--api-account-sessions"></a>

```http
GET /api/account/sessions
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `session` |

**Response** `200`: array of [SessionView](#schema-sessionviewcontracts)

### Sign out all other sessions

<a id="POST--api-account-sessions-revoke-others"></a>

```http
POST /api/account/sessions/revoke-others
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `session` |

**Response** `200`: [RevokeCountResponse](#schema-revokecountresponsecontracts)

### Sign out a session

<a id="DELETE--api-account-sessions-id"></a>

```http
DELETE /api/account/sessions/{id}
```

|  |  |
|---|---|
| Authorization | signed-in user |
| Service | `session` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## Schemas

### AccessRequestInput

<a id="schema-accessrequestinputcontracts"></a>

C# type `AccessRequestInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `appRoleId` | string (uuid), nullable | no |  |
| `groupId` | string (uuid), nullable | no |  |
| `justification` | string | yes |  |
| `durationDays` | integer, nullable | no |  |

### AccessRequestStatus

<a id="schema-accessrequeststatusdomain"></a>

C# type `AccessRequestStatusDomain`.

Enumeration, serialised as a string: `Pending`, `Approved`, `Rejected`, `Cancelled`, `Expired`.

### AdminRole

<a id="schema-adminroledomain"></a>

C# type `AdminRoleDomain`.

Enumeration, serialised as a string: `None`, `Auditor`, `TenantAdmin`.

### ApprovalView

<a id="schema-approvalviewcontracts"></a>

C# type `ApprovalViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `justification` | string | yes |  |
| `durationDays` | integer, nullable | no |  |
| `createdAt` | string (date-time) | yes |  |
| `beneficiary` | string | yes |  |
| `target` | string | yes |  |
| `privileged` | boolean | yes |  |

### AssignmentSource

<a id="schema-assignmentsourcedomain"></a>

C# type `AssignmentSourceDomain`.

Enumeration, serialised as a string: `Direct`, `AccessRequest`, `Directory`.

### AvailableProviderView

<a id="schema-availableproviderviewcontracts"></a>

C# type `AvailableProviderViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `displayName` | string | yes |  |
| `kind` | string | yes |  |

### CeremonyOptionsResponse

<a id="schema-ceremonyoptionsresponsecontracts"></a>

C# type `CeremonyOptionsResponseContracts`.

WebAuthn options serialised by Fido2NetLib (base64url binary fields) plus the ceremony id.

| Property | Type | Required | Description |
|---|---|---|---|
| `flowId` | string | yes |  |
| `options` | any JSON, nullable | no |  |

### ChangePasswordRequest

<a id="schema-changepasswordrequestcontracts"></a>

C# type `ChangePasswordRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `currentPassword` | string, nullable | no |  |
| `newPassword` | string | yes |  |

### DecisionInput

<a id="schema-decisioninputcontracts"></a>

C# type `DecisionInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `approve` | boolean | yes |  |
| `comment` | string, nullable | no |  |

### DsarInput

<a id="schema-dsarinputcontracts"></a>

C# type `DsarInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `type` | [DsarType](#schema-dsartypedomain) (enum) | yes |  |
| `details` | string, nullable | no |  |

### DsarStatus

<a id="schema-dsarstatusdomain"></a>

C# type `DsarStatusDomain`.

Enumeration, serialised as a string: `Received`, `InProgress`, `Completed`, `Rejected`.

### DsarType

<a id="schema-dsartypedomain"></a>

C# type `DsarTypeDomain`.

Enumeration, serialised as a string: `Access`, `Rectification`, `Erasure`, `Portability`.

### EnableTotpRequest

<a id="schema-enabletotprequestcontracts"></a>

C# type `EnableTotpRequestContracts`.

`PendingToken` is supplied during forced enrolment so the new factor also completes the sign-in.

| Property | Type | Required | Description |
|---|---|---|---|
| `code` | string | yes |  |
| `pendingToken` | string, nullable | no |  |

### EnableTotpResponse

<a id="schema-enabletotpresponsecontracts"></a>

C# type `EnableTotpResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `recoveryCodes` | array of string | yes |  |
| `assertion` | string, nullable | no |  |

### EntitlementView

<a id="schema-entitlementviewcontracts"></a>

C# type `EntitlementViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `roleAssignmentId` | string (uuid), nullable | no |  |
| `groupId` | string (uuid), nullable | no |  |
| `applicationId` | string (uuid), nullable | no |  |
| `applicationName` | string, nullable | no |  |
| `name` | string | yes |  |
| `kind` | string | yes |  |
| `source` | [AssignmentSource](#schema-assignmentsourcedomain) (enum) | yes |  |
| `grantedAt` | string (date-time) | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |
| `viaGroup` | boolean | yes |  |

### IdentitySource

<a id="schema-identitysourcedomain"></a>

C# type `IdentitySourceDomain`.

Enumeration, serialised as a string: `Local`, `Ldap`, `External`, `Scim`.

### ItemDecisionInput

<a id="schema-itemdecisioninputcontracts"></a>

C# type `ItemDecisionInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `decision` | [ReviewDecision](#schema-reviewdecisiondomain) (enum) | yes |  |
| `comment` | string, nullable | no |  |

### LinkedAccountView

<a id="schema-linkedaccountviewcontracts"></a>

C# type `LinkedAccountViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `providerId` | string (uuid) | yes |  |
| `provider` | string | yes |  |
| `email` | string, nullable | no |  |
| `createdAt` | string (date-time) | yes |  |
| `lastUsedAt` | string (date-time), nullable | no |  |

### LinkedAccountsResponse

<a id="schema-linkedaccountsresponsecontracts"></a>

C# type `LinkedAccountsResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `links` | array of [LinkedAccountView](#schema-linkedaccountviewcontracts) | yes |  |
| `availableProviders` | array of [AvailableProviderView](#schema-availableproviderviewcontracts) | yes |  |

### LocalizationPolicy

<a id="schema-localizationpolicydomain"></a>

C# type `LocalizationPolicyDomain`.

Languages a tenant offers on its sign-in pages, account console, admin console and e-mails. An empty `SupportedLocales` list offers every language Nexid ships (see `LocalesDomain`).

| Property | Type | Required | Description |
|---|---|---|---|
| `defaultLocale` | string | yes | Language used when neither the request, the user's profile nor the browser selects a supported one. |
| `supportedLocales` | array of string | yes | Locale codes offered to users (`en`, `de`, `pt-BR`…); empty = all. |

### MeResponse

<a id="schema-meresponsecontracts"></a>

C# type `MeResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `userName` | string | yes |  |
| `email` | string, nullable | no |  |
| `emailConfirmed` | boolean | yes |  |
| `phoneNumber` | string, nullable | no |  |
| `displayName` | string | yes |  |
| `givenName` | string, nullable | no |  |
| `familyName` | string, nullable | no |  |
| `locale` | string, nullable | no |  |
| `department` | string, nullable | no |  |
| `jobTitle` | string, nullable | no |  |
| `source` | [IdentitySource](#schema-identitysourcedomain) (enum) | yes |  |
| `adminRole` | [AdminRole](#schema-adminroledomain) (enum) | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `lastLoginAt` | string (date-time), nullable | no |  |
| `amr` | array of string | yes |  |
| `tenant` | [MeTenantView](#schema-metenantviewcontracts) | yes |  |

### MeTenantView

<a id="schema-metenantviewcontracts"></a>

C# type `MeTenantViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `slug` | string | yes |  |
| `name` | string | yes |  |
| `plan` | [SubscriptionPlan](#schema-subscriptionplandomain) (enum) | yes |  |
| `branding` | [TenantBranding](#schema-tenantbrandingdomain) | yes |  |
| `children` | array of [TenantChildDto](#schema-tenantchilddtocontracts) | yes |  |
| `localization` | [LocalizationPolicy](#schema-localizationpolicydomain) | yes |  |

### MyAccessRequestView

<a id="schema-myaccessrequestviewcontracts"></a>

C# type `MyAccessRequestViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `status` | [AccessRequestStatus](#schema-accessrequeststatusdomain) (enum) | yes |  |
| `justification` | string | yes |  |
| `durationDays` | integer, nullable | no |  |
| `createdAt` | string (date-time) | yes |  |
| `decidedAt` | string (date-time), nullable | no |  |
| `decisionComment` | string, nullable | no |  |
| `target` | string | yes |  |

### MyDsarView

<a id="schema-mydsarviewcontracts"></a>

C# type `MyDsarViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `type` | [DsarType](#schema-dsartypedomain) (enum) | yes |  |
| `status` | [DsarStatus](#schema-dsarstatusdomain) (enum) | yes |  |
| `receivedAt` | string (date-time) | yes |  |
| `dueAt` | string (date-time) | yes |  |
| `completedAt` | string (date-time), nullable | no |  |
| `resolutionNotes` | string, nullable | no |  |
| `hasExport` | boolean | yes |  |

### MyReviewItemView

<a id="schema-myreviewitemviewcontracts"></a>

C# type `MyReviewItemViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `entitlementLabel` | string | yes |  |
| `decision` | [ReviewDecision](#schema-reviewdecisiondomain) (enum) | yes |  |
| `comment` | string, nullable | no |  |
| `campaign` | string | yes |  |
| `dueAt` | string (date-time) | yes |  |
| `user` | [PersonView](#schema-personviewcontracts) | yes |  |

### PasskeyView

<a id="schema-passkeyviewcontracts"></a>

C# type `PasskeyViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `nickname` | string | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `lastUsedAt` | string (date-time), nullable | no |  |
| `isBackedUp` | boolean | yes |  |
| `isBackupEligible` | boolean | yes |  |
| `transports` | array of string | yes |  |

### PasswordStatusResponse

<a id="schema-passwordstatusresponsecontracts"></a>

C# type `PasswordStatusResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `hasPassword` | boolean | yes |  |
| `directoryManaged` | boolean | yes |  |

### PersonView

<a id="schema-personviewcontracts"></a>

C# type `PersonViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `userName` | string | yes |  |
| `displayName` | string | yes |  |
| `department` | string, nullable | no |  |
| `status` | [UserStatus](#schema-userstatusdomain) (enum) | yes |  |
| `lastLoginAt` | string (date-time), nullable | no |  |

### ProfileUpdateRequest

<a id="schema-profileupdaterequestcontracts"></a>

C# type `ProfileUpdateRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `displayName` | string, nullable | no |  |
| `givenName` | string, nullable | no |  |
| `familyName` | string, nullable | no |  |
| `locale` | string, nullable | no |  |
| `phoneNumber` | string, nullable | no |  |

### RecoveryCodesResponse

<a id="schema-recoverycodesresponsecontracts"></a>

C# type `RecoveryCodesResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `recoveryCodes` | array of string | yes |  |

### RegisterPasskeyRequest

<a id="schema-registerpasskeyrequestcontracts"></a>

C# type `RegisterPasskeyRequestContracts`.

`PendingToken` is supplied during forced enrolment so the new key also completes the sign-in.

| Property | Type | Required | Description |
|---|---|---|---|
| `flowId` | string | yes |  |
| `credential` | AuthenticatorAttestationRawResponse | yes |  |
| `nickname` | string, nullable | no |  |
| `pendingToken` | string, nullable | no |  |

### RegisterPasskeyResponse

<a id="schema-registerpasskeyresponsecontracts"></a>

C# type `RegisterPasskeyResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `nickname` | string | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `assertion` | string, nullable | no |  |

### RenamePasskeyRequest

<a id="schema-renamepasskeyrequestcontracts"></a>

C# type `RenamePasskeyRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `nickname` | string | yes |  |

### ReviewDecision

<a id="schema-reviewdecisiondomain"></a>

C# type `ReviewDecisionDomain`.

Enumeration, serialised as a string: `Pending`, `Keep`, `Revoke`.

### RevokeCountResponse

<a id="schema-revokecountresponsecontracts"></a>

C# type `RevokeCountResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `revoked` | integer | yes |  |

### SessionView

<a id="schema-sessionviewcontracts"></a>

C# type `SessionViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `userId` | string (uuid) | yes |  |
| `user` | string | yes |  |
| `userName` | string | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `lastSeenAt` | string (date-time) | yes |  |
| `expiresAt` | string (date-time) | yes |  |
| `ipAddress` | string, nullable | no |  |
| `deviceLabel` | string, nullable | no |  |
| `userAgent` | string, nullable | no |  |
| `authMethods` | array of string | yes |  |
| `persistent` | boolean | yes |  |
| `mfa` | boolean | yes |  |
| `current` | boolean | yes |  |

### SubscriptionPlan

<a id="schema-subscriptionplandomain"></a>

C# type `SubscriptionPlanDomain`.

Enumeration, serialised as a string: `Free`, `Pro`, `Enterprise`.

### TenantBranding

<a id="schema-tenantbrandingdomain"></a>

C# type `TenantBrandingDomain`.

| Property | Type | Required | Description |
|---|---|---|---|
| `displayName` | string, nullable | no |  |
| `logoUrl` | string, nullable | no |  |
| `faviconUrl` | string, nullable | no |  |
| `primaryColor` | string | yes |  |
| `accentColor` | string | yes |  |
| `backgroundColor` | string | yes |  |
| `surfaceColor` | string | yes |  |
| `textColor` | string | yes |  |
| `loginTitle` | string, nullable | no |  |
| `loginSubtitle` | string, nullable | no |  |
| `privacyPolicyUrl` | string, nullable | no |  |
| `termsUrl` | string, nullable | no |  |
| `supportEmail` | string, nullable | no |  |

### TenantChildDto

<a id="schema-tenantchilddtocontracts"></a>

C# type `TenantChildDtoContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `slug` | string | yes |  |
| `name` | string | yes |  |

### TotpSetupResponse

<a id="schema-totpsetupresponsecontracts"></a>

C# type `TotpSetupResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `sharedKey` | string | yes |  |
| `otpauthUri` | string | yes |  |

### TotpStatusResponse

<a id="schema-totpstatusresponsecontracts"></a>

C# type `TotpStatusResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `enabled` | boolean | yes |  |
| `recoveryCodesLeft` | integer | yes |  |

### UserStatus

<a id="schema-userstatusdomain"></a>

C# type `UserStatusDomain`.

Enumeration, serialised as a string: `Active`, `Suspended`, `Deprovisioned`, `PendingVerification`.
