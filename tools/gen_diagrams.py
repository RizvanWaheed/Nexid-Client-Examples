#!/usr/bin/env python3
"""Generates and renders the Graphviz diagrams of the documentation.

    python3 docs/tools/gen_diagrams.py

1. Derives diagrams from the source code into docs/diagrams/src/generated/*.dot:
     service-dependencies   synchronous internal HTTP calls (typed service clients used by each service)
     event-topology         publishers → integration events → consumers (outbox Enqueue / EventHandler<T>)
     gateway-routes         public route prefixes → owning service (Gateway/Routing/ServiceRoutesRouting.cs)
     erd-<schema>           entity-relationship diagram per database schema (DbContext + entity classes)
     erd-overview           every schema and its tables
2. Renders every docs/diagrams/src/**/*.dot to docs/diagrams/svg/<name>.svg with the shared Nexid theme.

Requires Graphviz (`dot`) 2.40+. SVGs are committed, so GitHub renders the Markdown image links directly.
"""
from __future__ import annotations

import html
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
DIAG = REPO / "docs" / "diagrams"
GEN = DIAG / "src" / "generated"
SVG = DIAG / "svg"
FONT = "Inter"

# ----------------------------------------------------------------------------- palette (shared with hand-written diagrams)
TIERS = {  # tier: (fill, border, text)
    "edge": ("#FFF4E5", "#E07A00", "#6B3A00"),
    "core": ("#E7F1FA", "#0066CC", "#003366"),
    "auth": ("#E6F6F7", "#00838F", "#004D54"),
    "protocol": ("#F1EAFB", "#6A3BB8", "#3A1F6B"),
    "gov": ("#FDEDEC", "#C9190B", "#6B0D06"),
    "authz": ("#EAF6EC", "#2E7D32", "#1B4D1F"),
    "data": ("#F2F2F2", "#4F5255", "#222222"),
    "ext": ("#FFFFFF", "#8A8D90", "#3C3F42"),
}
SERVICE_TIER = {
    "gateway": "edge", "session": "core", "directory": "core", "tenant": "core", "appregistry": "core",
    "password": "auth", "totp": "auth", "passkey": "auth", "federation": "auth", "ldap": "auth", "kerberos": "auth",
    "oidc": "protocol", "oauth": "protocol", "saml": "protocol", "wsfed": "protocol", "ldapserver": "protocol", "radius": "protocol", "scim": "protocol",
    "governance": "gov", "audit": "gov", "privacy": "gov",
    "authz-decision": "authz", "authz-rbac": "authz", "authz-groups": "authz", "authz-abac": "authz", "authz-rebac": "authz",
}
TIER_LABEL = {"edge": "Edge", "core": "Identity core", "auth": "Authentication methods", "protocol": "Protocol services", "gov": "Governance and compliance", "authz": "Authorization (src/Services/Authz.*)"}
FOLDER_SERVICE = {"Auth.Password": "password", "Auth.Totp": "totp", "Auth.Passkey": "passkey", "Auth.Federation": "federation", "Auth.Ldap": "ldap",
                  "Auth.Kerberos": "kerberos", "Protocol.OAuth": "oauth", "Protocol.Oidc": "oidc", "Protocol.Saml": "saml",
                  "Protocol.WsFederation": "wsfed", "Protocol.LdapServer": "ldapserver", "Protocol.Radius": "radius", "Protocol.Scim": "scim",
                  "AppRegistry": "appregistry", "Protocol.Shared": "oidc"}
CLIENT_TARGET = {"ITenantClientClientContracts": "tenant", "IDirectoryClientClientContracts": "directory", "IProvisioningClientClientContracts": "directory", "ISessionClientClientContracts": "session",
                 "IPasswordClientClientContracts": "password", "ILdapClientClientContracts": "ldap", "IAppRegistryClientClientContracts": "appregistry", "ITotpClientClientContracts": "totp",
                 "IFederationClientClientContracts": "federation", "IAuditClientClientContracts": "audit", "IPrivacyClientClientContracts": "privacy", "OAuthRegistrarAdapters": "oauth"}

THEME = f'''
  graph [fontname="{FONT}" fontsize=11 bgcolor="transparent" pad=0.25 nodesep=0.35 ranksep=0.55 newrank=true
         labeljust=l labelloc=t fontcolor="#151515" splines=spline outputorder=edgesfirst];
  node  [fontname="{FONT}" fontsize=10.5 shape=box style="rounded,filled" fillcolor="#FFFFFF" color="#4F5255" penwidth=1.1 margin="0.14,0.07" fontcolor="#151515"];
  edge  [fontname="{FONT}" fontsize=9 color="#6A6E73" arrowsize=0.7 penwidth=1.0 fontcolor="#3C3F42"];
'''


