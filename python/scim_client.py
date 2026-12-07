"""SCIM 2.0 provisioning (joiner → mover → leaver) against {issuer}/scim/v2/{tenant} with the bearer token nxscim_….

    python scim_client.py [--keep]
"""
import sys
import time
import uuid

import requests

from nexid_examples import settings

BASE = settings.required("NEXID_SCIM_URL").rstrip("/")
TOKEN = settings.required("NEXID_SCIM_TOKEN")
USER = "urn:ietf:params:scim:schemas:core:2.0:User"
ENTERPRISE = "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
GROUP = "urn:ietf:params:scim:schemas:core:2.0:Group"
PATCH = "urn:ietf:params:scim:api:messages:2.0:PatchOp"


def scim(method: str, path: str, body: dict | None = None, params: dict | None = None) -> dict:
    response = requests.request(method, f"{BASE}/{path}", json=body, params=params, timeout=settings.TIMEOUT, headers={
        "Authorization": f"Bearer {TOKEN}", "Accept": "application/scim+json", **({"Content-Type": "application/scim+json"} if body else {})})
    if not response.ok:
        error = response.json() if response.content else {}
        detail = " ".join(filter(None, [error.get("scimType"), error.get("detail")])) or response.text
        raise SystemExit(f"{method} {path} → {response.status_code}: {detail}")
    return response.json() if response.content else {}


def patch(*operations: dict) -> dict:
    return {"schemas": [PATCH], "Operations": list(operations)}


user_name = f"scim.python.{uuid.uuid4().hex[:8]}@acme.test"
config = scim("GET", "ServiceProviderConfig")
print(f"ServiceProviderConfig: patch={config.get('patch', {}).get('supported')}, "
      f"filter={config.get('filter', {}).get('supported')} (max {config.get('filter', {}).get('maxResults')})")

created = scim("POST", "Users", {
    "schemas": [USER, ENTERPRISE], "userName": user_name, "externalId": f"HR-{int(time.time()) % 100000}", "active": True,
    "displayName": "Pia Python", "name": {"givenName": "Pia", "familyName": "Python"},
    "emails": [{"value": user_name, "type": "work", "primary": True}], ENTERPRISE: {"department": "sales"}})
print(f"Created {user_name} (id {created['id']})")

found = scim("GET", "Users", params={"filter": f'userName eq "{user_name}"', "count": 1})
print(f"Filter userName eq → {(found.get('Resources') or [{}])[0].get('id')}")

scim("PATCH", f"Users/{created['id']}", patch({"op": "replace", "path": f"{ENTERPRISE}:department", "value": "finance"}))
print("Mover: department → finance")

group = scim("POST", "Groups", {"schemas": [GROUP], "displayName": f"scim-python-{uuid.uuid4().hex[:6]}", "members": [{"value": created["id"]}]})
print(f"Group {group['displayName']} with the user as member")
scim("PATCH", f"Groups/{group['id']}", patch({"op": "remove", "path": f'members[value eq "{created["id"]}"]'}))

scim("PATCH", f"Users/{created['id']}", patch({"op": "replace", "value": {"active": False}}))
print("Leaver: active=false (suspended; sessions and grants revoked)")

if "--keep" not in sys.argv:
    scim("DELETE", f"Groups/{group['id']}")
    scim("DELETE", f"Users/{created['id']}")
    print("Deleted the group and deprovisioned the user")
