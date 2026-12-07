"""Machine to machine: client credentials ("Examples · Orders worker", subject client:{id}, role order_viewer).

    python client_credentials.py
"""
import json

from nexid_examples import settings

token = settings.CachedClientCredentials("NEXID_WORKER_CLIENT_ID", "NEXID_WORKER_CLIENT_SECRET").get()
print("Access token claims:", json.dumps(settings.jwt_payload(token), indent=2))
# Expected: /me and /orders 200 (role order_viewer); approve 403 (machines hold no approver role)
for method, path in [("GET", "/me"), ("GET", "/orders"), ("POST", "/orders/o-1001/approve")]:
    print("\n" + settings.call_api(token, method, path))
