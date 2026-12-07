---
title: Authorization REST API
summary: AuthZEN decisions, access profile, entitlements and the RBAC, Groups, ABAC and ReBAC management APIs.
kind: reference
---

# Authorization REST API

The authorization services (`src/Services/Authz.*`) are reached through the gateway at the same origin as Nexid. They accept Nexid access
tokens with the audience `nexid-authz` (granted with the scopes `authz.check`, `authz.read`, `authz.admin`); the tenant is the token's
`tenant_id`. See the [Authorization Guide](../books/authorization.md).

**Conventions** JSON bodies use camelCase; enumerations are snake_case strings. Writes return `{ "revision": n }`, a consistency token
for later reads (`consistency: { "mode": "at_least_as_fresh", "atLeastRevision": n }`). Errors are RFC 9457 problem details with a
`code` (`validation`, `not_found`, `conflict`, `version_conflict`, `precondition_failed`, `model_disabled`, `unavailable`, …). The management
and check APIs of a model the tenant has not enabled answer `403 model_disabled`.

> [!NOTE]
> This reference is generated from the source by `docs/tools/gen_reference.py`. It lists 105 endpoints.

## Overview

| Resource | Service | Methods | Endpoints |
|---|---|---|---|
| [AuthZEN access evaluation](#authz-access) | `authz-decision` | POST | 2 |
| [Metadata](#authz-metadata) | `authz-decision` | GET | 1 |
| [Access-control profile](#authz-profile) | `authz-decision` | GET, PUT | 2 |
| [Entitlements](#authz-entitlements) | `authz-decision` | GET | 2 |
| [Decision point: bindings, settings, decision log, explain](#authz-decision) | `authz-decision` | DELETE, GET, POST, PUT | 13 |
| [RBAC — roles, assignments, separation of duty](#authz-rbac) | `authz-rbac` | DELETE, GET, POST, PUT | 16 |
| [Groups — groups, members, grants, sync](#authz-groups) | `authz-groups` | DELETE, GET, POST, PUT | 17 |
| [ABAC — policies, settings, attributes](#authz-abac) | `authz-abac` | DELETE, GET, POST, PUT | 19 |
| [ReBAC — schema, relationships, check, expand, lookup](#authz-rebac) | `authz-rebac` | GET, POST, PUT | 16 |
| [Internal (service-to-service)](#authz-internal) | several | GET, POST, PUT | 17 |

## AuthZEN access evaluation

<a id="authz-access"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/access/v1/evaluation`](#POST--access-v1-evaluation) | Access evaluation. |
| `POST` | [`/access/v1/evaluations`](#POST--access-v1-evaluations) | Access evaluations (batch). |

### Access evaluation

<a id="POST--access-v1-evaluation"></a>

```http
POST /access/v1/evaluation
```

Access evaluation.

|  |  |
|---|---|
| Authorization | `authz.check` (or `authz.admin`) |
| Service | `authz-decision` |

**Request body** `application/json`: [EvaluationRequest](#schema-evaluationrequestcontracts)

**Response** `200`: [EvaluationResponse](#schema-evaluationresponsecontracts)

### Access evaluations (batch)

<a id="POST--access-v1-evaluations"></a>

```http
POST /access/v1/evaluations
```

Access evaluations (batch).

|  |  |
|---|---|
| Authorization | `authz.check` (or `authz.admin`) |
| Service | `authz-decision` |

**Request body** `application/json`: [EvaluationsRequest](#schema-evaluationsrequestcontracts)

**Response** `200`: [EvaluationsResponse](#schema-evaluationsresponsecontracts)

## Metadata

<a id="authz-metadata"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/.well-known/authzen-configuration`](#GET--well-known-authzen-configuration) | PDP metadata (anonymous, not tenant-specific). |

### PDP metadata (anonymous, not tenant-specific)

<a id="GET--well-known-authzen-configuration"></a>

```http
GET /.well-known/authzen-configuration
```

PDP metadata (anonymous, not tenant-specific).

|  |  |
|---|---|
| Authorization | anonymous |
| Service | `authz-decision` |

**Response** `200`: [AuthZenConfiguration](#schema-authzenconfigurationcontracts)

## Access-control profile

<a id="authz-profile"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/v1/decision/profile`](#GET--v1-decision-profile) | The tenant's access-control profile. |
| `PUT` | [`/v1/decision/profile`](#PUT--v1-decision-profile) | Enabled models and entitlement delivery (api, token, cache). |

### The tenant's access-control profile

<a id="GET--v1-decision-profile"></a>

```http
GET /v1/decision/profile
```

The tenant's access-control profile.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-decision` |

**Response** `200`: [AccessProfileView](#schema-accessprofileviewcontracts)

### Enabled models and entitlement delivery (api, token, cache)

<a id="PUT--v1-decision-profile"></a>

```http
PUT /v1/decision/profile
```

Enabled models and entitlement delivery (api, token, cache).

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-decision` |

**Request body** `application/json`: [AccessProfileInput](#schema-accessprofileinputcontracts)

**Response** `200`

## Entitlements

<a id="authz-entitlements"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/v1/decision/entitlements/me`](#GET--v1-decision-entitlements-me) | The caller's entitlements. |
| `GET` | [`/v1/decision/entitlements/{subject}`](#GET--v1-decision-entitlements-subject) | A subject's roles, groups, permissions and attributes. |

### The caller's entitlements

<a id="GET--v1-decision-entitlements-me"></a>

```http
GET /v1/decision/entitlements/me
```

The caller's entitlements.

|  |  |
|---|---|
| Authorization | any token of the tenant (audience `nexid-authz`) |
| Service | `authz-decision` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `consistency` | query | string, nullable | no |

**Response** `200`: [EntitlementsView](#schema-entitlementsviewcontracts)

### A subject's roles, groups, permissions and attributes

<a id="GET--v1-decision-entitlements-subject"></a>

```http
GET /v1/decision/entitlements/{subject}
```

A subject's roles, groups, permissions and attributes.

|  |  |
|---|---|
| Authorization | `authz.check` (or `authz.admin`) |
| Service | `authz-decision` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `subject` | path | string | yes |
| `consistency` | query | string, nullable | no |

**Response** `200`: [EntitlementsView](#schema-entitlementsviewcontracts)

## Decision point: bindings, settings, decision log, explain

<a id="authz-decision"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/v1/decision/bindings`](#GET--v1-decision-bindings) | All bindings. |
| `POST` | [`/v1/decision/bindings`](#POST--v1-decision-bindings) | Bind engines to a resource type or action. |
| `GET` | [`/v1/decision/bindings/resolve`](#GET--v1-decision-bindings-resolve) | The binding a request would use. |
| `DELETE` | [`/v1/decision/bindings/{id}`](#DELETE--v1-decision-bindings-id) | Delete a binding. |
| `GET` | [`/v1/decision/bindings/{id}`](#GET--v1-decision-bindings-id) | One binding. |
| `PUT` | [`/v1/decision/bindings/{id}`](#PUT--v1-decision-bindings-id) | Replace a binding. |
| `GET` | [`/v1/decision/changes`](#GET--v1-decision-changes) | Configuration changes after a revision. |
| `GET` | [`/v1/decision/decisions`](#GET--v1-decision-decisions) | Decision log, newest first. |
| `GET` | [`/v1/decision/decisions/{id}`](#GET--v1-decision-decisions-id) | One logged decision. |
| `POST` | [`/v1/decision/explain`](#POST--v1-decision-explain) | Explain a decision engine by engine. |
| `GET` | [`/v1/decision/revision`](#GET--v1-decision-revision) | Current revision. |
| `GET` | [`/v1/decision/settings`](#GET--v1-decision-settings) | Decision settings. |
| `PUT` | [`/v1/decision/settings`](#PUT--v1-decision-settings) | Default engines, algorithm, log and cache. |

### All bindings

<a id="GET--v1-decision-bindings"></a>

```http
GET /v1/decision/bindings
```

All bindings.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-decision` |

**Response** `200`: array of [BindingView](#schema-bindingviewcontracts)

### Bind engines to a resource type or action

<a id="POST--v1-decision-bindings"></a>

```http
POST /v1/decision/bindings
```

Bind engines to a resource type or action.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-decision` |

**Request body** `application/json`: [BindingInput](#schema-bindinginputcontracts)

**Response** `200`

### The binding a request would use

<a id="GET--v1-decision-bindings-resolve"></a>

```http
GET /v1/decision/bindings/resolve
```

The binding a request would use.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-decision` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `resourceType` | query | string | yes |
| `action` | query | string | yes |

**Response** `200`: [ResolvedBindingView](#schema-resolvedbindingviewcontracts)

### Delete a binding

<a id="DELETE--v1-decision-bindings-id"></a>

```http
DELETE /v1/decision/bindings/{id}
```

Delete a binding.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-decision` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`

### One binding

<a id="GET--v1-decision-bindings-id"></a>

```http
GET /v1/decision/bindings/{id}
```

One binding.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-decision` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [BindingView](#schema-bindingviewcontracts), nullable

### Replace a binding

<a id="PUT--v1-decision-bindings-id"></a>

```http
PUT /v1/decision/bindings/{id}
```

Replace a binding.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-decision` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Request body** `application/json`: [BindingInput](#schema-bindinginputcontracts)

**Response** `200`

### Configuration changes after a revision

<a id="GET--v1-decision-changes"></a>

```http
GET /v1/decision/changes
```

Configuration changes after a revision.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-decision` |

**Response** `200`: [Page](#schema-pagecontracts) of [ChangeView](#schema-changeviewpersistence)

### Decision log, newest first

<a id="GET--v1-decision-decisions"></a>

```http
GET /v1/decision/decisions
```

Decision log, newest first.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-decision` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `subject` | query | string, nullable | no |
| `resource` | query | string, nullable | no |
| `action` | query | string, nullable | no |
| `allowed` | query | boolean, nullable | no |
| `from` | query | string (date-time), nullable | no |
| `to` | query | string (date-time), nullable | no |
| `cursor` | query | string, nullable | no |
| `limit` | query | integer, nullable | no |

**Response** `200`: [Page](#schema-pagecontracts) of [DecisionRecordView](#schema-decisionrecordviewcontracts)

### One logged decision

<a id="GET--v1-decision-decisions-id"></a>

```http
GET /v1/decision/decisions/{id}
```

One logged decision.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-decision` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`: [DecisionRecordView](#schema-decisionrecordviewcontracts), nullable

### Explain a decision engine by engine

<a id="POST--v1-decision-explain"></a>

```http
POST /v1/decision/explain
```

Explain a decision engine by engine.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-decision` |

**Request body** `application/json`: [EvaluationRequest](#schema-evaluationrequestcontracts)

**Response** `200`: [ExplainResponse](#schema-explainresponsecontracts)

### Current revision

<a id="GET--v1-decision-revision"></a>

```http
GET /v1/decision/revision
```

Current revision.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-decision` |

**Response** `200`: [WriteResult](#schema-writeresultcontracts)

### Decision settings

<a id="GET--v1-decision-settings"></a>

```http
GET /v1/decision/settings
```

Decision settings.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-decision` |

**Response** `200`: [DecisionSettingsView](#schema-decisionsettingsviewcontracts)

### Default engines, algorithm, log and cache

<a id="PUT--v1-decision-settings"></a>

```http
PUT /v1/decision/settings
```

Default engines, algorithm, log and cache.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-decision` |

**Request body** `application/json`: [DecisionSettingsInput](#schema-decisionsettingsinputcontracts)

**Response** `200`

## RBAC — roles, assignments, separation of duty

<a id="authz-rbac"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/v1/rbac/assignments`](#GET--v1-rbac-assignments) | List role assignments by subject, role or covering scope. |
| `POST` | [`/v1/rbac/assignments`](#POST--v1-rbac-assignments) | Assign a role to a user, client or group at a scope. |
| `DELETE` | [`/v1/rbac/assignments/{id}`](#DELETE--v1-rbac-assignments-id) | Revoke a role assignment. |
| `GET` | [`/v1/rbac/changes`](#GET--v1-rbac-changes) | Configuration changes after a revision. |
| `POST` | [`/v1/rbac/check`](#POST--v1-rbac-check) | Evaluate a request with RBAC only (set explain for a trace). |
| `GET` | [`/v1/rbac/revision`](#GET--v1-rbac-revision) | Current revision. |
| `GET` | [`/v1/rbac/roles`](#GET--v1-rbac-roles) | List roles, optionally those granting a permission. |
| `POST` | [`/v1/rbac/roles`](#POST--v1-rbac-roles) | Create a role. |
| `DELETE` | [`/v1/rbac/roles/{name}`](#DELETE--v1-rbac-roles-name) | Delete a role (force=true also revokes its assignments). |
| `GET` | [`/v1/rbac/roles/{name}`](#GET--v1-rbac-roles-name) | Get a role. |
| `PUT` | [`/v1/rbac/roles/{name}`](#PUT--v1-rbac-roles-name) | Replace a role's permissions, inheritance and description. |
| `GET` | [`/v1/rbac/sod`](#GET--v1-rbac-sod) | List separation-of-duty constraints. |
| `POST` | [`/v1/rbac/sod`](#POST--v1-rbac-sod) | Create a separation-of-duty constraint. |
| `GET` | [`/v1/rbac/sod/violations`](#GET--v1-rbac-sod-violations) | Assignments that break a separation-of-duty constraint. |
| `DELETE` | [`/v1/rbac/sod/{id}`](#DELETE--v1-rbac-sod-id) | Delete a separation-of-duty constraint. |
| `GET` | [`/v1/rbac/subjects/{subject}/access`](#GET--v1-rbac-subjects-subject-access) | Roles and permissions of a subject at a scope. |

### List role assignments by subject, role or covering scope

<a id="GET--v1-rbac-assignments"></a>

```http
GET /v1/rbac/assignments
```

List role assignments by subject, role or covering scope.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rbac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `subject` | query | string, nullable | no |
| `role` | query | string, nullable | no |
| `scope` | query | string, nullable | no |
| `includeExpired` | query | boolean, nullable | no |
| `cursor` | query | string, nullable | no |
| `limit` | query | integer, nullable | no |

**Response** `200`: [Page](#schema-pagecontracts) of [AssignmentView](#schema-assignmentviewcontracts)

### Assign a role to a user, client or group at a scope

<a id="POST--v1-rbac-assignments"></a>

```http
POST /v1/rbac/assignments
```

Assign a role to a user, client or group at a scope.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-rbac` |

**Request body** `application/json`: [AssignmentInput](#schema-assignmentinputcontracts)

**Response** `200`

### Revoke a role assignment

<a id="DELETE--v1-rbac-assignments-id"></a>

```http
DELETE /v1/rbac/assignments/{id}
```

Revoke a role assignment.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-rbac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`

### Configuration changes after a revision

<a id="GET--v1-rbac-changes"></a>

```http
GET /v1/rbac/changes
```

Configuration changes after a revision.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rbac` |

**Response** `200`: [Page](#schema-pagecontracts) of [ChangeView](#schema-changeviewpersistence)

### Evaluate a request with RBAC only (set explain for a trace)

<a id="POST--v1-rbac-check"></a>

```http
POST /v1/rbac/check
```

Evaluate a request with RBAC only (set explain for a trace).

|  |  |
|---|---|
| Authorization | `authz.check` (or `authz.admin`) |
| Service | `authz-rbac` |

**Request body** `application/json`: [EngineCheckRequest](#schema-enginecheckrequestcontracts)

**Response** `200`: [EngineDecision](#schema-enginedecisioncontracts)

### Current revision

<a id="GET--v1-rbac-revision"></a>

```http
GET /v1/rbac/revision
```

Current revision.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rbac` |

**Response** `200`: [WriteResult](#schema-writeresultcontracts)

### List roles, optionally those granting a permission

<a id="GET--v1-rbac-roles"></a>

```http
GET /v1/rbac/roles
```

List roles, optionally those granting a permission.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rbac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `search` | query | string, nullable | no |
| `permission` | query | string, nullable | no |

**Response** `200`: array of [RoleView](#schema-roleviewcontracts)

### Create a role

<a id="POST--v1-rbac-roles"></a>

```http
POST /v1/rbac/roles
```

Create a role.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-rbac` |

**Request body** `application/json`: [RoleInput](#schema-roleinputcontracts)

**Response** `200`

### Delete a role (force=true also revokes its assignments)

<a id="DELETE--v1-rbac-roles-name"></a>

```http
DELETE /v1/rbac/roles/{name}
```

Delete a role (force=true also revokes its assignments).

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-rbac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |
| `force` | query | boolean, nullable | no |

**Response** `200`

### Get a role

<a id="GET--v1-rbac-roles-name"></a>

```http
GET /v1/rbac/roles/{name}
```

Get a role.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rbac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |

**Response** `200`: [RoleView](#schema-roleviewcontracts), nullable

### Replace a role's permissions, inheritance and description

<a id="PUT--v1-rbac-roles-name"></a>

```http
PUT /v1/rbac/roles/{name}
```

Replace a role's permissions, inheritance and description.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-rbac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |

**Request body** `application/json`: [RoleInput](#schema-roleinputcontracts)

**Response** `200`

### List separation-of-duty constraints

<a id="GET--v1-rbac-sod"></a>

```http
GET /v1/rbac/sod
```

List separation-of-duty constraints.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rbac` |

**Response** `200`: array of [SodView](#schema-sodviewcontracts)

### Create a separation-of-duty constraint

<a id="POST--v1-rbac-sod"></a>

```http
POST /v1/rbac/sod
```

Create a separation-of-duty constraint.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-rbac` |

**Request body** `application/json`: [SodInput](#schema-sodinputcontracts)

**Response** `200`

### Assignments that break a separation-of-duty constraint

<a id="GET--v1-rbac-sod-violations"></a>

```http
GET /v1/rbac/sod/violations
```

Assignments that break a separation-of-duty constraint.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rbac` |

**Response** `200`: array of [SodViolationView](#schema-sodviolationviewcontracts)

### Delete a separation-of-duty constraint

<a id="DELETE--v1-rbac-sod-id"></a>

```http
DELETE /v1/rbac/sod/{id}
```

Delete a separation-of-duty constraint.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-rbac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`

### Roles and permissions of a subject at a scope

<a id="GET--v1-rbac-subjects-subject-access"></a>

```http
GET /v1/rbac/subjects/{subject}/access
```

Roles and permissions of a subject at a scope.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rbac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `subject` | path | string | yes |
| `scope` | query | string, nullable | no |

**Response** `200`: [SubjectAccessView](#schema-subjectaccessviewcontracts)

## Groups — groups, members, grants, sync

<a id="authz-groups"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/v1/groups`](#GET--v1-groups) | List groups. |
| `POST` | [`/v1/groups`](#POST--v1-groups) | Create a static or dynamic group. |
| `GET` | [`/v1/groups/changes`](#GET--v1-groups-changes) | Configuration changes after a revision. |
| `POST` | [`/v1/groups/check`](#POST--v1-groups-check) | Evaluate a request with group grants only. |
| `GET` | [`/v1/groups/grants`](#GET--v1-groups-grants) | List grants by group or matching permission. |
| `DELETE` | [`/v1/groups/grants/{id}`](#DELETE--v1-groups-grants-id) | Delete a grant. |
| `GET` | [`/v1/groups/revision`](#GET--v1-groups-revision) | Current revision. |
| `GET` | [`/v1/groups/subjects/{subject}/groups`](#GET--v1-groups-subjects-subject-groups) | Groups of a subject with membership paths. |
| `POST` | [`/v1/groups/sync`](#POST--v1-groups-sync) | Upsert groups and replace members from an identity source. |
| `DELETE` | [`/v1/groups/{name}`](#DELETE--v1-groups-name) | Delete a group with its memberships and grants. |
| `GET` | [`/v1/groups/{name}`](#GET--v1-groups-name) | Get a group. |
| `PUT` | [`/v1/groups/{name}`](#PUT--v1-groups-name) | Update a group's display name, description or rule. |
| `POST` | [`/v1/groups/{name}/grants`](#POST--v1-groups-name-grants) | Permit or deny the group an action at a scope. |
| `GET` | [`/v1/groups/{name}/members`](#GET--v1-groups-name-members) | List direct or transitive members. |
| `POST` | [`/v1/groups/{name}/members`](#POST--v1-groups-name-members) | Add a member (user, client or nested group). |
| `PUT` | [`/v1/groups/{name}/members`](#PUT--v1-groups-name-members) | Replace the direct members. |
| `DELETE` | [`/v1/groups/{name}/members/{member}`](#DELETE--v1-groups-name-members-member) | Remove a member. |

### List groups

<a id="GET--v1-groups"></a>

```http
GET /v1/groups
```

List groups.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-groups` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `search` | query | string, nullable | no |
| `cursor` | query | string, nullable | no |
| `limit` | query | integer, nullable | no |

**Response** `200`: Nexid.Authz.Contracts.Page<GroupView>

### Create a static or dynamic group

<a id="POST--v1-groups"></a>

```http
POST /v1/groups
```

Create a static or dynamic group.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-groups` |

**Request body** `application/json`: [GroupInput](#schema-groupinputcontracts)

**Response** `200`

### Configuration changes after a revision

<a id="GET--v1-groups-changes"></a>

```http
GET /v1/groups/changes
```

Configuration changes after a revision.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-groups` |

**Response** `200`: [Page](#schema-pagecontracts) of [ChangeView](#schema-changeviewpersistence)

### Evaluate a request with group grants only

<a id="POST--v1-groups-check"></a>

```http
POST /v1/groups/check
```

Evaluate a request with group grants only.

|  |  |
|---|---|
| Authorization | `authz.check` (or `authz.admin`) |
| Service | `authz-groups` |

**Request body** `application/json`: [EngineCheckRequest](#schema-enginecheckrequestcontracts)

**Response** `200`: [EngineDecision](#schema-enginedecisioncontracts)

### List grants by group or matching permission

<a id="GET--v1-groups-grants"></a>

```http
GET /v1/groups/grants
```

List grants by group or matching permission.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-groups` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `group` | query | string, nullable | no |
| `permission` | query | string, nullable | no |

**Response** `200`: array of [GrantView](#schema-grantviewcontracts)

### Delete a grant

<a id="DELETE--v1-groups-grants-id"></a>

```http
DELETE /v1/groups/grants/{id}
```

Delete a grant.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-groups` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`

### Current revision

<a id="GET--v1-groups-revision"></a>

```http
GET /v1/groups/revision
```

Current revision.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-groups` |

**Response** `200`: [WriteResult](#schema-writeresultcontracts)

### Groups of a subject with membership paths

<a id="GET--v1-groups-subjects-subject-groups"></a>

```http
GET /v1/groups/subjects/{subject}/groups
```

Groups of a subject with membership paths.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-groups` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `subject` | path | string | yes |

**Response** `200`: [SubjectGroupsView](#schema-subjectgroupsviewcontracts)

### Upsert groups and replace members from an identity source

<a id="POST--v1-groups-sync"></a>

```http
POST /v1/groups/sync
```

Upsert groups and replace members from an identity source.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-groups` |

**Request body** `application/json`: [SyncRequest](#schema-syncrequestcontracts)

**Response** `200`: [SyncResult](#schema-syncresultcontracts)

### Delete a group with its memberships and grants

<a id="DELETE--v1-groups-name"></a>

```http
DELETE /v1/groups/{name}
```

Delete a group with its memberships and grants.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-groups` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |

**Response** `200`

### Get a group

<a id="GET--v1-groups-name"></a>

```http
GET /v1/groups/{name}
```

Get a group.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-groups` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |

**Response** `200`: [GroupView](#schema-groupviewcontracts), nullable

### Update a group's display name, description or rule

<a id="PUT--v1-groups-name"></a>

```http
PUT /v1/groups/{name}
```

Update a group's display name, description or rule.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-groups` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |

**Request body** `application/json`: [GroupInput](#schema-groupinputcontracts)

**Response** `200`

### Permit or deny the group an action at a scope

<a id="POST--v1-groups-name-grants"></a>

```http
POST /v1/groups/{name}/grants
```

Permit or deny the group an action at a scope.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-groups` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |

**Request body** `application/json`: [GrantInput](#schema-grantinputcontracts)

**Response** `200`

### List direct or transitive members

<a id="GET--v1-groups-name-members"></a>

```http
GET /v1/groups/{name}/members
```

List direct or transitive members.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-groups` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |
| `transitive` | query | boolean, nullable | no |
| `cursor` | query | string, nullable | no |
| `limit` | query | integer, nullable | no |

**Response** `200`: [Page](#schema-pagecontracts) of [MemberView](#schema-memberviewcontracts)

### Add a member (user, client or nested group)

<a id="POST--v1-groups-name-members"></a>

```http
POST /v1/groups/{name}/members
```

Add a member (user, client or nested group).

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-groups` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |

**Request body** `application/json`: [MemberInput](#schema-memberinputcontracts)

**Response** `200`

### Replace the direct members

<a id="PUT--v1-groups-name-members"></a>

```http
PUT /v1/groups/{name}/members
```

Replace the direct members.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-groups` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |

**Request body** `application/json`: [ReplaceMembersInput](#schema-replacemembersinputcontracts)

**Response** `200`

### Remove a member

<a id="DELETE--v1-groups-name-members-member"></a>

```http
DELETE /v1/groups/{name}/members/{member}
```

Remove a member.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-groups` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |
| `member` | path | string | yes |

**Response** `200`

## ABAC — policies, settings, attributes

<a id="authz-abac"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/v1/abac/attributes`](#GET--v1-abac-attributes) | List stored attribute records by key prefix. |
| `GET` | [`/v1/abac/attributes/definitions`](#GET--v1-abac-attributes-definitions) | Attribute catalogue with usage. |
| `POST` | [`/v1/abac/attributes/definitions`](#POST--v1-abac-attributes-definitions) | Document an attribute. |
| `DELETE` | [`/v1/abac/attributes/definitions/{id}`](#DELETE--v1-abac-attributes-definitions-id) | Remove an attribute definition. |
| `DELETE` | [`/v1/abac/attributes/{key}`](#DELETE--v1-abac-attributes-key) | Delete stored attributes. |
| `GET` | [`/v1/abac/attributes/{key}`](#GET--v1-abac-attributes-key) | Get stored attributes. |
| `PUT` | [`/v1/abac/attributes/{key}`](#PUT--v1-abac-attributes-key) | Store attributes of a subject or resource. |
| `GET` | [`/v1/abac/changes`](#GET--v1-abac-changes) | Configuration changes after a revision. |
| `POST` | [`/v1/abac/check`](#POST--v1-abac-check) | Evaluate a request with ABAC policies only. |
| `GET` | [`/v1/abac/policies`](#GET--v1-abac-policies) | List policies in evaluation order. |
| `POST` | [`/v1/abac/policies`](#POST--v1-abac-policies) | Create a policy. |
| `POST` | [`/v1/abac/policies/test`](#POST--v1-abac-policies-test) | Evaluate a request with a trace, optionally with an unsaved policy. |
| `POST` | [`/v1/abac/policies/validate`](#POST--v1-abac-policies-validate) | Compile a policy without saving it. |
| `DELETE` | [`/v1/abac/policies/{name}`](#DELETE--v1-abac-policies-name) | Delete a policy. |
| `GET` | [`/v1/abac/policies/{name}`](#GET--v1-abac-policies-name) | Get a policy. |
| `PUT` | [`/v1/abac/policies/{name}`](#PUT--v1-abac-policies-name) | Replace a policy. |
| `GET` | [`/v1/abac/revision`](#GET--v1-abac-revision) | Current revision. |
| `GET` | [`/v1/abac/settings`](#GET--v1-abac-settings) | Get the policy combining algorithm. |
| `PUT` | [`/v1/abac/settings`](#PUT--v1-abac-settings) | Set the policy combining algorithm. |

### List stored attribute records by key prefix

<a id="GET--v1-abac-attributes"></a>

```http
GET /v1/abac/attributes
```

List stored attribute records by key prefix.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-abac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `prefix` | query | string, nullable | no |
| `cursor` | query | string, nullable | no |
| `limit` | query | integer, nullable | no |

**Response** `200`: [Page](#schema-pagecontracts) of [AttributeRecordView](#schema-attributerecordviewcontracts)

### Attribute catalogue with usage

<a id="GET--v1-abac-attributes-definitions"></a>

```http
GET /v1/abac/attributes/definitions
```

Attribute catalogue with usage.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-abac` |

**Response** `200`: array of [AttributeDefinitionView](#schema-attributedefinitionviewcontracts)

### Document an attribute

<a id="POST--v1-abac-attributes-definitions"></a>

```http
POST /v1/abac/attributes/definitions
```

Document an attribute.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-abac` |

**Request body** `application/json`: [AttributeDefinitionInput](#schema-attributedefinitioninputcontracts)

**Response** `200`

### Remove an attribute definition

<a id="DELETE--v1-abac-attributes-definitions-id"></a>

```http
DELETE /v1/abac/attributes/definitions/{id}
```

Remove an attribute definition.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-abac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `id` | path | string (uuid) | yes |

**Response** `200`

### Delete stored attributes

<a id="DELETE--v1-abac-attributes-key"></a>

```http
DELETE /v1/abac/attributes/{key}
```

Delete stored attributes.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-abac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `key` | path | string | yes |

**Response** `200`

### Get stored attributes

<a id="GET--v1-abac-attributes-key"></a>

```http
GET /v1/abac/attributes/{key}
```

Get stored attributes.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-abac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `key` | path | string | yes |

**Response** `200`: [AttributeRecordView](#schema-attributerecordviewcontracts), nullable

### Store attributes of a subject or resource

<a id="PUT--v1-abac-attributes-key"></a>

```http
PUT /v1/abac/attributes/{key}
```

Store attributes of a subject or resource.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-abac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `key` | path | string | yes |

**Request body** `application/json`: [AttributeRecordInput](#schema-attributerecordinputcontracts)

**Response** `200`

### Configuration changes after a revision

<a id="GET--v1-abac-changes"></a>

```http
GET /v1/abac/changes
```

Configuration changes after a revision.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-abac` |

**Response** `200`: [Page](#schema-pagecontracts) of [ChangeView](#schema-changeviewpersistence)

### Evaluate a request with ABAC policies only

<a id="POST--v1-abac-check"></a>

```http
POST /v1/abac/check
```

Evaluate a request with ABAC policies only.

|  |  |
|---|---|
| Authorization | `authz.check` (or `authz.admin`) |
| Service | `authz-abac` |

**Request body** `application/json`: [EngineCheckRequest](#schema-enginecheckrequestcontracts)

**Response** `200`: [EngineDecision](#schema-enginedecisioncontracts)

### List policies in evaluation order

<a id="GET--v1-abac-policies"></a>

```http
GET /v1/abac/policies
```

List policies in evaluation order.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-abac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `resourceType` | query | string, nullable | no |
| `action` | query | string, nullable | no |

**Response** `200`: array of [PolicyView](#schema-policyviewcontracts)

### Create a policy

<a id="POST--v1-abac-policies"></a>

```http
POST /v1/abac/policies
```

Create a policy.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-abac` |

**Request body** `application/json`: [PolicyInput](#schema-policyinputcontracts)

**Response** `200`

### Evaluate a request with a trace, optionally with an unsaved policy

<a id="POST--v1-abac-policies-test"></a>

```http
POST /v1/abac/policies/test
```

Evaluate a request with a trace, optionally with an unsaved policy.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-abac` |

**Request body** `application/json`: [TestPolicyRequest](#schema-testpolicyrequestcontracts)

**Response** `200`: [TestPolicyResponse](#schema-testpolicyresponsecontracts)

### Compile a policy without saving it

<a id="POST--v1-abac-policies-validate"></a>

```http
POST /v1/abac/policies/validate
```

Compile a policy without saving it.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-abac` |

**Request body** `application/json`: [PolicyInput](#schema-policyinputcontracts)

**Response** `200`: [PolicyView](#schema-policyviewcontracts)

### Delete a policy

<a id="DELETE--v1-abac-policies-name"></a>

```http
DELETE /v1/abac/policies/{name}
```

Delete a policy.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-abac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |

**Response** `200`

### Get a policy

<a id="GET--v1-abac-policies-name"></a>

```http
GET /v1/abac/policies/{name}
```

Get a policy.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-abac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |

**Response** `200`: [PolicyView](#schema-policyviewcontracts), nullable

### Replace a policy

<a id="PUT--v1-abac-policies-name"></a>

```http
PUT /v1/abac/policies/{name}
```

Replace a policy.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-abac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `name` | path | string | yes |

**Request body** `application/json`: [PolicyInput](#schema-policyinputcontracts)

**Response** `200`

### Current revision

<a id="GET--v1-abac-revision"></a>

```http
GET /v1/abac/revision
```

Current revision.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-abac` |

**Response** `200`: [WriteResult](#schema-writeresultcontracts)

### Get the policy combining algorithm

<a id="GET--v1-abac-settings"></a>

```http
GET /v1/abac/settings
```

Get the policy combining algorithm.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-abac` |

**Response** `200`: [SettingsView](#schema-settingsviewcontracts)

### Set the policy combining algorithm

<a id="PUT--v1-abac-settings"></a>

```http
PUT /v1/abac/settings
```

Set the policy combining algorithm.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-abac` |

**Request body** `application/json`: [SettingsInput](#schema-settingsinputcontracts)

**Response** `200`

## ReBAC — schema, relationships, check, expand, lookup

<a id="authz-rebac"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/v1/rebac/changes`](#GET--v1-rebac-changes) | Configuration changes after a revision. |
| `POST` | [`/v1/rebac/check`](#POST--v1-rebac-check) | Is the subject in resource#permission. |
| `POST` | [`/v1/rebac/evaluate`](#POST--v1-rebac-evaluate) | AuthZEN-shaped evaluation with ReBAC only. |
| `POST` | [`/v1/rebac/expand`](#POST--v1-rebac-expand) | Who is in resource#permission (one level). |
| `POST` | [`/v1/rebac/lookup-resources`](#POST--v1-rebac-lookup-resources) | Resources of a type the subject has the permission on. |
| `POST` | [`/v1/rebac/lookup-subjects`](#POST--v1-rebac-lookup-subjects) | Subjects of a type that have the permission on a resource. |
| `GET` | [`/v1/rebac/revision`](#GET--v1-rebac-revision) | Current revision. |
| `GET` | [`/v1/rebac/schema`](#GET--v1-rebac-schema) | The schema in force. |
| `PUT` | [`/v1/rebac/schema`](#PUT--v1-rebac-schema) | Write a new schema version. |
| `POST` | [`/v1/rebac/schema/validate`](#POST--v1-rebac-schema-validate) | Check a schema and the relationships it would invalidate. |
| `GET` | [`/v1/rebac/schema/versions`](#GET--v1-rebac-schema-versions) | Schema versions. |
| `GET` | [`/v1/rebac/schema/versions/{version}`](#GET--v1-rebac-schema-versions-version) | One schema version. |
| `GET` | [`/v1/rebac/tuples`](#GET--v1-rebac-tuples) | Read relationships (optionally at a revision). |
| `POST` | [`/v1/rebac/tuples`](#POST--v1-rebac-tuples) | Write and delete relationships atomically. |
| `GET` | [`/v1/rebac/tuples/changes`](#GET--v1-rebac-tuples-changes) | Relationship changes after a revision (watch). |
| `POST` | [`/v1/rebac/tuples/delete`](#POST--v1-rebac-tuples-delete) | Delete relationships matching a filter. |

### Configuration changes after a revision

<a id="GET--v1-rebac-changes"></a>

```http
GET /v1/rebac/changes
```

Configuration changes after a revision.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rebac` |

**Response** `200`: [Page](#schema-pagecontracts) of [ChangeView](#schema-changeviewpersistence)

### Is the subject in resource#permission

<a id="POST--v1-rebac-check"></a>

```http
POST /v1/rebac/check
```

Is the subject in resource#permission.

|  |  |
|---|---|
| Authorization | `authz.check` (or `authz.admin`) |
| Service | `authz-rebac` |

**Request body** `application/json`: [RebacCheckRequest](#schema-rebaccheckrequestcontracts)

**Response** `200`: [RebacCheckResponse](#schema-rebaccheckresponsecontracts)

### AuthZEN-shaped evaluation with ReBAC only

<a id="POST--v1-rebac-evaluate"></a>

```http
POST /v1/rebac/evaluate
```

AuthZEN-shaped evaluation with ReBAC only.

|  |  |
|---|---|
| Authorization | `authz.check` (or `authz.admin`) |
| Service | `authz-rebac` |

**Request body** `application/json`: [EngineCheckRequest](#schema-enginecheckrequestcontracts)

**Response** `200`: [EngineDecision](#schema-enginedecisioncontracts)

### Who is in resource#permission (one level)

<a id="POST--v1-rebac-expand"></a>

```http
POST /v1/rebac/expand
```

Who is in resource#permission (one level).

|  |  |
|---|---|
| Authorization | `authz.check` (or `authz.admin`) |
| Service | `authz-rebac` |

**Request body** `application/json`: [ExpandRequest](#schema-expandrequestcontracts)

**Response** `200`: [ExpandResponse](#schema-expandresponsecontracts)

### Resources of a type the subject has the permission on

<a id="POST--v1-rebac-lookup-resources"></a>

```http
POST /v1/rebac/lookup-resources
```

Resources of a type the subject has the permission on.

|  |  |
|---|---|
| Authorization | `authz.check` (or `authz.admin`) |
| Service | `authz-rebac` |

**Request body** `application/json`: [LookupResourcesRequest](#schema-lookupresourcesrequestcontracts)

**Response** `200`: [LookupResponse](#schema-lookupresponsecontracts)

### Subjects of a type that have the permission on a resource

<a id="POST--v1-rebac-lookup-subjects"></a>

```http
POST /v1/rebac/lookup-subjects
```

Subjects of a type that have the permission on a resource.

|  |  |
|---|---|
| Authorization | `authz.check` (or `authz.admin`) |
| Service | `authz-rebac` |

**Request body** `application/json`: [LookupSubjectsRequest](#schema-lookupsubjectsrequestcontracts)

**Response** `200`: [LookupResponse](#schema-lookupresponsecontracts)

### Current revision

<a id="GET--v1-rebac-revision"></a>

```http
GET /v1/rebac/revision
```

Current revision.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rebac` |

**Response** `200`: [WriteResult](#schema-writeresultcontracts)

### The schema in force

<a id="GET--v1-rebac-schema"></a>

```http
GET /v1/rebac/schema
```

The schema in force.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rebac` |

**Response** `200`: [SchemaView](#schema-schemaviewcontracts), nullable

### Write a new schema version

<a id="PUT--v1-rebac-schema"></a>

```http
PUT /v1/rebac/schema
```

Write a new schema version.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-rebac` |

**Request body** `application/json`: [SchemaInput](#schema-schemainputcontracts)

**Response** `200`

### Check a schema and the relationships it would invalidate

<a id="POST--v1-rebac-schema-validate"></a>

```http
POST /v1/rebac/schema/validate
```

Check a schema and the relationships it would invalidate.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-rebac` |

**Request body** `application/json`: [SchemaInput](#schema-schemainputcontracts)

**Response** `200`: [SchemaValidation](#schema-schemavalidationcontracts)

### Schema versions

<a id="GET--v1-rebac-schema-versions"></a>

```http
GET /v1/rebac/schema/versions
```

Schema versions.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rebac` |

**Response** `200`: array of [SchemaVersionView](#schema-schemaversionviewcontracts)

### One schema version

<a id="GET--v1-rebac-schema-versions-version"></a>

```http
GET /v1/rebac/schema/versions/{version}
```

One schema version.

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rebac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `version` | path | integer | yes |

**Response** `200`: [SchemaView](#schema-schemaviewcontracts), nullable

### Read relationships (optionally at a revision)

<a id="GET--v1-rebac-tuples"></a>

```http
GET /v1/rebac/tuples
```

Read relationships (optionally at a revision).

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rebac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `objectType` | query | string | yes |
| `objectId` | query | string, nullable | no |
| `relation` | query | string, nullable | no |
| `subjectType` | query | string, nullable | no |
| `subjectId` | query | string, nullable | no |
| `subjectRelation` | query | string, nullable | no |
| `atRevision` | query | integer (int64), nullable | no |
| `cursor` | query | string, nullable | no |
| `limit` | query | integer, nullable | no |

**Response** `200`: [Page](#schema-pagecontracts) of [TupleView](#schema-tupleviewcontracts)

### Write and delete relationships atomically

<a id="POST--v1-rebac-tuples"></a>

```http
POST /v1/rebac/tuples
```

Write and delete relationships atomically.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-rebac` |

**Request body** `application/json`: [WriteTuplesInput](#schema-writetuplesinputcontracts)

**Response** `200`: [WriteResult](#schema-writeresultcontracts)

### Relationship changes after a revision (watch)

<a id="GET--v1-rebac-tuples-changes"></a>

```http
GET /v1/rebac/tuples/changes
```

Relationship changes after a revision (watch).

|  |  |
|---|---|
| Authorization | `authz.read` |
| Service | `authz-rebac` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `after` | query | integer (int64), nullable | no |
| `limit` | query | integer, nullable | no |

**Response** `200`: [Page](#schema-pagecontracts) of [TupleChangeView](#schema-tuplechangeviewcontracts)

### Delete relationships matching a filter

<a id="POST--v1-rebac-tuples-delete"></a>

```http
POST /v1/rebac/tuples/delete
```

Delete relationships matching a filter.

|  |  |
|---|---|
| Authorization | `authz.admin` (or role `authz-admin`) |
| Service | `authz-rebac` |

**Request body** `application/json`: [DeleteTuplesInput](#schema-deletetuplesinputcontracts)

**Response** `200`: [DeleteResult](#schema-deleteresultcontracts)

## Internal (service-to-service)

<a id="authz-internal"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/internal/v1/check`](#POST--internal-v1-check) | Engine check for the decision point. |
| `POST` | [`/internal/v1/check`](#POST--internal-v1-check) | Engine check for the decision point. |
| `POST` | [`/internal/v1/check`](#POST--internal-v1-check) | Engine check for the decision point. |
| `POST` | [`/internal/v1/check`](#POST--internal-v1-check) | Engine check for the decision point. |
| `POST` | [`/internal/v1/check/batch`](#POST--internal-v1-check-batch) | Engine batch check for the decision point. |
| `POST` | [`/internal/v1/check/batch`](#POST--internal-v1-check-batch) | Engine batch check. |
| `POST` | [`/internal/v1/check/batch`](#POST--internal-v1-check-batch) | Engine batch check. |
| `POST` | [`/internal/v1/check/batch`](#POST--internal-v1-check-batch) | Engine batch check. |
| `POST` | [`/internal/v1/entitlements`](#POST--internal-v1-entitlements) | Roles and permissions of a subject for tokens and caches. |
| `POST` | [`/internal/v1/entitlements`](#POST--internal-v1-entitlements) | Groups and grant permissions of a subject for tokens and caches. |
| `POST` | [`/internal/v1/entitlements`](#POST--internal-v1-entitlements) | Selected stored attributes of a subject for tokens and caches. |
| `POST` | [`/internal/v1/facts/groups`](#POST--internal-v1-facts-groups) | Groups of a subject. |
| `POST` | [`/internal/v1/facts/roles`](#POST--internal-v1-facts-roles) | Roles of a subject and its groups. |
| `GET` | [`/internal/v1/profile`](#GET--internal-v1-profile) | Enabled models for the engines. |
| `PUT` | [`/internal/v1/profile`](#PUT--internal-v1-profile) | Replace the access profile from the Nexid console. |
| `GET` | [`/internal/v1/profile/details`](#GET--internal-v1-profile-details) | The full access profile, for the Nexid console. |
| `POST` | [`/internal/v1/token-entitlements`](#POST--internal-v1-token-entitlements) | Claims for a token Nexid is issuing. |

### Engine check for the decision point

<a id="POST--internal-v1-check"></a>

```http
POST /internal/v1/check
```

Engine check for the decision point.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-rbac` |

**Request body** `application/json`: [EngineCheckRequest](#schema-enginecheckrequestcontracts)

**Response** `200`: [EngineDecision](#schema-enginedecisioncontracts)

### Engine check for the decision point

<a id="POST--internal-v1-check"></a>

```http
POST /internal/v1/check
```

Engine check for the decision point.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-groups` |

**Request body** `application/json`: [EngineCheckRequest](#schema-enginecheckrequestcontracts)

**Response** `200`: [EngineDecision](#schema-enginedecisioncontracts)

### Engine check for the decision point

<a id="POST--internal-v1-check"></a>

```http
POST /internal/v1/check
```

Engine check for the decision point.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-abac` |

**Request body** `application/json`: [EngineCheckRequest](#schema-enginecheckrequestcontracts)

**Response** `200`: [EngineDecision](#schema-enginedecisioncontracts)

### Engine check for the decision point

<a id="POST--internal-v1-check"></a>

```http
POST /internal/v1/check
```

Engine check for the decision point.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-rebac` |

**Request body** `application/json`: [EngineCheckRequest](#schema-enginecheckrequestcontracts)

**Response** `200`: [EngineDecision](#schema-enginedecisioncontracts)

### Engine batch check for the decision point

<a id="POST--internal-v1-check-batch"></a>

```http
POST /internal/v1/check/batch
```

Engine batch check for the decision point.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-rbac` |

**Request body** `application/json`: [EngineBatchRequest](#schema-enginebatchrequestcontracts)

**Response** `200`: [EngineBatchResponse](#schema-enginebatchresponsecontracts)

### Engine batch check

<a id="POST--internal-v1-check-batch"></a>

```http
POST /internal/v1/check/batch
```

Engine batch check.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-groups` |

**Request body** `application/json`: [EngineBatchRequest](#schema-enginebatchrequestcontracts)

**Response** `200`: [EngineBatchResponse](#schema-enginebatchresponsecontracts)

### Engine batch check

<a id="POST--internal-v1-check-batch"></a>

```http
POST /internal/v1/check/batch
```

Engine batch check.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-abac` |

**Request body** `application/json`: [EngineBatchRequest](#schema-enginebatchrequestcontracts)

**Response** `200`: [EngineBatchResponse](#schema-enginebatchresponsecontracts)

### Engine batch check

<a id="POST--internal-v1-check-batch"></a>

```http
POST /internal/v1/check/batch
```

Engine batch check.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-rebac` |

**Request body** `application/json`: [EngineBatchRequest](#schema-enginebatchrequestcontracts)

**Response** `200`: [EngineBatchResponse](#schema-enginebatchresponsecontracts)

### Roles and permissions of a subject for tokens and caches

<a id="POST--internal-v1-entitlements"></a>

```http
POST /internal/v1/entitlements
```

Roles and permissions of a subject for tokens and caches.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-rbac` |

**Request body** `application/json`: [EntitlementsRequest](#schema-entitlementsrequestcontracts)

**Response** `200`: [EngineEntitlements](#schema-engineentitlementscontracts)

### Groups and grant permissions of a subject for tokens and caches

<a id="POST--internal-v1-entitlements"></a>

```http
POST /internal/v1/entitlements
```

Groups and grant permissions of a subject for tokens and caches.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-groups` |

**Request body** `application/json`: [EntitlementsRequest](#schema-entitlementsrequestcontracts)

**Response** `200`: [EngineEntitlements](#schema-engineentitlementscontracts)

### Selected stored attributes of a subject for tokens and caches

<a id="POST--internal-v1-entitlements"></a>

```http
POST /internal/v1/entitlements
```

Selected stored attributes of a subject for tokens and caches.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-abac` |

**Request body** `application/json`: [EntitlementsRequest](#schema-entitlementsrequestcontracts)

**Response** `200`: [EngineEntitlements](#schema-engineentitlementscontracts)

### Groups of a subject

<a id="POST--internal-v1-facts-groups"></a>

```http
POST /internal/v1/facts/groups
```

Groups of a subject.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-groups` |

**Request body** `application/json`: [GroupsOfRequest](#schema-groupsofrequestcontracts)

**Response** `200`: [NamesResponse](#schema-namesresponsecontracts)

### Roles of a subject and its groups

<a id="POST--internal-v1-facts-roles"></a>

```http
POST /internal/v1/facts/roles
```

Roles of a subject and its groups.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-rbac` |

**Request body** `application/json`: [RolesOfRequest](#schema-rolesofrequestcontracts)

**Response** `200`: [NamesResponse](#schema-namesresponsecontracts)

### Enabled models for the engines

<a id="GET--internal-v1-profile"></a>

```http
GET /internal/v1/profile
```

Enabled models for the engines.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-decision` |

**Response** `200`: [ProfileSummary](#schema-profilesummarycontracts)

### Replace the access profile from the Nexid console

<a id="PUT--internal-v1-profile"></a>

```http
PUT /internal/v1/profile
```

Replace the access profile from the Nexid console.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-decision` |

**Request body** `application/json`: [AccessProfileInput](#schema-accessprofileinputcontracts)

**Response** `200`

### The full access profile, for the Nexid console

<a id="GET--internal-v1-profile-details"></a>

```http
GET /internal/v1/profile/details
```

The full access profile, for the Nexid console.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-decision` |

**Response** `200`: [AccessProfileView](#schema-accessprofileviewcontracts)

### Claims for a token Nexid is issuing

<a id="POST--internal-v1-token-entitlements"></a>

```http
POST /internal/v1/token-entitlements
```

Claims for a token Nexid is issuing.

|  |  |
|---|---|
| Authorization | authorization service token (`Authz:Internal:SigningKey`) |
| Service | `authz-decision` |

**Request body** `application/json`: [TokenEntitlementsRequest](#schema-tokenentitlementsrequestcontracts)

**Response** `200`: [TokenEntitlementsResponse](#schema-tokenentitlementsresponsecontracts)

## Schemas

### AccessAction

<a id="schema-accessactioncontracts"></a>

C# type `AccessActionContracts`.

What is done: `{"name":"read"}`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `properties` | map of any JSON, nullable | no |  |

### AccessProfileInput

<a id="schema-accessprofileinputcontracts"></a>

C# type `AccessProfileInputContracts`.

PUT `/v1/decision/profile`. Omitted fields keep the defaults.

| Property | Type | Required | Description |
|---|---|---|---|
| `enabledModels` | array of string | yes |  |
| `delivery` | [EntitlementDelivery](#schema-entitlementdelivery) (enum) | no | Default `api`. |
| `content` | array of string, nullable | no |  |
| `attributes` | array of string, nullable | no |  |
| `includeInIdToken` | boolean | no | Default `false`. |
| `allTokens` | boolean | no | Default `false`. |
| `maxTokenBytes` | integer | no | Default `4096`. |
| `cacheSeconds` | integer | no | Default `3600`. |
| `version` | integer, nullable | no |  |

### AccessProfileView

<a id="schema-accessprofileviewcontracts"></a>

C# type `AccessProfileViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `enabledModels` | array of string | yes |  |
| `delivery` | [EntitlementDelivery](#schema-entitlementdelivery) (enum) | yes |  |
| `content` | array of string | yes |  |
| `attributes` | array of string | yes |  |
| `includeInIdToken` | boolean | yes |  |
| `allTokens` | boolean | yes |  |
| `maxTokenBytes` | integer | yes |  |
| `cacheSeconds` | integer | yes |  |
| `version` | integer | yes |  |
| `updatedAt` | string (date-time), nullable | no |  |
| `updatedBy` | string, nullable | no |  |
| `warnings` | array of string | yes | Configuration that the profile overrides, e.g. bindings naming a disabled model. |

### AccessResource

<a id="schema-accessresourcecontracts"></a>

C# type `AccessResourceContracts`.

What is acted on: `{"type":"document","id":"q3-report","properties":{"owner":"…","scope":"/org/acme/finance"}}`.

| Property | Type | Required | Description |
|---|---|---|---|
| `type` | string | yes |  |
| `id` | string | yes |  |
| `properties` | map of any JSON, nullable | no |  |

### AccessSubject

<a id="schema-accesssubjectcontracts"></a>

C# type `AccessSubjectContracts`.

Who asks: `{"type":"user","id":"7c1e…","properties":{"department":"sales"}}`.

| Property | Type | Required | Description |
|---|---|---|---|
| `type` | string | yes |  |
| `id` | string | yes |  |
| `properties` | map of any JSON, nullable | no |  |

### AssignmentInput

<a id="schema-assignmentinputcontracts"></a>

C# type `AssignmentInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `subject` | string | yes |  |
| `role` | string | yes |  |
| `scope` | string, nullable | no |  |
| `expiresAt` | string (date-time), nullable | no |  |
| `reason` | string, nullable | no |  |

### AssignmentView

<a id="schema-assignmentviewcontracts"></a>

C# type `AssignmentViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `subject` | string | yes |  |
| `role` | string | yes |  |
| `scope` | string | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |
| `reason` | string, nullable | no |  |
| `createdBy` | string | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `active` | boolean | yes |  |

### AttributeCategory

<a id="schema-attributecategory"></a>

Enumeration, serialised as a string: `Subject`, `Resource`, `Action`, `Context`, `Env`.

### AttributeDefinitionInput

<a id="schema-attributedefinitioninputcontracts"></a>

C# type `AttributeDefinitionInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `category` | [AttributeCategory](#schema-attributecategory) (enum) | yes |  |
| `name` | string | yes |  |
| `type` | [AttributeType](#schema-attributetype) (enum) | yes |  |
| `description` | string, nullable | no |  |
| `source` | string, nullable | no |  |

### AttributeDefinitionView

<a id="schema-attributedefinitionviewcontracts"></a>

C# type `AttributeDefinitionViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `path` | string | yes |  |
| `category` | [AttributeCategory](#schema-attributecategory) (enum) | yes |  |
| `name` | string | yes |  |
| `type` | [AttributeType](#schema-attributetype) (enum) | yes |  |
| `description` | string, nullable | no |  |
| `source` | string, nullable | no |  |
| `usedBy` | array of string | yes |  |

### AttributeRecordInput

<a id="schema-attributerecordinputcontracts"></a>

C# type `AttributeRecordInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `attributes` | map of any JSON | yes |  |

### AttributeRecordView

<a id="schema-attributerecordviewcontracts"></a>

C# type `AttributeRecordViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `key` | string | yes |  |
| `attributes` | map of any JSON | yes |  |
| `updatedAt` | string (date-time) | yes |  |
| `updatedBy` | string | yes |  |

### AttributeType

<a id="schema-attributetype"></a>

Enumeration, serialised as a string: `String`, `Number`, `Bool`, `List`, `Timestamp`, `Map`.

### AuthZenConfiguration

<a id="schema-authzenconfigurationcontracts"></a>

C# type `AuthZenConfigurationContracts`.

`/.well-known/authzen-configuration`.

| Property | Type | Required | Description |
|---|---|---|---|
| `policyDecisionPoint` | string | yes |  |
| `accessEvaluationEndpoint` | string | yes |  |
| `accessEvaluationsEndpoint` | string | yes |  |

### BindingInput

<a id="schema-bindinginputcontracts"></a>

C# type `BindingInputContracts`.

Create or replace a binding. `resourceType`/`action` default to `*`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `engines` | array of string | yes |  |
| `algorithm` | [CombiningAlgorithm](#schema-combiningalgorithm) (enum) | no | Default `deny_overrides`. |
| `resourceType` | string, nullable | no |  |
| `action` | string, nullable | no |  |
| `description` | string, nullable | no |  |
| `version` | integer, nullable | no |  |

### BindingView

<a id="schema-bindingviewcontracts"></a>

C# type `BindingViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `resourceType` | string | yes |  |
| `action` | string | yes |  |
| `engines` | array of string | yes |  |
| `algorithm` | [CombiningAlgorithm](#schema-combiningalgorithm) (enum) | yes |  |
| `description` | string, nullable | no |  |
| `version` | integer | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `updatedAt` | string (date-time) | yes |  |

### ChangeView

<a id="schema-changeviewpersistence"></a>

C# type `ChangeViewPersistence`.

| Property | Type | Required | Description |
|---|---|---|---|
| `revision` | integer (int64) | yes |  |
| `at` | string (date-time) | yes |  |
| `actor` | string | yes |  |
| `kind` | string | yes |  |
| `summary` | string | yes |  |

### CombiningAlgorithm

<a id="schema-combiningalgorithm"></a>

Enumeration, serialised as a string: `DenyOverrides`, `PermitOverrides`, `FirstApplicable`, `Unanimous`, `DenyUnlessPermit`, `PermitUnlessDeny`.

### Consistency

<a id="schema-consistencycontracts"></a>

C# type `ConsistencyContracts`.

How fresh the data behind a decision must be. `minimize_latency` (default) may use caches; `at_least_as_fresh` requires the engine revision to be ≥ `AtLeastRevision` (a token returned by a write); `fully_consistent` bypasses every cache.

| Property | Type | Required | Description |
|---|---|---|---|
| `mode` | string | no | Default `minimize_latency`. |
| `atLeastRevision` | integer (int64), nullable | no |  |

### DecisionContext

<a id="schema-decisioncontextcontracts"></a>

C# type `DecisionContextContracts`.

Response context: why, which binding, revision and obligations for the enforcement point.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string, nullable | no |  |
| `reasonAdmin` | map of string, nullable | no |  |
| `binding` | string, nullable | no |  |
| `obligations` | array of [Obligation](#schema-obligationcontracts), nullable | no |  |
| `error` | string, nullable | no |  |

### DecisionLogMode

<a id="schema-decisionlogmode"></a>

Enumeration, serialised as a string: `Off`, `Denies`, `All`.

### DecisionRecordView

<a id="schema-decisionrecordviewcontracts"></a>

C# type `DecisionRecordViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `at` | string (date-time) | yes |  |
| `subject` | string | yes |  |
| `action` | string | yes |  |
| `resource` | string | yes |  |
| `allowed` | boolean | yes |  |
| `effect` | [Effect](#schema-effect) (enum) | yes |  |
| `binding` | string | yes |  |
| `engines` | string | yes |  |
| `caller` | string | yes |  |
| `durationMs` | number | yes |  |
| `cached` | boolean | yes |  |
| `traceId` | string, nullable | no |  |

### DecisionSettingsInput

<a id="schema-decisionsettingsinputcontracts"></a>

C# type `DecisionSettingsInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `defaultEngines` | array of string | yes |  |
| `defaultAlgorithm` | [CombiningAlgorithm](#schema-combiningalgorithm) (enum) | yes |  |
| `logging` | [DecisionLogMode](#schema-decisionlogmode) (enum) | yes |  |
| `cacheSeconds` | integer | no | Default `0`. |
| `logRetentionDays` | integer | no | Default `30`. |

### DecisionSettingsView

<a id="schema-decisionsettingsviewcontracts"></a>

C# type `DecisionSettingsViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `defaultEngines` | array of string | yes |  |
| `defaultAlgorithm` | [CombiningAlgorithm](#schema-combiningalgorithm) (enum) | yes |  |
| `logging` | [DecisionLogMode](#schema-decisionlogmode) (enum) | yes |  |
| `cacheSeconds` | integer | yes |  |
| `logRetentionDays` | integer | yes |  |
| `updatedAt` | string (date-time), nullable | no |  |

### DeleteResult

<a id="schema-deleteresultcontracts"></a>

C# type `DeleteResultContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `deleted` | integer | yes |  |
| `revision` | integer (int64) | yes |  |

### DeleteTuplesInput

<a id="schema-deletetuplesinputcontracts"></a>

C# type `DeleteTuplesInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `filter` | [TupleFilter](#schema-tuplefiltercontracts) | yes |  |
| `preconditions` | array of [Precondition](#schema-preconditioncontracts), nullable | no |  |

### Effect

<a id="schema-effect"></a>

Enumeration, serialised as a string: `NotApplicable`, `Permit`, `Deny`, `Indeterminate`.

### EngineBatchRequest

<a id="schema-enginebatchrequestcontracts"></a>

C# type `EngineBatchRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `items` | array of [EngineCheckRequest](#schema-enginecheckrequestcontracts) | yes |  |

### EngineBatchResponse

<a id="schema-enginebatchresponsecontracts"></a>

C# type `EngineBatchResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `decisions` | array of [EngineDecision](#schema-enginedecisioncontracts) | yes |  |

### EngineCheckRequest

<a id="schema-enginecheckrequestcontracts"></a>

C# type `EngineCheckRequestContracts`.

Request from the decision point to one engine (POST /internal/v1/check).

| Property | Type | Required | Description |
|---|---|---|---|
| `subject` | [AccessSubject](#schema-accesssubjectcontracts) | yes |  |
| `action` | [AccessAction](#schema-accessactioncontracts) | yes |  |
| `resource` | [AccessResource](#schema-accessresourcecontracts) | yes |  |
| `context` | map of any JSON, nullable | no |  |
| `facts` | [SubjectFacts](#schema-subjectfactscontracts), nullable | no |  |
| `consistency` | [Consistency](#schema-consistencycontracts), nullable | no |  |
| `explain` | boolean | no | Default `false`. |

### EngineDecision

<a id="schema-enginedecisioncontracts"></a>

C# type `EngineDecisionContracts`.

One engine's answer. `Matched` names what produced it (role, group grant, policy/rule, relation path); `Trace` is filled only when the request asked to explain.

| Property | Type | Required | Description |
|---|---|---|---|
| `engine` | string | yes |  |
| `effect` | [Effect](#schema-effect) (enum) | yes |  |
| `reason` | string, nullable | no |  |
| `matched` | array of string, nullable | no |  |
| `revision` | integer (int64), nullable | no |  |
| `obligations` | array of [Obligation](#schema-obligationcontracts), nullable | no |  |
| `trace` | array of string, nullable | no |  |

### EngineEntitlements

<a id="schema-engineentitlementscontracts"></a>

C# type `EngineEntitlementsContracts`.

One engine's share. Permissions are `type:action`, followed by `@scope` when not granted at the root (`document:write@/org/acme/sales`). Roles assigned below the root are `role@scope`.

| Property | Type | Required | Description |
|---|---|---|---|
| `engine` | string | yes |  |
| `revision` | integer (int64) | yes |  |
| `roles` | array of string, nullable | no |  |
| `groups` | array of string, nullable | no |  |
| `permissions` | array of string, nullable | no |  |
| `deniedPermissions` | array of string, nullable | no |  |
| `attributes` | map of any JSON, nullable | no |  |

### EntitlementDelivery

<a id="schema-entitlementdelivery"></a>

Enumeration, serialised as a string: `Api`, `Token`, `Cache`.

### EntitlementsRequest

<a id="schema-entitlementsrequestcontracts"></a>

C# type `EntitlementsRequestContracts`.

Ask an engine for a subject's coarse-grained entitlements (POST `/internal/v1/entitlements`): what can be put in a token or a cache entry. Fine-grained, resource-specific questions still go to the decision point.

| Property | Type | Required | Description |
|---|---|---|---|
| `subject` | string | yes |  |
| `properties` | map of any JSON, nullable | no |  |
| `groups` | array of string, nullable | no | The subject's groups, resolved once by the decision point (RBAC uses them for group assignments). |
| `attributes` | array of string, nullable | no | ABAC: the stored subject attributes to return (none when empty). |

### EntitlementsView

<a id="schema-entitlementsviewcontracts"></a>

C# type `EntitlementsViewContracts`.

A subject's entitlements as served by the API (and stored in Redis).

| Property | Type | Required | Description |
|---|---|---|---|
| `subject` | string | yes |  |
| `roles` | array of string | yes |  |
| `groups` | array of string | yes |  |
| `permissions` | array of string | yes |  |
| `deniedPermissions` | array of string | yes |  |
| `attributes` | map of any JSON | yes |  |
| `revisions` | map of integer (int64) | yes |  |
| `computedAt` | string (date-time) | yes |  |
| `delivery` | [EntitlementDelivery](#schema-entitlementdelivery) (enum) | yes |  |
| `cached` | boolean | yes |  |

### EvaluationOptions

<a id="schema-evaluationoptionscontracts"></a>

C# type `EvaluationOptionsContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `evaluationsSemantic` | string, nullable | no |  |
| `consistency` | [Consistency](#schema-consistencycontracts), nullable | no |  |

### EvaluationRequest

<a id="schema-evaluationrequestcontracts"></a>

C# type `EvaluationRequestContracts`.

`{"subject":{…},"action":{…},"resource":{…},"context":{…}}`.

| Property | Type | Required | Description |
|---|---|---|---|
| `subject` | [AccessSubject](#schema-accesssubjectcontracts), nullable | no |  |
| `action` | [AccessAction](#schema-accessactioncontracts), nullable | no |  |
| `resource` | [AccessResource](#schema-accessresourcecontracts), nullable | no |  |
| `context` | map of any JSON, nullable | no |  |
| `options` | [EvaluationOptions](#schema-evaluationoptionscontracts), nullable | no |  |

### EvaluationResponse

<a id="schema-evaluationresponsecontracts"></a>

C# type `EvaluationResponseContracts`.

`{"decision":true,"context":{…}}`.

| Property | Type | Required | Description |
|---|---|---|---|
| `decision` | boolean | yes |  |
| `context` | [DecisionContext](#schema-decisioncontextcontracts), nullable | no |  |

### EvaluationsRequest

<a id="schema-evaluationsrequestcontracts"></a>

C# type `EvaluationsRequestContracts`.

Defaults at the top level, one entry per evaluation (entries override the defaults; contexts are merged).

| Property | Type | Required | Description |
|---|---|---|---|
| `subject` | [AccessSubject](#schema-accesssubjectcontracts), nullable | no |  |
| `action` | [AccessAction](#schema-accessactioncontracts), nullable | no |  |
| `resource` | [AccessResource](#schema-accessresourcecontracts), nullable | no |  |
| `context` | map of any JSON, nullable | no |  |
| `evaluations` | array of [EvaluationRequest](#schema-evaluationrequestcontracts), nullable | no |  |
| `options` | [EvaluationOptions](#schema-evaluationoptionscontracts), nullable | no |  |

### EvaluationsResponse

<a id="schema-evaluationsresponsecontracts"></a>

C# type `EvaluationsResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `evaluations` | array of [EvaluationResponse](#schema-evaluationresponsecontracts) | yes |  |

### ExpandNode

<a id="schema-expandnode"></a>

One node of an expansion tree (Zanzibar Expand): who is in `object#name`, one level deep.

| Property | Type | Required | Description |
|---|---|---|---|
| `kind` | string | yes |  |
| `of` | string | yes |  |
| `children` | array of [ExpandNode](#schema-expandnode), nullable | no |  |
| `subjects` | array of string, nullable | no |  |

### ExpandRequest

<a id="schema-expandrequestcontracts"></a>

C# type `ExpandRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `resource` | string | yes |  |
| `permission` | string | yes |  |
| `consistency` | [Consistency](#schema-consistencycontracts), nullable | no |  |

### ExpandResponse

<a id="schema-expandresponsecontracts"></a>

C# type `ExpandResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `tree` | [ExpandNode](#schema-expandnode) | yes |  |
| `revision` | integer (int64) | yes |  |

### ExplainResponse

<a id="schema-explainresponsecontracts"></a>

C# type `ExplainResponseContracts`.

Full account of one decision (POST `/v1/decision/explain`).

| Property | Type | Required | Description |
|---|---|---|---|
| `decision` | boolean | yes |  |
| `effect` | [Effect](#schema-effect) (enum) | yes |  |
| `binding` | string | yes |  |
| `algorithm` | [CombiningAlgorithm](#schema-combiningalgorithm) (enum) | yes |  |
| `engines` | array of [EngineDecision](#schema-enginedecisioncontracts) | yes |  |
| `facts` | [SubjectFacts](#schema-subjectfactscontracts), nullable | no |  |
| `configRevision` | integer (int64) | yes |  |
| `durationMs` | number | yes |  |

### GrantInput

<a id="schema-grantinputcontracts"></a>

C# type `GrantInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `permission` | string | yes |  |
| `scope` | string, nullable | no |  |
| `effect` | [Effect](#schema-effect) (enum) | no | Default `permit`. |
| `expiresAt` | string (date-time), nullable | no |  |
| `reason` | string, nullable | no |  |

### GrantView

<a id="schema-grantviewcontracts"></a>

C# type `GrantViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `group` | string | yes |  |
| `permission` | string | yes |  |
| `scope` | string | yes |  |
| `effect` | [Effect](#schema-effect) (enum) | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |
| `reason` | string, nullable | no |  |
| `createdBy` | string | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `active` | boolean | yes |  |

### GroupInput

<a id="schema-groupinputcontracts"></a>

C# type `GroupInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `displayName` | string, nullable | no |  |
| `description` | string, nullable | no |  |
| `kind` | [GroupKind](#schema-groupkind) (enum) | no | Default `static`. |
| `rule` | string, nullable | no |  |

### GroupKind

<a id="schema-groupkind"></a>

Enumeration, serialised as a string: `Static`, `Dynamic`.

### GroupPath

<a id="schema-grouppath"></a>

A group a subject belongs to and one path explaining why (`user:7 → emea-sales → sales`).

| Property | Type | Required | Description |
|---|---|---|---|
| `group` | string | yes |  |
| `path` | array of string | yes |  |
| `dynamic` | boolean | yes |  |

### GroupSource

<a id="schema-groupsource"></a>

Enumeration, serialised as a string: `Local`, `Nexid`, `External`.

### GroupView

<a id="schema-groupviewcontracts"></a>

C# type `GroupViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `displayName` | string, nullable | no |  |
| `description` | string, nullable | no |  |
| `kind` | [GroupKind](#schema-groupkind) (enum) | yes |  |
| `rule` | string, nullable | no |  |
| `source` | [GroupSource](#schema-groupsource) (enum) | yes |  |
| `externalId` | string, nullable | no |  |
| `directMembers` | integer | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `updatedAt` | string (date-time) | yes |  |

### GroupsOfRequest

<a id="schema-groupsofrequestcontracts"></a>

C# type `GroupsOfRequestContracts`.

Internal request bodies of the facts endpoints.

| Property | Type | Required | Description |
|---|---|---|---|
| `subject` | string | yes |  |
| `attributes` | map of System.Text.Json.JsonElement, nullable | no |  |

### LookupResourcesRequest

<a id="schema-lookupresourcesrequestcontracts"></a>

C# type `LookupResourcesRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `resourceType` | string | yes |  |
| `permission` | string | yes |  |
| `subject` | string | yes |  |
| `consistency` | [Consistency](#schema-consistencycontracts), nullable | no |  |
| `cursor` | string, nullable | no |  |
| `limit` | integer | no | Default `100`. |

### LookupResponse

<a id="schema-lookupresponsecontracts"></a>

C# type `LookupResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `results` | array of string | yes |  |
| `nextCursor` | string, nullable | no |  |
| `revision` | integer (int64) | yes |  |
| `truncated` | boolean | yes |  |

### LookupSubjectsRequest

<a id="schema-lookupsubjectsrequestcontracts"></a>

C# type `LookupSubjectsRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `resource` | string | yes |  |
| `permission` | string | yes |  |
| `subjectType` | string | yes |  |
| `consistency` | [Consistency](#schema-consistencycontracts), nullable | no |  |
| `cursor` | string, nullable | no |  |
| `limit` | integer | no | Default `100`. |

### MemberInput

<a id="schema-memberinputcontracts"></a>

C# type `MemberInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `member` | string | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |

### MemberView

<a id="schema-memberviewcontracts"></a>

C# type `MemberViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `member` | string | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |
| `addedBy` | string | yes |  |
| `addedAt` | string (date-time) | yes |  |
| `active` | boolean | yes |  |
| `path` | array of string, nullable | no |  |

### NamesResponse

<a id="schema-namesresponsecontracts"></a>

C# type `NamesResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `names` | array of string | yes |  |
| `revision` | integer (int64) | yes |  |

### Obligation

<a id="schema-obligationcontracts"></a>

C# type `ObligationContracts`.

An action the enforcement point must (obligation) or should (advice) perform with the decision.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string | yes |  |
| `arguments` | map of any JSON, nullable | no |  |
| `advice` | boolean | no | Default `false`. |

### ObligationInput

<a id="schema-obligationinputcontracts"></a>

C# type `ObligationInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string | yes |  |
| `advice` | boolean | no | Default `false`. |
| `arguments` | map of any JSON, nullable | no |  |

### Page

<a id="schema-pagecontracts"></a>

C# type `PageContracts`.

Cursor-paged list.

| Property | Type | Required | Description |
|---|---|---|---|
| `items` | array of T | yes |  |
| `nextCursor` | string, nullable | no |  |

### PolicyInput

<a id="schema-policyinputcontracts"></a>

C# type `PolicyInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `rules` | array of [RuleInput](#schema-ruleinputcontracts) | yes |  |
| `description` | string, nullable | no |  |
| `enabled` | boolean | no | Default `true`. |
| `priority` | integer | no | Default `100`. |
| `resourceTypes` | array of string, nullable | no |  |
| `actions` | array of string, nullable | no |  |
| `condition` | string, nullable | no |  |
| `algorithm` | [CombiningAlgorithm](#schema-combiningalgorithm) (enum) | no | Default `deny_overrides`. |

### PolicyOutcome

<a id="schema-policyoutcome"></a>

| Property | Type | Required | Description |
|---|---|---|---|
| `policy` | string | yes |  |
| `effect` | [Effect](#schema-effect) (enum) | yes |  |
| `rule` | string, nullable | no |  |
| `error` | string, nullable | no |  |

### PolicyView

<a id="schema-policyviewcontracts"></a>

C# type `PolicyViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `description` | string, nullable | no |  |
| `enabled` | boolean | yes |  |
| `priority` | integer | yes |  |
| `resourceTypes` | array of string | yes |  |
| `actions` | array of string | yes |  |
| `condition` | string, nullable | no |  |
| `algorithm` | [CombiningAlgorithm](#schema-combiningalgorithm) (enum) | yes |  |
| `rules` | array of [RuleInput](#schema-ruleinputcontracts) | yes |  |
| `version` | integer | yes |  |
| `references` | array of string | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `updatedAt` | string (date-time) | yes |  |

### Precondition

<a id="schema-preconditioncontracts"></a>

C# type `PreconditionContracts`.

`must_exist` or `must_not_exist` a live tuple matching the filter, checked inside the write transaction.

| Property | Type | Required | Description |
|---|---|---|---|
| `operation` | string | yes |  |
| `filter` | [TupleFilter](#schema-tuplefiltercontracts) | yes |  |

### ProfileSummary

<a id="schema-profilesummarycontracts"></a>

C# type `ProfileSummaryContracts`.

What the engines need to know about a tenant's access-control profile (GET `/internal/v1/profile`).

| Property | Type | Required | Description |
|---|---|---|---|
| `enabledModels` | array of string | yes |  |
| `revision` | integer (int64) | yes |  |

### RebacCheckRequest

<a id="schema-rebaccheckrequestcontracts"></a>

C# type `RebacCheckRequestContracts`.

Native check: `{"resource":"document:q3","permission":"view","subject":"user:alice"}`; subject may be a userset (`group:fin#member`).

| Property | Type | Required | Description |
|---|---|---|---|
| `resource` | string | yes |  |
| `permission` | string | yes |  |
| `subject` | string | yes |  |
| `consistency` | [Consistency](#schema-consistencycontracts), nullable | no |  |
| `contextualTuples` | array of string, nullable | no |  |
| `explain` | boolean | no | Default `false`. |

### RebacCheckResponse

<a id="schema-rebaccheckresponsecontracts"></a>

C# type `RebacCheckResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `allowed` | boolean | yes |  |
| `path` | array of string | yes |  |
| `revision` | integer (int64) | yes |  |
| `trace` | array of string, nullable | no |  |
| `lookups` | integer | yes |  |

### ReplaceMembersInput

<a id="schema-replacemembersinputcontracts"></a>

C# type `ReplaceMembersInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `members` | array of string | yes |  |

### ResolvedBindingView

<a id="schema-resolvedbindingviewcontracts"></a>

C# type `ResolvedBindingViewContracts`.

Which binding a request would use (GET `/v1/decision/bindings/resolve?resourceType=&amp;action=`).

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `engines` | array of string | yes |  |
| `algorithm` | [CombiningAlgorithm](#schema-combiningalgorithm) (enum) | yes |  |

### RoleInput

<a id="schema-roleinputcontracts"></a>

C# type `RoleInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `displayName` | string, nullable | no |  |
| `description` | string, nullable | no |  |
| `permissions` | array of string, nullable | no |  |
| `inherits` | array of string, nullable | no |  |
| `assignableScope` | string, nullable | no |  |

### RoleView

<a id="schema-roleviewcontracts"></a>

C# type `RoleViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `displayName` | string, nullable | no |  |
| `description` | string, nullable | no |  |
| `permissions` | array of string | yes |  |
| `inherits` | array of string | yes |  |
| `assignableScope` | string | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `updatedAt` | string (date-time) | yes |  |
| `assignments` | integer | yes |  |

### RolesOfRequest

<a id="schema-rolesofrequestcontracts"></a>

C# type `RolesOfRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `subject` | string | yes |  |
| `groups` | array of string, nullable | no |  |
| `scope` | string, nullable | no |  |

### RuleInput

<a id="schema-ruleinputcontracts"></a>

C# type `RuleInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string | yes |  |
| `effect` | [Effect](#schema-effect) (enum) | yes |  |
| `condition` | string, nullable | no |  |
| `description` | string, nullable | no |  |
| `obligations` | array of [ObligationInput](#schema-obligationinputcontracts), nullable | no |  |

### SchemaInput

<a id="schema-schemainputcontracts"></a>

C# type `SchemaInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `schema` | string | yes |  |

### SchemaTypeView

<a id="schema-schematypeviewcontracts"></a>

C# type `SchemaTypeViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `relations` | array of string | yes |  |
| `permissions` | array of string | yes |  |

### SchemaValidation

<a id="schema-schemavalidationcontracts"></a>

C# type `SchemaValidationContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `valid` | boolean | yes |  |
| `error` | string, nullable | no |  |
| `line` | integer, nullable | no |  |
| `column` | integer, nullable | no |  |
| `types` | array of [SchemaTypeView](#schema-schematypeviewcontracts), nullable | no |  |
| `incompatibleTuples` | array of string, nullable | no |  |

### SchemaVersionView

<a id="schema-schemaversionviewcontracts"></a>

C# type `SchemaVersionViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `version` | integer | yes |  |
| `revision` | integer (int64) | yes |  |
| `createdBy` | string | yes |  |
| `createdAt` | string (date-time) | yes |  |

### SchemaView

<a id="schema-schemaviewcontracts"></a>

C# type `SchemaViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `version` | integer | yes |  |
| `schema` | string | yes |  |
| `revision` | integer (int64) | yes |  |
| `createdBy` | string | yes |  |
| `createdAt` | string (date-time) | yes |  |
| `types` | array of [SchemaTypeView](#schema-schematypeviewcontracts) | yes |  |

### SettingsInput

<a id="schema-settingsinputcontracts"></a>

C# type `SettingsInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `policyAlgorithm` | [CombiningAlgorithm](#schema-combiningalgorithm) (enum) | yes |  |

### SettingsView

<a id="schema-settingsviewcontracts"></a>

C# type `SettingsViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `policyAlgorithm` | [CombiningAlgorithm](#schema-combiningalgorithm) (enum) | yes |  |
| `updatedAt` | string (date-time), nullable | no |  |

### SodInput

<a id="schema-sodinputcontracts"></a>

C# type `SodInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `roles` | array of string | yes |  |
| `maxRoles` | integer | no | Default `1`. |
| `description` | string, nullable | no |  |

### SodView

<a id="schema-sodviewcontracts"></a>

C# type `SodViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `name` | string | yes |  |
| `description` | string, nullable | no |  |
| `roles` | array of string | yes |  |
| `maxRoles` | integer | yes |  |
| `createdAt` | string (date-time) | yes |  |

### SodViolationView

<a id="schema-sodviolationviewcontracts"></a>

C# type `SodViolationViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `subject` | string | yes |  |
| `constraint` | string | yes |  |
| `roles` | array of string | yes |  |
| `scope` | string | yes |  |

### SubjectAccessView

<a id="schema-subjectaccessviewcontracts"></a>

C# type `SubjectAccessViewContracts`.

Roles and permissions that apply to a subject at a scope (directly and through its groups).

| Property | Type | Required | Description |
|---|---|---|---|
| `subject` | string | yes |  |
| `scope` | string | yes |  |
| `groups` | array of string | yes |  |
| `roles` | array of [SubjectRoleView](#schema-subjectroleviewcontracts) | yes |  |
| `permissions` | array of string | yes |  |
| `revision` | integer (int64) | yes |  |

### SubjectFacts

<a id="schema-subjectfactscontracts"></a>

C# type `SubjectFactsContracts`.

Facts about the subject that the decision point resolved once for all engines.

| Property | Type | Required | Description |
|---|---|---|---|
| `groups` | array of string, nullable | no |  |
| `roles` | array of string, nullable | no |  |

### SubjectGroupsView

<a id="schema-subjectgroupsviewcontracts"></a>

C# type `SubjectGroupsViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `subject` | string | yes |  |
| `groups` | array of [GroupPath](#schema-grouppath) | yes |  |
| `revision` | integer (int64) | yes |  |

### SubjectRoleView

<a id="schema-subjectroleviewcontracts"></a>

C# type `SubjectRoleViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `role` | string | yes |  |
| `via` | string | yes |  |
| `scope` | string | yes |  |
| `inherited` | array of string | yes |  |

### SyncGroup

<a id="schema-syncgroupcontracts"></a>

C# type `SyncGroupContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `name` | string | yes |  |
| `externalId` | string, nullable | no |  |
| `displayName` | string, nullable | no |  |
| `description` | string, nullable | no |  |
| `members` | array of string | yes |  |

### SyncRequest

<a id="schema-syncrequestcontracts"></a>

C# type `SyncRequestContracts`.

Bulk synchronisation from an identity source (POST `/v1/groups/sync`): groups are matched by `ExternalId` (or name), created or updated, and their membership is replaced by the given list. With `Prune`, groups of the same source that are not in the payload are deleted.

| Property | Type | Required | Description |
|---|---|---|---|
| `source` | [GroupSource](#schema-groupsource) (enum) | yes |  |
| `groups` | array of [SyncGroup](#schema-syncgroupcontracts) | yes |  |
| `prune` | boolean | no | Default `false`. |

### SyncResult

<a id="schema-syncresultcontracts"></a>

C# type `SyncResultContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `created` | integer | yes |  |
| `updated` | integer | yes |  |
| `deleted` | integer | yes |  |
| `membersAdded` | integer | yes |  |
| `membersRemoved` | integer | yes |  |
| `revision` | integer (int64) | yes |  |

### TestPolicyRequest

<a id="schema-testpolicyrequestcontracts"></a>

C# type `TestPolicyRequestContracts`.

Evaluate a request against the saved policies, optionally with one unsaved policy added (or replacing the saved one of the same name).

| Property | Type | Required | Description |
|---|---|---|---|
| `request` | [EngineCheckRequest](#schema-enginecheckrequestcontracts) | yes |  |
| `policy` | [PolicyInput](#schema-policyinputcontracts), nullable | no |  |

### TestPolicyResponse

<a id="schema-testpolicyresponsecontracts"></a>

C# type `TestPolicyResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `decision` | [EngineDecision](#schema-enginedecisioncontracts) | yes |  |
| `policies` | array of [PolicyOutcome](#schema-policyoutcome) | yes |  |
| `variables` | map of any, nullable | yes |  |

### TokenEntitlementsRequest

<a id="schema-tokenentitlementsrequestcontracts"></a>

C# type `TokenEntitlementsRequestContracts`.

POST `/internal/v1/token-entitlements`: called by Nexid's token endpoint while it issues a token.

| Property | Type | Required | Description |
|---|---|---|---|
| `subject` | string | yes | `user:{sub}` or `client:{client_id}`. |
| `clientId` | string | yes |  |
| `scopes` | array of string, nullable | no |  |
| `properties` | map of any JSON, nullable | no |  |

### TokenEntitlementsResponse

<a id="schema-tokenentitlementsresponsecontracts"></a>

C# type `TokenEntitlementsResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `apply` | boolean | yes | False when the tenant delivers entitlements by API, or the client did not ask for them. |
| `mode` | string | yes |  |
| `claims` | map of any JSON | yes | Claims to add (JSON values: strings, arrays, objects). |
| `idToken` | boolean | yes | Also add them to the ID token. |
| `overage` | boolean | no | Default `false`. |
| `error` | string, nullable | no |  |

### TupleChangeView

<a id="schema-tuplechangeviewcontracts"></a>

C# type `TupleChangeViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `revision` | integer (int64) | yes |  |
| `operation` | string | yes |  |
| `tuple` | string | yes |  |
| `at` | string (date-time) | yes |  |

### TupleFilter

<a id="schema-tuplefiltercontracts"></a>

C# type `TupleFilterContracts`.

A tuple filter; `ObjectType` is required, every other field narrows it.

| Property | Type | Required | Description |
|---|---|---|---|
| `objectType` | string | yes |  |
| `objectId` | string, nullable | no |  |
| `relation` | string, nullable | no |  |
| `subjectType` | string, nullable | no |  |
| `subjectId` | string, nullable | no |  |
| `subjectRelation` | string, nullable | no |  |

### TupleView

<a id="schema-tupleviewcontracts"></a>

C# type `TupleViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `tuple` | string | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |
| `createdRevision` | integer (int64) | yes |  |
| `createdBy` | string | yes |  |
| `createdAt` | string (date-time) | yes |  |

### TupleWrite

<a id="schema-tuplewritecontracts"></a>

C# type `TupleWriteContracts`.

`touch` (create or refresh), `create` (fail if present) or `delete` (no-op if absent).

| Property | Type | Required | Description |
|---|---|---|---|
| `operation` | string | yes |  |
| `tuple` | string | yes |  |
| `expiresAt` | string (date-time), nullable | no |  |

### WriteResult

<a id="schema-writeresultcontracts"></a>

C# type `WriteResultContracts`.

Revision token returned by writes (pass it back as `at_least_as_fresh`).

| Property | Type | Required | Description |
|---|---|---|---|
| `revision` | integer (int64) | yes |  |

### WriteTuplesInput

<a id="schema-writetuplesinputcontracts"></a>

C# type `WriteTuplesInputContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `writes` | array of [TupleWrite](#schema-tuplewritecontracts) | yes |  |
| `preconditions` | array of [Precondition](#schema-preconditioncontracts), nullable | no |  |