def svc_folder(path: Path) -> str | None:
    parts = path.relative_to(SRC).parts
    if parts[0] == "Gateway":
        return "gateway"
    if parts[0] == "Services" and parts[1].startswith("Authz."):
        return "authz-" + parts[1][len("Authz."):].lower()
    if parts[0] == "Services":
        return FOLDER_SERVICE.get(parts[1], parts[1].lower())
    return None


def cs_files(root: Path):
    for f in root.rglob("*.cs"):
        s = str(f)
        if "/obj/" in s or "/bin/" in s:
            continue
        yield f


def identity_files():
    """Code of the identity services: src/Services without the authorization services (Authz.*)."""
    for f in cs_files(SRC / "Services"):
        if not f.relative_to(SRC / "Services").parts[0].startswith("Authz."):
            yield f


def authz_files():
    """Code of the authorization services: src/Services/Authz.*."""
    for root in sorted((SRC / "Services").glob("Authz.*")):
        yield from cs_files(root)


def q(s: str) -> str:
    return '"' + s.replace('"', '\\"') + '"'


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def svc_node(name: str, extra: str = "") -> str:
    fill, border, text = TIERS[SERVICE_TIER.get(name, "data")]
    return f'{q(name)} [label=<<b>{esc(name)}</b>{extra}> fillcolor="{fill}" color="{border}" fontcolor="{text}"];'


def legend(rows: list[tuple[str, str]], title: str = "Legend") -> str:
    """rows: (html swatch cell, label)."""
    cells = "".join(f'<tr>{sw}<td align="left">{esc(lbl)}</td></tr>' for sw, lbl in rows)
    return (f'subgraph cluster_legend {{ label=""; style="rounded,dashed"; color="#C7C7C7"; margin=8;\n'
            f'  legend [shape=plaintext style="" margin=0 label=<<table border="0" cellborder="0" cellspacing="3" cellpadding="1">'
            f'<tr><td colspan="2" align="left"><b>{esc(title)}</b></td></tr>{cells}</table>>]; }}')


def swatch(tier: str) -> str:
    fill, border, _ = TIERS[tier]
    return f'<td border="1" color="{border}" bgcolor="{fill}" width="24"> </td>'


# ----------------------------------------------------------------------------- generated: service dependencies
def gen_dependencies() -> str:
    edges: dict[tuple[str, str], set[str]] = defaultdict(set)
    for f in identity_files():
        svc = svc_folder(f)
        code = f.read_text(encoding="utf-8", errors="ignore")
        for iface, target in CLIENT_TARGET.items():
            if re.search(r"\b" + iface + r"\b", code) and svc != target:
                edges[(svc, target)].add(re.sub(r"(ClientContracts|Adapters)$", "", iface).lstrip("I").replace("Client", "").replace("Registrar", ""))
    # the gateway introspects sessions and proxies every public route
    edges[("gateway", "session")].add("introspect")
    # Nexid → authorization bridge (AuthorizationPlatformClient: token entitlements, access profile)
    for f in identity_files():
        if re.search(r"\bAddAuthorizationPlatform\(", f.read_text(encoding="utf-8", errors="ignore")):
            edges[(svc_folder(f), "authz-decision")].add("authorization bridge")
    for (a, b), via in authz_edges().items():
        edges[(a, b)] |= via
    services = sorted({s for e in edges for s in e} | set(SERVICE_TIER))
    out = ["digraph service_dependencies {", THEME, '  rankdir=TB; ranksep=0.9; nodesep=0.3; splines=true;',
           '  label=<<b>Synchronous service dependencies</b><br/><font point-size="9" color="#6A6E73">internal HTTP /internal/* with service tokens · generated from the typed service clients each service uses</font>>;']
    for tier in ["edge", "protocol", "auth", "core", "gov", "authz"]:
        fill, border, text = TIERS[tier]
        members = [s for s in services if SERVICE_TIER.get(s) == tier]
        out.append(f'  subgraph cluster_{tier} {{ label=<<b>{TIER_LABEL[tier]}</b>>; style="rounded,filled"; fillcolor="{fill}55"; color="{border}"; fontcolor="{text}"; margin=10;')
        for s in members:
            out.append("    " + svc_node(s))
        out.append("  }")
    # order the tiers top to bottom: edge → protocol → auth → core → governance
    order = ["gateway", "saml", "radius", "directory", "audit"]
    for a, b in zip(order, order[1:]):
        out.append(f'  {q(a)} -> {q(b)} [style=invis weight=10];')
    calls_in = defaultdict(int)
    for (a, b) in edges:
        calls_in[b] += 1
    for (a, b), via in sorted(edges.items()):
        hot = calls_in[b] >= 6
        out.append(f'  {q(a)} -> {q(b)} [color="{TIERS[SERVICE_TIER.get(b, "data")][1]}" penwidth={1.6 if hot else 1.0} tooltip={q(a + " → " + b + ": " + ", ".join(sorted(via)))}];')
    out.append(legend([(swatch(t), TIER_LABEL[t]) for t in ["edge", "core", "auth", "protocol", "gov", "authz"]] +
                      [('<td><font color="#6A6E73">→</font></td>', "calls (thicker: hot dependency, 6+ callers)")]))
    out.append("}")
    return "\n".join(out)


