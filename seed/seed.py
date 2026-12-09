#!/usr/bin/env python3
"""
Seeds a local Nexid stack (Aspire or Docker Compose) with everything the client examples need, and writes the
resulting client ids, secrets and tokens to examples/.env.

    python3 examples/seed/seed.py                       # http://localhost:8080, tenant acme, bootstrap admin
    python3 examples/seed/seed.py --rotate-secrets      # issue new secrets/tokens even when .env already has them
    python3 examples/seed/seed.py --skip-authorization  # identity only (no Nexid Authorization data)

The script is idempotent: objects are looked up by name and reused. Secrets are only shown by Nexid once, so the
script keeps the values already in examples/.env and rotates a secret only when it is missing (or --rotate-secrets).

Standard library only (Python 3.10+). Talks to the public gateway only:
  * /api/auth/password/verify + /api/session/establish  -> administrator session cookie (as the console does)
  * /api/admin/**                                        -> users, groups, applications, protocols, SCIM
  * /connect/token (client credentials, authz.admin)     -> Nexid Authorization: profile, RBAC, Groups, ABAC, ReBAC
"""
from __future__ import annotations

import argparse
import base64
import http.cookiejar
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

EXAMPLES = Path(__file__).resolve().parent.parent
ENV_FILE = EXAMPLES / ".env"

# --------------------------------------------------------------------------------------------------------------------
# What the examples need. Ports: .NET 70xx, Node 71xx, Java 72xx, Python 73xx (see examples/README.md).
# --------------------------------------------------------------------------------------------------------------------
USER_PASSWORD_DEFAULT = "Examples-Pa55phrase!"

USERS = [
    # key, e-mail, display name, given, family, department, job title, ABAC approval limit
    ("alice", "alice@acme.test", "Alice Finance", "Alice", "Finance", "finance", "Finance manager", 10000),
    ("bob", "bob@acme.test", "Bob Sales", "Bob", "Sales", "sales", "Account executive", 1000),
    ("carol", "carol@acme.test", "Carol Contractor", "Carol", "Contractor", "sales", "Contractor", 0),
]
GROUPS = {"finance": ["alice"], "sales": ["bob", "carol"], "contractors": ["carol"]}

WEB_REDIRECTS = [
    "http://localhost:7001/signin-oidc",            # .NET OidcWebApp
    "http://localhost:7003/signin-oidc",            # .NET BlazorWebApp
    "http://localhost:7101/callback",               # Node web-express
    "http://localhost:7201/login/oauth2/code/nexid",  # Java web-login
    "http://localhost:7301/callback",               # Python flask-web
    "http://localhost:7601/callback",               # PHP web
    "http://localhost:7701/callback",               # Go web
    "http://localhost:7801/callback",               # Rust web
]
WEB_POST_LOGOUT = [
    "http://localhost:7001/signout-callback-oidc",
    "http://localhost:7003/signout-callback-oidc",
    "http://localhost:7101/",
    "http://localhost:7201/",
    "http://localhost:7301/",
    "http://localhost:7601/",
    "http://localhost:7701/",
    "http://localhost:7801/",
]
# Browser SPAs: node/spa (7103), angular (7403), react (7503). One public client, one redirect URI each.
SPA_REDIRECTS = ["http://localhost:7103/callback.html", "http://localhost:7403/callback", "http://localhost:7503/callback"]
SPA_POST_LOGOUT = ["http://localhost:7103/", "http://localhost:7403/", "http://localhost:7503/"]
NATIVE_REDIRECTS = ["http://127.0.0.1:7890/callback"]  # loopback (RFC 8252); the CLIs use the device flow
# Mobile apps (examples/mobile): one private-use URI scheme per app (RFC 8252 §7.1), so two example apps on one device
# never receive each other's redirects. Reverse-DNS names of a domain the publisher controls; the path is free.
MOBILE_SCHEMES = {
    "android-java": "com.nexid.examples.androidjava",
    "android-kotlin": "com.nexid.examples.androidkotlin",
    "ios-swift": "com.nexid.examples.iosswift",
    "react-native": "com.nexid.examples.reactnative",
    "flutter": "com.nexid.examples.flutter",
}
MOBILE_REDIRECTS = [f"{scheme}:/oauth2redirect" for scheme in MOBILE_SCHEMES.values()]
MOBILE_POST_LOGOUT = [f"{scheme}:/logout" for scheme in MOBILE_SCHEMES.values()]
KERBEROS_REDIRECTS = ["http://localhost:7006/signin-oidc"]
KERBEROS_POST_LOGOUT = ["http://localhost:7006/signout-callback-oidc"]

SAML_SPS = {
    # stack: (entity id, ACS URL, SLO URL)
    "dotnet": ("urn:nexid:examples:saml:dotnet", "http://localhost:7004/Saml2/Acs", "http://localhost:7004/Saml2/Logout"),
    "node": ("urn:nexid:examples:saml:node", "http://localhost:7104/saml/acs", "http://localhost:7104/saml/logout"),
    "java": ("urn:nexid:examples:saml:java", "http://localhost:7204/login/saml2/sso/nexid", "http://localhost:7204/logout/saml2/slo"),
    "python": ("urn:nexid:examples:saml:python", "http://localhost:7304/saml/acs", "http://localhost:7304/saml/sls"),
    "php": ("urn:nexid:examples:saml:php", "http://localhost:7604/saml/acs", "http://localhost:7604/saml/sls"),
    "go": ("urn:nexid:examples:saml:go", "http://localhost:7704/saml/acs", "http://localhost:7704/saml/slo"),
    "rust": ("urn:nexid:examples:saml:rust", "http://localhost:7804/saml/acs", "http://localhost:7804/saml/slo"),
}
WSFED_REALM = "urn:nexid:examples:wsfed:dotnet"
WSFED_REPLY = ["http://localhost:7005/signin-wsfed"]

