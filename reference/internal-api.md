---
title: Internal service API
summary: Service-to-service endpoints on the backend network.
kind: reference
---

# Internal service API

Services call each other on `http://{service}:8080/internal/...` with a short-lived service token. These routes are excluded from the
public API, blocked at NGINX (`location ^~ /internal/ { return 404; }`) and reachable only on the encrypted overlay network.
They are documented for developers working on Nexid itself and are not a stable contract.

> [!NOTE]
> This reference is generated from the source by `docs/tools/gen_reference.py`. It lists 61 endpoints.

## Overview

| Resource | Methods | Endpoints |
|---|---|---|
| [applications](#resource-applications) | GET, POST | 6 |
| [catalog](#resource-catalog) | GET | 1 |
| [credentials](#resource-credentials) | POST | 1 |
| [directory-sync](#resource-directory-sync) | POST | 1 |
| [directory-view](#resource-directory-view) | GET | 1 |
| [entitlements](#resource-entitlements) | GET, POST | 3 |
| [Groups](#resource-groups) | POST | 1 |
| [Identity providers (social and OIDC)](#resource-identity-providers) | GET | 1 |
| [LDAP / Active Directory connectors](#resource-ldap) | GET, POST | 2 |
| [login-options](#resource-login-options) | GET | 1 |
| [oauth](#resource-oauth) | POST | 1 |
| [passwords](#resource-passwords) | GET, POST | 5 |
| [Privacy (DSAR)](#resource-privacy) | GET | 1 |
| [provisioning](#resource-provisioning) | GET, POST | 11 |
| [Compliance reports](#resource-reports) | GET | 9 |
| [Sessions](#resource-sessions) | GET, POST | 3 |
| [Tenants](#resource-tenants) | GET | 4 |
| [TOTP](#resource-totp) | GET, POST | 2 |
| [Users](#resource-users) | GET, POST | 7 |

## applications

<a id="resource-applications"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/internal/applications/by-key/{protocol}/{key}`](#GET--internal-applications-by-key-protocol-key) | Get by key |
| `GET` | [`/internal/applications/reference`](#GET--internal-applications-reference) | Get the tenant reference application |
| `POST` | [`/internal/applications/reference`](#POST--internal-applications-reference) | Create the tenant reference application |
| `GET` | [`/internal/applications/{id}`](#GET--internal-applications-id) | Get application |
| `POST` | [`/internal/applications/{id}/decide`](#POST--internal-applications-id-decide) | Policy decision for an application |
| `POST` | [`/internal/applications/{id}/protocol-key`](#POST--internal-applications-id-protocol-key) | Register the protocol key of an application |

### Get by key

<a id="GET--internal-applications-by-key-protocol-key"></a>

```http
GET /internal/applications/by-key/{protocol}/{key}
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `appregistry` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `protocol` | path | [AppProtocol](#schema-appprotocoldomain) (enum) | yes |
| `key` | path | string | yes |

**Response** `200`

### Get the tenant reference application

<a id="GET--internal-applications-reference"></a>

```http
GET /internal/applications/reference
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `appregistry` |

**Response** `200`

### Create the tenant reference application

<a id="POST--internal-applications-reference"></a>

```http
POST /internal/applications/reference
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `appregistry` |

**Request body** `application/json`: [CreateReferenceAppRequest](#schema-createreferenceapprequestcontracts)

**Response** `200`: [ReferenceAppDto](#schema-referenceappdtocontracts)

### Get application

<a id="GET--internal-applications-id"></a>

```http
GET /internal/applications/{id}
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `appregistry` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`

### Policy decision for an application

<a id="POST--internal-applications-id-decide"></a>

```http
POST /internal/applications/{id}/decide
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `appregistry` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [AppPolicyRequest](#schema-apppolicyrequestcontracts)

**Response** `200`: [AppPolicyDecision](#schema-apppolicydecisioncontracts)

### Register the protocol key of an application

<a id="POST--internal-applications-id-protocol-key"></a>

```http
POST /internal/applications/{id}/protocol-key
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `appregistry` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [SetProtocolKeyRequest](#schema-setprotocolkeyrequestcontracts)

**Response** `204`

## catalog

<a id="resource-catalog"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/internal/catalog/{kind}/{id}`](#GET--internal-catalog-kind-id) | Resolve a catalog item |

### Resolve a catalog item

<a id="GET--internal-catalog-kind-id"></a>

```http
GET /internal/catalog/{kind}/{id}
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `kind` | path | string | yes |
| `id` | path | string (uuid) | yes |

**Response** `200`

## credentials

<a id="resource-credentials"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/internal/credentials/check`](#POST--internal-credentials-check) | Check |

### Check

<a id="POST--internal-credentials-check"></a>

```http
POST /internal/credentials/check
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `password` |

**Request body** `application/json`: [CredentialCheckRequest](#schema-credentialcheckrequestcontracts)

**Response** `200`: [CredentialCheckResult](#schema-credentialcheckresultcontracts)

## directory-sync

<a id="resource-directory-sync"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/internal/directory-sync`](#POST--internal-directory-sync) | Apply an LDAP synchronisation batch |

### Apply an LDAP synchronisation batch

<a id="POST--internal-directory-sync"></a>

```http
POST /internal/directory-sync
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Request body** `application/json`: [DirectorySyncBatch](#schema-directorysyncbatchcontracts)

**Response** `200`: [DirectorySyncResult](#schema-directorysyncresultcontracts)

## directory-view

<a id="resource-directory-view"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/internal/directory-view`](#GET--internal-directory-view) | Get directory view |

### Get directory view

<a id="GET--internal-directory-view"></a>

```http
GET /internal/directory-view
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `applicationId` | query | string (uuid) | yes |
| `assignedOnly` | query | boolean, nullable | no |

**Response** `200`: [DirectoryView](#schema-directoryviewcontracts)

## entitlements

<a id="resource-entitlements"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/internal/entitlements/grant`](#POST--internal-entitlements-grant) | Grant an entitlement |
| `GET` | [`/internal/entitlements/review-source`](#GET--internal-entitlements-review-source) | Get review source |
| `POST` | [`/internal/entitlements/revoke`](#POST--internal-entitlements-revoke) | Revoke an entitlement |

### Grant an entitlement

<a id="POST--internal-entitlements-grant"></a>

```http
POST /internal/entitlements/grant
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Request body** `application/json`: [GrantEntitlementRequest](#schema-grantentitlementrequestcontracts)

**Response** `204`

### Get review source

<a id="GET--internal-entitlements-review-source"></a>

```http
GET /internal/entitlements/review-source
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `applicationId` | query | string (uuid), nullable | no |
| `groupId` | query | string (uuid), nullable | no |

**Response** `200`: array of [ReviewSourceItem](#schema-reviewsourceitemcontracts)

### Revoke an entitlement

<a id="POST--internal-entitlements-revoke"></a>

```http
POST /internal/entitlements/revoke
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Request body** `application/json`: [RevokeEntitlementRequest](#schema-revokeentitlementrequestcontracts)

**Response** `204`

## Groups

<a id="resource-groups"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/internal/groups/existing`](#POST--internal-groups-existing) | Filter existing group ids |

### Filter existing group ids

<a id="POST--internal-groups-existing"></a>

```http
POST /internal/groups/existing
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Request body** `application/json`: [GroupIdsRequest](#schema-groupidsrequestcontracts)

**Response** `200`: array of string (uuid)

## Identity providers (social and OIDC)

<a id="resource-identity-providers"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/internal/identity-providers/public`](#GET--internal-identity-providers-public) | List identity providers shown on the login page |

### List identity providers shown on the login page

<a id="GET--internal-identity-providers-public"></a>

```http
GET /internal/identity-providers/public
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `federation` |

**Response** `200`: array of [PublicProviderDto](#schema-publicproviderdtocontracts)

## LDAP / Active Directory connectors

<a id="resource-ldap"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/internal/ldap/authenticate`](#POST--internal-ldap-authenticate) | Authenticate against an LDAP connector |
| `GET` | [`/internal/ldap/enabled`](#GET--internal-ldap-enabled) | Is an LDAP connector enabled |

### Authenticate against an LDAP connector

<a id="POST--internal-ldap-authenticate"></a>

```http
POST /internal/ldap/authenticate
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `ldap` |

**Request body** `application/json`: [LdapAuthenticateRequest](#schema-ldapauthenticaterequestcontracts)

**Response** `200`

### Is an LDAP connector enabled

<a id="GET--internal-ldap-enabled"></a>

```http
GET /internal/ldap/enabled
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `ldap` |

**Response** `200`: [BoolDto](#schema-booldtocontracts)

## login-options

<a id="resource-login-options"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/internal/login-options`](#GET--internal-login-options) | List login options |

### List login options

<a id="GET--internal-login-options"></a>

```http
GET /internal/login-options
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `kerberos` |

**Response** `200`: [KerberosLoginOptions](#schema-kerberosloginoptionscontracts)

## oauth

<a id="resource-oauth"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/internal/oauth/clients`](#POST--internal-oauth-clients) | Create an OAuth client |

### Create an OAuth client

<a id="POST--internal-oauth-clients"></a>

```http
POST /internal/oauth/clients
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `oauth` |

**Request body** `application/json`: [RegisterOAuthClientRequest](#schema-registeroauthclientrequestcontracts)

**Response** `200`: [OAuthClientRegistered](#schema-oauthclientregisteredcontracts)

## passwords

<a id="resource-passwords"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/internal/passwords/validate`](#POST--internal-passwords-validate) | Validate |
| `POST` | [`/internal/passwords/{userId}`](#POST--internal-passwords-userid) | Set initial password |
| `POST` | [`/internal/passwords/{userId}/confirmation-email`](#POST--internal-passwords-userid-confirmation-email) | Send confirmation e-mail |
| `GET` | [`/internal/passwords/{userId}/exists`](#GET--internal-passwords-userid-exists) | Does the user have a password |
| `POST` | [`/internal/passwords/{userId}/invitation`](#POST--internal-passwords-userid-invitation) | Send invitation e-mail |

### Validate

<a id="POST--internal-passwords-validate"></a>

```http
POST /internal/passwords/validate
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `password` |

**Request body** `application/json`: [ValidatePasswordRequest](#schema-validatepasswordrequestcontracts)

**Response** `204`

### Set initial password

<a id="POST--internal-passwords-userid"></a>

```http
POST /internal/passwords/{userId}
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `password` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `userId` | path | string (uuid) | yes |

**Request body** `application/json`: [SetPasswordRequest](#schema-setpasswordrequestcontracts)

**Response** `204`

### Send confirmation e-mail

<a id="POST--internal-passwords-userid-confirmation-email"></a>

```http
POST /internal/passwords/{userId}/confirmation-email
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `password` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `userId` | path | string (uuid) | yes |

**Response** `204`

### Does the user have a password

<a id="GET--internal-passwords-userid-exists"></a>

```http
GET /internal/passwords/{userId}/exists
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `password` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `userId` | path | string (uuid) | yes |

**Response** `200`: [BoolDto](#schema-booldtocontracts)

### Send invitation e-mail

<a id="POST--internal-passwords-userid-invitation"></a>

```http
POST /internal/passwords/{userId}/invitation
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `password` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `userId` | path | string (uuid) | yes |

**Response** `204`

## Privacy (DSAR)

<a id="resource-privacy"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/internal/privacy/export/{userId}`](#GET--internal-privacy-export-userid) | Export a user's data from this service |

### Export a user's data from this service

<a id="GET--internal-privacy-export-userid"></a>

```http
GET /internal/privacy/export/{userId}
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `audit` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `userId` | path | string (uuid) | yes |

**Response** `200`

## provisioning

<a id="resource-provisioning"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/internal/provisioning/groups`](#POST--internal-provisioning-groups) | Create group (SCIM) |
| `POST` | [`/internal/provisioning/groups/query`](#POST--internal-provisioning-groups-query) | Query groups (SCIM filter) |
| `GET` | [`/internal/provisioning/groups/{id}`](#GET--internal-provisioning-groups-id) | Get group (SCIM) |
| `POST` | [`/internal/provisioning/groups/{id}/delete`](#POST--internal-provisioning-groups-id-delete) | Delete group (SCIM) |
| `POST` | [`/internal/provisioning/groups/{id}/members`](#POST--internal-provisioning-groups-id-members) | Add member to group |
| `POST` | [`/internal/provisioning/groups/{id}/replace`](#POST--internal-provisioning-groups-id-replace) | Replace group (SCIM) |
| `POST` | [`/internal/provisioning/users`](#POST--internal-provisioning-users) | Create user (SCIM) |
| `POST` | [`/internal/provisioning/users/query`](#POST--internal-provisioning-users-query) | Query users (SCIM filter) |
| `GET` | [`/internal/provisioning/users/{id}`](#GET--internal-provisioning-users-id) | Get user (SCIM) |
| `POST` | [`/internal/provisioning/users/{id}/delete`](#POST--internal-provisioning-users-id-delete) | Delete user (SCIM) |
| `POST` | [`/internal/provisioning/users/{id}/replace`](#POST--internal-provisioning-users-id-replace) | Replace user (SCIM) |

### Create group (SCIM)

<a id="POST--internal-provisioning-groups"></a>

```http
POST /internal/provisioning/groups
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Request body** `application/json`: [ProvisionGroupRequest](#schema-provisiongrouprequestcontracts)

**Response** `200`: [ProvisionedGroup](#schema-provisionedgroupcontracts)

### Query groups (SCIM filter)

<a id="POST--internal-provisioning-groups-query"></a>

```http
POST /internal/provisioning/groups/query
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Request body** `application/json`: [ProvisioningQuery](#schema-provisioningquerycontracts)

**Response** `200`: [ProvisionedGroupPage](#schema-provisionedgrouppagecontracts)

### Get group (SCIM)

<a id="GET--internal-provisioning-groups-id"></a>

```http
GET /internal/provisioning/groups/{id}
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`

### Delete group (SCIM)

<a id="POST--internal-provisioning-groups-id-delete"></a>

```http
POST /internal/provisioning/groups/{id}/delete
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

### Add member to group

<a id="POST--internal-provisioning-groups-id-members"></a>

```http
POST /internal/provisioning/groups/{id}/members
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [GroupMembersChange](#schema-groupmemberschangecontracts)

**Response** `200`: [ProvisionedGroup](#schema-provisionedgroupcontracts)

### Replace group (SCIM)

<a id="POST--internal-provisioning-groups-id-replace"></a>

```http
POST /internal/provisioning/groups/{id}/replace
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [ProvisionGroupRequest](#schema-provisiongrouprequestcontracts)

**Response** `200`: [ProvisionedGroup](#schema-provisionedgroupcontracts)

### Create user (SCIM)

<a id="POST--internal-provisioning-users"></a>

```http
POST /internal/provisioning/users
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Request body** `application/json`: [ProvisionUserRequest](#schema-provisionuserrequestcontracts)

**Response** `200`: [ProvisionedUser](#schema-provisionedusercontracts)

### Query users (SCIM filter)

<a id="POST--internal-provisioning-users-query"></a>

```http
POST /internal/provisioning/users/query
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Request body** `application/json`: [ProvisioningQuery](#schema-provisioningquerycontracts)

**Response** `200`: [ProvisionedUserPage](#schema-provisioneduserpagecontracts)

### Get user (SCIM)

<a id="GET--internal-provisioning-users-id"></a>

```http
GET /internal/provisioning/users/{id}
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`

### Delete user (SCIM)

<a id="POST--internal-provisioning-users-id-delete"></a>

```http
POST /internal/provisioning/users/{id}/delete
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

### Replace user (SCIM)

<a id="POST--internal-provisioning-users-id-replace"></a>

```http
POST /internal/provisioning/users/{id}/replace
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [ProvisionUserRequest](#schema-provisionuserrequestcontracts)

**Response** `200`: [ProvisionedUser](#schema-provisionedusercontracts)

## Compliance reports

<a id="resource-reports"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/internal/reports/active-sessions`](#GET--internal-reports-active-sessions) | List active sessions |
| `GET` | [`/internal/reports/applications`](#GET--internal-reports-applications) | Applications report data |
| `GET` | [`/internal/reports/applications-mfa`](#GET--internal-reports-applications-mfa) | Get applications MFA |
| `GET` | [`/internal/reports/audit-counts`](#GET--internal-reports-audit-counts) | List audit counts |
| `GET` | [`/internal/reports/dsar-counts`](#GET--internal-reports-dsar-counts) | List DSAR counts |
| `GET` | [`/internal/reports/entitlements`](#GET--internal-reports-entitlements) | Entitlements report data |
| `GET` | [`/internal/reports/factor-users`](#GET--internal-reports-factor-users) | List factor users |
| `GET` | [`/internal/reports/mfa-users`](#GET--internal-reports-mfa-users) | List MFA users |
| `GET` | [`/internal/reports/users`](#GET--internal-reports-users) | Users report data |

### List active sessions

<a id="GET--internal-reports-active-sessions"></a>

```http
GET /internal/reports/active-sessions
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `session` |

**Response** `200`: [CountDto](#schema-countdtocontracts)

### Applications report data

<a id="GET--internal-reports-applications"></a>

```http
GET /internal/reports/applications
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `appregistry` |

**Response** `200`: [CountDto](#schema-countdtocontracts)

### Get applications MFA

<a id="GET--internal-reports-applications-mfa"></a>

```http
GET /internal/reports/applications-mfa
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `appregistry` |

**Response** `200`: [CountDto](#schema-countdtocontracts)

### List audit counts

<a id="GET--internal-reports-audit-counts"></a>

```http
GET /internal/reports/audit-counts
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `audit` |

**Response** `200`: [AuditCountsDto](#schema-auditcountsdtocontracts)

### List DSAR counts

<a id="GET--internal-reports-dsar-counts"></a>

```http
GET /internal/reports/dsar-counts
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `privacy` |

**Response** `200`: [DsarCountsDto](#schema-dsarcountsdtocontracts)

### Entitlements report data

<a id="GET--internal-reports-entitlements"></a>

```http
GET /internal/reports/entitlements
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Response** `200`: array of [EntitlementReportRow](#schema-entitlementreportrowcontracts)

### List factor users

<a id="GET--internal-reports-factor-users"></a>

```http
GET /internal/reports/factor-users
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `session` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `method` | query | string | yes |

**Response** `200`: array of string (uuid)

### List MFA users

<a id="GET--internal-reports-mfa-users"></a>

```http
GET /internal/reports/mfa-users
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `session` |

**Response** `200`: array of string (uuid)

### Users report data

<a id="GET--internal-reports-users"></a>

```http
GET /internal/reports/users
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Response** `200`: array of [UserReportRow](#schema-userreportrowcontracts)

## Sessions

<a id="resource-sessions"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/internal/sessions/introspect`](#POST--internal-sessions-introspect) | Introspect a session cookie |
| `GET` | [`/internal/sessions/{id}/active`](#GET--internal-sessions-id-active) | Is the session active |
| `POST` | [`/internal/sessions/{id}/revoke`](#POST--internal-sessions-id-revoke) | Revoke a session |

### Introspect a session cookie

<a id="POST--internal-sessions-introspect"></a>

```http
POST /internal/sessions/introspect
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `session` |

**Request body** `application/json`: [TokenRequest](#schema-tokenrequestcontracts)

**Response** `200`

### Is the session active

<a id="GET--internal-sessions-id-active"></a>

```http
GET /internal/sessions/{id}/active
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `session` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [BoolDto](#schema-booldtocontracts)

### Revoke a session

<a id="POST--internal-sessions-id-revoke"></a>

```http
POST /internal/sessions/{id}/revoke
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `session` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |
| `reason` | query | string, nullable | no |

**Response** `204`

## Tenants

<a id="resource-tenants"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/internal/tenants/by-slug/{slug}`](#GET--internal-tenants-by-slug-slug) | Get by slug |
| `GET` | [`/internal/tenants/{ancestorId}/descendants/{descendantId}`](#GET--internal-tenants-ancestorid-descendants-descendantid) | Is a tenant a descendant |
| `GET` | [`/internal/tenants/{id}`](#GET--internal-tenants-id) | Get tenant |
| `GET` | [`/internal/tenants/{id}/children`](#GET--internal-tenants-id-children) | List child tenants |

### Get by slug

<a id="GET--internal-tenants-by-slug-slug"></a>

```http
GET /internal/tenants/by-slug/{slug}
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `tenant` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `slug` | path | string | yes |

**Response** `200`

### Is a tenant a descendant

<a id="GET--internal-tenants-ancestorid-descendants-descendantid"></a>

```http
GET /internal/tenants/{ancestorId}/descendants/{descendantId}
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `tenant` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `ancestorId` | path | string (uuid) | yes |
| `descendantId` | path | string (uuid) | yes |

**Response** `200`: [BoolDto](#schema-booldtocontracts)

### Get tenant

<a id="GET--internal-tenants-id"></a>

```http
GET /internal/tenants/{id}
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `tenant` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`

### List child tenants

<a id="GET--internal-tenants-id-children"></a>

```http
GET /internal/tenants/{id}/children
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `tenant` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: array of [TenantChildDto](#schema-tenantchilddtocontracts)

## TOTP

<a id="resource-totp"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/internal/totp/{userId}/enabled`](#GET--internal-totp-userid-enabled) | Is the authenticator app enabled |
| `POST` | [`/internal/totp/{userId}/verify`](#POST--internal-totp-userid-verify) | Verify a TOTP code |

### Is the authenticator app enabled

<a id="GET--internal-totp-userid-enabled"></a>

```http
GET /internal/totp/{userId}/enabled
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `totp` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `userId` | path | string (uuid) | yes |

**Response** `200`: [BoolDto](#schema-booldtocontracts)

### Verify a TOTP code

<a id="POST--internal-totp-userid-verify"></a>

```http
POST /internal/totp/{userId}/verify
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `totp` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `userId` | path | string (uuid) | yes |

**Request body** `application/json`: [TotpCheckRequest](#schema-totpcheckrequestcontracts)

**Response** `200`: [BoolDto](#schema-booldtocontracts)

## Users

<a id="resource-users"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/internal/users`](#POST--internal-users) | Create user |
| `POST` | [`/internal/users/brief`](#POST--internal-users-brief) | Get brief user records |
| `GET` | [`/internal/users/count-active`](#GET--internal-users-count-active) | Get count active |
| `GET` | [`/internal/users/lookup`](#GET--internal-users-lookup) | Look up a user by name or e-mail |
| `GET` | [`/internal/users/{id}`](#GET--internal-users-id) | Get user |
| `GET` | [`/internal/users/{id}/claims-data`](#GET--internal-users-id-claims-data) | Get claim source data of user |
| `POST` | [`/internal/users/{id}/email-confirmed`](#POST--internal-users-id-email-confirmed) | Mark e-mail as confirmed |

### Create user

<a id="POST--internal-users"></a>

```http
POST /internal/users
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Request body** `application/json`: [CreateUserRequest](#schema-createuserrequestcontracts)

**Response** `200`: [UserDto](#schema-userdtocontracts)

### Get brief user records

<a id="POST--internal-users-brief"></a>

```http
POST /internal/users/brief
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Request body** `application/json`: [UserIdsRequest](#schema-useridsrequestcontracts)

**Response** `200`: array of [UserBriefDto](#schema-userbriefdtocontracts)

### Get count active

<a id="GET--internal-users-count-active"></a>

```http
GET /internal/users/count-active
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenantId` | query | string (uuid), nullable | no |

**Response** `200`: [CountDto](#schema-countdtocontracts)

### Look up a user by name or e-mail

<a id="GET--internal-users-lookup"></a>

```http
GET /internal/users/lookup
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `login` | query | string | yes |

**Response** `200`

### Get user

<a id="GET--internal-users-id"></a>

```http
GET /internal/users/{id}
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`

### Get claim source data of user

<a id="GET--internal-users-id-claims-data"></a>

```http
GET /internal/users/{id}/claims-data
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |
| `applicationId` | query | string (uuid) | yes |

**Response** `200`

### Mark e-mail as confirmed

<a id="POST--internal-users-id-email-confirmed"></a>

```http
POST /internal/users/{id}/email-confirmed
```

|  |  |
|---|---|
| Authorization | service token (`nexid:{service}`) |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## Schemas

### AdminRole

<a id="schema-adminroledomain"></a>

C# type `AdminRoleDomain`.

Enumeration, serialised as a string: `None`, `Auditor`, `TenantAdmin`.

### AppPolicyDecision

<a id="schema-apppolicydecisioncontracts"></a>

C# type `AppPolicyDecisionContracts`.

Decision of the policy decision point (App Registry) for one sign-in to one application, plus the claims to release. Every protocol service (OIDC, OAuth, SAML, WS-Federation, RADIUS, LDAP) enforces the same decision.

| Property | Type | Required | Description |
|---|---|---|---|
| `outcome` | string | yes |  |
| `reason` | string, nullable | no |  |
| `application` | [ApplicationInfoDto](#schema-applicationinfodtocontracts) | yes |  |
| `user` | [UserDto](#schema-userdtocontracts), nullable | no |  |
| `claims` | array of [ResolvedClaim](#schema-resolvedclaimcontracts) | yes |  |
| `roles` | array of string | yes |  |
| `groups` | array of string | yes |  |

### AppPolicyRequest

<a id="schema-apppolicyrequestcontracts"></a>

C# type `AppPolicyRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `userId` | string (uuid) | yes |  |
| `amr` | array of string | yes | Authentication methods of the current session (RFC 8176). |
| `scopes` | array of string | yes | Requested OAuth scopes / SAML attribute profile; drives which claims are released. |
| `mfaRequestedByClient` | boolean | yes | acr_values / RequestedAuthnContext asked for multi-factor authentication. |

### AppProtocol

<a id="schema-appprotocoldomain"></a>

C# type `AppProtocolDomain`.

Enumeration, serialised as a string: `Oidc`, `OAuth`, `Saml`, `WsFederation`, `Radius`, `Ldap`.

### ApplicationInfoDto

<a id="schema-applicationinfodtocontracts"></a>

C# type `ApplicationInfoDtoContracts`.

Protocol-neutral view of a registered application (App Registry service).

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `tenantId` | string (uuid) | yes |  |
| `displayName` | string | yes |  |
| `logoUrl` | string, nullable | no |  |
| `protocol` | [AppProtocol](#schema-appprotocoldomain) (enum) | yes |  |
| `protocolKey` | string, nullable | no |  |
| `allowedLoginMethods` | [LoginMethods](#schema-loginmethodsdomain) (enum) | yes |  |
| `mfaPolicy` | [MfaPolicyMode](#schema-mfapolicymodedomain) (enum) | yes |  |
| `enabled` | boolean | yes |  |
| `requireAssignment` | boolean | no | Default `false`. |

### ApplicationKind

<a id="schema-applicationkinddomain"></a>

C# type `ApplicationKindDomain`.

Enumeration, serialised as a string: `Web`, `SinglePage`, `Native`, `Machine`.

### AssignmentSource

<a id="schema-assignmentsourcedomain"></a>

C# type `AssignmentSourceDomain`.

Enumeration, serialised as a string: `Direct`, `AccessRequest`, `Directory`.

### AuditCountsDto

<a id="schema-auditcountsdtocontracts"></a>

C# type `AuditCountsDtoContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `failedWebhookDeliveries` | integer | yes |  |
| `failedLogins24h` | integer | yes |  |

### BoolDto

<a id="schema-booldtocontracts"></a>

C# type `BoolDtoContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `value` | boolean | yes |  |

### CountDto

<a id="schema-countdtocontracts"></a>

C# type `CountDtoContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `value` | integer | yes |  |

### CreateReferenceAppRequest

<a id="schema-createreferenceapprequestcontracts"></a>

C# type `CreateReferenceAppRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `tenantId` | string (uuid) | yes |  |
| `tenantSlug` | string | yes |  |

### CreateUserRequest

<a id="schema-createuserrequestcontracts"></a>

C# type `CreateUserRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `email` | string | yes |  |
| `userName` | string, nullable | no |  |
| `displayName` | string, nullable | no |  |
| `givenName` | string, nullable | no |  |
| `familyName` | string, nullable | no |  |
| `department` | string, nullable | no |  |
| `jobTitle` | string, nullable | no |  |
| `source` | [IdentitySource](#schema-identitysourcedomain) (enum) | no | Default `local`. |
| `sourceConnectorId` | string (uuid), nullable | no |  |
| `externalId` | string, nullable | no |  |
| `emailConfirmed` | boolean | no | Default `false`. |
| `adminRole` | [AdminRole](#schema-adminroledomain) (enum) | no | Default `none`. |
| `termsAccepted` | boolean | no | Default `false`. |
| `privacyPolicyVersion` | string, nullable | no |  |
| `defaultGroupId` | string (uuid), nullable | no |  |

### CredentialCheckRequest

<a id="schema-credentialcheckrequestcontracts"></a>

C# type `CredentialCheckRequestContracts`.

Server-side password check for protocols without a browser (RADIUS, LDAP simple bind).

| Property | Type | Required | Description |
|---|---|---|---|
| `login` | string | yes |  |
| `password` | string | yes |  |

### CredentialCheckResult

<a id="schema-credentialcheckresultcontracts"></a>

C# type `CredentialCheckResultContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `outcome` | string | yes | ok \| invalid \| locked \| inactive |
| `userId` | string (uuid), nullable | no |  |
| `amr` | array of string | yes |  |

### DirectorySyncBatch

<a id="schema-directorysyncbatchcontracts"></a>

C# type `DirectorySyncBatchContracts`.

Pushed by the LDAP service. `FullSync` means the batch contains every identity of the connector, allowing leavers to be detected when `DeprovisionMissing` is set.

| Property | Type | Required | Description |
|---|---|---|---|
| `connectorId` | string (uuid) | yes |  |
| `connectorName` | string | yes |  |
| `records` | array of [DirectorySyncRecord](#schema-directorysyncrecordcontracts) | yes |  |
| `fullSync` | boolean | yes |  |
| `deprovisionMissing` | boolean | yes |  |
| `syncGroups` | boolean | yes |  |
| `allowCreate` | boolean | yes |  |

### DirectorySyncRecord

<a id="schema-directorysyncrecordcontracts"></a>

C# type `DirectorySyncRecordContracts`.

One identity read from an external directory (LDAP/AD).

| Property | Type | Required | Description |
|---|---|---|---|
| `uniqueId` | string | yes |  |
| `username` | string | yes |  |
| `email` | string, nullable | no |  |
| `displayName` | string, nullable | no |  |
| `givenName` | string, nullable | no |  |
| `familyName` | string, nullable | no |  |
| `department` | string, nullable | no |  |
| `jobTitle` | string, nullable | no |  |
| `groupDns` | array of string | yes |  |
| `disabled` | boolean | yes |  |

### DirectorySyncResult

<a id="schema-directorysyncresultcontracts"></a>

C# type `DirectorySyncResultContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `seen` | integer | yes |  |
| `created` | integer | yes |  |
| `updated` | integer | yes |  |
| `disabled` | integer | yes |  |
| `deprovisioned` | integer | yes |  |
| `skipped` | integer | yes |  |
| `warnings` | array of string | yes |  |
| `userIdsByUniqueId` | map of string (uuid) | yes |  |

### DirectoryView

<a id="schema-directoryviewcontracts"></a>

C# type `DirectoryViewContracts`.

Snapshot of a tenant's directory for one application (only assigned users when the app requires assignment).

| Property | Type | Required | Description |
|---|---|---|---|
| `users` | array of [DirectoryViewUser](#schema-directoryviewusercontracts) | yes |  |
| `groups` | array of [DirectoryViewGroup](#schema-directoryviewgroupcontracts) | yes |  |
| `generatedAt` | string (date-time) | yes |  |

### DirectoryViewGroup

<a id="schema-directoryviewgroupcontracts"></a>

C# type `DirectoryViewGroupContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `description` | string, nullable | no |  |

### DirectoryViewUser

<a id="schema-directoryviewusercontracts"></a>

C# type `DirectoryViewUserContracts`.

An active user as projected to directory-style protocols (LDAP server, SCIM reads). Roles are for the requested application.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `userName` | string | yes |  |
| `email` | string, nullable | no |  |
| `displayName` | string | yes |  |
| `givenName` | string, nullable | no |  |
| `familyName` | string, nullable | no |  |
| `department` | string, nullable | no |  |
| `jobTitle` | string, nullable | no |  |
| `phoneNumber` | string, nullable | no |  |
| `locale` | string, nullable | no |  |
| `externalId` | string, nullable | no |  |
| `groupIds` | array of string (uuid) | yes |  |
| `roles` | array of string | yes |  |

### DsarCountsDto

<a id="schema-dsarcountsdtocontracts"></a>

C# type `DsarCountsDtoContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `open` | integer | yes |  |
| `overdue` | integer | yes |  |

### EntitlementReportRow

<a id="schema-entitlementreportrowcontracts"></a>

C# type `EntitlementReportRowContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `userId` | string (uuid) | yes |  |
| `userName` | string | yes |  |
| `application` | string | yes |  |
| `role` | string | yes |  |
| `grantedVia` | string | yes |  |
| `source` | [AssignmentSource](#schema-assignmentsourcedomain) (enum) | yes |  |
| `grantedAt` | string (date-time) | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |
| `privileged` | boolean | yes |  |

### GrantEntitlementRequest

<a id="schema-grantentitlementrequestcontracts"></a>

C# type `GrantEntitlementRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `userId` | string (uuid) | yes |  |
| `appRoleId` | string (uuid), nullable | no |  |
| `groupId` | string (uuid), nullable | no |  |
| `expiresAt` | string (date-time), nullable | no |  |
| `source` | [AssignmentSource](#schema-assignmentsourcedomain) (enum) | yes |  |
| `accessRequestId` | string (uuid), nullable | no |  |
| `grantedBy` | string (uuid), nullable | no |  |

### GroupIdsRequest

<a id="schema-groupidsrequestcontracts"></a>

C# type `GroupIdsRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `groupIds` | array of string (uuid) | yes |  |

### GroupMembersChange

<a id="schema-groupmemberschangecontracts"></a>

C# type `GroupMembersChangeContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `add` | array of string (uuid) | yes |  |
| `remove` | array of string (uuid) | yes |  |

### IdentitySource

<a id="schema-identitysourcedomain"></a>

C# type `IdentitySourceDomain`.

Enumeration, serialised as a string: `Local`, `Ldap`, `External`, `Scim`.

### KerberosLoginOptions

<a id="schema-kerberosloginoptionscontracts"></a>

C# type `KerberosLoginOptionsContracts`.

Consumed by the Tenant service's auth context (login page button).

| Property | Type | Required | Description |
|---|---|---|---|
| `enabled` | boolean | yes |  |

### LdapAuthenticateRequest

<a id="schema-ldapauthenticaterequestcontracts"></a>

C# type `LdapAuthenticateRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `login` | string | yes |  |
| `password` | string | yes |  |

### LoginMethods

<a id="schema-loginmethodsdomain"></a>

C# type `LoginMethodsDomain`.

Enumeration, serialised as a string: `None`, `Password`, `Passkey`, `Social`, `Ldap`, `Federation`, `Kerberos`, `All`.

### MfaPolicyMode

<a id="schema-mfapolicymodedomain"></a>

C# type `MfaPolicyModeDomain`.

Enumeration, serialised as a string: `Optional`, `Required`, `RequiredForGroups`.

### OAuthClientRegistered

<a id="schema-oauthclientregisteredcontracts"></a>

C# type `OAuthClientRegisteredContracts`.

The secret is returned once; the OAuth service stores only its hash.

| Property | Type | Required | Description |
|---|---|---|---|
| `clientId` | string | yes |  |
| `clientSecret` | string, nullable | no |  |

### PasswordPolicy

<a id="schema-passwordpolicydomain"></a>

C# type `PasswordPolicyDomain`.

| Property | Type | Required | Description |
|---|---|---|---|
| `minLength` | integer | yes |  |
| `requireUppercase` | boolean | yes |  |
| `requireLowercase` | boolean | yes |  |
| `requireDigit` | boolean | yes |  |
| `requireSymbol` | boolean | yes |  |
| `hibpEnabled` | boolean | yes | Reject passwords found in the Have I Been Pwned corpus. |
| `hibpMinBreachCount` | integer | yes |  |
| `maxFailedAttempts` | integer | yes |  |
| `lockoutMinutes` | integer | yes |  |

### ProvisionGroupRequest

<a id="schema-provisiongrouprequestcontracts"></a>

C# type `ProvisionGroupRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `displayName` | string | yes |  |
| `externalId` | string, nullable | no |  |
| `memberIds` | array of string (uuid), nullable | no | Full member set; null leaves membership unchanged. |
| `connectorId` | string (uuid), nullable | no |  |

### ProvisionUserRequest

<a id="schema-provisionuserrequestcontracts"></a>

C# type `ProvisionUserRequestContracts`.

Full user state as asserted by the provisioning client (create or replace).

| Property | Type | Required | Description |
|---|---|---|---|
| `userName` | string | yes |  |
| `email` | string, nullable | no |  |
| `displayName` | string, nullable | no |  |
| `givenName` | string, nullable | no |  |
| `familyName` | string, nullable | no |  |
| `department` | string, nullable | no |  |
| `jobTitle` | string, nullable | no |  |
| `phoneNumber` | string, nullable | no |  |
| `locale` | string, nullable | no |  |
| `externalId` | string, nullable | no |  |
| `active` | boolean | yes |  |
| `connectorId` | string (uuid), nullable | no |  |

### ProvisionedGroup

<a id="schema-provisionedgroupcontracts"></a>

C# type `ProvisionedGroupContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `displayName` | string | yes |  |
| `externalId` | string, nullable | no |  |
| `members` | array of [ProvisionedRef](#schema-provisionedrefcontracts) | yes |  |
| `createdAt` | string (date-time) | yes |  |

### ProvisionedGroupPage

<a id="schema-provisionedgrouppagecontracts"></a>

C# type `ProvisionedGroupPageContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `total` | integer | yes |  |
| `items` | array of [ProvisionedGroup](#schema-provisionedgroupcontracts) | yes |  |

### ProvisionedRef

<a id="schema-provisionedrefcontracts"></a>

C# type `ProvisionedRefContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `display` | string | yes |  |

### ProvisionedUser

<a id="schema-provisionedusercontracts"></a>

C# type `ProvisionedUserContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `userName` | string | yes |  |
| `email` | string, nullable | no |  |
| `displayName` | string, nullable | no |  |
| `givenName` | string, nullable | no |  |
| `familyName` | string, nullable | no |  |
| `department` | string, nullable | no |  |
| `jobTitle` | string, nullable | no |  |
| `phoneNumber` | string, nullable | no |  |
| `locale` | string, nullable | no |  |
| `externalId` | string, nullable | no |  |
| `active` | boolean | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `lastModified` | string (date-time) | yes |  |
| `groups` | array of [ProvisionedRef](#schema-provisionedrefcontracts) | yes |  |

### ProvisionedUserPage

<a id="schema-provisioneduserpagecontracts"></a>

C# type `ProvisionedUserPageContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `total` | integer | yes |  |
| `items` | array of [ProvisionedUser](#schema-provisionedusercontracts) | yes |  |

### ProvisioningCondition

<a id="schema-provisioningconditioncontracts"></a>

C# type `ProvisioningConditionContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `field` | [ProvisioningField](#schema-provisioningfieldcontracts) (enum) | yes |  |
| `operator` | [ProvisioningOperator](#schema-provisioningoperatorcontracts) (enum) | yes |  |
| `value` | string, nullable | no |  |

### ProvisioningField

<a id="schema-provisioningfieldcontracts"></a>

C# type `ProvisioningFieldContracts`.

Enumeration, serialised as a string: `Id`, `UserName`, `ExternalId`, `Email`, `DisplayName`, `GivenName`, `FamilyName`, `Active`.

### ProvisioningOperator

<a id="schema-provisioningoperatorcontracts"></a>

C# type `ProvisioningOperatorContracts`.

Enumeration, serialised as a string: `Eq`, `Ne`, `Co`, `Sw`, `Ew`, `Pr`.

### ProvisioningQuery

<a id="schema-provisioningquerycontracts"></a>

C# type `ProvisioningQueryContracts`.

Conjunction of conditions with 1-based paging (SCIM startIndex/count).

| Property | Type | Required | Description |
|---|---|---|---|
| `conditions` | array of [ProvisioningCondition](#schema-provisioningconditioncontracts) | yes |  |
| `startIndex` | integer | yes |  |
| `count` | integer | yes |  |

### PublicProviderDto

<a id="schema-publicproviderdtocontracts"></a>

C# type `PublicProviderDtoContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `displayName` | string | yes |  |
| `kind` | string | yes |  |
| `isFederation` | boolean | yes |  |

### ReferenceAppDto

<a id="schema-referenceappdtocontracts"></a>

C# type `ReferenceAppDtoContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `clientId` | string | yes |  |

### RegisterOAuthClientRequest

<a id="schema-registeroauthclientrequestcontracts"></a>

C# type `RegisterOAuthClientRequestContracts`.

Creates the OAuth 2.0 / OpenID Connect client registration of an application (OAuth service).

| Property | Type | Required | Description |
|---|---|---|---|
| `applicationId` | string (uuid) | yes |  |
| `tenantSlug` | string | yes |  |
| `displayName` | string | yes |  |
| `kind` | [ApplicationKind](#schema-applicationkinddomain) (enum) | yes |  |
| `redirectUris` | array of string | yes |  |
| `postLogoutRedirectUris` | array of string | yes |  |
| `allowRefreshTokens` | boolean | yes |  |
| `clientId` | string, nullable | no |  |

### ResolvedClaim

<a id="schema-resolvedclaimcontracts"></a>

C# type `ResolvedClaimContracts`.

A released claim/attribute. `IdToken` and `AccessToken` are destinations for OIDC/OAuth; assertion protocols (SAML, WS-Federation) release every claim marked `IdToken`.

| Property | Type | Required | Description |
|---|---|---|---|
| `type` | string | yes |  |
| `values` | array of string | yes |  |
| `idToken` | boolean | yes |  |
| `accessToken` | boolean | yes |  |

### ReviewSourceItem

<a id="schema-reviewsourceitemcontracts"></a>

C# type `ReviewSourceItemContracts`.

Entitlement that will be certified in an access review.

| Property | Type | Required | Description |
|---|---|---|---|
| `userId` | string (uuid) | yes |  |
| `roleAssignmentId` | string (uuid), nullable | no |  |
| `groupId` | string (uuid), nullable | no |  |
| `label` | string | yes |  |

### RevokeEntitlementRequest

<a id="schema-revokeentitlementrequestcontracts"></a>

C# type `RevokeEntitlementRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `userId` | string (uuid) | yes |  |
| `roleAssignmentId` | string (uuid), nullable | no |  |
| `groupId` | string (uuid), nullable | no |  |

### SetPasswordRequest

<a id="schema-setpasswordrequestcontracts"></a>

C# type `SetPasswordRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `password` | string | yes |  |

### SetProtocolKeyRequest

<a id="schema-setprotocolkeyrequestcontracts"></a>

C# type `SetProtocolKeyRequestContracts`.

Links an application to its protocol registration (client_id, SAML entity id, WS-Fed realm, RADIUS client name…).

| Property | Type | Required | Description |
|---|---|---|---|
| `protocol` | [AppProtocol](#schema-appprotocoldomain) (enum) | yes |  |
| `protocolKey` | string | yes |  |

### TenantChildDto

<a id="schema-tenantchilddtocontracts"></a>

C# type `TenantChildDtoContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `slug` | string | yes |  |
| `name` | string | yes |  |

### TokenRequest

<a id="schema-tokenrequestcontracts"></a>

C# type `TokenRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `token` | string | yes |  |

### TotpCheckRequest

<a id="schema-totpcheckrequestcontracts"></a>

C# type `TotpCheckRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `code` | string | yes |  |

### UserBriefDto

<a id="schema-userbriefdtocontracts"></a>

C# type `UserBriefDtoContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `userName` | string | yes |  |
| `displayName` | string | yes |  |
| `email` | string, nullable | no |  |
| `department` | string, nullable | no |  |
| `status` | [UserStatus](#schema-userstatusdomain) (enum) | yes |  |
| `lastLoginAt` | string (date-time), nullable | no |  |

### UserDto

<a id="schema-userdtocontracts"></a>

C# type `UserDtoContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `tenantId` | string (uuid) | yes |  |
| `userName` | string | yes |  |
| `email` | string, nullable | no |  |
| `emailConfirmed` | boolean | yes |  |
| `phoneNumber` | string, nullable | no |  |
| `displayName` | string | yes |  |
| `givenName` | string, nullable | no |  |
| `familyName` | string, nullable | no |  |
| `department` | string, nullable | no |  |
| `jobTitle` | string, nullable | no |  |
| `locale` | string, nullable | no |  |
| `status` | [UserStatus](#schema-userstatusdomain) (enum) | yes |  |
| `source` | [IdentitySource](#schema-identitysourcedomain) (enum) | yes |  |
| `sourceConnectorId` | string (uuid), nullable | no |  |
| `externalId` | string, nullable | no |  |
| `adminRole` | [AdminRole](#schema-adminroledomain) (enum) | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `lastLoginAt` | string (date-time), nullable | no |  |
| `pseudonymized` | boolean | yes |  |

### UserIdsRequest

<a id="schema-useridsrequestcontracts"></a>

C# type `UserIdsRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `userIds` | array of string (uuid) | yes |  |

### UserReportRow

<a id="schema-userreportrowcontracts"></a>

C# type `UserReportRowContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `userName` | string | yes |  |
| `email` | string, nullable | no |  |
| `displayName` | string | yes |  |
| `status` | [UserStatus](#schema-userstatusdomain) (enum) | yes |  |
| `source` | [IdentitySource](#schema-identitysourcedomain) (enum) | yes |  |
| `adminRole` | [AdminRole](#schema-adminroledomain) (enum) | yes |  |
| `lastLoginAt` | string (date-time), nullable | no |  |
| `createdAt` | string (date-time) | yes |  |

### UserStatus

<a id="schema-userstatusdomain"></a>

C# type `UserStatusDomain`.

Enumeration, serialised as a string: `Active`, `Suspended`, `Deprovisioned`, `PendingVerification`.

### ValidatePasswordRequest

<a id="schema-validatepasswordrequestcontracts"></a>

C# type `ValidatePasswordRequestContracts`.

Pre-flight password check (e.g. before a tenant exists). Without a policy the current tenant's policy is used.

| Property | Type | Required | Description |
|---|---|---|---|
| `password` | string | yes |  |
| `userName` | string, nullable | no |  |
| `email` | string, nullable | no |  |
| `policy` | [PasswordPolicy](#schema-passwordpolicydomain), nullable | no |  |