def authz_edges() -> dict[tuple[str, str], set[str]]:
    """Calls between the authorization services, from their code: engine clients, fact clients, the profile client."""
    edges: dict[tuple[str, str], set[str]] = defaultdict(set)
    engines = ["rbac", "groups", "abac", "rebac"]
    for f in authz_files():
        svc = svc_folder(f)
        code = f.read_text(encoding="utf-8", errors="ignore")
        if "IEngineClientAbstractions" in code and svc == "authz-decision":
            for e in engines:
                edges[(svc, "authz-" + e)].add("check · entitlements")
        if re.search(r"\bfacts\.GroupsOfAsync|GroupsOfAsync\(", code) and svc != "authz-groups":
            edges[(svc, "authz-groups")].add("group facts")
        if re.search(r"\bRolesOfAsync\(", code) and svc != "authz-rbac":
            edges[(svc, "authz-rbac")].add("role facts")
        if "RequireModel(" in code and svc != "authz-decision":
            edges[(svc, "authz-decision")].add("access profile")
    return edges


def gen_authz_dependencies() -> str:
    edges = authz_edges()
    for f in identity_files():
        if re.search(r"\bAddAuthorizationPlatform\(", f.read_text(encoding="utf-8", errors="ignore")):
            edges[(svc_folder(f), "authz-decision")].add("token entitlements" if svc_folder(f) == "oauth" else "access profile (console)")
    nodes = sorted({n for e in edges for n in e})
    out = ["digraph authz_dependencies {", THEME, '  rankdir=LR; ranksep=1.1; nodesep=0.4;',
           '  label=<<b>Authorization: service calls</b><br/><font point-size="9" color="#6A6E73">/internal/v1/* with authorization service tokens · generated from the engine, fact and profile clients each service uses</font>>;']
    fill, border, text = TIERS["authz"]
    out.append(f'  subgraph cluster_authz {{ label=<<b>{TIER_LABEL["authz"]}</b>>; style="rounded,filled"; fillcolor="{fill}55"; color="{border}"; fontcolor="{text}"; margin=12;')
    for n in nodes:
        if n.startswith("authz-"):
            out.append("    " + svc_node(n))
    out.append("  }")
    for n in nodes:
        if not n.startswith("authz-"):
            out.append("  " + svc_node(n))
    for (a, b), via in sorted(edges.items()):
        out.append(f'  {q(a)} -> {q(b)} [label={q(", ".join(sorted(via)))} color="{TIERS[SERVICE_TIER.get(b, "data")][1]}"];')
    out.append("}")
    return "\n".join(out)


# ----------------------------------------------------------------------------- generated: event topology
def integration_events() -> list[str]:
    names = []
    for f in cs_files(SRC / "SideCar"):
        names += re.findall(r"record\s+(\w+)\s*\([^;{]*?\)\s*:\s*IntegrationEventMessaging\b", f.read_text(encoding="utf-8", errors="ignore"), re.S)
    return sorted(set(names))


def event_map():
    known = set(integration_events())
    pubs: dict[str, set[str]] = defaultdict(set)
    subs: dict[str, set[str]] = defaultdict(set)
    for f in cs_files(SRC):
        svc = svc_folder(f) or ("every service" if "SideCar" in str(f) else None)
        if not svc:
            continue
        code = f.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"(?:Enqueue|PublishAsync)\(\s*new\s+(\w+)\s*\(", code):
            if m.group(1) in known:
                pubs[m.group(1)].add(svc)
        if svc == "every service":  # shared building blocks publish on behalf of every service (e.g. AuditPublisher)
            for m in re.finditer(r"new\s+(\w+)\s*\(", code):
                if m.group(1) in known and re.search(r"Publish|Enqueue|outbox", code):
                    pubs[m.group(1)].add(svc)
        for m in re.finditer(r":\s*EventHandlerMessaging<(\w+)>", code):
            if svc != "every service":
                subs[m.group(1)].add(svc)
    return sorted(known), pubs, subs


