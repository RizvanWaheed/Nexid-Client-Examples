---
title: Protocol endpoints
summary: OpenID Connect, OAuth 2.0, SAML 2.0, WS-Federation and SCIM 2.0 endpoints.
kind: reference
---

# Protocol endpoints

These endpoints implement the standards. Their behaviour is defined by the specifications; this page lists the routes Nexid exposes.
`{tenant}` is the tenant slug. For OIDC and OAuth the tenant is resolved from the `client_id`.
See the [Securing Applications and Services Guide](../books/securing-apps.md) for how to use them.

The discovery document (`GET /.well-known/openid-configuration`) and the signing keys (`GET /.well-known/jwks`) are served
by the OpenID Connect service itself and are not listed below. None of these endpoints sends CORS headers: browser
applications on another origin reach the back-channel endpoints through a same-origin proxy (see
[Single-page apps](../books/securing-apps.md#openid-connect)).

> [!NOTE]
> This reference is generated from the source by `docs/tools/gen_reference.py`. It lists 39 endpoints.

## Overview

| Resource | Methods | Endpoints |
|---|---|---|
| [OpenID Connect and OAuth 2.0](#resource-connect) | GET, POST | 12 |
| [SAML 2.0](#resource-saml) | GET, POST | 9 |
| [SCIM 2.0](#resource-scim) | DELETE, GET, PATCH, POST, PUT | 15 |
| [WS-Federation](#resource-wsfed) | GET, POST | 3 |

## OpenID Connect and OAuth 2.0

<a id="resource-connect"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/connect/authorize`](#GET--connect-authorize) | Authorization endpoint |
| `POST` | [`/connect/authorize`](#POST--connect-authorize) | Authorization endpoint (form post) |
| `POST` | [`/connect/device`](#POST--connect-device) | Device authorization endpoint |
| `GET` | [`/connect/endsession`](#GET--connect-endsession) | End-session (logout) endpoint |
| `POST` | [`/connect/endsession`](#POST--connect-endsession) | End-session (logout) endpoint (form post) |
| `POST` | [`/connect/introspect`](#POST--connect-introspect) | Token introspection |
| `POST` | [`/connect/revoke`](#POST--connect-revoke) | Token revocation |
| `POST` | [`/connect/token`](#POST--connect-token) | Token endpoint |
| `GET` | [`/connect/userinfo`](#GET--connect-userinfo) | UserInfo endpoint |
| `POST` | [`/connect/userinfo`](#POST--connect-userinfo) | UserInfo endpoint (form post) |
| `GET` | [`/connect/verify`](#GET--connect-verify) | Device verification page |
| `POST` | [`/connect/verify`](#POST--connect-verify) | Approve or deny a device code |

### Authorization endpoint

<a id="GET--connect-authorize"></a>

```http
GET /connect/authorize
```

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `oidc` |

**Response** `200`

### Authorization endpoint (form post)

<a id="POST--connect-authorize"></a>

```http
POST /connect/authorize
```

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `oidc` |

**Response** `200`

### Device authorization endpoint

<a id="POST--connect-device"></a>

```http
POST /connect/device
```

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `oidc, oauth` |

**Response** `200`

### End-session (logout) endpoint

<a id="GET--connect-endsession"></a>

```http
GET /connect/endsession
```

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `oidc` |

**Response** `200`

### End-session (logout) endpoint (form post)

<a id="POST--connect-endsession"></a>

```http
POST /connect/endsession
```

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `oidc` |

**Response** `200`

### Token introspection

<a id="POST--connect-introspect"></a>

```http
POST /connect/introspect
```

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `oidc, oauth` |

**Response** `200`

### Token revocation

<a id="POST--connect-revoke"></a>

```http
POST /connect/revoke
```

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `oidc, oauth` |

**Response** `200`

### Token endpoint

<a id="POST--connect-token"></a>

```http
POST /connect/token
```

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `oauth` |

**Response** `200`

### UserInfo endpoint

<a id="GET--connect-userinfo"></a>

```http
GET /connect/userinfo
```

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `oidc` |

**Response** `200`

### UserInfo endpoint (form post)

<a id="POST--connect-userinfo"></a>

```http
POST /connect/userinfo
```

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `oidc` |

**Response** `200`

### Device verification page

<a id="GET--connect-verify"></a>

```http
GET /connect/verify
```

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `oauth` |

**Response** `200`

### Approve or deny a device code

<a id="POST--connect-verify"></a>

```http
POST /connect/verify
```

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `oauth` |

**Response** `200`

## SAML 2.0

<a id="resource-saml"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/saml/{tenant}/metadata`](#GET--saml-tenant-metadata) | IdP metadata |
| `GET` | [`/saml/{tenant}/slo`](#GET--saml-tenant-slo) | Single logout (HTTP-Redirect) |
| `POST` | [`/saml/{tenant}/slo`](#POST--saml-tenant-slo) | Single logout (HTTP-POST) |
| `GET` | [`/saml/{tenant}/slo/start`](#GET--saml-tenant-slo-start) | Start IdP-initiated logout |
| `POST` | [`/saml/{tenant}/sp/acs`](#POST--saml-tenant-sp-acs) | Assertion consumer service |
| `GET` | [`/saml/{tenant}/sp/metadata`](#GET--saml-tenant-sp-metadata) | SP metadata (Nexid as service provider) |
| `GET` | [`/saml/{tenant}/sso`](#GET--saml-tenant-sso) | Single sign-on (HTTP-Redirect) |
| `POST` | [`/saml/{tenant}/sso`](#POST--saml-tenant-sso) | Single sign-on (HTTP-POST) |
| `GET` | [`/saml/{tenant}/sso/init/{appId}`](#GET--saml-tenant-sso-init-appid) | IdP-initiated single sign-on |

### IdP metadata

<a id="GET--saml-tenant-metadata"></a>

```http
GET /saml/{tenant}/metadata
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`

### Single logout (HTTP-Redirect)

<a id="GET--saml-tenant-slo"></a>

```http
GET /saml/{tenant}/slo
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`: [LogoutOutcome](#schema-logoutoutcomecontracts)

### Single logout (HTTP-POST)

<a id="POST--saml-tenant-slo"></a>

```http
POST /saml/{tenant}/slo
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`: [LogoutOutcome](#schema-logoutoutcomecontracts)

### Start IdP-initiated logout

<a id="GET--saml-tenant-slo-start"></a>

```http
GET /saml/{tenant}/slo/start
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |
| `returnUrl` | query | string, nullable | no |

**Response** `200`: [LogoutOutcome](#schema-logoutoutcomecontracts)

### Assertion consumer service

<a id="POST--saml-tenant-sp-acs"></a>

```http
POST /saml/{tenant}/sp/acs
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`: [FederationOutcome](#schema-federationoutcomecontracts)

### SP metadata (Nexid as service provider)

<a id="GET--saml-tenant-sp-metadata"></a>

```http
GET /saml/{tenant}/sp/metadata
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`

### Single sign-on (HTTP-Redirect)

<a id="GET--saml-tenant-sso"></a>

```http
GET /saml/{tenant}/sso
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |
| `resume` | query | string, nullable | no |

**Response** `200`: [SsoOutcome](#schema-ssooutcomecontracts)

### Single sign-on (HTTP-POST)

<a id="POST--saml-tenant-sso"></a>

```http
POST /saml/{tenant}/sso
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |
| `resume` | query | string, nullable | no |

**Response** `200`: [SsoOutcome](#schema-ssooutcomecontracts)

### IdP-initiated single sign-on

<a id="GET--saml-tenant-sso-init-appid"></a>

```http
GET /saml/{tenant}/sso/init/{appId}
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |
| `appId` | path | string (uuid) | yes |
| `relayState` | query | string, nullable | no |

**Response** `200`: [SsoOutcome](#schema-ssooutcomecontracts)

## SCIM 2.0

<a id="resource-scim"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/scim/v2/{tenant}/Groups`](#GET--scim-v2-tenant-groups) | List or filter groups |
| `POST` | [`/scim/v2/{tenant}/Groups`](#POST--scim-v2-tenant-groups) | Create group |
| `GET` | [`/scim/v2/{tenant}/Groups/{id}`](#GET--scim-v2-tenant-groups-id) | Get group |
| `PUT` | [`/scim/v2/{tenant}/Groups/{id}`](#PUT--scim-v2-tenant-groups-id) | Replace group |
| `PATCH` | [`/scim/v2/{tenant}/Groups/{id}`](#PATCH--scim-v2-tenant-groups-id) | Patch group |
| `DELETE` | [`/scim/v2/{tenant}/Groups/{id}`](#DELETE--scim-v2-tenant-groups-id) | Delete group |
| `GET` | [`/scim/v2/{tenant}/ResourceTypes`](#GET--scim-v2-tenant-resourcetypes) | Resource types |
| `GET` | [`/scim/v2/{tenant}/Schemas`](#GET--scim-v2-tenant-schemas) | Schemas |
| `GET` | [`/scim/v2/{tenant}/ServiceProviderConfig`](#GET--scim-v2-tenant-serviceproviderconfig) | Service provider configuration |
| `GET` | [`/scim/v2/{tenant}/Users`](#GET--scim-v2-tenant-users) | List or filter users |
| `POST` | [`/scim/v2/{tenant}/Users`](#POST--scim-v2-tenant-users) | Create user |
| `GET` | [`/scim/v2/{tenant}/Users/{id}`](#GET--scim-v2-tenant-users-id) | Get user |
| `PUT` | [`/scim/v2/{tenant}/Users/{id}`](#PUT--scim-v2-tenant-users-id) | Replace user |
| `PATCH` | [`/scim/v2/{tenant}/Users/{id}`](#PATCH--scim-v2-tenant-users-id) | Patch user |
| `DELETE` | [`/scim/v2/{tenant}/Users/{id}`](#DELETE--scim-v2-tenant-users-id) | Delete user |

### List or filter groups

<a id="GET--scim-v2-tenant-groups"></a>

```http
GET /scim/v2/{tenant}/Groups
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |
| `filter` | query | string, nullable | no |
| `startIndex` | query | integer, nullable | no |
| `count` | query | integer, nullable | no |
| `excludedAttributes` | query | string, nullable | no |

**Response** `200`: object

### Create group

<a id="POST--scim-v2-tenant-groups"></a>

```http
POST /scim/v2/{tenant}/Groups
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`: [ProvisionedGroup](#schema-provisionedgroupcontracts)

### Get group

<a id="GET--scim-v2-tenant-groups-id"></a>

```http
GET /scim/v2/{tenant}/Groups/{id}
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string | yes |
| `tenant` | path | string | yes |
| `excludedAttributes` | query | string, nullable | no |

**Response** `200`: [ProvisionedGroup](#schema-provisionedgroupcontracts)

### Replace group

<a id="PUT--scim-v2-tenant-groups-id"></a>

```http
PUT /scim/v2/{tenant}/Groups/{id}
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string | yes |
| `tenant` | path | string | yes |

**Response** `200`: [ProvisionedGroup](#schema-provisionedgroupcontracts)

### Patch group

<a id="PATCH--scim-v2-tenant-groups-id"></a>

```http
PATCH /scim/v2/{tenant}/Groups/{id}
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string | yes |
| `tenant` | path | string | yes |

**Response** `200`: [ProvisionedGroup](#schema-provisionedgroupcontracts)

### Delete group

<a id="DELETE--scim-v2-tenant-groups-id"></a>

```http
DELETE /scim/v2/{tenant}/Groups/{id}
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string | yes |
| `tenant` | path | string | yes |

**Response** `200`

### Resource types

<a id="GET--scim-v2-tenant-resourcetypes"></a>

```http
GET /scim/v2/{tenant}/ResourceTypes
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`: object

### Schemas

<a id="GET--scim-v2-tenant-schemas"></a>

```http
GET /scim/v2/{tenant}/Schemas
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`: object

### Service provider configuration

<a id="GET--scim-v2-tenant-serviceproviderconfig"></a>

```http
GET /scim/v2/{tenant}/ServiceProviderConfig
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`: object

### List or filter users

<a id="GET--scim-v2-tenant-users"></a>

```http
GET /scim/v2/{tenant}/Users
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |
| `filter` | query | string, nullable | no |
| `startIndex` | query | integer, nullable | no |
| `count` | query | integer, nullable | no |

**Response** `200`: object

### Create user

<a id="POST--scim-v2-tenant-users"></a>

```http
POST /scim/v2/{tenant}/Users
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`: [ProvisionedUser](#schema-provisionedusercontracts)

### Get user

<a id="GET--scim-v2-tenant-users-id"></a>

```http
GET /scim/v2/{tenant}/Users/{id}
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string | yes |
| `tenant` | path | string | yes |

**Response** `200`: [ProvisionedUser](#schema-provisionedusercontracts)

### Replace user

<a id="PUT--scim-v2-tenant-users-id"></a>

```http
PUT /scim/v2/{tenant}/Users/{id}
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string | yes |
| `tenant` | path | string | yes |

**Response** `200`: [ProvisionedUser](#schema-provisionedusercontracts)

### Patch user

<a id="PATCH--scim-v2-tenant-users-id"></a>

```http
PATCH /scim/v2/{tenant}/Users/{id}
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string | yes |
| `tenant` | path | string | yes |

**Response** `200`: [ProvisionedUser](#schema-provisionedusercontracts)

### Delete user

<a id="DELETE--scim-v2-tenant-users-id"></a>

```http
DELETE /scim/v2/{tenant}/Users/{id}
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `scim` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string | yes |
| `tenant` | path | string | yes |

**Response** `200`

## WS-Federation

<a id="resource-wsfed"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/wsfed/{tenant}`](#GET--wsfed-tenant) | Passive sign-in / sign-out |
| `POST` | [`/wsfed/{tenant}`](#POST--wsfed-tenant) | Passive sign-in / sign-out (form post) |
| `GET` | [`/wsfed/{tenant}/FederationMetadata/2007-06/FederationMetadata.xml`](#GET--wsfed-tenant-federationmetadata-2007-06-federationmetadata-xml) | Federation metadata |

### Passive sign-in / sign-out

<a id="GET--wsfed-tenant"></a>

```http
GET /wsfed/{tenant}
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `wsfed` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`: [WsFedOutcome](#schema-wsfedoutcomecontracts)

### Passive sign-in / sign-out (form post)

<a id="POST--wsfed-tenant"></a>

```http
POST /wsfed/{tenant}
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `wsfed` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`: [WsFedOutcome](#schema-wsfedoutcomecontracts)

### Federation metadata

<a id="GET--wsfed-tenant-federationmetadata-2007-06-federationmetadata-xml"></a>

```http
GET /wsfed/{tenant}/FederationMetadata/2007-06/FederationMetadata.xml
```

|  |  |
|---|---|
| Authorization | protocol-specific |
| Service | `wsfed` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `tenant` | path | string | yes |

**Response** `200`

## Schemas

### FederationOutcome

<a id="schema-federationoutcomecontracts"></a>

C# type `FederationOutcomeContracts`.

Successful upstream sign-in (first-factor assertion for the Session service) or an error code for the login page.

| Property | Type | Required | Description |
|---|---|---|---|
| `assertion` | string, nullable | no |  |
| `error` | string, nullable | no |  |

### LogoutOutcome

<a id="schema-logoutoutcomecontracts"></a>

C# type `LogoutOutcomeContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `outbound` | [SamlOutbound](#schema-samloutboundcontracts), nullable | no |  |
| `error` | string, nullable | no |  |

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

### SamlOutbound

<a id="schema-samloutboundcontracts"></a>

C# type `SamlOutboundContracts`.

An outbound message: a redirect URL, or an auto-posted form to `Url`.

| Property | Type | Required | Description |
|---|---|---|---|
| `isPost` | boolean | yes |  |
| `url` | string | yes |  |
| `fields` | map of string | yes |  |

### SsoOutcome

<a id="schema-ssooutcomecontracts"></a>

C# type `SsoOutcomeContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `kind` | [SsoOutcomeKind](#schema-ssooutcomekindcontracts) (enum) | yes |  |
| `outbound` | [SamlOutbound](#schema-samloutboundcontracts), nullable | no |  |
| `applicationId` | string (uuid), nullable | no |  |
| `error` | string, nullable | no |  |

### SsoOutcomeKind

<a id="schema-ssooutcomekindcontracts"></a>

C# type `SsoOutcomeKindContracts`.

Enumeration, serialised as a string: `Respond`, `Login`, `ForcedLogin`, `Mfa`, `Error`.

### WsFedOutcome

<a id="schema-wsfedoutcomecontracts"></a>

C# type `WsFedOutcomeContracts`.

`Fields` are posted to `ReplyUrl` (wa, wresult, wctx).

| Property | Type | Required | Description |
|---|---|---|---|
| `kind` | [WsFedOutcomeKind](#schema-wsfedoutcomekindcontracts) (enum) | yes |  |
| `replyUrl` | string, nullable | no |  |
| `fields` | map of string, nullable | no |  |
| `applicationId` | string (uuid), nullable | no |  |
| `error` | string, nullable | no |  |

### WsFedOutcomeKind

<a id="schema-wsfedoutcomekindcontracts"></a>

C# type `WsFedOutcomeKindContracts`.

Enumeration, serialised as a string: `Respond`, `Login`, `ForcedLogin`, `Mfa`, `Error`.