# MCP server example (examples/dotnet/Nexid.Examples.McpServer): its RFC 8707 resource identifier and scopes.
MCP_RESOURCE = "http://localhost:7010/mcp"
# orders.read is listed for the MCP server too: it calls the Orders API on the user's behalf (token exchange), and an
# exchanged token never has more scopes than the one it replaces, so the user consents to it when signing in to the MCP server.
MCP_SCOPES = ["mcp:tools", "orders.read"]
ORDERS_RESOURCE = "http://localhost:7002"
ORDERS_SCOPES = ["orders.read"]

LDAP_ORGANIZATION = "orders"
LDAP_ATTRIBUTES = ["uid", "cn", "sn", "givenName", "mail", "displayName", "title", "departmentNumber", "memberOf", "nexidRole", "entryUUID"]
LDAP_SERVICE_ACCOUNT = "svc-orders"

# RADIUS NAS entries: the examples run on the host. Under Aspire the RADIUS listener sees 127.0.0.1; under Docker
# Compose it sees the Docker bridge gateway (an address in 172.16.0.0/12). Override with NEXID_RADIUS_NAS.
RADIUS_NAS_DEFAULT = ["127.0.0.1", "172.16.0.0/12"]

REBAC_SCHEMA = """definition user {}

definition group {
    relation member: user | group#member
}

definition folder {
    relation parent: folder
    relation viewer: user | group#member
    permission view = viewer + parent->view
}

definition document {
    relation parent: folder
    relation owner: user
    relation editor: user | group#member
    relation viewer: user | group#member
    permission edit = owner + editor
    permission view = viewer + edit + parent->view
}
"""


class SeedError(RuntimeError):
    pass


# --------------------------------------------------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------------------------------------------------
@dataclass
class Response:
    status: int
    body: Any
    text: str


class Http:
    """Small JSON client with a cookie jar (admin session) and optional bearer token."""

    def __init__(self, base: str, verbose: bool) -> None:
        self.base = base.rstrip("/")
        self.verbose = verbose
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.bearer: str | None = None
        self.headers: dict[str, str] = {}

    def request(self, method: str, path: str, body: Any = None, *, headers: dict[str, str] | None = None,
                form: dict[str, str] | None = None, ok: tuple[int, ...] = (200, 201, 204)) -> Response:
        url = path if path.startswith("http") else self.base + path
        data: bytes | None = None
        h = {"Accept": "application/json", **self.headers, **(headers or {})}
        if form is not None:
            data = urllib.parse.urlencode(form).encode()
            h["Content-Type"] = "application/x-www-form-urlencoded"
        elif body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        if self.bearer and "Authorization" not in h:
            h["Authorization"] = f"Bearer {self.bearer}"
        req = urllib.request.Request(url, data=data, method=method, headers=h)
        for attempt in range(4):
            try:
                with self.opener.open(req, timeout=30) as r:
                    status, raw = r.status, r.read()
                break
            except urllib.error.HTTPError as e:
                status, raw = e.code, e.read()
                if status in (502, 503, 504) and attempt < 3:
                    time.sleep(2 * (attempt + 1))
                    continue
                break
            except urllib.error.URLError as e:
                if attempt < 3:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise SeedError(f"{method} {url}: {e.reason}. Is the stack running?") from e
        text = raw.decode("utf-8", "replace")
        try:
            parsed = json.loads(text) if text else None
        except json.JSONDecodeError:
            parsed = None
        if self.verbose:
            print(f"  {method} {path} -> {status}")
        if status not in ok:
            detail = parsed.get("title") or parsed.get("detail") if isinstance(parsed, dict) else text[:300]
            raise SeedError(f"{method} {path} returned {status}: {detail}")
        return Response(status, parsed, text)

    def get(self, path: str, **kw: Any) -> Response:
        return self.request("GET", path, **kw)

    def post(self, path: str, body: Any = None, **kw: Any) -> Response:
        return self.request("POST", path, body, **kw)

    def put(self, path: str, body: Any = None, **kw: Any) -> Response:
        return self.request("PUT", path, body, **kw)

    def delete(self, path: str, **kw: Any) -> Response:
        return self.request("DELETE", path, **kw)


def items(body: Any) -> list[dict[str, Any]]:
    """Admin lists are either arrays or pages ({items, total, page, pageSize})."""
    if isinstance(body, list):
        return body
    if isinstance(body, dict):
        for key in ("items", "data", "results"):
            if isinstance(body.get(key), list):
                return body[key]
    return []


# --------------------------------------------------------------------------------------------------------------------
# .env
# --------------------------------------------------------------------------------------------------------------------
def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip().strip('"')
    return values


@dataclass
class Output:
    previous: dict[str, str]
    values: dict[str, str] = field(default_factory=dict)
    comments: dict[str, str] = field(default_factory=dict)

    def set(self, key: str, value: str | None, comment: str | None = None) -> None:
        if value is None:
            return
        self.values[key] = value
        if comment:
            self.comments[key] = comment

    def write(self, path: Path) -> None:
        lines = [
            "# Generated by examples/seed/seed.py. Contains client secrets for the local development stack only.",
            "# Every example reads these variables (or this file). Do not commit it.",
            "",
        ]
        for key, value in self.values.items():
            if key in self.comments:
                lines.append(f"# {self.comments[key]}")
            lines.append(f"{key}={value}")
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


