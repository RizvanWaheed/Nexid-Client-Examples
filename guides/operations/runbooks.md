---
title: Operational runbooks
summary: Step-by-step procedures for routine and incident operations.
category: Operations
order: 1
---

# Operational runbooks

These procedures cover recurring operational tasks. Each assumes the stack is named `nexid`.

## Runbook index

| Task | Steps |
|---|---|
| Rotate OIDC signing certificate | Create the new PKCS#12 and a new secret version. Update `oidc` and `oauth` to the new secret in a quiet period (rolling update). Clients refresh the JWKS automatically. Access tokens signed by the old key are rejected afterwards, so users may need to sign in again |
| Rotate a tenant's SAML key | Admin → SAML federation → Rotate now (the previous key stays in metadata). Ask SPs that pin certificates to update |
| Replace LDAPS certificate | `docker secret create nexid_ldaps_cert_v2 …`, update the service secret mapping, `docker service update` |
| New Kerberos keytab | Export with the new kvno, create the secret version, update the `kerberos` service |
| Revoke everything for a user | Suspend the user (Admin → Users). The `session` service revokes browser sessions and `oauth` revokes refresh tokens and grants. Every protocol refuses the user on the next policy decision |
| Dead letters | Inspect `bus.dead_letters`, fix the cause, then re-publish the original event (by `event_id`, while it is still in `bus.events`) or apply the change manually |
| Moving a busy service to its own DB | Restore its schema to a new server and point its connection string there. `bus` must stay shared |
| Lost Redis | Restart it. Users retry an in-flight passkey or RADIUS challenge step. Authorization entitlements and decision-cache entries are recomputed on demand |

## Inspect and replay dead letters

**Procedure**

1. List the failed events:

   ```sql
   SELECT d.id, d.consumer, d.type, d.error, d.failed_at, e.payload
   FROM bus.dead_letters d LEFT JOIN bus.events e ON e.id = d.event_id
   ORDER BY d.failed_at DESC LIMIT 50;
   ```

2. Fix the cause, usually a bug or a missing dependency shown in `error`.
3. Re-apply the effect. Either act again in the admin console (for example, revoke the user's sessions again), or publish the original payload again as a new event of the same `type`. Every consumer of that type then processes it again, so make sure the effect is idempotent. `bus.events` keeps payloads for `Nexid:Retention:BusEventDays` only.

## Revoke all access of a user immediately

**Procedure**

1. In the admin console, open **Users** and select the user.
2. Click **Suspend** and enter a reason.

Nexid then publishes `UserStatusChanged`. In response:
* the `session` service revokes every browser session
* `oauth` revokes refresh tokens and grants
* if you deprovision instead of suspending, `governance` also cancels the user's pending access requests

Every protocol (OIDC, SAML, WS-Fed, LDAP, RADIUS, Kerberos) asks the policy decision point on each sign-in, and it refuses suspended users. Tokens and SAML sessions that were already issued to applications stay valid until they expire, so keep their lifetimes short.

## Unlock an administrator who lost every factor

Another tenant administrator opens the user and clicks **Reset MFA**, which removes the authenticator app and passkeys. If no administrator can sign in, reset it in the database as a break-glass procedure and record it in your change log.

## Authorization services

| Symptom | Cause | Action |
|---|---|---|
| Tokens carry `authz_mode=api` although the organisation delivers by token or cache | the token endpoint could not reach `authz-decision` within `Nexid:Authorization:TimeoutMilliseconds`, or an enabled model failed (no partial entitlements) | check `authz-decision` and the engines' `/health/ready`; `oauth` logs `Token entitlements unavailable` / `degraded to api`. Tokens issued after recovery carry the entitlements again |
| `oauth`/`tenant` never call the authorization services | no key outside Development (`Nexid:Authorization:SigningKey` / `nexid_authz_internal_key`) or `Nexid:Authorization:Enabled=false` | mount the secret on both services and redeploy |
| Engines answer `503 profile_unavailable` | `authz-decision` unreachable for more than 15 minutes | restore `authz-decision`; engines recover within 30 s |
| `403 model_disabled` | the organisation has not enabled that model | Admin → Settings → Access control |
| `401` from the authorization APIs with a valid Nexid token | token without the audience `nexid-authz` (no `authz.*` scope requested), wrong `Authz:Authentication:Authority`, or containers cannot fetch JWKS | request an `authz.*` scope; set `Authz__Authentication__BackchannelAddress=http://gateway:8080` |
| Decisions slow | an engine at its 1.5 s timeout (Indeterminate → deny) | `POST /v1/decision/explain` shows per-engine results; scale the engine, check ReBAC check limits |
| Revoke access immediately | token delivery keeps entitlements until the token is refreshed | revoke in the model (role assignment, membership, tuple), then revoke the user's refresh tokens; cache and API delivery are stale-checked against model revisions at once |
| Rotate `nexid_authz_internal_key` | — | create the new secret, update the five `authz-*` services, `oauth` and `tenant` in one rolling update (service tokens live 2 minutes, so a short overlap fails a few internal calls, which degrade safely) |

## Additional resources

* [Managing keys and secrets](../server/keys-and-secrets.md)
* [Backup and disaster recovery](../high-availability/backup-restore.md)
