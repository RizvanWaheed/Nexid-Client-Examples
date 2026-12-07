"""Nexid example · Orders API in FastAPI (http://localhost:7302) — same contract as the .NET, NestJS and Spring APIs.

    GET  /orders              permission order:read from the caller's entitlements
    GET  /orders/{id}         AuthZEN "read" on order {id}
    POST /orders/{id}/approve AuthZEN "approve" with resource properties (RBAC role AND ABAC limit)
    GET  /orders/{id}/export  AuthZEN "export"; honours the "watermark" obligation
    GET  /orders/{id}/actions AuthZEN batch: which of read / approve / export the caller may do (for UIs)
    GET  /documents/{id}      AuthZEN "view" on document {id} (ReBAC)
    GET  /me                  subject, client and entitlements

    uvicorn orders_api:app --port 7302      (or: python orders_api.py)
"""
from __future__ import annotations

import json
import logging
from typing import Annotated, Any
from urllib.parse import quote

import jwt
import requests
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from nexid_examples import settings

log = logging.getLogger("orders-api")
app = FastAPI(title="Nexid example · Orders API (FastAPI)")
# The browser SPAs (examples/node/spa :7103, examples/angular :7403, examples/react :7503) call this API directly.
app.add_middleware(CORSMiddleware, allow_origins=(settings.optional("ORDERS_API_CORS_ORIGINS", "http://localhost:7103,http://localhost:7403,http://localhost:7503") or "").split(","),
                   allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])

ALLOWED_CLIENTS = {c.strip() for c in settings.required("ORDERS_API_ALLOWED_CLIENTS").split(",") if c.strip()}
JWKS = jwt.PyJWKClient(settings.discovery()["jwks_uri"], cache_keys=True, lifespan=600)
AUTHZ_TOKEN = settings.CachedClientCredentials("NEXID_API_CLIENT_ID", "NEXID_API_CLIENT_SECRET", "authz.check")
bearer = HTTPBearer(auto_error=False)

ORDERS: dict[str, dict[str, Any]] = {
    "o-1001": {"id": "o-1001", "customer": "Contoso", "department": "finance", "amount": 2500, "status": "open"},
    "o-1002": {"id": "o-1002", "customer": "Fabrikam", "department": "finance", "amount": 25000, "status": "open"},
    "o-1003": {"id": "o-1003", "customer": "Northwind", "department": "sales", "amount": 800, "status": "open"},
}