def node_colors(s: str) -> str:
    if s == "every service":
        return 'fillcolor="#F2F2F2" color="#4F5255" style="rounded,filled,dashed"'
    fill, border, text = TIERS[SERVICE_TIER.get(s, "data")]
    return f'fillcolor="{fill}" color="{border}" fontcolor="{text}"'


def gen_events() -> str:
    events, pubs, subs = event_map()
    out = ["digraph event_topology {", THEME, '  rankdir=LR; ranksep=1.6; nodesep=0.16;',
           '  label=<<b>Event topology</b><br/><font point-size="9" color="#6A6E73">transactional outbox bus.events · publishers → integration events → consumers · generated from Enqueue/PublishAsync and EventHandler&lt;T&gt;</font>>;']
    publishers = sorted({s for v in pubs.values() for s in v})
    consumers = sorted({s for v in subs.values() for s in v})
    out.append('  subgraph cluster_pub { label=<<b>Publishers</b>>; style="rounded,dashed"; color="#C7C7C7"; margin=10;')
    out += [f'    "p_{s}" [label=<<b>{esc(s)}</b>> {node_colors(s)}];' for s in publishers]
    out.append("  }")
    out.append('  subgraph cluster_bus { label=<<b>bus.events</b>  <font point-size="9">transactional outbox, numbered by the sequencer, consumed in commit order</font>>; style="rounded,filled"; fillcolor="#F7F7F8"; color="#4F5255"; margin=12;')
    out += [f'    "e_{e}" [label=<{esc(e)}> shape=cds style="filled" fillcolor="#FFFFFF" color="#4F5255" fontsize=9.5 height=0.34 margin="0.12,0.04"];' for e in events]
    out.append("  }")
    out.append('  subgraph cluster_sub { label=<<b>Consumers</b>>; style="rounded,dashed"; color="#C7C7C7"; margin=10;')
    out += [f'    "c_{s}" [label=<<b>{esc(s)}</b>> {node_colors(s)}];' for s in consumers]
    out.append("  }")
    for e in events:
        for s in sorted(pubs.get(e, ())):
            out.append(f'  "p_{s}" -> "e_{e}" [color="{TIERS[SERVICE_TIER.get(s, "data")][1]}"];')
        for s in sorted(subs.get(e, ())):
            out.append(f'  "e_{e}" -> "c_{s}" [color="#8A8D90"];')
    out.append("}")
    return "\n".join(out)


def gen_event_matrix() -> str:
    events, pubs, subs = event_map()
    services = [s for s in ["every service"] + list(SERVICE_TIER) if any(s in pubs.get(e, ()) or s in subs.get(e, ()) for e in events)]
    head = "".join(f'<td bgcolor="{TIERS[SERVICE_TIER.get(s, "data")][0]}" width="38"><font point-size="8.5" color="{TIERS[SERVICE_TIER.get(s, "data")][2]}"><b>{esc(s.replace("every service", "all"))}</b></font></td>' for s in services)
    rows = []
    for i, e in enumerate(events):
        bg = "#FFFFFF" if i % 2 else "#FAFAFA"
        cells = []
        for s in services:
            p, c = s in pubs.get(e, ()), s in subs.get(e, ())
            mark = ('<font color="#0066CC"><b>P</b></font>' if p else "") + ('<font color="#3E8635"><b>C</b></font>' if c else "")
            cells.append(f'<td bgcolor="{bg}">{mark or " "}</td>')
        rows.append(f'<tr><td align="left" bgcolor="{bg}"><font point-size="9.5">{esc(e)}</font></td>{"".join(cells)}</tr>')
    return ("digraph event_matrix {\n" + THEME +
            '  label=<<b>Event catalogue matrix</b><br/><font point-size="9" color="#6A6E73">P publishes · C consumes · "all" = published by shared building blocks on behalf of every service</font>>;\n'
            f'  m [shape=plaintext style="" margin=0 label=<<table border="1" cellborder="1" cellspacing="0" cellpadding="4" color="#D2D2D2">'
            f'<tr><td align="left" bgcolor="#F2F2F2"><b>Event</b></td>{head}</tr>{"".join(rows)}</table>>];\n}}')


