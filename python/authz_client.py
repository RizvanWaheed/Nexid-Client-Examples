"""Nexid Authorization from Python with plain HTTP (any AuthZEN 1.0 client works): decisions with authz.check
("Examples · Orders API"), management reads with authz.read ("Examples · Authorization admin").

    python authz_client.py
"""
import json

import requests

from nexid_examples import settings

CHECK = settings.CachedClientCredentials("NEXID_API_CLIENT_ID", "NEXID_API_CLIENT_SECRET", "authz.check")
READ = settings.CachedClientCredentials("NEXID_AUTHZ_ADMIN_CLIENT_ID", "NEXID_AUTHZ_ADMIN_CLIENT_SECRET", "authz.read authz.check")


def post(token: settings.CachedClientCredentials, path: str, body: dict) -> dict:
    response = requests.post(settings.ISSUER + path, json=body, timeout=settings.TIMEOUT, headers={"Authorization": f"Bearer {token.get()}"})
    if not response.ok:  # fail closed
        print(f"  {path} → {response.status_code} {response.text}")
        return {"decision": False}
    return response.json()


users = {"alice": settings.required("EXAMPLE_ALICE_ID"), "bob": settings.required("EXAMPLE_BOB_ID"), "carol": settings.required("EXAMPLE_CAROL_ID")}
orders = [("o-1001", "finance", 2500), ("o-1002", "finance", 25000), ("o-1003", "sales", 800)]
actions = ["read", "approve", "export"]


def order_resource(order_id: str, department: str, amount: int) -> dict:
    return {"type": "order", "id": order_id, "properties": {"department": department, "amount": amount, "scope": f"/org/acme/{department}"}}


print("AuthZEN /access/v1/evaluations — one batch per user (read · approve · export on each order)\n")
for name, user_id in users.items():
    evaluations = [{"action": {"name": a}, "resource": order_resource(*o)} for o in orders for a in actions]
    results = post(CHECK, "/access/v1/evaluations", {"subject": {"type": "user", "id": user_id}, "context": {"ip": "203.0.113.10"},
                                                     "evaluations": evaluations}).get("evaluations", [])
    cells = []
    for i, (order_id, _, _) in enumerate(orders):
        marks = []
        for j in range(len(actions)):
            r = results[i * len(actions) + j] if i * len(actions) + j < len(results) else {}
            obligations = ",".join(o["id"] for o in (r.get("context") or {}).get("obligations") or [])
            marks.append(("✔" if r.get("decision") else "✘") + (f"+{obligations}" if obligations else ""))
        cells.append(f"{order_id}: {' '.join(marks)}")
    print(f"{name:<6} " + "   ".join(cells))

revision = int(settings.optional("NEXID_AUTHZ_REBAC_REVISION", "0"))
edit = post(CHECK, "/access/v1/evaluation", {
    "subject": {"type": "user", "id": users["alice"]}, "action": {"name": "edit"}, "resource": {"type": "document", "id": "q3-forecast"},
    "options": {"consistency": {"mode": "at_least_as_fresh", "atLeastRevision": revision}}})
print(f"\nalice edit document q3-forecast (at least as fresh as revision {revision}): {'✔' if edit.get('decision') else '✘'}")

lookup = post(READ, "/v1/rebac/lookup-resources", {"resourceType": "document", "permission": "view", "subject": f"user:{users['bob']}"})
print("\nReBAC lookup-resources — documents bob can view:", json.dumps(lookup))

explain = post(READ, "/v1/decision/explain", {"subject": {"type": "user", "id": users["alice"]}, "action": {"name": "approve"},
                                              "resource": order_resource("o-1002", "finance", 25000)})
print("\nExplain — why may alice not approve o-1002 (25 000)?\n" + json.dumps(explain, indent=2))