# --------------------------------------------------------------------------------------------------------------------
# Seeder
# --------------------------------------------------------------------------------------------------------------------
class Seeder:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.http = Http(args.url, args.verbose)
        self.out = Output(read_env(ENV_FILE))
        self.user_ids: dict[str, str] = {}
        self.group_ids: dict[str, str] = {}
        self.client_ids: dict[str, str] = {}

    # ---------------------------------------------------------------- helpers
    def step(self, text: str) -> None:
        print(f"• {text}")

    def kept_or_rotated(self, key: str) -> str | None:
        """Secret already in .env, unless --rotate-secrets."""
        return None if self.args.rotate_secrets else self.out.previous.get(key)

    # ---------------------------------------------------------------- admin session
    def sign_in(self) -> None:
        self.step(f"Signing in as {self.args.admin_email} (tenant {self.args.tenant})")
        auth_headers = {"X-Tenant": self.args.tenant, "X-Nexid-Csrf": "1"}
        verified = self.http.post("/api/auth/password/verify",
                                  {"username": self.args.admin_email, "password": self.args.admin_password},
                                  headers=auth_headers).body
        assertion = (verified or {}).get("assertion")
        if not assertion:
            raise SeedError("Password sign-in did not return an assertion. Check the administrator e-mail and password.")
        established = self.http.post("/api/session/establish", {"assertion": assertion, "rememberMe": False},
                                     headers=auth_headers).body or {}
        if established.get("status") == "mfa_required":
            raise SeedError("The administrator has multi-factor authentication enabled. Use an administrator "
                            "without MFA for seeding (or reset MFA for the bootstrap administrator).")
        # Every later admin call: CSRF header + session cookie (set by /api/session/establish).
        self.http.headers["X-Nexid-Csrf"] = "1"

    # ---------------------------------------------------------------- directory
    def ensure_users(self) -> None:
        self.step("Users")
        password = self.args.user_password
        for key, email, display, given, family, department, title, _ in USERS:
            found = [u for u in items(self.http.get("/api/admin/users?" + urllib.parse.urlencode(
                {"search": email, "pageSize": 50})).body) if str(u.get("email", "")).lower() == email]
            if found:
                self.user_ids[key] = found[0]["id"]
                print(f"    {email} exists")
                continue
            created = self.http.post("/api/admin/users", {
                "email": email, "displayName": display, "givenName": given, "familyName": family,
                "department": department, "jobTitle": title, "adminRole": "None",
                "password": password, "sendInvitation": False,
            }).body
            self.user_ids[key] = created["id"]
            if created.get("passwordError"):
                raise SeedError(f"{email} was created but its password was refused: {created['passwordError']}. "
                                "Pass --user-password with a value that meets the tenant's password policy.")
            print(f"    {email} created")
        for key, email, *_ in USERS:
            self.out.set(f"EXAMPLE_{key.upper()}_ID", self.user_ids[key],
                         "User ids: subjects user:<id> in Nexid Authorization" if key == "alice" else None)
        self.out.set("EXAMPLE_USER_PASSWORD", password, "Password of alice@acme.test, bob@acme.test and carol@acme.test")

    def ensure_groups(self) -> None:
        self.step("Directory groups")
        existing = {g["name"]: g for g in items(self.http.get("/api/admin/groups").body)}
        for name, members in GROUPS.items():
            group = existing.get(name) or self.http.post("/api/admin/groups", {
                "name": name, "description": f"Examples: {name}", "requestable": False, "ownerUserId": None}).body
            gid = group["id"]
            self.group_ids[name] = gid
            detail = self.http.get(f"/api/admin/groups/{gid}").body or {}
            present = {str(m.get("userId") or m.get("id")) for m in detail.get("members", [])}
            missing = [self.user_ids[m] for m in members if self.user_ids[m] not in present]
            if missing:
                self.http.post(f"/api/admin/groups/{gid}/members", {"userIds": missing, "expiresAt": None}, ok=(200, 201, 204, 409))
            print(f"    {name}: {', '.join(members)}")

    # ---------------------------------------------------------------- applications
    def ensure_app(self, name: str, protocol: str, description: str) -> str:
        apps = items(self.http.get("/api/admin/apps").body)
        for app in apps:
            if app.get("displayName") == name:
                if app.get("protocol") != protocol:
                    raise SeedError(f"Application '{name}' exists with protocol {app.get('protocol')}, expected {protocol}. Delete it and re-run.")
                return app["id"]
        return self.http.post("/api/admin/apps", {"displayName": name, "description": description, "protocol": protocol}).body["id"]

    def set_policy(self, app_id: str, *, methods: str = "All", require_assignment: bool = True) -> None:
        self.http.put(f"/api/admin/apps/{app_id}/policy", {
            "mfaPolicy": "Optional", "mfaGroupIds": [], "allowedLoginMethods": methods,
            "requireAssignment": require_assignment, "ownerUserId": None, "enabled": True, "logoUrl": None})

    def ensure_app_role(self, app_id: str, name: str, description: str) -> str:
        for role in items(self.http.get(f"/api/admin/apps/{app_id}/roles").body):
            if role.get("name") == name:
                return role["id"]
        return self.http.post(f"/api/admin/apps/{app_id}/roles", {
            "name": name, "description": description, "requestable": False, "maxDurationDays": None, "privileged": False}).body["id"]

    def assign_to_groups(self, role_id: str, groups: list[str]) -> None:
        for group in groups:
            self.http.post(f"/api/admin/groups/{self.group_ids[group]}/roles", {"appRoleId": role_id}, ok=(200, 201, 204, 409))

    def assign_to_user(self, role_id: str, user: str) -> None:
        self.http.post(f"/api/admin/users/{self.user_ids[user]}/roles", {"appRoleId": role_id, "expiresAt": None}, ok=(200, 201, 204, 409))

    def ensure_oauth(self, app_id: str, prefix: str, kind: str, *, redirects: list[str] | None = None,
                     post_logout: list[str] | None = None, refresh: bool = True, device: bool = False,
                     authz_scopes: list[str] | None = None, resources: list[str] | None = None,
                     token_exchange: dict[str, Any] | None = None) -> None:
        settings = {"redirectUris": redirects or [], "postLogoutRedirectUris": post_logout or [],
                    "allowRefreshTokens": refresh, "allowDeviceFlow": device, "authorizationScopes": authz_scopes or [],
                    "resources": resources or [], **(token_exchange or {})}
        created = self.http.post(f"/api/admin/apps/{app_id}/oauth", {"kind": kind, **settings}).body or {}
        client_id = created.get("clientId")
        secret = created.get("clientSecret")
        if created.get("clientId") and (resources or token_exchange):  # registered without them: set them now
            self.http.put(f"/api/admin/apps/{app_id}/oauth", settings)
        if secret is None:  # existing client: bring its settings in line, keep or rotate the secret
            self.http.put(f"/api/admin/apps/{app_id}/oauth", settings)
            client_id = client_id or self.http.get(f"/api/admin/apps/{app_id}/oauth").body["clientId"]
            if kind in ("Web", "Machine"):
                secret = self.kept_or_rotated(f"{prefix}_CLIENT_SECRET")
                if secret is None:
                    secret = self.http.post(f"/api/admin/apps/{app_id}/oauth/secret").body["clientSecret"]
        self.client_ids[prefix] = client_id
        self.out.set(f"{prefix}_CLIENT_ID", client_id)
        if kind in ("Web", "Machine"):
            self.out.set(f"{prefix}_CLIENT_SECRET", secret)

    def ensure_api_resources(self) -> None:
        """RFC 8707 API resources: the MCP server example (examples/dotnet/Nexid.Examples.McpServer)."""
        self.step("API resources")
        existing = {r["identifier"]: r for r in items(self.http.get("/api/admin/api-resources").body)}
        for identifier, name, description, scopes in [
            (MCP_RESOURCE, "Examples · MCP server", "MCP server of examples/dotnet (tools over Streamable HTTP)", MCP_SCOPES),
            (ORDERS_RESOURCE, "Examples · Orders API", "Orders API of examples/ (as a target of token exchange)", ORDERS_SCOPES),
        ]:
            # The MCP server is opened to self-registered MCP clients (RFC 7591, client ID metadata documents).
            body = {"identifier": identifier, "name": name, "description": description, "scopes": scopes, "enabled": True,
                    "dynamicClients": identifier == MCP_RESOURCE}
            if identifier not in existing:
                self.http.post("/api/admin/api-resources", body)
            elif existing[identifier].get("id"):
                self.http.put(f"/api/admin/api-resources/{existing[identifier]['id']}", body)
        self.out.set("MCP_RESOURCE", MCP_RESOURCE)

    def ensure_ciba(self) -> None:
        """OpenID Connect CIBA: agents may ask this organisation's users for approval (push, My Account, e-mail)."""
        self.step("Agent approvals (CIBA)")
        self.http.put("/api/admin/oauth/ciba", {"enabled": True, "push": True, "email": True, "sms": False, "account": True,
                                               "requireBindingMessage": True, "defaultExpirySeconds": 300})

    def ensure_client_registration(self) -> None:
        """RFC 7591: MCP clients register with an initial access token; client ID metadata documents are accepted."""
        self.step("Client registration")
        self.http.put("/api/admin/oauth/registration",
                      {"mode": "token", "clientMetadataDocuments": True, "trustedClientDomains": [], "unusedClientDays": 30})
        tokens = items(self.http.get("/api/admin/oauth/registration/tokens").body)
        previous = self.out.previous.get("NEXID_REGISTRATION_TOKEN")
        comment = "Initial access token for RFC 7591 registration (Authorization: Bearer on POST /connect/register)"
        if previous and any(t.get("name") == "Examples · MCP clients" and t.get("usable") for t in tokens):
            self.out.set("NEXID_REGISTRATION_TOKEN", previous, comment)  # its value is shown only once: keep it
            return
        created = self.http.post("/api/admin/oauth/registration/tokens",
                                 {"name": "Examples · MCP clients", "expiresInDays": 30, "maxUses": None}).body
        self.out.set("NEXID_REGISTRATION_TOKEN", created["value"], comment)

    def ensure_oidc_clients(self) -> None:
        self.step("OpenID Connect / OAuth 2.0 clients")
        groups = list(GROUPS)

        web = self.ensure_app("Examples · Orders web", "Oidc", "Server-side web apps of examples/ (code + PKCE + secret)")
        self.set_policy(web)
        member = self.ensure_app_role(web, "member", "Can sign in to the Orders apps")
        approver = self.ensure_app_role(web, "approver", "Approves orders (role claim)")
        self.assign_to_groups(member, groups)
        self.assign_to_user(approver, "alice")
        self.ensure_oauth(web, "NEXID_WEB", "Web", redirects=WEB_REDIRECTS, post_logout=WEB_POST_LOGOUT,
                          authz_scopes=["authz.entitlements"])

        spa = self.ensure_app("Examples · Orders SPA", "Oidc", "Browser single-page app of examples/ (code + PKCE)")
        self.set_policy(spa)
        self.assign_to_groups(self.ensure_app_role(spa, "member", "Can sign in"), groups)
        self.ensure_oauth(spa, "NEXID_SPA", "SinglePage", redirects=SPA_REDIRECTS, post_logout=SPA_POST_LOGOUT,
                          authz_scopes=["authz.entitlements"])

        native = self.ensure_app("Examples · Orders CLI", "Oidc", "Native/CLI clients of examples/ (device flow)")
        self.set_policy(native)
        self.assign_to_groups(self.ensure_app_role(native, "member", "Can sign in"), groups)
        self.ensure_oauth(native, "NEXID_NATIVE", "Native", redirects=NATIVE_REDIRECTS, device=True,
                          authz_scopes=["authz.entitlements"], resources=[MCP_RESOURCE])

        # Mobile apps: public Native client, code + PKCE through the system browser, refresh tokens kept in the
        # Keychain / Keystore. They ask the Orders API (GET /orders/{id}/actions) what the user may do: a public client
        # never holds authz.check.
        mobile = self.ensure_app("Examples · Mobile", "Oidc", "Android, iOS, React Native and Flutter apps of examples/mobile (code + PKCE)")
        self.set_policy(mobile)
        self.assign_to_groups(self.ensure_app_role(mobile, "member", "Can sign in"), groups)
        self.ensure_oauth(mobile, "NEXID_MOBILE", "Native", redirects=MOBILE_REDIRECTS, post_logout=MOBILE_POST_LOGOUT,
                          authz_scopes=["authz.entitlements"])

        kerberos = self.ensure_app("Examples · Windows sign-in", "Oidc", "OIDC web app that only accepts Kerberos (SPNEGO) sign-in")
        self.set_policy(kerberos, methods="Kerberos")
        self.assign_to_groups(self.ensure_app_role(kerberos, "member", "Can sign in"), groups)
        self.ensure_oauth(kerberos, "NEXID_KERBEROS", "Web", redirects=KERBEROS_REDIRECTS, post_logout=KERBEROS_POST_LOGOUT)

        api = self.ensure_app("Examples · Orders API", "OAuth", "Resource server of examples/: asks Nexid Authorization (authz.check)")
        self.ensure_oauth(api, "NEXID_API", "Machine", refresh=False, authz_scopes=["authz.check"])

        # The MCP server's own client: it exchanges its callers' tokens (RFC 8693, delegation) for Orders API tokens.
        mcp = self.ensure_app("Examples · MCP server", "OAuth", "MCP server of examples/dotnet: token exchange to the Orders API")
        self.ensure_oauth(mcp, "NEXID_MCP", "Machine", refresh=False, resources=[ORDERS_RESOURCE],
                          token_exchange={"tokenExchange": True, "tokenExchangeMode": "delegation", "servedResources": [MCP_RESOURCE],
                                          "ciba": True, "cibaDeliveryMode": "poll"})

        worker = self.ensure_app("Examples · Orders worker", "OAuth", "Background job of examples/ (client credentials)")
        self.ensure_oauth(worker, "NEXID_WORKER", "Machine", refresh=False)

        admin = self.ensure_app("Examples · Authorization admin", "OAuth", "Configures Nexid Authorization for examples/ (authz.admin)")
        self.ensure_oauth(admin, "NEXID_AUTHZ_ADMIN", "Machine", refresh=False, authz_scopes=["authz.admin", "authz.read", "authz.check"])

        # Biometric API clients (examples/biometrics): a back end that registers subjects, enrolls, verifies and identifies.
        bio = self.ensure_app("Examples · Biometrics", "OAuth", "Biometric API client of examples/biometrics (biometrics.*)")
        self.ensure_oauth(bio, "NEXID_BIOMETRICS", "Machine", refresh=False,
                          authz_scopes=["biometrics.read", "biometrics.enroll", "biometrics.verify", "biometrics.identify", "biometrics.admin"])

        allowed = ",".join(self.client_ids[k] for k in ("NEXID_WEB", "NEXID_SPA", "NEXID_NATIVE", "NEXID_MOBILE", "NEXID_WORKER"))
        self.out.set("ORDERS_API_ALLOWED_CLIENTS", allowed,
                     "client_id/azp values the Orders APIs accept (user tokens carry no audience unless authz.* scopes are requested)")

    def ensure_saml(self) -> None:
        self.step("SAML 2.0 service providers")
        for stack, (entity_id, acs, slo) in SAML_SPS.items():
            app = self.ensure_app(f"Examples · SAML SP ({stack})", "Saml", f"SAML service provider of examples/{stack}")
            self.set_policy(app)
            self.assign_to_groups(self.ensure_app_role(app, "member", "Can sign in"), list(GROUPS))
            self.http.put(f"/api/admin/apps/{app}/saml", {
                "entityId": entity_id,
                "assertionConsumerServices": [{"url": acs, "index": 0, "isDefault": True, "binding": "Post"}],
                "singleLogoutUrl": slo, "singleLogoutBinding": "Redirect",
                "signingCertificates": [], "encryptionCertificate": None,
                "requireSignedRequests": False, "signResponse": True, "signAssertion": True, "encryptAssertion": False,
                "nameIdFormat": "EmailAddress", "nameIdClaim": None, "attributeProfile": "Basic",
                "assertionLifetimeMinutes": 5, "allowIdpInitiated": True, "defaultRelayState": None})
            self.out.set(f"NEXID_SAML_SP_ENTITY_ID_{stack.upper()}", entity_id)
        self.out.set("NEXID_SAML_IDP_METADATA", f"{self.http.base}/saml/{self.args.tenant}/metadata", "IdP metadata of the tenant")
        self.out.set("NEXID_SAML_IDP_ENTITY_ID", f"{self.http.base}/saml/{self.args.tenant}/metadata")
        self.out.set("NEXID_SAML_IDP_SSO_URL", f"{self.http.base}/saml/{self.args.tenant}/sso")
        self.out.set("NEXID_SAML_IDP_SLO_URL", f"{self.http.base}/saml/{self.args.tenant}/slo")

    def ensure_wsfed(self) -> None:
        self.step("WS-Federation relying party")
        app = self.ensure_app("Examples · WS-Federation RP (dotnet)", "WsFederation", "WS-Federation relying party of examples/dotnet")
        self.set_policy(app)
        self.assign_to_groups(self.ensure_app_role(app, "member", "Can sign in"), list(GROUPS))
        self.http.put(f"/api/admin/apps/{app}/wsfed", {"realm": WSFED_REALM, "replyUrls": WSFED_REPLY, "tokenType": "Saml20",
                                                       "nameIdClaim": "email", "tokenLifetimeMinutes": 60})
        self.out.set("NEXID_WSFED_REALM", WSFED_REALM)
        self.out.set("NEXID_WSFED_METADATA", f"{self.http.base}/wsfed/{self.args.tenant}/FederationMetadata/2007-06/FederationMetadata.xml")

    def ensure_ldap(self) -> None:
        self.step("LDAP application")
        app = self.ensure_app("Examples · LDAP directory", "Ldap", "LDAP clients of examples/ (bind + search)")
        self.set_policy(app)
        self.assign_to_groups(self.ensure_app_role(app, "member", "Visible in the LDAP subtree"), list(GROUPS))
        self.http.put(f"/api/admin/apps/{app}/ldap", {"organization": LDAP_ORGANIZATION, "releasedAttributes": LDAP_ATTRIBUTES,
                                                      "usersCanSearch": False})
        view = self.http.get(f"/api/admin/apps/{app}/ldap").body or {}
        accounts = [a for a in view.get("serviceAccounts", []) if a.get("name") == LDAP_SERVICE_ACCOUNT]
        password = self.kept_or_rotated("NEXID_LDAP_BIND_PASSWORD") if accounts else None
        if password is None:
            for account in accounts:  # the secret is shown once: replace the account to obtain a new one
                self.http.delete(f"/api/admin/apps/{app}/ldap/service-accounts/{account['id']}")
            created = self.http.post(f"/api/admin/apps/{app}/ldap/service-accounts", {"name": LDAP_SERVICE_ACCOUNT}).body
            accounts = [created["account"]]
            password = created["secret"]
        tenant_dn = f"dc={self.args.tenant},dc=nexid"
        self.out.set("NEXID_LDAP_URL", self.args.ldap_url, "ldap://localhost:3389 under Aspire, ldap://localhost:389 under Docker Compose")
        self.out.set("NEXID_LDAP_BASE_DN", f"o={LDAP_ORGANIZATION},{tenant_dn}")
        self.out.set("NEXID_LDAP_BIND_DN", accounts[0].get("bindDn") or f"cn={LDAP_SERVICE_ACCOUNT},o={LDAP_ORGANIZATION},{tenant_dn}")
        self.out.set("NEXID_LDAP_BIND_PASSWORD", password)

    def ensure_radius(self) -> None:
        self.step("RADIUS application")
        app = self.ensure_app("Examples · RADIUS (VPN)", "Radius", "RADIUS clients of examples/ (PAP + Message-Authenticator)")
        self.set_policy(app)
        role = self.ensure_app_role(app, "vpn-users", "Returned as Filter-Id")
        self.assign_to_groups(role, list(GROUPS))
        secret = self.out.previous.get("NEXID_RADIUS_SECRET") if not self.args.rotate_secrets else None
        secret = secret or secrets.token_urlsafe(24)
        info = self.http.get(f"/api/admin/apps/{app}/radius").body or {}
        clients = {c["address"]: c for c in info.get("clients", [])}
        for address in self.args.radius_nas:
            body = {"name": f"examples {address}", "address": address, "sharedSecret": secret, "requireMessageAuthenticator": True,
                    "mfaMode": "Challenge", "sendRolesAsFilterId": True, "enabled": True}
            if address in clients:
                self.http.put(f"/api/admin/apps/{app}/radius/clients/{clients[address]['id']}", body)
            else:
                self.http.post(f"/api/admin/apps/{app}/radius/clients", body)
        port = info.get("authenticationPort") or 1812
        self.out.set("NEXID_RADIUS_HOST", "127.0.0.1")
        self.out.set("NEXID_RADIUS_PORT", str(port))
        self.out.set("NEXID_RADIUS_SECRET", secret)

    def ensure_scim(self) -> None:
        self.step("SCIM provisioning client")
        name = "Examples SCIM client"
        token = self.kept_or_rotated("NEXID_SCIM_TOKEN")
        existing = [c for c in items(self.http.get("/api/admin/scim/clients").body) if c.get("name") == name]
        if existing and token:
            base_url = existing[0].get("baseUrl")
        else:
            for c in existing:
                self.http.delete(f"/api/admin/scim/clients/{c['id']}")
            created = self.http.post("/api/admin/scim/clients", {"name": name, "expiresInDays": 90}).body
            token, base_url = created["token"], created["client"].get("baseUrl")
        self.out.set("NEXID_SCIM_URL", base_url or f"{self.http.base}/scim/v2/{self.args.tenant}")
        self.out.set("NEXID_SCIM_TOKEN", token)

    # ---------------------------------------------------------------- Nexid Authorization
    def authz_token(self) -> str:
        cid, secret = self.out.values["NEXID_AUTHZ_ADMIN_CLIENT_ID"], self.out.values["NEXID_AUTHZ_ADMIN_CLIENT_SECRET"]
        basic = base64.b64encode(f"{urllib.parse.quote_plus(cid)}:{urllib.parse.quote_plus(secret)}".encode()).decode()  # RFC 6749 §2.3.1
        for attempt in range(5):  # a just-rotated secret can take a moment to reach every replica
            try:
                return self.http.post("/connect/token", form={"grant_type": "client_credentials", "scope": "authz.admin authz.read"},
                                      headers={"Authorization": f"Basic {basic}"}).body["access_token"]
            except SeedError:
                if attempt == 4:
                    raise
                time.sleep(2)
        raise SeedError("unreachable")

    def seed_authorization(self) -> None:
        self.step("Nexid Authorization (profile, RBAC, Groups, ABAC, ReBAC, bindings)")
        authz = Http(self.args.url, self.args.verbose)
        authz.bearer = self.authz_token()
        uid = {k: f"user:{v}" for k, v in self.user_ids.items()}
        worker = f"client:{self.client_ids['NEXID_WORKER']}"

        # Profile: all four models; entitlements as token claims for clients that request authz.entitlements.
        profile = authz.get("/v1/decision/profile").body or {}
        authz.put("/v1/decision/profile", {
            "enabledModels": ["rbac", "groups", "abac", "rebac"], "delivery": "token",
            "content": ["roles", "groups", "permissions", "attributes"], "attributes": ["department"],
            "includeInIdToken": False, "allTokens": False, "maxTokenBytes": 4096, "cacheSeconds": 3600,
            "version": profile.get("version")})

        # RBAC
        roles = [
            {"name": "order_viewer", "displayName": "Order viewer", "permissions": ["order:read"]},
            {"name": "order_approver", "displayName": "Order approver", "permissions": ["order:approve", "order:export"],
             "inherits": ["order_viewer"]},
            {"name": "report_reader", "displayName": "Report reader", "permissions": ["report:read"]},
        ]
        for role in roles:
            if authz.post("/v1/rbac/roles", role, ok=(200, 201, 409)).status == 409:
                authz.put(f"/v1/rbac/roles/{role['name']}", role)
        assignments = [
            ("group:sales", "order_viewer", "/"),
            ("group:finance", "order_viewer", "/"),
            (uid["alice"], "order_approver", "/org/acme/finance"),
            (uid["alice"], "report_reader", "/"),
            (worker, "order_viewer", "/"),
        ]
        for subject, role, scope in assignments:
            current = items(authz.get("/v1/rbac/assignments?" + urllib.parse.urlencode({"subject": subject, "role": role})).body)
            if not any(a.get("scope") == scope for a in current):
                authz.post("/v1/rbac/assignments", {"subject": subject, "role": role, "scope": scope, "reason": "examples/seed"})

        # Groups (the authorization platform's own groups; Nexid's directory groups can be synced with /v1/groups/sync)
        for name, members in GROUPS.items():
            authz.post("/v1/groups", {"name": name, "description": f"Examples: {name}"}, ok=(200, 201, 409))
            for member in members:
                authz.post(f"/v1/groups/{name}/members", {"member": uid[member]}, ok=(200, 201, 204, 409))
        grants = items(authz.get("/v1/groups/grants?group=sales").body) + items(authz.get("/v1/groups/grants?group=contractors").body)
        def has_grant(group: str, permission: str, effect: str) -> bool:
            return any(g.get("group") == group and g.get("permission") == permission and str(g.get("effect")).lower() == effect for g in grants)
        if not has_grant("sales", "report:read", "permit"):
            authz.post("/v1/groups/sales/grants", {"permission": "report:read", "reason": "examples/seed"})
        if not has_grant("contractors", "order:export", "deny"):
            authz.post("/v1/groups/contractors/grants", {"permission": "order:export", "effect": "deny", "reason": "examples/seed"})

        # ABAC: subject attributes + two policies
        for key, *_rest in USERS:
            department, limit = _rest[4], _rest[6]
            authz.put(f"/v1/abac/attributes/{uid[key]}", {"attributes": {"department": department, "approval_limit": limit}})
        policies = [
            {"name": "order_approval_limit", "description": "Approvers approve orders of their own department up to their limit",
             "resourceTypes": ["order"], "actions": ["approve"],
             "rules": [{"id": "own_department_within_limit", "effect": "permit",
                        "condition": "subject.department == resource.department && resource.amount <= subject.approval_limit"}]},
            {"name": "order_export_watermark", "description": "Exports leaving the corporate network carry a watermark",
             "resourceTypes": ["order"], "actions": ["export"],
             "rules": [{"id": "external_watermark", "effect": "permit",
                        "condition": "has(context.ip) && !ipInRange(context.ip, '10.0.0.0/8')",
                        "obligations": [{"id": "watermark", "arguments": {"text": "Confidential"}}]}]},
        ]
        for policy in policies:
            if authz.post("/v1/abac/policies", policy, ok=(200, 201, 409)).status == 409:
                authz.put(f"/v1/abac/policies/{policy['name']}", policy)

        # ReBAC: schema + relationships
        authz.put("/v1/rebac/schema", {"schema": REBAC_SCHEMA})
        writes = [
            f"group:finance#member@{uid['alice']}",
            f"group:sales#member@{uid['bob']}",
            "folder:finance#viewer@group:finance#member",
            "document:q3-forecast#parent@folder:finance",
            f"document:q3-forecast#owner@{uid['alice']}",
            f"document:price-list#editor@{uid['bob']}",
            "document:price-list#viewer@group:finance#member",
        ]
        revision = authz.post("/v1/rebac/tuples", {"writes": [{"operation": "touch", "tuple": t} for t in writes]}).body or {}

        # Decision point: which engines decide which resource types/actions
        bindings = [
            {"name": "orders", "resourceType": "order", "engines": ["rbac", "groups", "abac"], "algorithm": "deny_overrides",
             "description": "Orders: roles and group grants, ABAC obligations"},
            {"name": "order-approval", "resourceType": "order", "action": "approve", "engines": ["rbac", "abac"], "algorithm": "unanimous",
             "description": "Approval needs the role AND the ABAC limit"},
            {"name": "documents", "resourceType": "document", "engines": ["rebac"], "algorithm": "deny_overrides",
             "description": "Documents: relationships (ReBAC)"},
            {"name": "reports", "resourceType": "report", "engines": ["rbac", "groups"], "algorithm": "deny_overrides",
             "description": "Reports: roles and group grants"},
        ]
        existing = {b["name"]: b for b in items(authz.get("/v1/decision/bindings").body)}
        for binding in bindings:
            if binding["name"] in existing:
                current = existing[binding["name"]]
                authz.put(f"/v1/decision/bindings/{current['id']}", {**binding, "version": current.get("version")})
            else:
                authz.post("/v1/decision/bindings", binding)
        self.out.set("NEXID_AUTHZ_REBAC_REVISION", str(revision.get("revision", "")),
                     "Revision of the seeded relationships (use with consistency at_least_as_fresh)")

    # ---------------------------------------------------------------- run
    def run(self) -> None:
        base = self.http.base
        self.out.set("NEXID_ISSUER", base, "Public origin of Nexid: OIDC issuer, gateway for every API")
        self.out.set("NEXID_TENANT", self.args.tenant)
        self.sign_in()
        self.ensure_users()
        self.ensure_groups()
        self.ensure_api_resources()
        self.ensure_client_registration()
        self.ensure_ciba()
        self.ensure_oidc_clients()
        self.ensure_saml()
        self.ensure_wsfed()
        self.ensure_ldap()
        self.ensure_radius()
        self.ensure_scim()
        self.out.write(ENV_FILE)  # identity part is useful even if authorization fails below
        if not self.args.skip_authorization:
            self.seed_authorization()
            self.out.write(ENV_FILE)
        print(f"\nDone. Wrote {ENV_FILE.relative_to(EXAMPLES.parent)} ({len(self.out.values)} values).")
        print("Sign in to the examples as alice@acme.test, bob@acme.test or carol@acme.test with EXAMPLE_USER_PASSWORD.")