# ----------------------------------------------------------------------------- generated: gateway routes
def gen_routes() -> str:
    code = (SRC / "Gateway/Nexid.Gateway/Routing/ServiceRoutesRouting.cs").read_text()
    consts = dict(re.findall(r'const string (\w+) = "([a-z-]+)"', (SRC / "SideCar/Authentication/Nexid.Auth.Application/ServiceNames.cs").read_text()))
    routes = []
    for m in re.finditer(r'new\(\s*\$?"([^"]+)"\s*,\s*ServiceNames\.(\w+)', code):
        path = m.group(1).replace("{Rest}", "**").replace("{{", "{").replace("}}", "}")
        routes.append((path, consts.get(m.group(2), m.group(2).lower())))
    groups = defaultdict(list)
    for path, svc in routes:
        seg = path.strip("/").split("/")
        key = "/" + "/".join(seg[:2]) if seg[0] in ("api", "v1") else "/" + seg[0]
        groups[key].append((path, svc))
    out = ["digraph gateway_routes {", THEME, '  rankdir=LR; ranksep=1.4; nodesep=0.08;',
           f'  label=<<b>Gateway routing map</b><br/><font point-size="9" color="#6A6E73">{len(routes)} YARP routes from Gateway/Routing/ServiceRoutesRouting.cs · public prefix → owning service</font>>;',
           '  gw [label=<<b>gateway</b><br/><font point-size="9">YARP · auth context · rate limits · CSRF</font>> fillcolor="#FFF4E5" color="#E07A00" fontcolor="#6B3A00" height=1.2];']
    targets = sorted({s for _, s in routes})
    for i, (g, items) in enumerate(sorted(groups.items())):
        rows = "".join(f'<tr><td align="left" port="r{j}"><font face="DejaVu Sans Mono" point-size="8.5">{esc(p)}</font></td></tr>' for j, (p, _) in enumerate(items))
        out.append(f'  g{i} [shape=plaintext style="" margin=0 label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="3" color="#C7C7C7" bgcolor="#FFFFFF" style="rounded">'
                   f'<tr><td align="left" bgcolor="#F2F2F2"><b>{esc(g)}</b></td></tr>{rows}</table>>];')
        out.append(f'  gw -> g{i} [arrowhead=none color="#C7C7C7"];')
        for j, (p, s) in enumerate(items):
            out.append(f'  g{i}:r{j}:e -> {q(s)} [color="{TIERS[SERVICE_TIER.get(s, "data")][1]}" arrowsize=0.55 penwidth=0.8];')
    for s in targets:
        out.append("  " + svc_node(s))
    out.append("}")
    return "\n".join(out)


# ----------------------------------------------------------------------------- generated: ERDs
CS_TO_PG = {"Guid": "uuid", "string": "text", "bool": "boolean", "int": "integer", "long": "bigint", "short": "smallint",
            "DateTimeOffset": "timestamptz", "DateTime": "timestamp", "DateOnly": "date", "TimeSpan": "interval", "decimal": "numeric",
            "double": "double", "byte[]": "bytea", "JsonDocument": "jsonb", "JsonElement": "jsonb", "uint": "bigint"}


def load_classes() -> dict[str, dict]:
    classes = {}
    for f in cs_files(SRC):
        code = f.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"public\s+(?:sealed\s+|abstract\s+|partial\s+)*class\s+(\w+)\s*(?::\s*([^{\n]+))?\s*\{", code):
            name = m.group(1)
            start = m.end()
            depth, i = 1, start
            while i < len(code) and depth:
                depth += {"{": 1, "}": -1}.get(code[i], 0)
                i += 1
            body = code[start:i]
            # only top-level properties of this class (skip nested blocks)
            props = re.findall(r"^\s{4}public\s+(?:required\s+|virtual\s+|override\s+)*([\w<>\[\]?,. ]+?)\s+(\w+)\s*\{\s*get;", body, re.M)
            enums = set(re.findall(r"public\s+enum\s+(\w+)", code))
            entry = {"props": props, "base": (m.group(2) or "").strip(), "file": f}
            classes.setdefault(name, entry)
            classes.setdefault("@all", {}).setdefault(name, []).append(entry)
    return classes


def class_for(classes: dict, name: str, near: Path) -> dict | None:
    """The definition of `name` closest to `near` (Group, Role, Policy exist in identity and authorization)."""
    candidates = classes.get("@all", {}).get(name, [])
    if not candidates:
        return None
    def shared(c):
        a, b = c["file"].parts, near.parts
        n = 0
        while n < min(len(a), len(b)) and a[n] == b[n]:
            n += 1
        return n
    return max(candidates, key=shared)