def caller(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> dict[str, Any]:
    """Offline validation: signature (JWKS), issuer, expiry, typ "at+jwt" (RFC 9068 — ID tokens are refused) and the client.
    Nexid user access tokens carry no audience unless an authz.* scope was requested, so callers are identified by
    client_id / azp."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(401, "Bearer token required.", headers={"WWW-Authenticate": "Bearer"})
    token = credentials.credentials
    try:
        if jwt.get_unverified_header(token).get("typ", "").lower() not in ("at+jwt", "application/at+jwt"):
            raise jwt.InvalidTokenError("typ must be at+jwt")
        key = JWKS.get_signing_key_from_jwt(token)
        claims = jwt.decode(token, key.key, algorithms=["RS256", "PS256", "ES256"], issuer=settings.ISSUER, leeway=30,
                            options={"require": ["exp", "iat", "sub"], "verify_aud": False})
    except jwt.PyJWTError as error:
        raise HTTPException(401, f"Invalid token: {error}", headers={"WWW-Authenticate": 'Bearer error="invalid_token"'}) from error
    client = claims.get("client_id") or claims.get("azp")
    if client not in ALLOWED_CLIENTS:
        raise HTTPException(401, f"Client {client} may not call this API.")
    return claims


Caller = Annotated[dict[str, Any], Depends(caller)]


def subject(claims: dict[str, Any]) -> dict[str, str]:
    """user:{sub} for user tokens, client:{client_id} for client-credentials tokens."""
    client = claims.get("client_id") or claims.get("azp")
    if claims.get("sub") and claims["sub"] != client:
        return {"type": "user", "id": claims["sub"]}
    return {"type": "client", "id": str(client)}


def authz(method: str, path: str, body: dict | None = None) -> dict | None:
    try:
        response = requests.request(method, settings.ISSUER + path, json=body, timeout=2,
                                    headers={"Authorization": f"Bearer {AUTHZ_TOKEN.get()}"})
        return response.json() if response.ok else None
    except (requests.RequestException, settings.OAuthError, ValueError) as error:
        log.warning("Nexid Authorization unavailable: %s", error)
        return None


def evaluate(claims: dict, action: str, resource: dict, context: dict | None = None) -> dict:
    """AuthZEN decision; fails closed."""
    result = authz("POST", "/access/v1/evaluation", {"subject": subject(claims), "action": {"name": action}, "resource": resource, "context": context or {}})
    return result if isinstance(result, dict) else {"decision": False, "context": {"error": "decision point unavailable"}}


def as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value]
    if isinstance(value, str) and value.startswith("["):
        return [str(v) for v in json.loads(value)]
    return [str(value)]


def entitlements(claims: dict) -> dict:
    """Token claims when the tenant delivers entitlements by token, otherwise the entitlements API."""
    if claims.get("authz_mode") == "token":
        attributes = claims.get("authz_attributes") or {}
        return {"source": "token", "roles": as_list(claims.get("authz_roles")), "groups": as_list(claims.get("authz_groups")),
                "permissions": as_list(claims.get("authz_permissions")), "deniedPermissions": as_list(claims.get("authz_denied")),
                "attributes": json.loads(attributes) if isinstance(attributes, str) else attributes}
    s = subject(claims)
    result = authz("GET", f"/v1/decision/entitlements/{quote(s['type'] + ':' + s['id'], safe='')}")
    if not isinstance(result, dict):
        return {"source": "unavailable", "roles": [], "groups": [], "permissions": [], "deniedPermissions": [], "attributes": {}}
    return {"source": "api", **{k: result.get(k) or ([] if k != "attributes" else {}) for k in ("roles", "groups", "permissions", "deniedPermissions", "attributes")}}


def has_permission(e: dict, permission: str, scope: str = "/") -> bool:
    """Granted by a role or group grant covering the scope, not denied by a group grant covering it."""
    want_type, _, want_action = permission.partition(":")

    def matches(granted: str) -> bool:
        pattern, _, at = granted.partition("@")
        t, _, a = pattern.partition(":")
        at = at or "/"
        covers = at == "/" or scope == at or scope.startswith(at.rstrip("/") + "/")
        return t in ("*", want_type) and a in ("*", want_action) and covers

    return any(map(matches, e["permissions"])) and not any(map(matches, e["deniedPermissions"]))


def order_resource(order: dict) -> dict:
    d = order["department"]
    return {"type": "order", "id": order["id"], "properties": {"department": d, "amount": order["amount"], "scope": f"/org/acme/{d}"}}


def forbidden(title: str, decision: dict | None = None) -> HTTPException:
    return HTTPException(403, {"title": title, "decisionId": ((decision or {}).get("context") or {}).get("id")})


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@app.get("/orders")
def list_orders(claims: Caller):
    e = entitlements(claims)
    if not has_permission(e, "order:read"):
        raise forbidden(f"Permission order:read required (entitlements from {e['source']}).")
    return list(ORDERS.values())


@app.get("/orders/{order_id}")
def get_order(order_id: str, claims: Caller):
    decision = evaluate(claims, "read", {"type": "order", "id": order_id})
    if not decision.get("decision"):
        raise forbidden(f"Not allowed to read order {order_id}.", decision)
    if order_id not in ORDERS:
        raise HTTPException(404)
    return ORDERS[order_id]


@app.post("/orders/{order_id}/approve")
def approve(order_id: str, claims: Caller, request: Request):
    order = ORDERS.get(order_id)
    if order is None:
        raise HTTPException(404)
    decision = evaluate(claims, "approve", order_resource(order), {"ip": client_ip(request)})
    if not decision.get("decision"):
        raise forbidden(f"Not allowed to approve order {order_id}.", decision)
    ORDERS[order_id] = {**order, "status": "approved"}
    return ORDERS[order_id]


@app.get("/orders/{order_id}/export", response_class=PlainTextResponse)
def export(order_id: str, claims: Caller, request: Request):
    order = ORDERS.get(order_id)
    if order is None:
        raise HTTPException(404)
    decision = evaluate(claims, "export", order_resource(order), {"ip": client_ip(request)})
    if not decision.get("decision"):
        raise forbidden(f"Not allowed to export order {order_id}.", decision)
    lines = []
    for obligation in (decision.get("context") or {}).get("obligations") or []:  # obligations must be honoured, or refuse
        if obligation.get("id") != "watermark":
            raise HTTPException(500, f"Unsupported obligation {obligation.get('id')}.")
        lines.append(f"# {(obligation.get('arguments') or {}).get('text', 'Confidential')}")
    lines += ["id,customer,department,amount,status", ",".join(str(order[k]) for k in ("id", "customer", "department", "amount", "status"))]
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/csv")


@app.get("/orders/{order_id}/actions")
def actions(order_id: str, claims: Caller, request: Request):
    """What the caller may do with one order, decided by Nexid in one AuthZEN batch. Public clients (mobile apps, SPAs)
    cannot ask Nexid themselves (authz.check is for confidential clients), so they ask the API. Hints for the UI only:
    every action is decided again when it is called."""
    order = ORDERS.get(order_id)
    if order is None:
        raise HTTPException(404)
    items = [("read", {"type": "order", "id": order_id}), ("approve", order_resource(order)), ("export", order_resource(order))]
    result = authz("POST", "/access/v1/evaluations", {
        "subject": subject(claims), "context": {"ip": client_ip(request)},
        "evaluations": [{"action": {"name": name}, "resource": resource} for name, resource in items]})
    evaluations = (result or {}).get("evaluations") or []  # fails closed: a missing decision is a denial
    out = []
    for i, (name, _) in enumerate(items):
        d = evaluations[i] if i < len(evaluations) and isinstance(evaluations[i], dict) else {}
        context = d.get("context") or {}
        out.append({"name": name, "allowed": d.get("decision") is True, "decisionId": context.get("id"),
                    "obligations": [o.get("id") for o in context.get("obligations") or []]})
    return {"order": order_id, "actions": out}


@app.get("/documents/{document_id}")
def document(document_id: str, claims: Caller):
    decision = evaluate(claims, "view", {"type": "document", "id": document_id})  # ReBAC: the schema permission
    if not decision.get("decision"):
        raise forbidden(f"Not allowed to view document {document_id}.", decision)
    return {"id": document_id, "title": f"Document {document_id}"}


@app.get("/me")
def me(claims: Caller):
    return {"subject": subject(claims), "client": claims.get("client_id") or claims.get("azp"), "scopes": claims.get("scope"),
            "entitlements": entitlements(claims)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="localhost", port=7302)