def main() -> int:
    env = read_env(ENV_FILE)
    p = argparse.ArgumentParser(description="Seed a local Nexid stack for examples/.")
    p.add_argument("--url", default=os.environ.get("NEXID_URL", env.get("NEXID_ISSUER", "http://localhost:8080")),
                   help="Public origin (gateway). Default http://localhost:8080")
    p.add_argument("--tenant", default=os.environ.get("NEXID_TENANT", "acme"))
    p.add_argument("--admin-email", default=os.environ.get("NEXID_ADMIN_EMAIL", "admin@acme.test"))
    p.add_argument("--admin-password", default=os.environ.get("NEXID_ADMIN_PASSWORD", "Nexid-Dev-Only-Pa55phrase!"))
    p.add_argument("--user-password", default=os.environ.get("EXAMPLE_USER_PASSWORD", env.get("EXAMPLE_USER_PASSWORD", USER_PASSWORD_DEFAULT)),
                   help="Password set for alice, bob and carol when they are created")
    p.add_argument("--ldap-url", default=os.environ.get("NEXID_LDAP_URL", env.get("NEXID_LDAP_URL", "ldap://localhost:3389")),
                   help="ldap://localhost:3389 (Aspire) or ldap://localhost:389 (Docker Compose)")
    p.add_argument("--radius-nas", nargs="+", default=os.environ.get("NEXID_RADIUS_NAS", " ".join(RADIUS_NAS_DEFAULT)).split(),
                   help="Source addresses/CIDRs of the RADIUS examples")
    p.add_argument("--rotate-secrets", action="store_true", help="Issue new client secrets, LDAP password and SCIM token")
    p.add_argument("--skip-authorization", action="store_true", help="Do not configure Nexid Authorization")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()
    try:
        Seeder(args).run()
        return 0
    except SeedError as e:
        print(f"\nseed failed: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