def load_enums() -> set[str]:
    names = set()
    for f in cs_files(SRC):
        names.update(re.findall(r"public\s+enum\s+(\w+)", f.read_text(encoding="utf-8", errors="ignore")))
    return names


def parse_contexts():
    contexts = []
    for f in cs_files(SRC / "Services"):  # identity and authorization (Authz.*) services
        code = f.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"class\s+(\w+DbContext\w*)\b[^{]*:\s*ServiceDbContext\w*", code)
        if not m:
            continue
        schema = re.search(r'SchemaName\s*=\s*"([^"]+)"', code)
        aliases = dict(re.findall(r"using\s+(\w+)\s*=\s*[\w.]*?\.(\w+)\s*;", code))
        sets = [(aliases.get(e, e), n) for e, n in re.findall(r"DbSet<(\w+)>\s+(\w+)", code)]
        code = re.sub(r"\b(" + "|".join(map(re.escape, aliases)) + r")\b", lambda m: aliases[m.group(1)], code) if aliases else code
        keys = {e: [k.strip().split(".")[-1] for k in ks.split(",")] for e, ks in
                re.findall(r"Entity<(\w+)>\([^;]*?HasKey\(x\s*=>\s*new\s*\{\s*([^}]+)\}", code, re.S)}
        for e, k in re.findall(r"Entity<(\w+)>\([^;]*?HasKey\(x\s*=>\s*x\.(\w+)\)", code, re.S):
            keys.setdefault(e, [k])
        # keys declared after other statements of an `e => { … }` block
        for e, body in re.findall(r"b\.Entity<(\w+)>\((.*?)\}\);", code, re.S):
            km = re.search(r"HasKey\(x\s*=>\s*(?:new\s*\{\s*([^}]+)\}|x\.(\w+))\)", body)
            if km and e not in keys:
                keys[e] = [k.strip().split(".")[-1] for k in (km.group(1) or km.group(2)).split(",")]
        # relationships: HasOne(x => x.Nav).WithMany(...).HasForeignKey(x => x.Fk) inside Entity<E>
        rels = []
        for block in re.finditer(r"b\.Entity<(\w+)>\((.*?)\n\s{8}\}\);|b\.Entity<(\w+)>\(e\s*=>\s*(e\.[^;]+);", code, re.S):
            ent = block.group(1) or block.group(3)
            text = block.group(2) or block.group(4)
            for r in re.finditer(r"HasOne(?:<(\w+)>)?\(\s*(?:x\s*=>\s*x\.(\w+))?\s*\)\s*\.With(Many|One)\([^)]*\)\s*\.HasForeignKey(?:<\w+>)?\(\s*x\s*=>\s*x\.(\w+)\s*\)", text):
                rels.append((ent, r.group(1) or r.group(2), r.group(3), r.group(4)))
        uniques = defaultdict(set)
        for e, body in re.findall(r"b\.Entity<(\w+)>\((.*?)\}\);", code, re.S):
            for cols in re.findall(r"HasIndex\(x\s*=>\s*(?:new\s*\{\s*([^}]+)\}|x\.(\w+))\)\s*\.IsUnique\(\)", body):
                for c in (cols[0] or cols[1]).split(","):
                    uniques[e].add(c.strip().split(".")[-1])
        lengths = {}
        for e, body in re.findall(r"b\.Entity<(\w+)>\((.*?)\}\);", code, re.S):
            for p, n in re.findall(r"Property\(x\s*=>\s*x\.(\w+)\)\.HasMaxLength\((\d+)\)", body):
                lengths[(e, p)] = n
        contexts.append({"name": m.group(1), "schema": schema.group(1) if schema else m.group(1).split("DbContext")[0].lower(),
                         "sets": sets, "keys": keys, "rels": rels, "uniques": uniques, "lengths": lengths, "service": svc_folder(f), "file": f})
    return contexts


def pg_type(t: str, enums: set[str]) -> str:
    t = t.strip()
    nullable = t.endswith("?")
    b = t.rstrip("?")
    if b in enums:
        return "text (enum)", nullable
    if re.match(r"^(List|IList|ICollection|IReadOnlyList|string\[\]|HashSet)<?string>?", b) or b == "string[]":
        return "text[]", nullable
    return CS_TO_PG.get(b, b), nullable


def is_scalar(t: str, classes: dict, enums: set[str]) -> bool:
    b = t.strip().rstrip("?")
    if b in CS_TO_PG or b in enums or b in ("string[]",) or re.match(r"^(List|IReadOnlyList|ICollection)<string>$", b):
        return True
    return False


