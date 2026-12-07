"""Device authorization grant (RFC 8628) with the public Native client "Examples · Orders CLI".

    python device.py
"""
import json
import time

import requests

from nexid_examples import settings

client_id = settings.required("NEXID_NATIVE_CLIENT_ID")
response = requests.post(settings.discovery()["device_authorization_endpoint"], timeout=settings.TIMEOUT, data={
    "client_id": client_id, "scope": "openid profile email roles groups offline_access authz.entitlements"})
response.raise_for_status()
device = response.json()
print(f"\nTo sign in, open {device['verification_uri']} and enter the code {device['user_code']}")
if device.get("verification_uri_complete"):
    print(f"(or open {device['verification_uri_complete']})")
print("Waiting for approval…")

interval = max(int(device.get("interval", 5)), 1)
deadline = time.monotonic() + int(device.get("expires_in", 600))
tokens = None
while time.monotonic() < deadline:
    time.sleep(interval)
    try:
        tokens = settings.token_request({"grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                                         "device_code": device["device_code"], "client_id": client_id})
        break
    except settings.OAuthError as error:
        if error.error == "authorization_pending":
            continue
        if error.error == "slow_down":  # RFC 8628 §3.5
            interval += 5
            continue
        raise SystemExit(f"Sign-in failed: {error}")  # access_denied, expired_token, …
if tokens is None:
    raise SystemExit("The device code expired before it was approved.")

print(f"\nSigned in. Access token expires in {tokens.get('expires_in')} s.")
print("ID token claims:", json.dumps(settings.jwt_payload(tokens.get("id_token", "")), indent=2))
userinfo = requests.get(settings.discovery()["userinfo_endpoint"], headers={"Authorization": f"Bearer {tokens['access_token']}"}, timeout=settings.TIMEOUT)
print("UserInfo:", userinfo.text)
for path in ("/me", "/orders"):
    print("\n" + settings.call_api(tokens["access_token"], "GET", path))

if tokens.get("refresh_token"):
    renewed = settings.token_request({"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"], "client_id": client_id})
    print(f"\nRefreshed; refresh token rotated: {renewed.get('refresh_token') != tokens['refresh_token']}")
