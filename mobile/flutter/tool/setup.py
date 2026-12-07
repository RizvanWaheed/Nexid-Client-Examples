#!/usr/bin/env python3
"""Creates the Android and iOS projects of the Flutter example and wires AppAuth into them.

    cd examples/mobile/flutter && python3 tool/setup.py

1. flutter create --platforms android,ios . (keeps lib/ and pubspec.yaml)
2. Android: AppAuth's redirect scheme (manifest placeholder appAuthRedirectScheme), plain HTTP to localhost only.
3. iOS: plain HTTP to the local development stack only (NSAllowsLocalNetworking).
"""
import plistlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEME = "com.nexid.examples.flutter"

subprocess.run(["flutter", "create", "--org", "com.nexid.examples", "--project-name", "nexid_example_flutter",
                "--platforms", "android,ios", "."], cwd=ROOT, check=True)

# Android: the redirect scheme AppAuth's RedirectUriReceiverActivity listens on.
gradle = next((p for p in [ROOT / "android/app/build.gradle.kts", ROOT / "android/app/build.gradle"] if p.exists()), None)
if gradle is None:
    sys.exit("android/app/build.gradle(.kts) not found")
text = gradle.read_text()
if "appAuthRedirectScheme" not in text:
    line = (f'        manifestPlaceholders["appAuthRedirectScheme"] = "{SCHEME}"\n' if gradle.suffix == ".kts"
            else f"        manifestPlaceholders += [appAuthRedirectScheme: '{SCHEME}']\n")
    text = re.sub(r"(defaultConfig\s*\{\n)", r"\1" + line, text, count=1)
    gradle.write_text(text)

# Android: plain HTTP only to localhost (adb reverse); everything else HTTPS.
xml = ROOT / "android/app/src/main/res/xml/network_security_config.xml"
xml.parent.mkdir(parents=True, exist_ok=True)
xml.write_text("""<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false" />
    <domain-config cleartextTrafficPermitted="true">
        <domain includeSubdomains="false">localhost</domain>
        <domain includeSubdomains="false">127.0.0.1</domain>
    </domain-config>
</network-security-config>
""")
manifest = ROOT / "android/app/src/main/AndroidManifest.xml"
m = manifest.read_text()
if "networkSecurityConfig" not in m:
    m = m.replace("<application", '<application\n        android:networkSecurityConfig="@xml/network_security_config"\n        android:allowBackup="false"', 1)
    manifest.write_text(m)

# iOS: plain HTTP to the local development stack (http://localhost:8080 in the simulator).
info = ROOT / "ios/Runner/Info.plist"
with info.open("rb") as f:
    plist = plistlib.load(f)
plist.setdefault("NSAppTransportSecurity", {})["NSAllowsLocalNetworking"] = True
with info.open("wb") as f:
    plistlib.dump(plist, f)

print(f"Done. Redirect scheme {SCHEME}. Next: python3 ../configure.py --only flutter && flutter run")
