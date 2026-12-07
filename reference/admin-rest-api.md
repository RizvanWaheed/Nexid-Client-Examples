---
title: Administration REST API
summary: Manage users, groups, applications, identity sources, governance and audit over HTTP.
kind: reference
---

# Administration REST API

The Administration REST API is what the admin console uses. Every operation available in the console is available here.

**Base URL** `https://{host}/api/admin`. **Authentication** a signed-in administrator session (the `nexid_session` cookie) sent through the gateway.
The tenant is always taken from the session, never from the request. A tenant administrator can act on a child tenant by sending
`X-Nexid-Act-As: {childTenantId}`.

**Roles** `TenantAdmin` can call everything. `Auditor` can call every `GET` endpoint. Write operations by an auditor return `403`.

**Conventions** JSON bodies use camelCase. Enumerations are strings. Lists are paged with `page` (from 1) and `pageSize` (1–200, default 25) and
return `{ items, total, page, pageSize }`. Errors use RFC 7807 problem details (`400` validation, `403` forbidden, `404` not found, `409` conflict).

> [!NOTE]
> This reference is generated from the source by `docs/tools/gen_reference.py`. It lists 130 endpoints.

## Overview

| Resource | Methods | Endpoints |
|---|---|---|
| [Access requests](#resource-access-requests) | GET, POST | 2 |
| [Applications](#resource-apps) | DELETE, GET, POST, PUT | 5 |
| [apps/{appId}/assignments](#resource-apps-appid-assignments) | GET | 1 |
| [apps/{appId}/claims](#resource-apps-appid-claims) | PUT | 1 |
| [Application protocol: LDAP](#resource-apps-appid-ldap) | DELETE, GET, POST, PUT | 5 |
| [Application protocol: OAuth / OIDC client](#resource-apps-appid-oauth) | GET, POST, PUT | 4 |
| [apps/{appId}/policy](#resource-apps-appid-policy) | PUT | 1 |
| [Application protocol: RADIUS](#resource-apps-appid-radius) | DELETE, GET, POST, PUT | 5 |
| [Application roles](#resource-apps-appid-roles) | DELETE, GET, POST, PUT | 4 |
| [Application protocol: SAML service provider](#resource-apps-appid-saml) | GET, POST, PUT | 3 |
| [Application protocol: WS-Federation](#resource-apps-appid-wsfed) | GET, PUT | 2 |
| [Audit log](#resource-audit) | GET | 4 |
| [Groups](#resource-groups) | DELETE, GET, POST, PUT | 9 |
| [Identity providers (social and OIDC)](#resource-identity-providers) | DELETE, GET, POST, PUT | 5 |
| [Kerberos realms](#resource-kerberos) | DELETE, GET, POST, PUT | 4 |
| [LDAP / Active Directory connectors](#resource-ldap) | DELETE, GET, POST, PUT | 6 |
| [Privacy (DSAR)](#resource-privacy) | GET, POST | 9 |
| [Compliance reports](#resource-reports) | GET | 5 |
| [Access reviews](#resource-reviews) | GET, POST | 5 |
| [SAML signing keys](#resource-saml) | GET, POST | 2 |
| [SAML identity providers](#resource-saml-identity-providers) | DELETE, GET, POST, PUT | 6 |
| [SCIM clients](#resource-scim) | DELETE, GET, POST | 5 |
| [Sessions](#resource-sessions) | DELETE, GET, POST | 3 |
| [Tenant settings](#resource-tenant) | GET, POST, PUT | 12 |
| [Users](#resource-users) | DELETE, GET, POST, PUT | 12 |
| [User passwords](#resource-users-userid-password) | POST | 2 |
| [SIEM webhooks](#resource-webhooks) | DELETE, GET, POST, PUT | 8 |

## Access requests

<a id="resource-access-requests"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/access-requests`](#GET--api-admin-access-requests) | List access requests |
| `POST` | [`/api/admin/access-requests/{id}/decision`](#POST--api-admin-access-requests-id-decision) | Approve or reject an access request |

### List access requests

<a id="GET--api-admin-access-requests"></a>

```http
GET /api/admin/access-requests
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `governance` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `status` | query | [AccessRequestStatus](#schema-accessrequeststatusdomain) (enum), nullable | no |

**Response** `200`: array of [AdminAccessRequestView](#schema-adminaccessrequestviewcontracts)

### Approve or reject an access request

<a id="POST--api-admin-access-requests-id-decision"></a>

```http
POST /api/admin/access-requests/{id}/decision
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `governance` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [DecisionInput](#schema-decisioninputcontracts)

**Response** `204`

## Applications

<a id="resource-apps"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/apps`](#GET--api-admin-apps) | List applications |
| `POST` | [`/api/admin/apps`](#POST--api-admin-apps) | Register application |
| `GET` | [`/api/admin/apps/{id}`](#GET--api-admin-apps-id) | Get application |
| `PUT` | [`/api/admin/apps/{id}`](#PUT--api-admin-apps-id) | Update app |
| `DELETE` | [`/api/admin/apps/{id}`](#DELETE--api-admin-apps-id) | Delete application |

### List applications

<a id="GET--api-admin-apps"></a>

```http
GET /api/admin/apps
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `appregistry` |

**Response** `200`: array of [AppListItem](#schema-applistitemcontracts)

### Register application

<a id="POST--api-admin-apps"></a>

```http
POST /api/admin/apps
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `appregistry` |

**Request body** `application/json`: [AppInput](#schema-appinputcontracts)

**Response** `201`

### Get application

<a id="GET--api-admin-apps-id"></a>

```http
GET /api/admin/apps/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `appregistry` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [AppDetailView](#schema-appdetailviewcontracts)

### Update app

<a id="PUT--api-admin-apps-id"></a>

```http
PUT /api/admin/apps/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `appregistry` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [AppDetailsInput](#schema-appdetailsinputcontracts)

**Response** `204`

### Delete application

<a id="DELETE--api-admin-apps-id"></a>

```http
DELETE /api/admin/apps/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `appregistry` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## apps/{appId}/assignments

<a id="resource-apps-appid-assignments"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/apps/{appId}/assignments`](#GET--api-admin-apps-appid-assignments) | List assignments of application |

### List assignments of application

<a id="GET--api-admin-apps-appid-assignments"></a>

```http
GET /api/admin/apps/{appId}/assignments
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Response** `200`: array of [AssignmentView](#schema-assignmentviewcontracts)

## apps/{appId}/claims

<a id="resource-apps-appid-claims"></a>

| Method | Path | Summary |
|---|---|---|
| `PUT` | [`/api/admin/apps/{id}/claims`](#PUT--api-admin-apps-id-claims) | Update claims of app |

### Update claims of app

<a id="PUT--api-admin-apps-id-claims"></a>

```http
PUT /api/admin/apps/{id}/claims
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `appregistry` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## Application protocol: LDAP

<a id="resource-apps-appid-ldap"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/apps/{appId}/ldap`](#GET--api-admin-apps-appid-ldap) | Get LDAP settings |
| `PUT` | [`/api/admin/apps/{appId}/ldap`](#PUT--api-admin-apps-appid-ldap) | Update LDAP of app |
| `POST` | [`/api/admin/apps/{appId}/ldap/service-accounts`](#POST--api-admin-apps-appid-ldap-service-accounts) | Create service account |
| `DELETE` | [`/api/admin/apps/{appId}/ldap/service-accounts/{accountId}`](#DELETE--api-admin-apps-appid-ldap-service-accounts-accountid) | Delete service account |
| `POST` | [`/api/admin/apps/{appId}/ldap/service-accounts/{accountId}/rotate`](#POST--api-admin-apps-appid-ldap-service-accounts-accountid-rotate) | Rotate service account |

### Get LDAP settings

<a id="GET--api-admin-apps-appid-ldap"></a>

```http
GET /api/admin/apps/{appId}/ldap
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `ldapserver` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Response** `200`

### Update LDAP of app

<a id="PUT--api-admin-apps-appid-ldap"></a>

```http
PUT /api/admin/apps/{appId}/ldap
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `ldapserver` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Request body** `application/json`: [LdapApplicationInput](#schema-ldapapplicationinputcontracts)

**Response** `200`: [LdapApplicationView](#schema-ldapapplicationviewcontracts)

### Create service account

<a id="POST--api-admin-apps-appid-ldap-service-accounts"></a>

```http
POST /api/admin/apps/{appId}/ldap/service-accounts
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `ldapserver` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Request body** `application/json`: [ServiceAccountInput](#schema-serviceaccountinputcontracts)

**Response** `201`

### Delete service account

<a id="DELETE--api-admin-apps-appid-ldap-service-accounts-accountid"></a>

```http
DELETE /api/admin/apps/{appId}/ldap/service-accounts/{accountId}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `ldapserver` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |
| `accountId` | path | string (uuid) | yes |

**Response** `204`

### Rotate service account

<a id="POST--api-admin-apps-appid-ldap-service-accounts-accountid-rotate"></a>

```http
POST /api/admin/apps/{appId}/ldap/service-accounts/{accountId}/rotate
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `ldapserver` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |
| `accountId` | path | string (uuid) | yes |

**Response** `200`: [ServiceAccountCreated](#schema-serviceaccountcreatedcontracts)

## Application protocol: OAuth / OIDC client

<a id="resource-apps-appid-oauth"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/apps/{appId}/oauth`](#GET--api-admin-apps-appid-oauth) | Get OAuth/OIDC client settings |
| `POST` | [`/api/admin/apps/{appId}/oauth`](#POST--api-admin-apps-appid-oauth) | Configure the OAuth/OIDC client |
| `PUT` | [`/api/admin/apps/{appId}/oauth`](#PUT--api-admin-apps-appid-oauth) | Update OAuth of app |
| `POST` | [`/api/admin/apps/{appId}/oauth/secret`](#POST--api-admin-apps-appid-oauth-secret) | Regenerate the client secret |

### Get OAuth/OIDC client settings

<a id="GET--api-admin-apps-appid-oauth"></a>

```http
GET /api/admin/apps/{appId}/oauth
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `oauth` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Response** `200`: [OAuthSettingsView](#schema-oauthsettingsviewcontracts)

### Configure the OAuth/OIDC client

<a id="POST--api-admin-apps-appid-oauth"></a>

```http
POST /api/admin/apps/{appId}/oauth
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `oauth` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Request body** `application/json`: [CreateOAuthClientInput](#schema-createoauthclientinputcontracts)

**Response** `201`

### Update OAuth of app

<a id="PUT--api-admin-apps-appid-oauth"></a>

```http
PUT /api/admin/apps/{appId}/oauth
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `oauth` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Request body** `application/json`: [OAuthSettingsInput](#schema-oauthsettingsinputcontracts)

**Response** `204`

### Regenerate the client secret

<a id="POST--api-admin-apps-appid-oauth-secret"></a>

```http
POST /api/admin/apps/{appId}/oauth/secret
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `oauth` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Response** `200`: [SecretResponse](#schema-secretresponsecontracts)

## apps/{appId}/policy

<a id="resource-apps-appid-policy"></a>

| Method | Path | Summary |
|---|---|---|
| `PUT` | [`/api/admin/apps/{id}/policy`](#PUT--api-admin-apps-id-policy) | Update policy of app |

### Update policy of app

<a id="PUT--api-admin-apps-id-policy"></a>

```http
PUT /api/admin/apps/{id}/policy
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `appregistry` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [PolicyInput](#schema-policyinputcontracts)

**Response** `204`

## Application protocol: RADIUS

<a id="resource-apps-appid-radius"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/apps/{appId}/radius`](#GET--api-admin-apps-appid-radius) | Get RADIUS settings |
| `POST` | [`/api/admin/apps/{appId}/radius/clients`](#POST--api-admin-apps-appid-radius-clients) | Add a RADIUS client (NAS) |
| `PUT` | [`/api/admin/apps/{appId}/radius/clients/{clientId}`](#PUT--api-admin-apps-appid-radius-clients-clientid) | Update a RADIUS client (NAS) |
| `DELETE` | [`/api/admin/apps/{appId}/radius/clients/{clientId}`](#DELETE--api-admin-apps-appid-radius-clients-clientid) | Delete a RADIUS client (NAS) |
| `POST` | [`/api/admin/apps/{appId}/radius/clients/{clientId}/rotate-secret`](#POST--api-admin-apps-appid-radius-clients-clientid-rotate-secret) | Rotate a RADIUS shared secret |

### Get RADIUS settings

<a id="GET--api-admin-apps-appid-radius"></a>

```http
GET /api/admin/apps/{appId}/radius
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `radius` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Response** `200`: [RadiusServerInfo](#schema-radiusserverinfocontracts)

### Add a RADIUS client (NAS)

<a id="POST--api-admin-apps-appid-radius-clients"></a>

```http
POST /api/admin/apps/{appId}/radius/clients
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `radius` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Request body** `application/json`: [RadiusClientInput](#schema-radiusclientinputcontracts)

**Response** `201`

### Update a RADIUS client (NAS)

<a id="PUT--api-admin-apps-appid-radius-clients-clientid"></a>

```http
PUT /api/admin/apps/{appId}/radius/clients/{clientId}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `radius` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |
| `clientId` | path | string (uuid) | yes |

**Request body** `application/json`: [RadiusClientInput](#schema-radiusclientinputcontracts)

**Response** `200`: [RadiusClientSaved](#schema-radiusclientsavedcontracts)

### Delete a RADIUS client (NAS)

<a id="DELETE--api-admin-apps-appid-radius-clients-clientid"></a>

```http
DELETE /api/admin/apps/{appId}/radius/clients/{clientId}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `radius` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |
| `clientId` | path | string (uuid) | yes |

**Response** `204`

### Rotate a RADIUS shared secret

<a id="POST--api-admin-apps-appid-radius-clients-clientid-rotate-secret"></a>

```http
POST /api/admin/apps/{appId}/radius/clients/{clientId}/rotate-secret
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `radius` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |
| `clientId` | path | string (uuid) | yes |

**Response** `200`: [RadiusClientSaved](#schema-radiusclientsavedcontracts)

## Application roles

<a id="resource-apps-appid-roles"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/apps/{appId}/roles`](#GET--api-admin-apps-appid-roles) | List roles of application |
| `POST` | [`/api/admin/apps/{appId}/roles`](#POST--api-admin-apps-appid-roles) | Add role to app |
| `PUT` | [`/api/admin/apps/{appId}/roles/{roleId}`](#PUT--api-admin-apps-appid-roles-roleid) | Update role |
| `DELETE` | [`/api/admin/apps/{appId}/roles/{roleId}`](#DELETE--api-admin-apps-appid-roles-roleid) | Remove role from app |

### List roles of application

<a id="GET--api-admin-apps-appid-roles"></a>

```http
GET /api/admin/apps/{appId}/roles
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Response** `200`: array of [AppRoleView](#schema-approleviewcontracts)

### Add role to app

<a id="POST--api-admin-apps-appid-roles"></a>

```http
POST /api/admin/apps/{appId}/roles
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Request body** `application/json`: [AppRoleInput](#schema-approleinputcontracts)

**Response** `201`

### Update role

<a id="PUT--api-admin-apps-appid-roles-roleid"></a>

```http
PUT /api/admin/apps/{appId}/roles/{roleId}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |
| `roleId` | path | string (uuid) | yes |

**Request body** `application/json`: [AppRoleInput](#schema-approleinputcontracts)

**Response** `204`

### Remove role from app

<a id="DELETE--api-admin-apps-appid-roles-roleid"></a>

```http
DELETE /api/admin/apps/{appId}/roles/{roleId}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |
| `roleId` | path | string (uuid) | yes |

**Response** `204`

## Application protocol: SAML service provider

<a id="resource-apps-appid-saml"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/apps/{appId}/saml`](#GET--api-admin-apps-appid-saml) | Get SAML service provider settings |
| `PUT` | [`/api/admin/apps/{appId}/saml`](#PUT--api-admin-apps-appid-saml) | Update SAML of app |
| `POST` | [`/api/admin/apps/{appId}/saml/metadata`](#POST--api-admin-apps-appid-saml-metadata) | Import SP metadata |

### Get SAML service provider settings

<a id="GET--api-admin-apps-appid-saml"></a>

```http
GET /api/admin/apps/{appId}/saml
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Response** `200`

### Update SAML of app

<a id="PUT--api-admin-apps-appid-saml"></a>

```http
PUT /api/admin/apps/{appId}/saml
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Request body** `application/json`: [ServiceProviderInput](#schema-serviceproviderinputcontracts)

**Response** `200`: [ServiceProviderView](#schema-serviceproviderviewcontracts)

### Import SP metadata

<a id="POST--api-admin-apps-appid-saml-metadata"></a>

```http
POST /api/admin/apps/{appId}/saml/metadata
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appid` | path | string (uuid) | yes |

**Request body** `application/json`: [MetadataImportInput](#schema-metadataimportinputcontracts)

**Response** `200`: [ServiceProviderInput](#schema-serviceproviderinputcontracts)

## Application protocol: WS-Federation

<a id="resource-apps-appid-wsfed"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/apps/{appId}/wsfed`](#GET--api-admin-apps-appid-wsfed) | Get WS-Federation settings |
| `PUT` | [`/api/admin/apps/{appId}/wsfed`](#PUT--api-admin-apps-appid-wsfed) | Update WS-Fed of app |

### Get WS-Federation settings

<a id="GET--api-admin-apps-appid-wsfed"></a>

```http
GET /api/admin/apps/{appId}/wsfed
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `wsfed` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Response** `200`

### Update WS-Fed of app

<a id="PUT--api-admin-apps-appid-wsfed"></a>

```http
PUT /api/admin/apps/{appId}/wsfed
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `wsfed` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `appId` | path | string (uuid) | yes |

**Request body** `application/json`: [RelyingPartyInput](#schema-relyingpartyinputcontracts)

**Response** `200`: [RelyingPartyView](#schema-relyingpartyviewcontracts)

## Audit log

<a id="resource-audit"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/audit`](#GET--api-admin-audit) | Search the audit log |
| `GET` | [`/api/admin/audit/event-types`](#GET--api-admin-audit-event-types) | List event types |
| `GET` | [`/api/admin/audit/export`](#GET--api-admin-audit-export) | Export the audit log |
| `GET` | [`/api/admin/audit/verify`](#GET--api-admin-audit-verify) | Verify the audit hash chain |

### Search the audit log

<a id="GET--api-admin-audit"></a>

```http
GET /api/admin/audit
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `audit` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `type` | query | string, nullable | no |
| `actor` | query | string, nullable | no |
| `target` | query | string, nullable | no |
| `outcome` | query | [AuditOutcome](#schema-auditoutcomedomain) (enum), nullable | no |
| `from` | query | string (date-time), nullable | no |
| `to` | query | string (date-time), nullable | no |
| `search` | query | string, nullable | no |
| `page` | query | integer, nullable | no |
| `pageSize` | query | integer, nullable | no |

**Response** `200`: [Paged](#schema-pagedcontracts) of [AuditRow](#schema-auditrowcontracts)

### List event types

<a id="GET--api-admin-audit-event-types"></a>

```http
GET /api/admin/audit/event-types
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `audit` |

**Response** `200`: array of string

### Export the audit log

<a id="GET--api-admin-audit-export"></a>

```http
GET /api/admin/audit/export
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `audit` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `type` | query | string, nullable | no |
| `actor` | query | string, nullable | no |
| `target` | query | string, nullable | no |
| `outcome` | query | [AuditOutcome](#schema-auditoutcomedomain) (enum), nullable | no |
| `from` | query | string (date-time), nullable | no |
| `to` | query | string (date-time), nullable | no |
| `search` | query | string, nullable | no |

**Response** `200`

### Verify the audit hash chain

<a id="GET--api-admin-audit-verify"></a>

```http
GET /api/admin/audit/verify
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `audit` |

**Response** `200`: [AuditVerificationResult](#schema-auditverificationresultservices)

## Groups

<a id="resource-groups"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/groups`](#GET--api-admin-groups) | List groups |
| `POST` | [`/api/admin/groups`](#POST--api-admin-groups) | Create group |
| `GET` | [`/api/admin/groups/{id}`](#GET--api-admin-groups-id) | Get group |
| `PUT` | [`/api/admin/groups/{id}`](#PUT--api-admin-groups-id) | Update group |
| `DELETE` | [`/api/admin/groups/{id}`](#DELETE--api-admin-groups-id) | Delete group |
| `POST` | [`/api/admin/groups/{id}/members`](#POST--api-admin-groups-id-members) | Add member to group |
| `DELETE` | [`/api/admin/groups/{id}/members/{userId}`](#DELETE--api-admin-groups-id-members-userid) | Remove member from group |
| `POST` | [`/api/admin/groups/{id}/roles`](#POST--api-admin-groups-id-roles) | Add role to group |
| `DELETE` | [`/api/admin/groups/{id}/roles/{assignmentId}`](#DELETE--api-admin-groups-id-roles-assignmentid) | Remove role from group |

### List groups

<a id="GET--api-admin-groups"></a>

```http
GET /api/admin/groups
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `search` | query | string, nullable | no |

**Response** `200`: array of [GroupListItem](#schema-grouplistitemcontracts)

### Create group

<a id="POST--api-admin-groups"></a>

```http
POST /api/admin/groups
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Request body** `application/json`: [GroupInput](#schema-groupinputcontracts)

**Response** `201`

### Get group

<a id="GET--api-admin-groups-id"></a>

```http
GET /api/admin/groups/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [GroupDetailView](#schema-groupdetailviewcontracts)

### Update group

<a id="PUT--api-admin-groups-id"></a>

```http
PUT /api/admin/groups/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [GroupInput](#schema-groupinputcontracts)

**Response** `204`

### Delete group

<a id="DELETE--api-admin-groups-id"></a>

```http
DELETE /api/admin/groups/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

### Add member to group

<a id="POST--api-admin-groups-id-members"></a>

```http
POST /api/admin/groups/{id}/members
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [MembersInput](#schema-membersinputcontracts)

**Response** `200`: [AddedCountResponse](#schema-addedcountresponsecontracts)

### Remove member from group

<a id="DELETE--api-admin-groups-id-members-userid"></a>

```http
DELETE /api/admin/groups/{id}/members/{userId}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |
| `userId` | path | string (uuid) | yes |

**Response** `204`

### Add role to group

<a id="POST--api-admin-groups-id-roles"></a>

```http
POST /api/admin/groups/{id}/roles
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [GroupRoleInput](#schema-grouproleinputcontracts)

**Response** `201`

### Remove role from group

<a id="DELETE--api-admin-groups-id-roles-assignmentid"></a>

```http
DELETE /api/admin/groups/{id}/roles/{assignmentId}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |
| `assignmentId` | path | string (uuid) | yes |

**Response** `204`

## Identity providers (social and OIDC)

<a id="resource-identity-providers"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/identity-providers`](#GET--api-admin-identity-providers) | List identity providers |
| `POST` | [`/api/admin/identity-providers`](#POST--api-admin-identity-providers) | Create identity provider |
| `GET` | [`/api/admin/identity-providers/callback-uri`](#GET--api-admin-identity-providers-callback-uri) | Get callback uri |
| `PUT` | [`/api/admin/identity-providers/{id}`](#PUT--api-admin-identity-providers-id) | Update identity provider |
| `DELETE` | [`/api/admin/identity-providers/{id}`](#DELETE--api-admin-identity-providers-id) | Delete identity provider |

### List identity providers

<a id="GET--api-admin-identity-providers"></a>

```http
GET /api/admin/identity-providers
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `federation` |

**Response** `200`: array of [ProviderView](#schema-providerviewcontracts)

### Create identity provider

<a id="POST--api-admin-identity-providers"></a>

```http
POST /api/admin/identity-providers
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `federation` |

**Request body** `application/json`: [ProviderInput](#schema-providerinputcontracts)

**Response** `201`

### Get callback uri

<a id="GET--api-admin-identity-providers-callback-uri"></a>

```http
GET /api/admin/identity-providers/callback-uri
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `federation` |

**Response** `200`: [CallbackUriResponse](#schema-callbackuriresponsecontracts)

### Update identity provider

<a id="PUT--api-admin-identity-providers-id"></a>

```http
PUT /api/admin/identity-providers/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `federation` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [ProviderInput](#schema-providerinputcontracts)

**Response** `204`

### Delete identity provider

<a id="DELETE--api-admin-identity-providers-id"></a>

```http
DELETE /api/admin/identity-providers/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `federation` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## Kerberos realms

<a id="resource-kerberos"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/kerberos/realms`](#GET--api-admin-kerberos-realms) | List Kerberos realms |
| `POST` | [`/api/admin/kerberos/realms`](#POST--api-admin-kerberos-realms) | Add Kerberos realm |
| `PUT` | [`/api/admin/kerberos/realms/{id}`](#PUT--api-admin-kerberos-realms-id) | Update Kerberos realm |
| `DELETE` | [`/api/admin/kerberos/realms/{id}`](#DELETE--api-admin-kerberos-realms-id) | Delete Kerberos realm |

### List Kerberos realms

<a id="GET--api-admin-kerberos-realms"></a>

```http
GET /api/admin/kerberos/realms
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `kerberos` |

**Response** `200`: array of [RealmView](#schema-realmviewcontracts)

### Add Kerberos realm

<a id="POST--api-admin-kerberos-realms"></a>

```http
POST /api/admin/kerberos/realms
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `kerberos` |

**Request body** `application/json`: [RealmInput](#schema-realminputcontracts)

**Response** `201`

### Update Kerberos realm

<a id="PUT--api-admin-kerberos-realms-id"></a>

```http
PUT /api/admin/kerberos/realms/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `kerberos` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [RealmInput](#schema-realminputcontracts)

**Response** `200`: [RealmView](#schema-realmviewcontracts)

### Delete Kerberos realm

<a id="DELETE--api-admin-kerberos-realms-id"></a>

```http
DELETE /api/admin/kerberos/realms/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `kerberos` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## LDAP / Active Directory connectors

<a id="resource-ldap"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/ldap`](#GET--api-admin-ldap) | List LDAP connectors |
| `POST` | [`/api/admin/ldap`](#POST--api-admin-ldap) | Create LDAP connector |
| `PUT` | [`/api/admin/ldap/{id}`](#PUT--api-admin-ldap-id) | Update LDAP connector |
| `DELETE` | [`/api/admin/ldap/{id}`](#DELETE--api-admin-ldap-id) | Delete LDAP connector |
| `POST` | [`/api/admin/ldap/{id}/sync`](#POST--api-admin-ldap-id-sync) | Synchronise now |
| `POST` | [`/api/admin/ldap/{id}/test`](#POST--api-admin-ldap-id-test) | Test the connection |

### List LDAP connectors

<a id="GET--api-admin-ldap"></a>

```http
GET /api/admin/ldap
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `ldap` |

**Response** `200`: array of [LdapConnectorView](#schema-ldapconnectorviewcontracts)

### Create LDAP connector

<a id="POST--api-admin-ldap"></a>

```http
POST /api/admin/ldap
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `ldap` |

**Request body** `application/json`: [LdapConnectorInput](#schema-ldapconnectorinputcontracts)

**Response** `201`

### Update LDAP connector

<a id="PUT--api-admin-ldap-id"></a>

```http
PUT /api/admin/ldap/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `ldap` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [LdapConnectorInput](#schema-ldapconnectorinputcontracts)

**Response** `204`

### Delete LDAP connector

<a id="DELETE--api-admin-ldap-id"></a>

```http
DELETE /api/admin/ldap/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `ldap` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

### Synchronise now

<a id="POST--api-admin-ldap-id-sync"></a>

```http
POST /api/admin/ldap/{id}/sync
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `ldap` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`

### Test the connection

<a id="POST--api-admin-ldap-id-test"></a>

```http
POST /api/admin/ldap/{id}/test
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `ldap` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [LdapTestResult](#schema-ldaptestresultcontracts)

## Privacy (DSAR)

<a id="resource-privacy"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/privacy/requests`](#GET--api-admin-privacy-requests) | List privacy requests |
| `POST` | [`/api/admin/privacy/requests`](#POST--api-admin-privacy-requests) | Record a privacy request |
| `GET` | [`/api/admin/privacy/requests/{id}`](#GET--api-admin-privacy-requests-id) | Get privacy request |
| `POST` | [`/api/admin/privacy/requests/{id}/complete`](#POST--api-admin-privacy-requests-id-complete) | Complete a privacy request |
| `POST` | [`/api/admin/privacy/requests/{id}/erase`](#POST--api-admin-privacy-requests-id-erase) | Erase the subject's personal data |
| `GET` | [`/api/admin/privacy/requests/{id}/export`](#GET--api-admin-privacy-requests-id-export) | Download the data export of a request |
| `POST` | [`/api/admin/privacy/requests/{id}/fulfil-access`](#POST--api-admin-privacy-requests-id-fulfil-access) | Add fulfil access to request |
| `POST` | [`/api/admin/privacy/requests/{id}/reject`](#POST--api-admin-privacy-requests-id-reject) | Reject a privacy request |
| `POST` | [`/api/admin/privacy/requests/{id}/start`](#POST--api-admin-privacy-requests-id-start) | Start processing a privacy request |

### List privacy requests

<a id="GET--api-admin-privacy-requests"></a>

```http
GET /api/admin/privacy/requests
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `privacy` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `status` | query | [DsarStatus](#schema-dsarstatusdomain) (enum), nullable | no |

**Response** `200`: array of [DsarListItem](#schema-dsarlistitemcontracts)

### Record a privacy request

<a id="POST--api-admin-privacy-requests"></a>

```http
POST /api/admin/privacy/requests
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `privacy` |

**Request body** `application/json`: [RegisterDsarInput](#schema-registerdsarinputcontracts)

**Response** `201`

### Get privacy request

<a id="GET--api-admin-privacy-requests-id"></a>

```http
GET /api/admin/privacy/requests/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `privacy` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [DsarDetailView](#schema-dsardetailviewcontracts)

### Complete a privacy request

<a id="POST--api-admin-privacy-requests-id-complete"></a>

```http
POST /api/admin/privacy/requests/{id}/complete
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `privacy` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [NotesInput](#schema-notesinputcontracts)

**Response** `200`: [DsarStatusResponse](#schema-dsarstatusresponsecontracts)

### Erase the subject's personal data

<a id="POST--api-admin-privacy-requests-id-erase"></a>

```http
POST /api/admin/privacy/requests/{id}/erase
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `privacy` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `202`

### Download the data export of a request

<a id="GET--api-admin-privacy-requests-id-export"></a>

```http
GET /api/admin/privacy/requests/{id}/export
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `privacy` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`

### Add fulfil access to request

<a id="POST--api-admin-privacy-requests-id-fulfil-access"></a>

```http
POST /api/admin/privacy/requests/{id}/fulfil-access
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `privacy` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [DsarStatusResponse](#schema-dsarstatusresponsecontracts)

### Reject a privacy request

<a id="POST--api-admin-privacy-requests-id-reject"></a>

```http
POST /api/admin/privacy/requests/{id}/reject
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `privacy` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [NotesInput](#schema-notesinputcontracts)

**Response** `204`

### Start processing a privacy request

<a id="POST--api-admin-privacy-requests-id-start"></a>

```http
POST /api/admin/privacy/requests/{id}/start
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `privacy` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## Compliance reports

<a id="resource-reports"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/reports/entitlements`](#GET--api-admin-reports-entitlements) | Entitlement report |
| `GET` | [`/api/admin/reports/inactive`](#GET--api-admin-reports-inactive) | Inactive users report |
| `GET` | [`/api/admin/reports/no-mfa`](#GET--api-admin-reports-no-mfa) | Users without MFA report |
| `GET` | [`/api/admin/reports/privileged`](#GET--api-admin-reports-privileged) | Privileged access report |
| `GET` | [`/api/admin/reports/summary`](#GET--api-admin-reports-summary) | Compliance summary |

### Entitlement report

<a id="GET--api-admin-reports-entitlements"></a>

```http
GET /api/admin/reports/entitlements
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `governance` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `format` | query | string, nullable | no |

**Response** `200`

### Inactive users report

<a id="GET--api-admin-reports-inactive"></a>

```http
GET /api/admin/reports/inactive
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `governance` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `days` | query | integer, nullable | no |
| `format` | query | string, nullable | no |

**Response** `200`

### Users without MFA report

<a id="GET--api-admin-reports-no-mfa"></a>

```http
GET /api/admin/reports/no-mfa
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `governance` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `format` | query | string, nullable | no |

**Response** `200`

### Privileged access report

<a id="GET--api-admin-reports-privileged"></a>

```http
GET /api/admin/reports/privileged
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `governance` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `format` | query | string, nullable | no |

**Response** `200`

### Compliance summary

<a id="GET--api-admin-reports-summary"></a>

```http
GET /api/admin/reports/summary
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `governance` |

**Response** `200`: [ComplianceSummary](#schema-compliancesummaryservices)

## Access reviews

<a id="resource-reviews"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/reviews`](#GET--api-admin-reviews) | List access review campaigns |
| `POST` | [`/api/admin/reviews`](#POST--api-admin-reviews) | Create an access review campaign |
| `POST` | [`/api/admin/reviews/items/{itemId}`](#POST--api-admin-reviews-items-itemid) | Decide a review item |
| `GET` | [`/api/admin/reviews/{id}`](#GET--api-admin-reviews-id) | Get access review campaign |
| `POST` | [`/api/admin/reviews/{id}/close`](#POST--api-admin-reviews-id-close) | Close a review campaign |

### List access review campaigns

<a id="GET--api-admin-reviews"></a>

```http
GET /api/admin/reviews
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `governance` |

**Response** `200`: array of [CampaignListItem](#schema-campaignlistitemcontracts)

### Create an access review campaign

<a id="POST--api-admin-reviews"></a>

```http
POST /api/admin/reviews
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `governance` |

**Request body** `application/json`: [CampaignInput](#schema-campaigninputcontracts)

**Response** `201`

### Decide a review item

<a id="POST--api-admin-reviews-items-itemid"></a>

```http
POST /api/admin/reviews/items/{itemId}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `governance` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `itemId` | path | string (uuid) | yes |

**Request body** `application/json`: [ItemDecisionInput](#schema-itemdecisioninputcontracts)

**Response** `204`

### Get access review campaign

<a id="GET--api-admin-reviews-id"></a>

```http
GET /api/admin/reviews/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `governance` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [CampaignDetailView](#schema-campaigndetailviewcontracts)

### Close a review campaign

<a id="POST--api-admin-reviews-id-close"></a>

```http
POST /api/admin/reviews/{id}/close
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `governance` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [RevokedCountResponse](#schema-revokedcountresponsecontracts)

## SAML signing keys

<a id="resource-saml"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/saml/endpoints`](#GET--api-admin-saml-endpoints) | Get Nexid SAML endpoints and metadata URLs |
| `POST` | [`/api/admin/saml/signing-key/rotate`](#POST--api-admin-saml-signing-key-rotate) | Rotate the tenant SAML signing key |

### Get Nexid SAML endpoints and metadata URLs

<a id="GET--api-admin-saml-endpoints"></a>

```http
GET /api/admin/saml/endpoints
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `saml` |

**Response** `200`: [IdpEndpointsView](#schema-idpendpointsviewcontracts)

### Rotate the tenant SAML signing key

<a id="POST--api-admin-saml-signing-key-rotate"></a>

```http
POST /api/admin/saml/signing-key/rotate
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `saml` |

**Response** `204`

## SAML identity providers

<a id="resource-saml-identity-providers"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/saml/identity-providers`](#GET--api-admin-saml-identity-providers) | List identity providers |
| `POST` | [`/api/admin/saml/identity-providers`](#POST--api-admin-saml-identity-providers) | Create identity provider |
| `POST` | [`/api/admin/saml/identity-providers/metadata`](#POST--api-admin-saml-identity-providers-metadata) | Import IdP metadata |
| `GET` | [`/api/admin/saml/identity-providers/{id}`](#GET--api-admin-saml-identity-providers-id) | Get identity provider |
| `PUT` | [`/api/admin/saml/identity-providers/{id}`](#PUT--api-admin-saml-identity-providers-id) | Update identity provider |
| `DELETE` | [`/api/admin/saml/identity-providers/{id}`](#DELETE--api-admin-saml-identity-providers-id) | Delete identity provider |

### List identity providers

<a id="GET--api-admin-saml-identity-providers"></a>

```http
GET /api/admin/saml/identity-providers
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `saml` |

**Response** `200`: array of [IdentityProviderView](#schema-identityproviderviewcontracts)

### Create identity provider

<a id="POST--api-admin-saml-identity-providers"></a>

```http
POST /api/admin/saml/identity-providers
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `saml` |

**Request body** `application/json`: [IdentityProviderInput](#schema-identityproviderinputcontracts)

**Response** `201`

### Import IdP metadata

<a id="POST--api-admin-saml-identity-providers-metadata"></a>

```http
POST /api/admin/saml/identity-providers/metadata
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `saml` |

**Request body** `application/json`: [MetadataImportInput](#schema-metadataimportinputcontracts)

**Response** `200`: [IdentityProviderInput](#schema-identityproviderinputcontracts)

### Get identity provider

<a id="GET--api-admin-saml-identity-providers-id"></a>

```http
GET /api/admin/saml/identity-providers/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [IdentityProviderView](#schema-identityproviderviewcontracts)

### Update identity provider

<a id="PUT--api-admin-saml-identity-providers-id"></a>

```http
PUT /api/admin/saml/identity-providers/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [IdentityProviderInput](#schema-identityproviderinputcontracts)

**Response** `200`: [IdentityProviderView](#schema-identityproviderviewcontracts)

### Delete identity provider

<a id="DELETE--api-admin-saml-identity-providers-id"></a>

```http
DELETE /api/admin/saml/identity-providers/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## SCIM clients

<a id="resource-scim"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/scim/clients`](#GET--api-admin-scim-clients) | List SCIM clients |
| `POST` | [`/api/admin/scim/clients`](#POST--api-admin-scim-clients) | Create SCIM client and token |
| `DELETE` | [`/api/admin/scim/clients/{id}`](#DELETE--api-admin-scim-clients-id) | Delete SCIM client |
| `POST` | [`/api/admin/scim/clients/{id}/disable`](#POST--api-admin-scim-clients-id-disable) | Disable SCIM client |
| `POST` | [`/api/admin/scim/clients/{id}/enable`](#POST--api-admin-scim-clients-id-enable) | Enable SCIM client |

### List SCIM clients

<a id="GET--api-admin-scim-clients"></a>

```http
GET /api/admin/scim/clients
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `scim` |

**Response** `200`: array of [ScimClientView](#schema-scimclientviewcontracts)

### Create SCIM client and token

<a id="POST--api-admin-scim-clients"></a>

```http
POST /api/admin/scim/clients
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `scim` |

**Request body** `application/json`: [ScimClientInput](#schema-scimclientinputcontracts)

**Response** `201`

### Delete SCIM client

<a id="DELETE--api-admin-scim-clients-id"></a>

```http
DELETE /api/admin/scim/clients/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

### Disable SCIM client

<a id="POST--api-admin-scim-clients-id-disable"></a>

```http
POST /api/admin/scim/clients/{id}/disable
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

### Enable SCIM client

<a id="POST--api-admin-scim-clients-id-enable"></a>

```http
POST /api/admin/scim/clients/{id}/enable
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## Sessions

<a id="resource-sessions"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/sessions`](#GET--api-admin-sessions) | List sessions |
| `POST` | [`/api/admin/sessions/revoke`](#POST--api-admin-sessions-revoke) | Revoke sessions in bulk |
| `DELETE` | [`/api/admin/sessions/{id}`](#DELETE--api-admin-sessions-id) | Revoke a session |

### List sessions

<a id="GET--api-admin-sessions"></a>

```http
GET /api/admin/sessions
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `session` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `userId` | query | string (uuid), nullable | no |

**Response** `200`: array of [SessionView](#schema-sessionviewcontracts)

### Revoke sessions in bulk

<a id="POST--api-admin-sessions-revoke"></a>

```http
POST /api/admin/sessions/revoke
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `session` |

**Request body** `application/json`: [BulkRevokeRequest](#schema-bulkrevokerequestcontracts)

**Response** `200`

### Revoke a session

<a id="DELETE--api-admin-sessions-id"></a>

```http
DELETE /api/admin/sessions/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `session` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

## Tenant settings

<a id="resource-tenant"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/tenant`](#GET--api-admin-tenant) | Get tenant settings |
| `GET` | [`/api/admin/tenant/authorization`](#GET--api-admin-tenant-authorization) | Get authorization |
| `PUT` | [`/api/admin/tenant/authorization`](#PUT--api-admin-tenant-authorization) | Update authorization |
| `PUT` | [`/api/admin/tenant/branding`](#PUT--api-admin-tenant-branding) | Update branding |
| `GET` | [`/api/admin/tenant/children`](#GET--api-admin-tenant-children) | List child tenants |
| `POST` | [`/api/admin/tenant/children`](#POST--api-admin-tenant-children) | Create a child tenant |
| `GET` | [`/api/admin/tenant/license`](#GET--api-admin-tenant-license) | Get plan and license |
| `PUT` | [`/api/admin/tenant/localization`](#PUT--api-admin-tenant-localization) | Update localization |
| `PUT` | [`/api/admin/tenant/name`](#PUT--api-admin-tenant-name) | Rename tenant |
| `PUT` | [`/api/admin/tenant/password-policy`](#PUT--api-admin-tenant-password-policy) | Update password policy |
| `PUT` | [`/api/admin/tenant/registration`](#PUT--api-admin-tenant-registration) | Update self-registration settings |
| `PUT` | [`/api/admin/tenant/session-policy`](#PUT--api-admin-tenant-session-policy) | Update session policy |

### Get tenant settings

<a id="GET--api-admin-tenant"></a>

```http
GET /api/admin/tenant
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `tenant` |

**Response** `200`: [TenantView](#schema-tenantviewcontracts)

### Get authorization

<a id="GET--api-admin-tenant-authorization"></a>

```http
GET /api/admin/tenant/authorization
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `tenant` |

**Response** `200`: [AuthorizationProfileView](#schema-authorizationprofileviewcontracts)

### Update authorization

<a id="PUT--api-admin-tenant-authorization"></a>

```http
PUT /api/admin/tenant/authorization
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `tenant` |

**Request body** `application/json`: [AuthorizationProfileInput](#schema-authorizationprofileinputcontracts)

**Response** `200`

### Update branding

<a id="PUT--api-admin-tenant-branding"></a>

```http
PUT /api/admin/tenant/branding
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `tenant` |

**Request body** `application/json`: [TenantBranding](#schema-tenantbrandingdomain)

**Response** `200`

### List child tenants

<a id="GET--api-admin-tenant-children"></a>

```http
GET /api/admin/tenant/children
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `tenant` |

**Response** `200`: array of [ChildTenantView](#schema-childtenantviewcontracts)

### Create a child tenant

<a id="POST--api-admin-tenant-children"></a>

```http
POST /api/admin/tenant/children
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `tenant` |

**Request body** `application/json`: [ChildTenantInput](#schema-childtenantinputcontracts)

**Response** `201`

### Get plan and license

<a id="GET--api-admin-tenant-license"></a>

```http
GET /api/admin/tenant/license
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `tenant` |

**Response** `200`: [LicenseUsage](#schema-licenseusageservices)

### Update localization

<a id="PUT--api-admin-tenant-localization"></a>

```http
PUT /api/admin/tenant/localization
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `tenant` |

**Request body** `application/json`: [LocalizationPolicy](#schema-localizationpolicydomain)

**Response** `200`

### Rename tenant

<a id="PUT--api-admin-tenant-name"></a>

```http
PUT /api/admin/tenant/name
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `tenant` |

**Request body** `application/json`: [TenantNameInput](#schema-tenantnameinputcontracts)

**Response** `200`

### Update password policy

<a id="PUT--api-admin-tenant-password-policy"></a>

```http
PUT /api/admin/tenant/password-policy
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `tenant` |

**Request body** `application/json`: [PasswordPolicy](#schema-passwordpolicydomain)

**Response** `200`

### Update self-registration settings

<a id="PUT--api-admin-tenant-registration"></a>

```http
PUT /api/admin/tenant/registration
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `tenant` |

**Request body** `application/json`: [RegistrationPolicy](#schema-registrationpolicydomain)

**Response** `200`

### Update session policy

<a id="PUT--api-admin-tenant-session-policy"></a>

```http
PUT /api/admin/tenant/session-policy
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `tenant` |

**Request body** `application/json`: [SessionPolicy](#schema-sessionpolicydomain)

**Response** `200`

## Users

<a id="resource-users"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/users`](#GET--api-admin-users) | List users |
| `POST` | [`/api/admin/users`](#POST--api-admin-users) | Create user |
| `GET` | [`/api/admin/users/{id}`](#GET--api-admin-users-id) | Get user |
| `PUT` | [`/api/admin/users/{id}`](#PUT--api-admin-users-id) | Update user |
| `POST` | [`/api/admin/users/{id}/deprovision`](#POST--api-admin-users-id-deprovision) | Deprovision user |
| `GET` | [`/api/admin/users/{id}/entitlements`](#GET--api-admin-users-id-entitlements) | List entitlements of user |
| `POST` | [`/api/admin/users/{id}/reactivate`](#POST--api-admin-users-id-reactivate) | Reactivate user |
| `POST` | [`/api/admin/users/{id}/reset-mfa`](#POST--api-admin-users-id-reset-mfa) | Reset MFA |
| `POST` | [`/api/admin/users/{id}/revoke-sessions`](#POST--api-admin-users-id-revoke-sessions) | Revoke sessions |
| `POST` | [`/api/admin/users/{id}/roles`](#POST--api-admin-users-id-roles) | Assign a role to user |
| `DELETE` | [`/api/admin/users/{id}/roles/{assignmentId}`](#DELETE--api-admin-users-id-roles-assignmentid) | Remove a role from user |
| `POST` | [`/api/admin/users/{id}/suspend`](#POST--api-admin-users-id-suspend) | Suspend user |

### List users

<a id="GET--api-admin-users"></a>

```http
GET /api/admin/users
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `search` | query | string, nullable | no |
| `status` | query | [UserStatus](#schema-userstatusdomain) (enum), nullable | no |
| `adminRole` | query | [AdminRole](#schema-adminroledomain) (enum), nullable | no |
| `page` | query | integer, nullable | no |
| `pageSize` | query | integer, nullable | no |

**Response** `200`: [Paged](#schema-pagedcontracts) of [UserListItem](#schema-userlistitemcontracts)

### Create user

<a id="POST--api-admin-users"></a>

```http
POST /api/admin/users
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Request body** `application/json`: [AdminCreateUserRequest](#schema-admincreateuserrequestcontracts)

**Response** `201`

### Get user

<a id="GET--api-admin-users-id"></a>

```http
GET /api/admin/users/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [UserDetailView](#schema-userdetailviewcontracts)

### Update user

<a id="PUT--api-admin-users-id"></a>

```http
PUT /api/admin/users/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [AdminUpdateUserRequest](#schema-adminupdateuserrequestcontracts)

**Response** `204`

### Deprovision user

<a id="POST--api-admin-users-id-deprovision"></a>

```http
POST /api/admin/users/{id}/deprovision
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [ReasonRequest](#schema-reasonrequestcontracts)

**Response** `204`

### List entitlements of user

<a id="GET--api-admin-users-id-entitlements"></a>

```http
GET /api/admin/users/{id}/entitlements
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: array of [EntitlementView](#schema-entitlementviewcontracts)

### Reactivate user

<a id="POST--api-admin-users-id-reactivate"></a>

```http
POST /api/admin/users/{id}/reactivate
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

### Reset MFA

<a id="POST--api-admin-users-id-reset-mfa"></a>

```http
POST /api/admin/users/{id}/reset-mfa
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `202`

### Revoke sessions

<a id="POST--api-admin-users-id-revoke-sessions"></a>

```http
POST /api/admin/users/{id}/revoke-sessions
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `202`

### Assign a role to user

<a id="POST--api-admin-users-id-roles"></a>

```http
POST /api/admin/users/{id}/roles
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [AssignRoleRequest](#schema-assignrolerequestcontracts)

**Response** `201`

### Remove a role from user

<a id="DELETE--api-admin-users-id-roles-assignmentid"></a>

```http
DELETE /api/admin/users/{id}/roles/{assignmentId}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |
| `assignmentId` | path | string (uuid) | yes |

**Response** `204`

### Suspend user

<a id="POST--api-admin-users-id-suspend"></a>

```http
POST /api/admin/users/{id}/suspend
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `directory` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [ReasonRequest](#schema-reasonrequestcontracts)

**Response** `204`

## User passwords

<a id="resource-users-userid-password"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/api/admin/users/{userId}/password/reset-email`](#POST--api-admin-users-userid-password-reset-email) | Send a password reset e-mail |
| `POST` | [`/api/admin/users/{userId}/password/unlock`](#POST--api-admin-users-userid-password-unlock) | Unlock a locked-out account |

### Send a password reset e-mail

<a id="POST--api-admin-users-userid-password-reset-email"></a>

```http
POST /api/admin/users/{userId}/password/reset-email
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `password` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `userId` | path | string (uuid) | yes |

**Response** `202`

### Unlock a locked-out account

<a id="POST--api-admin-users-userid-password-unlock"></a>

```http
POST /api/admin/users/{userId}/password/unlock
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `password` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `userId` | path | string (uuid) | yes |

**Response** `204`

## SIEM webhooks

<a id="resource-webhooks"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/admin/webhooks`](#GET--api-admin-webhooks) | List webhooks |
| `POST` | [`/api/admin/webhooks`](#POST--api-admin-webhooks) | Create webhook |
| `POST` | [`/api/admin/webhooks/deliveries/{deliveryId}/retry`](#POST--api-admin-webhooks-deliveries-deliveryid-retry) | Retry a webhook delivery |
| `PUT` | [`/api/admin/webhooks/{id}`](#PUT--api-admin-webhooks-id) | Update webhook |
| `DELETE` | [`/api/admin/webhooks/{id}`](#DELETE--api-admin-webhooks-id) | Delete webhook |
| `GET` | [`/api/admin/webhooks/{id}/deliveries`](#GET--api-admin-webhooks-id-deliveries) | List deliveries of webhook |
| `POST` | [`/api/admin/webhooks/{id}/rotate-secret`](#POST--api-admin-webhooks-id-rotate-secret) | Rotate webhook signing secret |
| `POST` | [`/api/admin/webhooks/{id}/test`](#POST--api-admin-webhooks-id-test) | Send a test event |

### List webhooks

<a id="GET--api-admin-webhooks"></a>

```http
GET /api/admin/webhooks
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `audit` |

**Response** `200`: array of [WebhookListItem](#schema-webhooklistitemcontracts)

### Create webhook

<a id="POST--api-admin-webhooks"></a>

```http
POST /api/admin/webhooks
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `audit` |

**Request body** `application/json`: [WebhookInput](#schema-webhookinputcontracts)

**Response** `201`

### Retry a webhook delivery

<a id="POST--api-admin-webhooks-deliveries-deliveryid-retry"></a>

```http
POST /api/admin/webhooks/deliveries/{deliveryId}/retry
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `audit` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `deliveryId` | path | string (uuid) | yes |

**Response** `202`

### Update webhook

<a id="PUT--api-admin-webhooks-id"></a>

```http
PUT /api/admin/webhooks/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `audit` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [WebhookInput](#schema-webhookinputcontracts)

**Response** `204`

### Delete webhook

<a id="DELETE--api-admin-webhooks-id"></a>

```http
DELETE /api/admin/webhooks/{id}
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `audit` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `204`

### List deliveries of webhook

<a id="GET--api-admin-webhooks-id-deliveries"></a>

```http
GET /api/admin/webhooks/{id}/deliveries
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` or `Auditor` |
| Service | `audit` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: array of [DeliveryView](#schema-deliveryviewcontracts)

### Rotate webhook signing secret

<a id="POST--api-admin-webhooks-id-rotate-secret"></a>

```http
POST /api/admin/webhooks/{id}/rotate-secret
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `audit` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [SigningSecretResponse](#schema-signingsecretresponsecontracts)

### Send a test event

<a id="POST--api-admin-webhooks-id-test"></a>

```http
POST /api/admin/webhooks/{id}/test
```

|  |  |
|---|---|
| Authorization | `TenantAdmin` |
| Service | `audit` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `202`

## Schemas

### AccessRequestStatus

<a id="schema-accessrequeststatusdomain"></a>

C# type `AccessRequestStatusDomain`.

Enumeration, serialised as a string: `Pending`, `Approved`, `Rejected`, `Cancelled`, `Expired`.

### AcsEndpoint

<a id="schema-acsendpoint"></a>

| Property | Type | Required | Description |
|---|---|---|---|
| `url` | string | yes |  |
| `index` | integer | yes |  |
| `isDefault` | boolean | yes |  |
| `binding` | [SamlBindingType](#schema-samlbindingtype) (enum) | yes |  |

### AddedCountResponse

<a id="schema-addedcountresponsecontracts"></a>

C# type `AddedCountResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `added` | integer | yes |  |

### AdminAccessRequestView

<a id="schema-adminaccessrequestviewcontracts"></a>

C# type `AdminAccessRequestViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `status` | [AccessRequestStatus](#schema-accessrequeststatusdomain) (enum) | yes |  |
| `justification` | string | yes |  |
| `durationDays` | integer, nullable | no |  |
| `createdAt` | string (date-time) | yes |  |
| `decidedAt` | string (date-time), nullable | no |  |
| `decidedBy` | string (uuid), nullable | no |  |
| `decisionComment` | string, nullable | no |  |
| `beneficiary` | [PersonView](#schema-personviewcontracts) | yes |  |
| `target` | string | yes |  |
| `privileged` | boolean | yes |  |

### AdminCreateUserRequest

<a id="schema-admincreateuserrequestcontracts"></a>

C# type `AdminCreateUserRequestContracts`.

A user created by an administrator (`POST /api/admin/users`).

| Property | Type | Required | Description |
|---|---|---|---|
| `email` | string | yes | Sign-in e-mail address, unique in the tenant. |
| `displayName` | string, nullable | no |  |
| `givenName` | string, nullable | no |  |
| `familyName` | string, nullable | no |  |
| `department` | string, nullable | no |  |
| `jobTitle` | string, nullable | no |  |
| `adminRole` | [AdminRole](#schema-adminroledomain) (enum) | yes | Console role: `None` for ordinary users. |
| `password` | string, nullable | no | Initial password, checked against the tenant's password policy. When it is refused the user is still created and the response's `passwordError` says why. Leave empty to let the user choose one from the invitation. |
| `sendInvitation` | boolean | yes | Send the set-password invitation e-mail. Always sent when no password is given. |

### AdminRole

<a id="schema-adminroledomain"></a>

C# type `AdminRoleDomain`.

Enumeration, serialised as a string: `None`, `Auditor`, `TenantAdmin`.

### AdminUpdateUserRequest

<a id="schema-adminupdateuserrequestcontracts"></a>

C# type `AdminUpdateUserRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `displayName` | string, nullable | no |  |
| `givenName` | string, nullable | no |  |
| `familyName` | string, nullable | no |  |
| `department` | string, nullable | no |  |
| `jobTitle` | string, nullable | no |  |
| `phoneNumber` | string, nullable | no |  |
| `managerId` | string (uuid), nullable | no |  |
| `adminRole` | [AdminRole](#schema-adminroledomain) (enum) | yes |  |
| `emailConfirmed` | boolean | yes |  |

### AppDetailView

<a id="schema-appdetailviewcontracts"></a>

C# type `AppDetailViewContracts`.

Protocol settings are served by the protocol service at /api/admin/apps/{id}/{protocol}; roles by the Directory.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `displayName` | string | yes |  |
| `description` | string, nullable | no |  |
| `logoUrl` | string, nullable | no |  |
| `protocol` | [AppProtocol](#schema-appprotocoldomain) (enum) | yes |  |
| `protocolKey` | string, nullable | no |  |
| `ownerUserId` | string (uuid), nullable | no |  |
| `mfaPolicy` | [MfaPolicyMode](#schema-mfapolicymodedomain) (enum) | yes |  |
| `mfaGroupIds` | array of string (uuid) | yes |  |
| `allowedLoginMethods` | [LoginMethods](#schema-loginmethodsdomain) (enum) | yes |  |
| `requireAssignment` | boolean | yes |  |
| `claimMappings` | array of [ClaimMapping](#schema-claimmapping) | yes |  |
| `isReferenceApp` | boolean | yes |  |
| `enabled` | boolean | yes |  |
| `createdAt` | string (date-time) | yes |  |

### AppDetailsInput

<a id="schema-appdetailsinputcontracts"></a>

C# type `AppDetailsInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `displayName` | string | yes |  |
| `description` | string, nullable | no |  |

### AppInput

<a id="schema-appinputcontracts"></a>

C# type `AppInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `displayName` | string | yes |  |
| `description` | string, nullable | no |  |
| `protocol` | [AppProtocol](#schema-appprotocoldomain) (enum) | yes |  |

### AppListItem

<a id="schema-applistitemcontracts"></a>

C# type `AppListItemContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `displayName` | string | yes |  |
| `protocol` | [AppProtocol](#schema-appprotocoldomain) (enum) | yes |  |
| `protocolKey` | string, nullable | no |  |
| `mfaPolicy` | [MfaPolicyMode](#schema-mfapolicymodedomain) (enum) | yes |  |
| `allowedLoginMethods` | [LoginMethods](#schema-loginmethodsdomain) (enum) | yes |  |
| `requireAssignment` | boolean | yes |  |
| `enabled` | boolean | yes |  |
| `isReferenceApp` | boolean | yes |  |
| `createdAt` | string (date-time) | yes |  |

### AppProtocol

<a id="schema-appprotocoldomain"></a>

C# type `AppProtocolDomain`.

Enumeration, serialised as a string: `Oidc`, `OAuth`, `Saml`, `WsFederation`, `Radius`, `Ldap`.

### AppRoleInput

<a id="schema-approleinputcontracts"></a>

C# type `AppRoleInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `description` | string, nullable | no |  |
| `requestable` | boolean | yes |  |
| `maxDurationDays` | integer, nullable | no |  |
| `privileged` | boolean | yes |  |

### AppRoleView

<a id="schema-approleviewcontracts"></a>

C# type `AppRoleViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `description` | string, nullable | no |  |
| `requestable` | boolean | yes |  |
| `maxDurationDays` | integer, nullable | no |  |
| `privileged` | boolean | yes |  |

### ApplicationKind

<a id="schema-applicationkinddomain"></a>

C# type `ApplicationKindDomain`.

Enumeration, serialised as a string: `Web`, `SinglePage`, `Native`, `Machine`.

### AssignRoleRequest

<a id="schema-assignrolerequestcontracts"></a>

C# type `AssignRoleRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `appRoleId` | string (uuid) | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |

### AssignmentSource

<a id="schema-assignmentsourcedomain"></a>

C# type `AssignmentSourceDomain`.

Enumeration, serialised as a string: `Direct`, `AccessRequest`, `Directory`.

### AssignmentView

<a id="schema-assignmentviewcontracts"></a>

C# type `AssignmentViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `role` | string | yes |  |
| `userId` | string (uuid), nullable | no |  |
| `groupId` | string (uuid), nullable | no |  |
| `user` | string, nullable | no |  |
| `group` | string, nullable | no |  |
| `source` | [AssignmentSource](#schema-assignmentsourcedomain) (enum) | yes |  |
| `grantedAt` | string (date-time) | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |

### AttributeProfile

<a id="schema-attributeprofile"></a>

Enumeration, serialised as a string: `Basic`, `Oid`, `Microsoft`.

### AuditOutcome

<a id="schema-auditoutcomedomain"></a>

C# type `AuditOutcomeDomain`.

Enumeration, serialised as a string: `Success`, `Failure`.

### AuditRow

<a id="schema-auditrowcontracts"></a>

C# type `AuditRowContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `sequence` | integer (int64) | yes |  |
| `timestamp` | string (date-time) | yes |  |
| `service` | string | yes |  |
| `eventType` | string | yes |  |
| `outcome` | [AuditOutcome](#schema-auditoutcomedomain) (enum) | yes |  |
| `actorType` | string, nullable | no |  |
| `actorId` | string, nullable | no |  |
| `actorDisplay` | string, nullable | no |  |
| `targetType` | string, nullable | no |  |
| `targetId` | string, nullable | no |  |
| `ipAddress` | string, nullable | no |  |
| `data` | string, nullable | no |  |
| `hash` | string | yes |  |

### AuditVerificationResult

<a id="schema-auditverificationresultservices"></a>

C# type `AuditVerificationResultServices`.

| Property | Type | Required | Description |
|---|---|---|---|
| `valid` | boolean | yes |  |
| `eventsChecked` | integer (int64) | yes |  |
| `firstInvalidSequence` | integer (int64), nullable | no |  |
| `reason` | string, nullable | no |  |

### AuthorizationProfileInput

<a id="schema-authorizationprofileinputcontracts"></a>

C# type `AuthorizationProfileInputContracts`.

PUT `/api/admin/tenant/authorization`; validated by the authorization services.

| Property | Type | Required | Description |
|---|---|---|---|
| `enabledModels` | array of string | yes |  |
| `delivery` | string | yes |  |
| `content` | array of string, nullable | no |  |
| `attributes` | array of string, nullable | no |  |
| `includeInIdToken` | boolean | yes |  |
| `allTokens` | boolean | yes |  |
| `maxTokenBytes` | integer | yes |  |
| `cacheSeconds` | integer | yes |  |
| `version` | integer, nullable | no |  |

### AuthorizationProfileView

<a id="schema-authorizationprofileviewcontracts"></a>

C# type `AuthorizationProfileViewContracts`.

The organisation's access-control profile, owned by the authorization services (decision point) and edited here from the console.

| Property | Type | Required | Description |
|---|---|---|---|
| `enabledModels` | array of string | yes | `rbac`, `groups`, `abac`, `rebac`. |
| `delivery` | string | yes | `api` (applications ask after authentication), `token` (claims), `cache` (Redis + reference claim). |
| `content` | array of string | yes | `roles`, `groups`, `permissions`, `attributes`. |
| `attributes` | array of string | yes |  |
| `includeInIdToken` | boolean | yes |  |
| `allTokens` | boolean | yes |  |
| `maxTokenBytes` | integer | yes |  |
| `cacheSeconds` | integer | yes |  |
| `version` | integer | yes |  |
| `updatedAt` | string (date-time), nullable | no |  |
| `warnings` | array of string | yes |  |

### BulkRevokeRequest

<a id="schema-bulkrevokerequestcontracts"></a>

C# type `BulkRevokeRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `sessionIds` | array of string (uuid), nullable | no |  |
| `userId` | string (uuid), nullable | no |  |
| `allUsers` | boolean | yes |  |
| `reason` | string, nullable | no |  |

### CallbackUriResponse

<a id="schema-callbackuriresponsecontracts"></a>

C# type `CallbackUriResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `redirectUri` | string | yes |  |

### CampaignDetailView

<a id="schema-campaigndetailviewcontracts"></a>

C# type `CampaignDetailViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `applicationId` | string (uuid), nullable | no |  |
| `groupId` | string (uuid), nullable | no |  |
| `reviewerId` | string (uuid) | yes |  |
| `dueAt` | string (date-time) | yes |  |
| `status` | [ReviewCampaignStatus](#schema-reviewcampaignstatusdomain) (enum) | yes |  |
| `revokeUndecided` | boolean | yes |  |
| `closedAt` | string (date-time), nullable | no |  |
| `items` | array of [CampaignItemView](#schema-campaignitemviewcontracts) | yes |  |

### CampaignInput

<a id="schema-campaigninputcontracts"></a>

C# type `CampaignInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `applicationId` | string (uuid), nullable | no |  |
| `groupId` | string (uuid), nullable | no |  |
| `reviewerId` | string (uuid) | yes |  |
| `dueAt` | string (date-time) | yes |  |
| `revokeUndecided` | boolean | yes |  |

### CampaignItemView

<a id="schema-campaignitemviewcontracts"></a>

C# type `CampaignItemViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `entitlementLabel` | string | yes |  |
| `decision` | [ReviewDecision](#schema-reviewdecisiondomain) (enum) | yes |  |
| `decidedAt` | string (date-time), nullable | no |  |
| `comment` | string, nullable | no |  |
| `user` | [PersonView](#schema-personviewcontracts) | yes |  |

### CampaignListItem

<a id="schema-campaignlistitemcontracts"></a>

C# type `CampaignListItemContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `applicationId` | string (uuid), nullable | no |  |
| `groupId` | string (uuid), nullable | no |  |
| `reviewerId` | string (uuid) | yes |  |
| `dueAt` | string (date-time) | yes |  |
| `status` | [ReviewCampaignStatus](#schema-reviewcampaignstatusdomain) (enum) | yes |  |
| `revokeUndecided` | boolean | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `closedAt` | string (date-time), nullable | no |  |
| `reviewer` | string, nullable | no |  |
| `total` | integer | yes |  |
| `decided` | integer | yes |  |
| `revoked` | integer | yes |  |

### CertificateView

<a id="schema-certificateviewcontracts"></a>

C# type `CertificateViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `thumbprint` | string | yes |  |
| `notAfter` | string (date-time) | yes |  |
| `active` | boolean | yes |  |
| `pem` | string | yes |  |

### ChildTenantInput

<a id="schema-childtenantinputcontracts"></a>

C# type `ChildTenantInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `slug` | string | yes |  |
| `adminEmail` | string | yes |  |
| `adminDisplayName` | string, nullable | no |  |

### ChildTenantView

<a id="schema-childtenantviewcontracts"></a>

C# type `ChildTenantViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `slug` | string | yes |  |
| `name` | string | yes |  |
| `status` | [TenantStatus](#schema-tenantstatusdomain) (enum) | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `activeUsers` | integer | yes |  |
| `grandchildren` | integer | yes |  |

### ClaimMapping

<a id="schema-claimmapping"></a>

Configurable claim (OIDC/OAuth) or attribute (SAML/WS-Federation/RADIUS) released for an application.

| Property | Type | Required | Description |
|---|---|---|---|
| `claimType` | required string | yes |  |
| `source` | [ClaimSource](#schema-claimsourcedomain) (enum) | yes |  |
| `value` | string, nullable | no | Attribute name for UserAttribute, literal for Static; ignored for GroupNames/AppRoles. |
| `requiredScope` | string, nullable | no | Only release when this scope was granted (null = always). |
| `includeInIdToken` | boolean | yes |  |
| `includeInAccessToken` | boolean | yes |  |

### ClaimSource

<a id="schema-claimsourcedomain"></a>

C# type `ClaimSourceDomain`.

Enumeration, serialised as a string: `UserAttribute`, `Static`, `GroupNames`, `AppRoles`.

### ComplianceSummary

<a id="schema-compliancesummaryservices"></a>

C# type `ComplianceSummaryServices`.

| Property | Type | Required | Description |
|---|---|---|---|
| `totalUsers` | integer | yes |  |
| `activeUsers` | integer | yes |  |
| `suspendedUsers` | integer | yes |  |
| `deprovisionedUsers` | integer | yes |  |
| `mfaEnrolledActiveUsers` | integer | yes |  |
| `mfaCoveragePercent` | number | yes |  |
| `passkeyUsers` | integer | yes |  |
| `privilegedUsers` | integer | yes |  |
| `inactiveUsers90Days` | integer | yes |  |
| `activeSessions` | integer | yes |  |
| `applications` | integer | yes |  |
| `appsRequiringMfa` | integer | yes |  |
| `pendingAccessRequests` | integer | yes |  |
| `openReviewCampaigns` | integer | yes |  |
| `openDataSubjectRequests` | integer | yes |  |
| `overdueDataSubjectRequests` | integer | yes |  |
| `failedWebhookDeliveries` | integer | yes |  |
| `failedLogins24h` | integer | yes |  |

### CreateOAuthClientInput

<a id="schema-createoauthclientinputcontracts"></a>

C# type `CreateOAuthClientInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `kind` | [ApplicationKind](#schema-applicationkinddomain) (enum) | yes |  |
| `redirectUris` | array of string | yes |  |
| `postLogoutRedirectUris` | array of string | yes |  |
| `allowRefreshTokens` | boolean | yes |  |
| `allowDeviceFlow` | boolean | yes |  |
| `authorizationScopes` | array of string, nullable | no |  |

### DecisionInput

<a id="schema-decisioninputcontracts"></a>

C# type `DecisionInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `approve` | boolean | yes |  |
| `comment` | string, nullable | no |  |

### DeliveryStatus

<a id="schema-deliverystatusdomain"></a>

C# type `DeliveryStatusDomain`.

Enumeration, serialised as a string: `Pending`, `Succeeded`, `Failed`.

### DeliveryView

<a id="schema-deliveryviewcontracts"></a>

C# type `DeliveryViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `status` | [DeliveryStatus](#schema-deliverystatusdomain) (enum) | yes |  |
| `attempts` | integer | yes |  |
| `nextAttemptAt` | string (date-time) | yes |  |
| `deliveredAt` | string (date-time), nullable | no |  |
| `lastStatusCode` | integer, nullable | no |  |
| `lastError` | string, nullable | no |  |
| `eventType` | string | yes |  |
| `sequence` | integer (int64) | yes |  |

### DsarDetailView

<a id="schema-dsardetailviewcontracts"></a>

C# type `DsarDetailViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `userId` | string (uuid), nullable | no |  |
| `subjectEmail` | string | yes |  |
| `type` | [DsarType](#schema-dsartypedomain) (enum) | yes |  |
| `status` | [DsarStatus](#schema-dsarstatusdomain) (enum) | yes |  |
| `details` | string, nullable | no |  |
| `channel` | string | yes |  |
| `receivedAt` | string (date-time) | yes |  |
| `dueAt` | string (date-time) | yes |  |
| `completedAt` | string (date-time), nullable | no |  |
| `handledBy` | string (uuid), nullable | no |  |
| `resolutionNotes` | string, nullable | no |  |
| `hasExport` | boolean | yes |  |
| `erasureInProgress` | boolean | yes |  |
| `subject` | [DsarSubjectView](#schema-dsarsubjectviewcontracts), nullable | no |  |

### DsarListItem

<a id="schema-dsarlistitemcontracts"></a>

C# type `DsarListItemContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `userId` | string (uuid), nullable | no |  |
| `subjectEmail` | string | yes |  |
| `type` | [DsarType](#schema-dsartypedomain) (enum) | yes |  |
| `status` | [DsarStatus](#schema-dsarstatusdomain) (enum) | yes |  |
| `channel` | string | yes |  |
| `receivedAt` | string (date-time) | yes |  |
| `dueAt` | string (date-time) | yes |  |
| `completedAt` | string (date-time), nullable | no |  |
| `overdue` | boolean | yes |  |
| `daysLeft` | integer | yes |  |

### DsarStatus

<a id="schema-dsarstatusdomain"></a>

C# type `DsarStatusDomain`.

Enumeration, serialised as a string: `Received`, `InProgress`, `Completed`, `Rejected`.

### DsarStatusResponse

<a id="schema-dsarstatusresponsecontracts"></a>

C# type `DsarStatusResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `status` | [DsarStatus](#schema-dsarstatusdomain) (enum) | yes |  |
| `completedAt` | string (date-time), nullable | no |  |

### DsarSubjectView

<a id="schema-dsarsubjectviewcontracts"></a>

C# type `DsarSubjectViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `userName` | string | yes |  |
| `displayName` | string | yes |  |
| `status` | [UserStatus](#schema-userstatusdomain) (enum) | yes |  |
| `pseudonymized` | boolean | yes |  |

### DsarType

<a id="schema-dsartypedomain"></a>

C# type `DsarTypeDomain`.

Enumeration, serialised as a string: `Access`, `Rectification`, `Erasure`, `Portability`.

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

### ExternalProviderKind

<a id="schema-externalproviderkinddomain"></a>

C# type `ExternalProviderKindDomain`.

Enumeration, serialised as a string: `Google`, `GitHub`, `Microsoft`, `Apple`, `Oidc`.

### GroupDetailView

<a id="schema-groupdetailviewcontracts"></a>

C# type `GroupDetailViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `description` | string, nullable | no |  |
| `source` | [IdentitySource](#schema-identitysourcedomain) (enum) | yes |  |
| `externalId` | string, nullable | no |  |
| `requestable` | boolean | yes |  |
| `ownerUserId` | string (uuid), nullable | no |  |
| `members` | array of [GroupMemberView](#schema-groupmemberviewcontracts) | yes |  |
| `roles` | array of [GroupRoleView](#schema-grouproleviewcontracts) | yes |  |

### GroupInput

<a id="schema-groupinputcontracts"></a>

C# type `GroupInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `description` | string, nullable | no |  |
| `requestable` | boolean | yes |  |
| `ownerUserId` | string (uuid), nullable | no |  |

### GroupListItem

<a id="schema-grouplistitemcontracts"></a>

C# type `GroupListItemContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `description` | string, nullable | no |  |
| `source` | [IdentitySource](#schema-identitysourcedomain) (enum) | yes |  |
| `requestable` | boolean | yes |  |
| `ownerUserId` | string (uuid), nullable | no |  |
| `members` | integer | yes |  |
| `createdAt` | string (date-time) | yes |  |

### GroupMemberView

<a id="schema-groupmemberviewcontracts"></a>

C# type `GroupMemberViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `userId` | string (uuid) | yes |  |
| `userName` | string | yes |  |
| `displayName` | string, nullable | no |  |
| `status` | [UserStatus](#schema-userstatusdomain) (enum) | yes |  |
| `source` | [AssignmentSource](#schema-assignmentsourcedomain) (enum) | yes |  |
| `addedAt` | string (date-time) | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |

### GroupMembershipView

<a id="schema-groupmembershipviewcontracts"></a>

C# type `GroupMembershipViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `groupId` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `source` | [AssignmentSource](#schema-assignmentsourcedomain) (enum) | yes |  |
| `addedAt` | string (date-time) | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |

### GroupRoleInput

<a id="schema-grouproleinputcontracts"></a>

C# type `GroupRoleInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `appRoleId` | string (uuid) | yes |  |

### GroupRoleView

<a id="schema-grouproleviewcontracts"></a>

C# type `GroupRoleViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `appRoleId` | string (uuid) | yes |  |
| `role` | string | yes |  |
| `application` | string | yes |  |
| `grantedAt` | string (date-time) | yes |  |

### IdentityProviderInput

<a id="schema-identityproviderinputcontracts"></a>

C# type `IdentityProviderInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `displayName` | string | yes |  |
| `entityId` | string | yes |  |
| `singleSignOnUrl` | string | yes |  |
| `singleSignOnBinding` | [SamlBindingType](#schema-samlbindingtype) (enum) | yes |  |
| `signingCertificates` | array of string | yes |  |
| `signAuthnRequests` | boolean | yes |  |
| `requireSignedAssertions` | boolean | yes |  |
| `requestedNameIdFormat` | [NameIdFormat](#schema-nameidformat) (enum) | yes |  |
| `attributeMap` | [SamlAttributeMap](#schema-samlattributemap), nullable | no |  |
| `autoProvision` | boolean | yes |  |
| `autoLinkByEmail` | boolean | yes |  |
| `defaultGroupId` | string (uuid), nullable | no |  |
| `showOnLoginPage` | boolean | yes |  |
| `enabled` | boolean | yes |  |
| `clockSkewSeconds` | integer | yes |  |

### IdentityProviderView

<a id="schema-identityproviderviewcontracts"></a>

C# type `IdentityProviderViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `settings` | [IdentityProviderInput](#schema-identityproviderinputcontracts) | yes |  |
| `certificates` | array of [CertificateView](#schema-certificateviewcontracts) | yes |  |
| `spEntityId` | string | yes |  |
| `acsUrl` | string | yes |  |
| `spMetadataUrl` | string | yes |  |
| `createdAt` | string (date-time) | yes |  |

### IdentitySource

<a id="schema-identitysourcedomain"></a>

C# type `IdentitySourceDomain`.

Enumeration, serialised as a string: `Local`, `Ldap`, `External`, `Scim`.

### IdpEndpointsView

<a id="schema-idpendpointsviewcontracts"></a>

C# type `IdpEndpointsViewContracts`.

What an administrator enters at the service provider: Nexid's IdP endpoints and signing certificates.

| Property | Type | Required | Description |
|---|---|---|---|
| `entityId` | string | yes |  |
| `metadataUrl` | string | yes |  |
| `singleSignOnUrl` | string | yes |  |
| `singleLogoutUrl` | string | yes |  |
| `spEntityId` | string | yes |  |
| `acsUrl` | string | yes |  |
| `signingCertificates` | array of [CertificateView](#schema-certificateviewcontracts) | yes |  |

### ItemDecisionInput

<a id="schema-itemdecisioninputcontracts"></a>

C# type `ItemDecisionInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `decision` | [ReviewDecision](#schema-reviewdecisiondomain) (enum) | yes |  |
| `comment` | string, nullable | no |  |

### KerberosUserMapping

<a id="schema-kerberosusermapping"></a>

Enumeration, serialised as a string: `PrincipalAsEmail`, `NameAsUserName`, `NameWithEmailDomain`.

### LdapApplicationInput

<a id="schema-ldapapplicationinputcontracts"></a>

C# type `LdapApplicationInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `organization` | string | yes |  |
| `releasedAttributes` | array of string | yes |  |
| `usersCanSearch` | boolean | yes |  |

### LdapApplicationView

<a id="schema-ldapapplicationviewcontracts"></a>

C# type `LdapApplicationViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `applicationId` | string (uuid) | yes |  |
| `settings` | [LdapApplicationInput](#schema-ldapapplicationinputcontracts) | yes |  |
| `serviceAccounts` | array of [ServiceAccountView](#schema-serviceaccountviewcontracts) | yes |  |
| `connection` | [LdapConnectionInfo](#schema-ldapconnectioninfocontracts) | yes |  |
| `availableAttributes` | array of string | yes |  |

### LdapAttributeMap

<a id="schema-ldapattributemap"></a>

| Property | Type | Required | Description |
|---|---|---|---|
| `uniqueId` | string | yes |  |
| `username` | string | yes |  |
| `email` | string | yes |  |
| `displayName` | string | yes |  |
| `givenName` | string | yes |  |
| `familyName` | string | yes |  |
| `department` | string | yes |  |
| `jobTitle` | string | yes |  |
| `memberOf` | string | yes |  |

### LdapConnectionInfo

<a id="schema-ldapconnectioninfocontracts"></a>

C# type `LdapConnectionInfoContracts`.

What to configure in the LDAP client application.

| Property | Type | Required | Description |
|---|---|---|---|
| `host` | string | yes |  |
| `ldapPort` | integer, nullable | no |  |
| `ldapsPort` | integer, nullable | no |  |
| `startTls` | boolean | yes |  |
| `tlsRequiredForBind` | boolean | yes |  |
| `baseDn` | string | yes |  |
| `usersDn` | string | yes |  |
| `groupsDn` | string | yes |  |
| `userDnTemplate` | string | yes |  |
| `userFilter` | string | yes |  |
| `groupFilter` | string | yes |  |
| `mfaHint` | string | yes |  |

### LdapConnectorInput

<a id="schema-ldapconnectorinputcontracts"></a>

C# type `LdapConnectorInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `host` | string | yes |  |
| `port` | integer | yes |  |
| `useSsl` | boolean | yes |  |
| `isActiveDirectory` | boolean | yes |  |
| `bindDn` | string | yes |  |
| `bindPassword` | string, nullable | no |  |
| `baseDn` | string | yes |  |
| `userFilter` | string | yes |  |
| `loginAttribute` | string | yes |  |
| `attributeMap` | [LdapAttributeMap](#schema-ldapattributemap) | yes |  |
| `jitProvisioning` | boolean | yes |  |
| `syncGroups` | boolean | yes |  |
| `deprovisionMissing` | boolean | yes |  |
| `syncIntervalMinutes` | integer | yes |  |
| `enabled` | boolean | yes |  |

### LdapConnectorView

<a id="schema-ldapconnectorviewcontracts"></a>

C# type `LdapConnectorViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `host` | string | yes |  |
| `port` | integer | yes |  |
| `useSsl` | boolean | yes |  |
| `isActiveDirectory` | boolean | yes |  |
| `bindDn` | string | yes |  |
| `baseDn` | string | yes |  |
| `userFilter` | string | yes |  |
| `loginAttribute` | string | yes |  |
| `attributeMap` | [LdapAttributeMap](#schema-ldapattributemap) | yes |  |
| `jitProvisioning` | boolean | yes |  |
| `syncGroups` | boolean | yes |  |
| `deprovisionMissing` | boolean | yes |  |
| `syncIntervalMinutes` | integer | yes |  |
| `enabled` | boolean | yes |  |
| `lastSyncAt` | string (date-time), nullable | no |  |
| `lastSyncSucceeded` | boolean, nullable | no |  |
| `lastSyncMessage` | string, nullable | no |  |
| `hasBindPassword` | boolean | yes |  |
| `users` | integer | yes |  |

### LdapTestResult

<a id="schema-ldaptestresultcontracts"></a>

C# type `LdapTestResultContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `ok` | boolean | yes |  |
| `message` | string | yes |  |
| `sample` | integer | yes |  |

### LicenseUsage

<a id="schema-licenseusageservices"></a>

C# type `LicenseUsageServices`.

| Property | Type | Required | Description |
|---|---|---|---|
| `plan` | [SubscriptionPlan](#schema-subscriptionplandomain) (enum) | yes |  |
| `activeIdentities` | integer | yes |  |
| `maxActiveIdentities` | integer, nullable | no |  |
| `childTenants` | integer | yes |  |
| `maxChildTenants` | integer, nullable | no |  |
| `limits` | [PlanLimits](#schema-planlimitsdomain) | yes |  |

### LocalizationPolicy

<a id="schema-localizationpolicydomain"></a>

C# type `LocalizationPolicyDomain`.

Languages a tenant offers on its sign-in pages, account console, admin console and e-mails. An empty `SupportedLocales` list offers every language Nexid ships (see `LocalesDomain`).

| Property | Type | Required | Description |
|---|---|---|---|
| `defaultLocale` | string | yes | Language used when neither the request, the user's profile nor the browser selects a supported one. |
| `supportedLocales` | array of string | yes | Locale codes offered to users (`en`, `de`, `pt-BR`…); empty = all. |

### LoginMethods

<a id="schema-loginmethodsdomain"></a>

C# type `LoginMethodsDomain`.

Enumeration, serialised as a string: `None`, `Password`, `Passkey`, `Social`, `Ldap`, `Federation`, `Kerberos`, `All`.

### MembersInput

<a id="schema-membersinputcontracts"></a>

C# type `MembersInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `userIds` | array of string (uuid) | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |

### MetadataImportInput

<a id="schema-metadataimportinputcontracts"></a>

C# type `MetadataImportInputContracts`.

Either inline metadata XML or an HTTPS URL to fetch it from.

| Property | Type | Required | Description |
|---|---|---|---|
| `xml` | string, nullable | no |  |
| `url` | string, nullable | no |  |

### MfaPolicyMode

<a id="schema-mfapolicymodedomain"></a>

C# type `MfaPolicyModeDomain`.

Enumeration, serialised as a string: `Optional`, `Required`, `RequiredForGroups`.

### NameIdFormat

<a id="schema-nameidformat"></a>

Enumeration, serialised as a string: `Unspecified`, `EmailAddress`, `Persistent`, `Transient`.

### NotesInput

<a id="schema-notesinputcontracts"></a>

C# type `NotesInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `notes` | string | yes |  |

### OAuthSettingsInput

<a id="schema-oauthsettingsinputcontracts"></a>

C# type `OAuthSettingsInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `redirectUris` | array of string | yes |  |
| `postLogoutRedirectUris` | array of string | yes |  |
| `allowRefreshTokens` | boolean | yes |  |
| `allowDeviceFlow` | boolean | yes |  |
| `authorizationScopes` | array of string, nullable | no | Scopes of the authorization services this client may request (`authz.check`, `authz.read`, `authz.admin`); tokens granted them carry the audience `nexid-authz`. Null or empty: none. |

### OAuthSettingsView

<a id="schema-oauthsettingsviewcontracts"></a>

C# type `OAuthSettingsViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `clientId` | string | yes |  |
| `kind` | [ApplicationKind](#schema-applicationkinddomain) (enum) | yes |  |
| `clientType` | string | yes |  |
| `redirectUris` | array of string | yes |  |
| `postLogoutRedirectUris` | array of string | yes |  |
| `allowRefreshTokens` | boolean | yes |  |
| `allowDeviceFlow` | boolean | yes |  |
| `authorizationScopes` | array of string, nullable | no |  |

### Paged

<a id="schema-pagedcontracts"></a>

C# type `PagedContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `items` | array of T | yes |  |
| `total` | integer | yes |  |
| `page` | integer | yes |  |
| `pageSize` | integer | yes |  |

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

### PlanLimits

<a id="schema-planlimitsdomain"></a>

C# type `PlanLimitsDomain`.

Commercial limits per plan. Free = 5 active identities; Pro = 1,000 + LDAP and federation; Enterprise = unlimited + SIEM webhooks. Child tenants (hierarchy) are counted separately.

| Property | Type | Required | Description |
|---|---|---|---|
| `maxActiveIdentities` | integer, nullable | no |  |
| `maxChildTenants` | integer, nullable | no |  |
| `ldapConnectors` | boolean | yes |  |
| `federationConnectors` | boolean | yes |  |
| `siemWebhooks` | boolean | yes |  |

### PolicyInput

<a id="schema-policyinputcontracts"></a>

C# type `PolicyInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `mfaPolicy` | [MfaPolicyMode](#schema-mfapolicymodedomain) (enum) | yes |  |
| `mfaGroupIds` | array of string (uuid) | yes |  |
| `allowedLoginMethods` | [LoginMethods](#schema-loginmethodsdomain) (enum) | yes |  |
| `requireAssignment` | boolean | yes |  |
| `ownerUserId` | string (uuid), nullable | no |  |
| `enabled` | boolean | yes |  |
| `logoUrl` | string, nullable | no |  |

### ProviderInput

<a id="schema-providerinputcontracts"></a>

C# type `ProviderInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `kind` | [ExternalProviderKind](#schema-externalproviderkinddomain) (enum) | yes |  |
| `displayName` | string | yes |  |
| `clientId` | string | yes |  |
| `clientSecret` | string, nullable | no |  |
| `scopes` | string, nullable | no |  |
| `authority` | string, nullable | no |  |
| `appleTeamId` | string, nullable | no |  |
| `appleKeyId` | string, nullable | no |  |
| `applePrivateKey` | string, nullable | no |  |
| `enabled` | boolean | yes |  |
| `autoProvision` | boolean | yes |  |
| `autoLinkByVerifiedEmail` | boolean | yes |  |
| `defaultGroupId` | string (uuid), nullable | no |  |

### ProviderView

<a id="schema-providerviewcontracts"></a>

C# type `ProviderViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `kind` | [ExternalProviderKind](#schema-externalproviderkinddomain) (enum) | yes |  |
| `displayName` | string | yes |  |
| `clientId` | string | yes |  |
| `scopes` | string, nullable | no |  |
| `authority` | string, nullable | no |  |
| `appleTeamId` | string, nullable | no |  |
| `appleKeyId` | string, nullable | no |  |
| `enabled` | boolean | yes |  |
| `autoProvision` | boolean | yes |  |
| `autoLinkByVerifiedEmail` | boolean | yes |  |
| `defaultGroupId` | string (uuid), nullable | no |  |
| `createdAt` | string (date-time) | yes |  |
| `hasSecret` | boolean | yes |  |
| `hasAppleKey` | boolean | yes |  |
| `linkedUsers` | integer | yes |  |

### RadiusClientInput

<a id="schema-radiusclientinputcontracts"></a>

C# type `RadiusClientInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `address` | string | yes |  |
| `sharedSecret` | string, nullable | no | On create: null generates one. On update: null keeps the current secret. |
| `requireMessageAuthenticator` | boolean | yes |  |
| `mfaMode` | [RadiusMfaMode](#schema-radiusmfamode) (enum) | yes |  |
| `sendRolesAsFilterId` | boolean | yes |  |
| `enabled` | boolean | yes |  |

### RadiusClientSaved

<a id="schema-radiusclientsavedcontracts"></a>

C# type `RadiusClientSavedContracts`.

`SharedSecret` is returned only when it was generated by Nexid.

| Property | Type | Required | Description |
|---|---|---|---|
| `client` | [RadiusClientView](#schema-radiusclientviewcontracts) | yes |  |
| `sharedSecret` | string, nullable | no |  |

### RadiusClientView

<a id="schema-radiusclientviewcontracts"></a>

C# type `RadiusClientViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `address` | string | yes |  |
| `requireMessageAuthenticator` | boolean | yes |  |
| `mfaMode` | [RadiusMfaMode](#schema-radiusmfamode) (enum) | yes |  |
| `sendRolesAsFilterId` | boolean | yes |  |
| `enabled` | boolean | yes |  |
| `createdAt` | string (date-time) | yes |  |

### RadiusMfaMode

<a id="schema-radiusmfamode"></a>

Enumeration, serialised as a string: `Challenge`, `AppendedCode`.

### RadiusServerInfo

<a id="schema-radiusserverinfocontracts"></a>

C# type `RadiusServerInfoContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `host` | string | yes |  |
| `authenticationPort` | integer | yes |  |
| `supportedMethods` | array of string | yes |  |
| `clients` | array of [RadiusClientView](#schema-radiusclientviewcontracts) | yes |  |

### RealmInput

<a id="schema-realminputcontracts"></a>

C# type `RealmInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `realm` | string | yes |  |
| `userMapping` | [KerberosUserMapping](#schema-kerberosusermapping) (enum) | yes |  |
| `emailDomain` | string, nullable | no |  |
| `enabled` | boolean | yes |  |

### RealmView

<a id="schema-realmviewcontracts"></a>

C# type `RealmViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `realm` | string | yes |  |
| `userMapping` | [KerberosUserMapping](#schema-kerberosusermapping) (enum) | yes |  |
| `emailDomain` | string, nullable | no |  |
| `enabled` | boolean | yes |  |
| `createdAt` | string (date-time) | yes |  |

### ReasonRequest

<a id="schema-reasonrequestcontracts"></a>

C# type `ReasonRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `reason` | string, nullable | no |  |

### RegisterDsarInput

<a id="schema-registerdsarinputcontracts"></a>

C# type `RegisterDsarInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `subjectEmail` | string | yes |  |
| `type` | [DsarType](#schema-dsartypedomain) (enum) | yes |  |
| `details` | string, nullable | no |  |

### RegistrationPolicy

<a id="schema-registrationpolicydomain"></a>

C# type `RegistrationPolicyDomain`.

| Property | Type | Required | Description |
|---|---|---|---|
| `selfRegistrationEnabled` | boolean | yes |  |
| `requireEmailConfirmation` | boolean | yes |  |
| `allowedEmailDomains` | array of string | yes |  |
| `privacyPolicyVersion` | string, nullable | no |  |

### RelyingPartyInput

<a id="schema-relyingpartyinputcontracts"></a>

C# type `RelyingPartyInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `realm` | string | yes |  |
| `replyUrls` | array of string | yes |  |
| `tokenType` | [WsFedTokenType](#schema-wsfedtokentype) (enum) | yes |  |
| `nameIdClaim` | string | yes |  |
| `tokenLifetimeMinutes` | integer | yes |  |

### RelyingPartyView

<a id="schema-relyingpartyviewcontracts"></a>

C# type `RelyingPartyViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `applicationId` | string (uuid) | yes |  |
| `settings` | [RelyingPartyInput](#schema-relyingpartyinputcontracts) | yes |  |
| `issuer` | string | yes |  |
| `passiveEndpoint` | string | yes |  |
| `metadataUrl` | string | yes |  |
| `signingCertificateThumbprints` | array of string | yes |  |

### ReviewCampaignStatus

<a id="schema-reviewcampaignstatusdomain"></a>

C# type `ReviewCampaignStatusDomain`.

Enumeration, serialised as a string: `Open`, `Closed`.

### ReviewDecision

<a id="schema-reviewdecisiondomain"></a>

C# type `ReviewDecisionDomain`.

Enumeration, serialised as a string: `Pending`, `Keep`, `Revoke`.

### RevokedCountResponse

<a id="schema-revokedcountresponsecontracts"></a>

C# type `RevokedCountResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `revoked` | integer | yes |  |

### SamlAttributeMap

<a id="schema-samlattributemap"></a>

Attribute names an upstream IdP uses for profile data; each entry lists alternatives, first match wins.

| Property | Type | Required | Description |
|---|---|---|---|
| `email` | array of string | yes |  |
| `givenName` | array of string | yes |  |
| `familyName` | array of string | yes |  |
| `displayName` | array of string | yes |  |

### SamlBindingType

<a id="schema-samlbindingtype"></a>

Enumeration, serialised as a string: `Redirect`, `Post`.

### ScimClientInput

<a id="schema-scimclientinputcontracts"></a>

C# type `ScimClientInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `expiresInDays` | integer, nullable | no |  |

### ScimClientView

<a id="schema-scimclientviewcontracts"></a>

C# type `ScimClientViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `tokenHint` | string | yes |  |
| `enabled` | boolean | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |
| `lastUsedAt` | string (date-time), nullable | no |  |
| `baseUrl` | string | yes |  |

### SecretResponse

<a id="schema-secretresponsecontracts"></a>

C# type `SecretResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `clientSecret` | string | yes |  |

### ServiceAccountCreated

<a id="schema-serviceaccountcreatedcontracts"></a>

C# type `ServiceAccountCreatedContracts`.

The secret is shown once.

| Property | Type | Required | Description |
|---|---|---|---|
| `account` | [ServiceAccountView](#schema-serviceaccountviewcontracts) | yes |  |
| `secret` | string | yes |  |

### ServiceAccountInput

<a id="schema-serviceaccountinputcontracts"></a>

C# type `ServiceAccountInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |

### ServiceAccountView

<a id="schema-serviceaccountviewcontracts"></a>

C# type `ServiceAccountViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `bindDn` | string | yes |  |
| `enabled` | boolean | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `lastUsedAt` | string (date-time), nullable | no |  |

### ServiceProviderInput

<a id="schema-serviceproviderinputcontracts"></a>

C# type `ServiceProviderInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `entityId` | string | yes |  |
| `assertionConsumerServices` | array of [AcsEndpoint](#schema-acsendpoint) | yes |  |
| `singleLogoutUrl` | string, nullable | no |  |
| `singleLogoutBinding` | [SamlBindingType](#schema-samlbindingtype) (enum) | yes |  |
| `signingCertificates` | array of string | yes |  |
| `encryptionCertificate` | string, nullable | no |  |
| `requireSignedRequests` | boolean | yes |  |
| `signResponse` | boolean | yes |  |
| `signAssertion` | boolean | yes |  |
| `encryptAssertion` | boolean | yes |  |
| `nameIdFormat` | [NameIdFormat](#schema-nameidformat) (enum) | yes |  |
| `nameIdClaim` | string, nullable | no |  |
| `attributeProfile` | [AttributeProfile](#schema-attributeprofile) (enum) | yes |  |
| `assertionLifetimeMinutes` | integer | yes |  |
| `allowIdpInitiated` | boolean | yes |  |
| `defaultRelayState` | string, nullable | no |  |

### ServiceProviderView

<a id="schema-serviceproviderviewcontracts"></a>

C# type `ServiceProviderViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `applicationId` | string (uuid) | yes |  |
| `settings` | [ServiceProviderInput](#schema-serviceproviderinputcontracts) | yes |  |
| `certificates` | array of [CertificateView](#schema-certificateviewcontracts) | yes |  |
| `identityProvider` | [IdpEndpointsView](#schema-idpendpointsviewcontracts) | yes |  |

### SessionPolicy

<a id="schema-sessionpolicydomain"></a>

C# type `SessionPolicyDomain`.

| Property | Type | Required | Description |
|---|---|---|---|
| `idleTimeoutMinutes` | integer | yes |  |
| `absoluteLifetimeHours` | integer | yes |  |
| `rememberMeDays` | integer | yes |  |
| `maxSessionsPerUser` | integer | yes |  |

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

### SigningSecretResponse

<a id="schema-signingsecretresponsecontracts"></a>

C# type `SigningSecretResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `signingSecret` | string | yes |  |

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

### TenantNameInput

<a id="schema-tenantnameinputcontracts"></a>

C# type `TenantNameInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |

### TenantParentView

<a id="schema-tenantparentviewcontracts"></a>

C# type `TenantParentViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `slug` | string | yes |  |
| `name` | string | yes |  |

### TenantStatus

<a id="schema-tenantstatusdomain"></a>

C# type `TenantStatusDomain`.

Enumeration, serialised as a string: `Active`, `Suspended`.

### TenantView

<a id="schema-tenantviewcontracts"></a>

C# type `TenantViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `slug` | string | yes |  |
| `name` | string | yes |  |
| `plan` | [SubscriptionPlan](#schema-subscriptionplandomain) (enum) | yes |  |
| `status` | [TenantStatus](#schema-tenantstatusdomain) (enum) | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `parent` | [TenantParentView](#schema-tenantparentviewcontracts), nullable | no |  |
| `branding` | [TenantBranding](#schema-tenantbrandingdomain) | yes |  |
| `passwordPolicy` | [PasswordPolicy](#schema-passwordpolicydomain) | yes |  |
| `sessionPolicy` | [SessionPolicy](#schema-sessionpolicydomain) | yes |  |
| `registration` | [RegistrationPolicy](#schema-registrationpolicydomain) | yes |  |
| `license` | [LicenseUsage](#schema-licenseusageservices) | yes |  |
| `localization` | [LocalizationPolicy](#schema-localizationpolicydomain) | yes |  |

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

### UserDetailView

<a id="schema-userdetailviewcontracts"></a>

C# type `UserDetailViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `profile` | [UserDto](#schema-userdtocontracts) | yes |  |
| `statusChangedAt` | string (date-time), nullable | no |  |
| `termsAcceptedAt` | string (date-time), nullable | no |  |
| `privacyPolicyVersion` | string, nullable | no |  |
| `manager` | [UserBriefDto](#schema-userbriefdtocontracts), nullable | no |  |
| `groups` | array of [GroupMembershipView](#schema-groupmembershipviewcontracts) | yes |  |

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

### UserListItem

<a id="schema-userlistitemcontracts"></a>

C# type `UserListItemContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `userName` | string | yes |  |
| `email` | string, nullable | no |  |
| `displayName` | string, nullable | no |  |
| `department` | string, nullable | no |  |
| `status` | [UserStatus](#schema-userstatusdomain) (enum) | yes |  |
| `source` | [IdentitySource](#schema-identitysourcedomain) (enum) | yes |  |
| `adminRole` | [AdminRole](#schema-adminroledomain) (enum) | yes |  |
| `lastLoginAt` | string (date-time), nullable | no |  |
| `createdAt` | string (date-time) | yes |  |

### UserStatus

<a id="schema-userstatusdomain"></a>

C# type `UserStatusDomain`.

Enumeration, serialised as a string: `Active`, `Suspended`, `Deprovisioned`, `PendingVerification`.

### WebhookFormat

<a id="schema-webhookformatdomain"></a>

C# type `WebhookFormatDomain`.

Enumeration, serialised as a string: `Json`, `Cef`.

### WebhookInput

<a id="schema-webhookinputcontracts"></a>

C# type `WebhookInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `url` | string | yes |  |
| `format` | [WebhookFormat](#schema-webhookformatdomain) (enum) | yes |  |
| `eventPrefixes` | array of string | yes |  |
| `enabled` | boolean | yes |  |

### WebhookListItem

<a id="schema-webhooklistitemcontracts"></a>

C# type `WebhookListItemContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `url` | string | yes |  |
| `format` | [WebhookFormat](#schema-webhookformatdomain) (enum) | yes |  |
| `eventPrefixes` | array of string | yes |  |
| `enabled` | boolean | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `pending` | integer | yes |  |
| `failed` | integer | yes |  |
| `lastDelivered` | string (date-time), nullable | no |  |

### WsFedTokenType

<a id="schema-wsfedtokentype"></a>

Enumeration, serialised as a string: `Saml11`, `Saml20`.
