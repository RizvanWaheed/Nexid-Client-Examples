#!/usr/bin/env python3
"""Writes the settings of the mobile examples from examples/.env (written by examples/seed/seed.py).

    python3 examples/mobile/configure.py                       # every app; Orders API http://localhost:7002 (.NET)
    python3 examples/mobile/configure.py --orders-api http://localhost:7702

Each app reads a small JSON file bundled with it (git-ignored): the issuer, the public client id of
"Examples · Mobile" (NEXID_MOBILE_CLIENT_ID), the app's own redirect URIs, the scopes and the Orders API. Nothing
secret: a mobile app is a public client and holds no client secret.

The issuer must be the address Nexid calls itself (NEXID_ISSUER, http://localhost:8080 locally): the app checks that
the ID token's issuer matches. On the Android emulator or a USB device, forward the ports so that "localhost" reaches
the computer:  adb reverse tcp:8080 tcp:8080 && adb reverse tcp:7002 tcp:7002   (the iOS simulator shares the host's).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV_FILE = HERE.parent / ".env"

# app → (private-use URI scheme registered by the seed, where the app reads its settings)
APPS = {
    "android-java": ("com.nexid.examples.androidjava", "android-java/app/src/main/assets/nexid.json"),
    "android-kotlin": ("com.nexid.examples.androidkotlin", "android-kotlin/app/src/main/assets/nexid.json"),
    "ios-swift": ("com.nexid.examples.iosswift", "ios-swift/NexidExample/Nexid.json"),
    "react-native": ("com.nexid.examples.reactnative", "react-native/nexid.json"),
    "flutter": ("com.nexid.examples.flutter", "flutter/assets/nexid.json"),
}
SCOPE = "openid profile email roles groups offline_access authz.entitlements"


def read_env() -> dict[str, str]:
    if not ENV_FILE.exists():
        sys.exit(f"{ENV_FILE} not found: run `python3 examples/seed/seed.py` against the running stack first.")
    values = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("'\"")
    return values


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--orders-api", default="http://localhost:7002", help="Orders API the apps call (any of the 7 stacks)")
    ap.add_argument("--only", choices=sorted(APPS), action="append", help="configure only these apps")
    args = ap.parse_args()
    env = read_env()
    issuer, client_id = env.get("NEXID_ISSUER", "").rstrip("/"), env.get("NEXID_MOBILE_CLIENT_ID", "")
    if not issuer or not client_id:
        sys.exit("NEXID_ISSUER or NEXID_MOBILE_CLIENT_ID missing in examples/.env: run the seed again (it registers 'Examples · Mobile').")
    for name in args.only or APPS:
        scheme, target = APPS[name]
        config = {
            "issuer": issuer,
            "clientId": client_id,
            "redirectUri": f"{scheme}:/oauth2redirect",
            "postLogoutRedirectUri": f"{scheme}:/logout",
            "scope": SCOPE,
            "ordersApi": args.orders_api.rstrip("/"),
        }
        path = HERE / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        print(f"{name:15} → {path.relative_to(HERE)}")
    print(f"\nIssuer {issuer}, client {client_id}, Orders API {args.orders_api}.")
    print("Android: adb reverse tcp:8080 tcp:8080 && adb reverse tcp:" + args.orders_api.rsplit(":", 1)[-1].split("/")[0] + " tcp:" + args.orders_api.rsplit(":", 1)[-1].split("/")[0])


if __name__ == "__main__":
    main()