def gen_erds() -> dict[str, str]:
    classes, enums = load_classes(), load_enums()
    contexts = parse_contexts()
    outputs = {}
    overview = ["digraph erd_overview {", THEME, '  rankdir=LR; nodesep=0.25; ranksep=0.5; packmode="array_u4"; pack=true;',
                '  label=<<b>Database: schemas and tables</b><br/><font point-size="9" color="#6A6E73">one database · one schema (PostgreSQL, SQL Server) or table prefix (Oracle, MySQL) per service · identity schemas also have data_protection_keys · authz_* schemas also have revisions and changes · generated from the DbContexts</font>>;']
    seen_schema = set()
    for ctx in sorted(contexts, key=lambda c: c["schema"]):
        schema = ctx["schema"]
        ents = [(e, n) for e, n in ctx["sets"] if e in classes and e not in ("EventEnvelopeMessaging", "DataProtectionKey")]
        local = {e: class_for(classes, e, ctx["file"]) for e, _ in ents}
        if not ents:
            continue
        tier = SERVICE_TIER.get(ctx["service"], "data")
        fill, border, text = TIERS[tier]
        names = {e for e, _ in ents}
        lines = [f"digraph erd_{schema} {{", THEME, '  rankdir=LR; nodesep=0.35; ranksep=0.9; splines=spline;',
                 f'  label=<<b>Schema {esc(schema)}</b>  <font point-size="9" color="#6A6E73">owned by the {esc(ctx["service"])} service · {len(ents)} tables · PK primary key · FK foreign key · UK unique index · generated from {esc(ctx["name"])}</font>>;',
                 '  node [shape=plaintext style="" margin=0];']
        for e, table in ents:
            pk = ctx["keys"].get(e, ["Id"])
            fks = {fk for (src, _, _, fk) in ctx["rels"] if src == e}
            rows = []
            for ptype, pname in local[e]["props"]:
                if not is_scalar(ptype, classes, enums):
                    continue
                t, nullable = pg_type(ptype, enums)
                if t == "text" and (e, pname) in ctx["lengths"]:
                    t = f"varchar({ctx['lengths'][(e, pname)]})"
                tags = []
                if pname in pk:
                    tags.append("PK")
                if pname in fks or (pname.endswith("Id") and pname[:-2] in names and pname not in pk):
                    tags.append("FK")
                if pname in ctx["uniques"].get(e, ()):
                    tags.append("UK")
                tag = " ".join(tags)
                name_html = f"<b>{esc(pname)}</b>" if "PK" in tags else esc(pname)
                null_html = '<font color="#8A8D90">null</font>' if nullable else ""
                tag_col = {"PK": "#C9190B", "FK": "#0066CC", "UK": "#6A3BB8"}.get(tags[0], "#3C3F42") if tags else "#3C3F42"
                tag_cell = f'<font point-size="8.5" color="{tag_col}">{tag}</font>' if tag else " "
                rows.append(f'<tr><td align="left" port="{pname}">{tag_cell}</td>'
                            f'<td align="left">{name_html}</td><td align="left"><font color="#6A6E73" point-size="8.5">{esc(t)}</font></td><td align="left">{null_html or " "}</td></tr>')
            lines.append(f'  {q(e)} [label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="3" color="{border}" bgcolor="#FFFFFF">'
                         f'<tr><td colspan="4" bgcolor="{fill}" align="left"><font color="{text}"><b>{esc(table)}</b></font> <font point-size="8" color="#6A6E73">{esc(e)}</font></td></tr>'
                         + "".join(rows) + "</table>>];")
        drawn = set()
        for (src, target, many, fk) in ctx["rels"]:
            tgt = target if target in names else next((n for n in names if fk == n + "Id"), None)
            if not tgt or tgt not in names:
                # navigation name differs from the type name: resolve from the property type
                nav_type = next((pt for pt, pn in local[src]["props"] if pn == target), None)
                tgt = nav_type.rstrip("?") if nav_type and nav_type.rstrip("?") in names else None
            if not tgt:
                continue
            drawn.add((src, fk))
            lines.append(f'  {q(src)}:{fk} -> {q(tgt)}:Id [dir=both arrowtail={"crowodot" if many == "Many" else "teeodot"} arrowhead=teetee color="{border}" penwidth=1.1];')
        for e in names:  # conventional FKs (XxxId) not configured explicitly
            for ptype, pname in local[e]["props"]:
                if pname.endswith("Id") and pname[:-2] in names and (e, pname) not in drawn and pname[:-2] != e:
                    lines.append(f'  {q(e)}:{pname} -> {q(pname[:-2])}:Id [dir=both arrowtail=crowodot arrowhead=teetee color="{border}" style=dashed penwidth=1.0];')
        lines.append("}")
        outputs[f"erd-{schema}"] = "\n".join(lines)
        if schema not in seen_schema:
            seen_schema.add(schema)
            rows = "".join(f'<tr><td align="left"><font point-size="9">{esc(t)}</font></td></tr>' for _, t in ents)
            overview.append(f'  s_{re.sub(r"[^a-z0-9]", "_", schema)} [shape=plaintext style="" margin=0 label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="3" color="{border}" bgcolor="#FFFFFF" style="rounded">'
                            f'<tr><td bgcolor="{fill}" align="left"><font color="{text}"><b>{esc(schema)}</b></font> <font point-size="8" color="#6A6E73">{esc(ctx["service"])}</font></td></tr>{rows}</table>>];')
    overview.append('  s_bus [shape=plaintext style="" margin=0 label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="3" color="#4F5255" bgcolor="#FFFFFF" style="rounded">'
                    '<tr><td bgcolor="#F2F2F2" align="left"><b>bus</b> <font point-size="8" color="#6A6E73">shared outbox</font></td></tr>'
                    '<tr><td align="left"><font point-size="9">events</font></td></tr><tr><td align="left"><font point-size="9">consumer_offsets</font></td></tr>'
                    '<tr><td align="left"><font point-size="9">dead_letters</font></td></tr></table>>];')
    overview.append("}")
    outputs["erd-overview"] = "\n".join(overview)
    return outputs


# ----------------------------------------------------------------------------- render
def inject_theme(dot: str) -> str:
    if "// no-theme" in dot or THEME.strip() in dot:
        return dot
    return re.sub(r"^(\s*(?:strict\s+)?(?:di)?graph\s+\w*\s*\{)", lambda m: m.group(1) + "\n" + THEME, dot, count=1, flags=re.M)


def render(dot_file: Path) -> Path:
    dot = inject_theme(dot_file.read_text(encoding="utf-8"))
    res = subprocess.run(["dot", "-Tsvg"], input=dot, capture_output=True, text=True)
    if res.returncode != 0:
        sys.exit(f"{dot_file}: {res.stderr.strip()}")
    svg = res.stdout
    svg = re.sub(r"<\?xml[^>]*>\s*|<!DOCTYPE[^>]*>\s*|<!--.*?-->\s*", "", svg, flags=re.S)
    m = re.search(r'<svg width="([\d.]+)pt" height="([\d.]+)pt"', svg)
    if m:
        w, h = float(m.group(1)), float(m.group(2))
        svg = svg.replace(m.group(0), f'<svg width="{w * 4 / 3:.0f}" height="{h * 4 / 3:.0f}" style="max-width:100%;height:auto"', 1)
    svg = svg.replace(f'font-family="{FONT}"', f'font-family="{FONT}, Segoe UI, Helvetica, Arial, sans-serif"')
    svg = svg.replace('font-family="DejaVu Sans Mono"', 'font-family="DejaVu Sans Mono, Consolas, Menlo, monospace"')
    svg = re.sub(r'<polygon fill="transparent" stroke="transparent"[^>]*/>\s*', "", svg, count=1)
    out = SVG / (dot_file.stem + ".svg")
    out.write_text(svg, encoding="utf-8")
    return out


def main():
    GEN.mkdir(parents=True, exist_ok=True)
    SVG.mkdir(parents=True, exist_ok=True)
    for old in GEN.glob("*.dot"):
        old.unlink()
    generated = {"service-dependencies": gen_dependencies(), "authz-dependencies": gen_authz_dependencies(), "event-topology": gen_events(), "event-matrix": gen_event_matrix(), "gateway-routes": gen_routes(), **gen_erds()}
    for name, text in generated.items():
        (GEN / f"{name}.dot").write_text(text + "\n", encoding="utf-8")
    sources = sorted((DIAG / "src").rglob("*.dot"))
    names = [s.stem for s in sources]
    dup = {n for n in names if names.count(n) > 1}
    if dup:
        sys.exit(f"duplicate diagram names: {dup}")
    for old in SVG.glob("*.svg"):
        if old.stem not in names:
            old.unlink()
    for s in sources:
        render(s)
    print(f"diagrams: {len(generated)} generated, {len(sources)} rendered → {SVG.relative_to(REPO)}")


if __name__ == "__main__":
    main()
