#!/usr/bin/env python3
"""Generates the reference chapters of the documentation from the source code.

    python3 docs/tools/gen_reference.py

Writes docs/reference/*.md:
  admin-rest-api.md      /api/admin/**            (tenant administrators and auditors)
  account-rest-api.md    /api/account/**          (signed-in users)
  sign-in-api.md         /api/auth, /api/session, /api/onboarding (browser sign-in flows)
  protocol-endpoints.md  /connect, /saml, /wsfed, /scim (standards endpoints)
  internal-api.md        /internal/**             (service-to-service, never exposed)
  authorization-rest-api.md  src/Services/Authz.*: AuthZEN, decision, RBAC, Groups, ABAC, ReBAC (and their internal APIs)
  all-configuration.md   every *Options section, connection strings and environment variables

Endpoints are read from minimal-API route groups (MapAdminGroup/MapUserGroup/MapEdgeGroup/MapInternalGroup) and
MVC attributes; request and response schemas from C# records/classes; configuration from classes with a Section constant.
Re-run after changing endpoints, DTOs or options. The build script (build_site.py) runs it automatically.
"""
from __future__ import annotations

import re
from collections import OrderedDict, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
# The authorization platform: its services src/Services/Authz.<Model>, the SDK src/Sdk/Nexid.Authz.Client and its
# building blocks src/SideCar/Authorization/Nexid.Authz.*.
AUTHZ_SDK = SRC / "Sdk" / "Nexid.Authz.Client"
AUTHZ_ROOTS = [*sorted(p for p in (SRC / "Services").glob("Authz.*") if p.is_dir()), AUTHZ_SDK,
               *sorted(p for p in (SRC / "SideCar" / "Authorization").glob("Nexid.Authz.*") if p.is_dir())]
# Platform-neutral building blocks (Nexid.Common.*), read by both platforms.
COMMON = SRC / "SideCar" / "Common"


def is_authz(path: Path) -> bool:
    return any(root in path.parents for root in AUTHZ_ROOTS)


def authz_files(pattern: str = "*.cs"):
    for root in AUTHZ_ROOTS:
        yield from root.rglob(pattern)
OUT = REPO / "docs" / "reference"

PRIMITIVES = {"string", "int", "long", "short", "bool", "Guid", "DateTimeOffset", "DateTime", "DateOnly", "TimeSpan", "double",
              "decimal", "float", "byte", "Uri", "object", "JsonElement", "JsonNode", "JsonObject"}
SERVICE_TYPES = {"CancellationToken", "HttpContext", "HttpRequest", "HttpResponse", "ClaimsPrincipal", "CurrentUserSecurity", "TimeProvider",
                 "IFormCollection", "LinkGenerator", "IServiceProvider"}
JSON_TYPE = {"string": "string", "int": "integer", "long": "integer (int64)", "short": "integer", "bool": "boolean", "Guid": "string (uuid)",
             "DateTimeOffset": "string (date-time)", "DateTime": "string (date-time)", "DateOnly": "string (date)", "TimeSpan": "string (duration)",
             "double": "number", "decimal": "number", "float": "number", "byte": "integer", "Uri": "string (uri)", "object": "any",
             "JsonElement": "any JSON", "JsonNode": "any JSON", "JsonObject": "object", "byte[]": "string (base64)", "IFormFile": "file"}


# --------------------------------------------------------------------------- C# helpers
def strip_comments(code: str) -> str:
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.S)
    return re.sub(r"(?<![:/])//(?!/).*", "", code)  # keep /// doc comments and URLs


def balanced(text: str, start: int, open_ch="(", close_ch=")") -> tuple[str, int]:
    """text[start] == open_ch; returns (inner, index after closing)."""
    depth, i, in_str = 0, start, None
    while i < len(text):
        c = text[i]
        if in_str:
            if c == "\\" and in_str == '"':
                i += 2; continue
            if c == in_str:
                in_str = None
        elif c in "\"'":
            in_str = c
        elif c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return text[start + 1:i], i + 1
        i += 1
    return text[start + 1:], len(text)


def split_top(s: str, sep=",") -> list[str]:
    """Split at top-level separators; '<' / '>' count only as generic brackets (not in "=>", ">=", comparisons)."""
    parts, depth, angle, cur, in_str = [], 0, 0, [], None
    for i, c in enumerate(s):
        if in_str:
            cur.append(c)
            if c == in_str:
                in_str = None
            continue
        if c in "\"'":
            in_str = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "<" and i > 0 and (s[i - 1].isalnum() or s[i - 1] == "_") and i + 1 < len(s) and (s[i + 1].isalpha() or s[i + 1] in "(_["):
            angle += 1
        elif c == ">" and angle > 0 and s[i - 1] != "=":
            angle -= 1
        if c == sep and depth == 0 and angle == 0:
            parts.append("".join(cur)); cur = []
        else:
            cur.append(c)
    if "".join(cur).strip():
        parts.append("".join(cur))
    return [p.strip() for p in parts]


@dataclass
class Param:
    type: str
    name: str
    attrs: str = ""
    default: str | None = None


def parse_params(s: str) -> list[Param]:
    out = []
    for p in split_top(s):
        if not p:
            continue
        attrs = " ".join(re.findall(r"\[[^\]]*\]", p))
        p = re.sub(r"\[[^\]]*\]\s*", "", p).strip()
        default = None
        if "=" in p:
            p, default = [x.strip() for x in p.split("=", 1)]
        p = re.sub(r"^(this|params|ref|out|in)\s+", "", p)
        m = re.match(r"^(.+?)\s+@?(\w+)$", p)
        if m:
            out.append(Param(m.group(1).strip(), m.group(2), attrs, default))
    return out


def camel(name: str) -> str:
    return name[:1].lower() + name[1:] if name else name


def bare(t: str) -> str:
    return t.rstrip("?").strip()


# --------------------------------------------------------------------------- type model
@dataclass
class TypeDef:
    name: str
    kind: str  # record | class | enum
    fields: list[tuple[str, str, str]] = field(default_factory=list)  # (name, type, doc)
    values: list[str] = field(default_factory=list)
    doc: str = ""
    file: str = ""

    @property
    def wire(self) -> str:
        """JSON/OpenAPI schema name: [WireName("…")] if present, else the C# name without its folder suffix
        (types are named <Name><Folder>; see WireNames in the shared kernels)."""
        if self.file:
            src = (REPO / self.file).read_text(encoding="utf-8", errors="ignore")
            m = re.search(r'\[WireName\("(\w+)"\)\]\s*(?:\[[^\]]*\]\s*)*(?:public|internal)[^{(;]*?\b' + re.escape(self.name) + r'\b', src)
            if m:
                return m.group(1)
            ns = re.search(r"^namespace\s+([\w.]+)", src, re.M)
            seg = ns.group(1).rsplit(".", 1)[-1] if ns else ""
            if seg and self.name.endswith(seg) and len(self.name) > len(seg):
                return self.name[: -len(seg)]
        return self.name


def xml_doc(block: str) -> str:
    text = " ".join(re.findall(r"///\s?(.*)", block))
    text = re.sub(r"</?summary>", "", text)
    text = re.sub(r'<see cref="(?:\w+\.)*(\w+)"\s*/>', r"`\1`", text)
    text = re.sub(r"<(?:c|code)>(.*?)</(?:c|code)>", r"`\1`", text)
    text = re.sub(r"<paramref name=\"(\w+)\"\s*/>", r"`\1`", text)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()


def enum_default(value: str) -> str:
    """`EntitlementDelivery.Api` → `api` (enums are serialised as snake_case strings)."""
    m = re.fullmatch(r"[A-Z]\w*\.([A-Z]\w*)", value.strip())
    return re.sub(r"(?<!^)([A-Z])", r"_\1", m.group(1)).lower() if m else value


def load_types(authz: bool = False) -> dict[str, TypeDef]:
    types: dict[str, TypeDef] = {}
    for f in (authz_files() if authz else SRC.rglob("*.cs")):
        if "/obj/" in str(f) or "/bin/" in str(f):
            continue
        if not authz and is_authz(f):
            continue  # the authorization services have their own types (load_authz_types)
        raw = f.read_text(encoding="utf-8", errors="ignore")
        code = strip_comments(raw)
        for m in re.finditer(r"((?:\s*///.*\n)*)\s*(?:\[[^\]]*\]\s*)*(?:public|internal)\s+(?:sealed\s+|abstract\s+|partial\s+|readonly\s+)*record\s+(?:class\s+|struct\s+)?(\w+)(?:<[^>]*>)?\s*\(", code):
            name = m.group(2)
            inner, end = balanced(code, m.end() - 1)
            td = TypeDef(name, "record", doc=xml_doc(re.sub(r"<param\b[\s\S]*?</param>", "", m.group(1))), file=str(f.relative_to(REPO)))
            # <param name="X">…</param> of a positional record documents property X
            joined = " ".join(re.findall(r"///\s?(.*)", m.group(1)))
            param_docs = {pm.group(1): xml_doc("/// " + pm.group(2)) for pm in re.finditer(r'<param name="(\w+)">(.*?)</param>', joined)}
            for p in parse_params(inner):
                default = f"Default `{enum_default(p.default)}`." if p.default not in (None, "null") else ""
                td.fields.append((p.name, p.type, " ".join(s for s in (param_docs.get(p.name, ""), default) if s)))
            # extra properties declared in the record body
            rest = code[end:end + 4000]
            if rest.lstrip().startswith("{"):
                body, _ = balanced(rest, rest.index("{"), "{", "}")
                for pm in re.finditer(r"((?:\s*///.*\n)*)\s*public\s+(?!static|const)([\w<>\[\]?,. ]+?)\s+(\w+)\s*\{\s*get;\s*(?:init;|set;)", body):
                    td.fields.append((pm.group(3), pm.group(2).strip(), xml_doc(pm.group(1))))
            types.setdefault(name, td)
        for m in re.finditer(r"((?:\s*///.*\n)*)\s*(?:\[[^\]]*\]\s*)*public\s+(?:sealed\s+|partial\s+)*class\s+(\w+)\s*(?::[^{]*)?\{", code):
            name = m.group(2)
            if name in types:
                continue
            body, _ = balanced(code, m.end() - 1, "{", "}")
            props = [(pm.group(3), pm.group(2).strip(), xml_doc(pm.group(1)), (pm.group(4) or "").strip().rstrip(";"))
                     for pm in re.finditer(r"((?:\s*///.*\n)*)\s*public\s+(?!static|const|override|abstract|virtual)([\w<>\[\]?,. ]+?)\s+(\w+)\s*\{\s*get;\s*(?:private\s+|protected\s+|internal\s+)?(?:init;|set;)\s*\}(\s*=\s*[^;]+;)?", body)]
            if props:
                td = TypeDef(name, "class", doc=xml_doc(m.group(1)), file=str(f.relative_to(REPO)))
                td.fields = [(n, t, d) for n, t, d, _ in props]
                td.defaults = {n: dv.lstrip("= ").strip() for n, _, _, dv in props}  # type: ignore[attr-defined]
                types[name] = td
        for m in re.finditer(r"public\s+enum\s+(\w+)\s*(?::\s*\w+\s*)?\{([^}]*)\}", code):
            vals = [re.sub(r"\s*=.*", "", v, flags=re.S).strip() for v in re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", m.group(2), flags=re.S)).split(",")]
            types.setdefault(m.group(1), TypeDef(m.group(1), "enum", values=[v for v in vals if v], file=str(f.relative_to(REPO))))
    return types


TYPES: dict[str, TypeDef] = {}


def inner_types(t: str) -> list[str]:
    return [x for x in re.findall(r"[A-Za-z_]\w*", t) if x in TYPES]


def json_type(t: str) -> str:
    t = t.strip()
    nullable = t.endswith("?")
    b = bare(t)
    m = re.match(r"^(?:IReadOnlyList|IReadOnlyCollection|IEnumerable|ICollection|IList|List|HashSet|ISet|IReadOnlySet)<(.+)>$", b) or re.match(r"^(.+)\[\]$", b)
    if b == "byte[]":
        res = JSON_TYPE["byte[]"]
    elif m:
        res = f"array of {json_type(m.group(1))}"
    elif (dm := re.match(r"^(?:IReadOnlyDictionary|IDictionary|Dictionary)<\s*\w+\s*,\s*(.+)>$", b)):
        res = f"map of {json_type(dm.group(1))}"
    elif b in JSON_TYPE:
        res = JSON_TYPE[b]
    elif b in TYPES:
        td = TYPES[b]
        res = f"[{td.wire}](#{schema_anchor(b)})" + (" (enum)" if td.kind == "enum" else "")
    elif (gm := re.match(r"^(\w+)<(.+)>$", b)) and gm.group(1) in TYPES:
        res = f"[{TYPES[gm.group(1)].wire}](#{schema_anchor(gm.group(1))}) of {json_type(gm.group(2))}"
    else:
        res = re.sub(r"[A-Za-z_]\w*", lambda x: TYPES[x.group()].wire if x.group() in TYPES else x.group(), b)
    return res + (", nullable" if nullable else "")


def schema_anchor(name: str) -> str:
    return "schema-" + name.lower()


# --------------------------------------------------------------------------- endpoints
@dataclass
class Endpoint:
    method: str
    path: str
    group_kind: str
    service: str
    file: str
    handler: str
    path_params: list[Param] = field(default_factory=list)
    query: list[Param] = field(default_factory=list)
    body: Param | None = None
    form: list[Param] = field(default_factory=list)
    response: str | None = None
    status: str = "200"
    anonymous: bool = False
    rate_limit: str | None = None
    doc: str = ""


def service_of(path: Path) -> str:
    parts = path.relative_to(SRC).parts
    if parts[0] == "Gateway":
        return "gateway"
    if parts[0] == "Services" and parts[1].startswith("Authz."):
        return "authz-" + parts[1][len("Authz."):].lower()
    if parts[0] == "Sdk":
        return "authorization services"
    if parts[0] == "SideCar" and parts[1] == "Authorization":
        return "authorization services"
    name = parts[1] if parts[0] == "Services" else parts[1]
    return {"Auth.Password": "password", "Auth.Totp": "totp", "Auth.Passkey": "passkey", "Auth.Federation": "federation",
            "Auth.Ldap": "ldap", "Auth.Kerberos": "kerberos", "Protocol.OAuth": "oauth", "Protocol.Oidc": "oidc",
            "Protocol.Saml": "saml", "Protocol.WsFederation": "wsfed", "Protocol.LdapServer": "ldapserver",
            "Protocol.Radius": "radius", "Protocol.Scim": "scim", "AppRegistry": "appregistry", "Protocol.Shared": "oidc, oauth"}.get(name, name.lower())


def is_service_param(p: Param) -> bool:
    t = bare(p.type)
    base = re.sub(r"<.*>$", "", t)
    if "FromServices" in p.attrs or t in SERVICE_TYPES or base in {"IOptions", "IOptionsSnapshot", "IOptionsMonitor", "ILogger"}:
        return True
    if re.match(r"^I[A-Z]", base):
        return True
    if base in TYPES and TYPES[base].kind in ("record", "class", "enum"):
        return bool(re.search(r"(Service|Options|Settings|Context|Interactor|Client|Handler|Writer|Store)$", base))
    if base in PRIMITIVES or t.endswith("[]"):
        return False
    return True


def route_params(route: str) -> dict[str, str]:
    return {m.group(1).lower(): (m.group(2) or "string") for m in re.finditer(r"\{\*?(\w+)(?::(\w+))?[^}]*\}", route)}


def normalize_route(path: str) -> str:
    path = re.sub(r"\{(\*?\w+)(?::[^}]+)?\}", r"{\1}", path)
    path = re.sub(r"/+", "/", path)
    return path.rstrip("/") if len(path) > 1 else path


def find_method(code: str, name: str) -> tuple[str, list[Param], str, str] | None:
    m = re.search(r"((?:\s*///.*\n)*)\s*(?:private|public|internal)\s+static\s+(?:async\s+)?([\w<>\[\]?,. ()]+?)\s+" + re.escape(name) + r"\s*\(", code)
    if not m:
        return None
    params, end = balanced(code, m.end() - 1)
    nxt = re.search(r"\n\s*(?:private|public|internal)\s+static\s", code[end:])
    body = code[end:end + (nxt.start() if nxt else 6000)]
    return m.group(2).strip(), parse_params(params), body, xml_doc(m.group(1))


def response_type(ret: str) -> str | None:
    ret = ret.strip()
    m = re.match(r"^(?:Task|ValueTask)<(.+)>$", ret)
    if m:
        ret = m.group(1).strip()
    elif ret in ("Task", "ValueTask", "void"):
        return None
    if re.match(r"^(IResult|OutcomeCqrs|UnitCqrs|Results<.*>|.*HttpResult.*|Ok<.*>|NoContent|object|ActionResult.*|IActionResult)$", ret):
        return None
    return ret


def status_from(body: str, method: str, resp: str | None) -> str:
    codes = []
    for name, code in (("Results.Ok", "200"), ("TypedResults.Ok", "200"), ("Results.Created", "201"), ("TypedResults.Created", "201"),
                       ("Results.Accepted", "202"), ("Results.NoContent", "204"), ("TypedResults.NoContent", "204"),
                       ("Results.Redirect", "302"), ("Results.File", "200"), ("Results.Content", "200"), ("Results.Text", "200"), ("Results.Json", "200")):
        if name in body and code not in codes:
            codes.append(code)
    if not codes:
        codes = ["200"]
    return " / ".join(codes)


DISPATCH = re.compile(r"\bdispatcher\.(SendAsync|QueryAsync)\(\s*new\s+(\w+)\(")
REQUESTS: dict[tuple[str, str], dict] = {}


def load_requests() -> None:
    """CQRS requests: (namespace, name) -> result type and the handler's source (the endpoint only dispatches)."""
    for f in SRC.rglob("*.cs"):
        if "/Features/" not in str(f) or "/obj/" in str(f):
            continue
        code = f.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"public\s+sealed\s+record\s+(\w+)\b[^;]*?:\s*(ICommandCqrs|IQueryCqrs)<(.+)>\s*;", code, re.S)
        ns = re.search(r"^namespace\s+([\w.]+);", code, re.M)
        if not m or not ns:
            continue
        handler = f.with_name(handler_name(m.group(1), f.parent.name) + ".cs")
        hbody = strip_comments(handler.read_text(encoding="utf-8", errors="ignore")) if handler.exists() else ""
        REQUESTS[(ns.group(1), m.group(1))] = {"result": m.group(3).strip(), "handler_body": hbody}


def handler_name(request: str, folder: str) -> str:
    """Handler of a CQRS request: types end with their folder name (CreateCommandUsers → CreateCommandHandlerUsers)."""
    if folder and request.endswith(folder) and len(request) > len(folder):
        return request[: -len(folder)] + "Handler" + folder
    return request + "Handler"


def resolve_request(name: str, endpoint_source: str) -> dict | None:
    for ns in re.findall(r"^using\s+([\w.]+);", endpoint_source, re.M):
        if (ns, name) in REQUESTS:
            return REQUESTS[(ns, name)]
    return None


def load_endpoints() -> list[Endpoint]:
    if not REQUESTS:
        load_requests()
    eps: list[Endpoint] = []
    for f in sorted(SRC.rglob("*.cs")):
        sf = str(f)
        if "/obj/" in sf or "/bin/" in sf or "/tests/" in sf:
            continue
        raw = f.read_text(encoding="utf-8", errors="ignore")
        if ".Map" not in raw and "[Http" not in raw:
            continue
        code = strip_comments(raw)
        groups = {m.group(1): (m.group(2), m.group(3)) for m in re.finditer(r"var\s+(\w+)\s*=\s*\w+\.(Map\w*Group)\(\"([^\"]*)\"\)", code)}
        for m in re.finditer(r"\b(\w+)\.Map(Get|Post|Put|Patch|Delete|Methods)\(", code):
            var, verb = m.group(1), m.group(2)
            if var not in groups:
                continue
            kind, prefix = groups[var]
            args, end = balanced(code, m.end() - 1)
            parts = split_top(args)
            if len(parts) < 2 or not parts[0].startswith('"'):
                continue
            route = prefix + "/" + parts[0].strip('"').lstrip("/")
            methods = [verb.upper()] if verb != "Methods" else [x.split(".")[-1].upper().strip('"') for x in re.findall(r"HttpMethods\.\w+|\"[A-Z]+\"", parts[1])]
            handler_src = parts[-1]
            chain = code[end:end + 400].split(";")[0]
            anonymous = ".AllowAnonymous()" in chain
            rl = re.search(r"RequireRateLimiting\(\"?([\w.]+)\"?\)", chain)
            ret, params, body, doc, hname = None, [], handler_src, "", "inline"
            lm = re.match(r"^(?:static\s+)?(?:async\s+)?\(", handler_src)
            if lm:
                inner, _ = balanced(handler_src, handler_src.index("("))
                params = parse_params(inner)
            elif re.match(r"^\w+$", handler_src):
                hname = handler_src
                found = find_method(code, handler_src)
                if found:
                    ret, params, body, doc = found
            elif re.match(r"^\w+\s*=>", handler_src) or handler_src.startswith("()"):
                params = []
            dispatched = DISPATCH.search(body)
            if dispatched:
                req = resolve_request(dispatched.group(2), raw)
                if req:
                    ret = f"Task<{req['result']}>"
                    body = re.sub(r"(?<![\w.])OutcomeCqrs\.", "Results.", req["handler_body"])
            rp = route_params(route)
            for method in methods:
                ep = Endpoint(method, normalize_route(route), kind, service_of(f), str(f.relative_to(REPO)), hname,
                              anonymous=anonymous, rate_limit=rl.group(1) if rl else None, doc=doc)
                for p in params:
                    if p.name.lower() in rp:
                        ep.path_params.append(Param(rp[p.name.lower()] if rp[p.name.lower()] != "string" else bare(p.type), p.name))
                    elif "FromForm" in p.attrs or bare(p.type) in ("IFormFile", "IFormCollection") and bare(p.type) != "IFormCollection":
                        ep.form.append(p)
                    elif "FromQuery" in p.attrs:
                        ep.query.append(p)
                    elif "FromHeader" in p.attrs:
                        continue
                    elif is_service_param(p):
                        continue
                    elif "FromBody" in p.attrs or (bare(p.type) in TYPES and TYPES[bare(p.type)].kind != "enum"):
                        if method in ("POST", "PUT", "PATCH", "DELETE"):
                            ep.body = p
                        else:
                            ep.query.append(p)
                    else:
                        ep.query.append(p)
                for name in rp:  # route parameters not bound by the handler signature
                    if not any(x.name.lower() == name for x in ep.path_params):
                        ep.path_params.append(Param(rp[name] if rp[name] != "string" else "string", name))
                ep.response = response_type(ret) if ret else None
                ep.status = status_from(body, method, ep.response)
                eps.append(ep)
        # MVC controllers (OpenIddict passthrough endpoints)
        for m in re.finditer(r"\[((?:Http(?:Get|Post)\(\"~?/?[^\"]+\"\)\s*,?\s*)+)[^\]]*\]", code):
            for hm in re.finditer(r"Http(Get|Post)\(\"~?(/?[^\"]+)\"\)", m.group(1)):
                eps.append(Endpoint(hm.group(1).upper(), normalize_route("/" + hm.group(2).lstrip("/")), "Mvc", service_of(f),
                                    str(f.relative_to(REPO)), "controller", anonymous=True))
    # OpenIddict-handled endpoints without controller actions
    have = {(e.method, e.path) for e in eps}
    for f in SRC.rglob("*.cs"):
        if "/obj/" in str(f):
            continue
        t = f.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"Set(\w+?)EndpointUris?\(\"([^\"]+)\"\)", t):
            path = "/" + m.group(2).lstrip("/")
            if not any(p == path for _, p in have):
                eps.append(Endpoint("POST", path, "OpenIddict", service_of(f), str(f.relative_to(REPO)), "openiddict", anonymous=True))
                have.add(("POST", path))
    uniq = OrderedDict()
    for e in eps:
        uniq.setdefault((e.method, e.path), e)
    return list(uniq.values())


# --------------------------------------------------------------------------- summaries
VERB_WORDS = {"suspend", "reactivate", "deprovision", "rotate", "revoke", "approve", "reject", "cancel", "close", "start", "launch",
              "test", "sync", "verify", "export", "import", "reset", "enable", "disable", "decide", "complete", "confirm", "resend",
              "assign", "unassign", "refresh", "regenerate", "preview", "decline", "erase", "submit", "retry", "redeliver", "challenge",
              "register", "begin", "finish", "login", "logout", "enroll", "activate", "deactivate", "publish", "validate", "lookup", "resolve"}


def singular(w: str) -> str:
    w = w.replace("-", " ")
    if w.endswith("ies"):
        return w[:-3] + "y"
    if w.endswith("sses") or w.endswith("ches") or w.endswith("shes") or w.endswith("xes"):
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss") and not w.endswith("us"):
        return w[:-1]
    return w


ACRONYMS = {"mfa": "MFA", "totp": "TOTP", "scim": "SCIM", "saml": "SAML", "ldap": "LDAP", "oauth": "OAuth", "oidc": "OIDC", "sso": "SSO",
            "slo": "SLO", "radius": "RADIUS", "wsfed": "WS-Fed", "dsar": "DSAR", "siem": "SIEM", "idp": "IdP", "sp": "SP", "nas": "NAS",
            "acs": "ACS", "jwks": "JWKS", "url": "URL", "id": "ID", "csv": "CSV", "ip": "IP"}


def words(seg: str) -> str:
    return " ".join(ACRONYMS.get(w, w) for w in seg.replace("-", " ").replace("_", " ").split())


def _summarize(ep: Endpoint) -> str:
    raw = [s for s in ep.path.split("/") if s]
    skip = {"api", "admin", "account", "internal", "auth", "v2"}
    segs = [s for s in raw if s not in skip]
    if not segs:
        return f"{ep.method.capitalize()} root"
    last = segs[-1]
    ends_with_id = last.startswith("{")
    lits = [s for s in segs if not s.startswith("{")]
    if not lits:
        return f"{ep.method.capitalize()} {words(last.strip('{}'))}"
    word = lits[-1]
    first = word.split("-")[0]
    # parent resource: literal before the {id} that precedes `word`
    idx = segs.index(word) if word in segs else len(segs) - 1
    parent = None
    if idx >= 2 and segs[idx - 1].startswith("{") and not segs[idx - 2].startswith("{"):
        parent = singular(words(segs[idx - 2]))
    if ep.method == "GET":
        if ends_with_id:
            return f"Get {singular(words(word))}"
        if parent:
            return f"Get {words(word)} of {parent}"
        return f"List {words(word)}" if word.endswith("s") and not word.endswith("ss") else f"Get {words(word)}"
    if first in VERB_WORDS and not ends_with_id:
        text = words(word)
        text = text[:1].upper() + text[1:]
        return f"{text} {parent}" if parent and len(word.split("-")) == 1 else text
    if ep.method == "POST":
        if ends_with_id:
            return f"Post {singular(words(word))}"
        if parent and word.endswith("s"):
            return f"Add {singular(words(word))} to {parent}"
        return f"Create {singular(words(word))}" if word.endswith("s") else words(word)[:1].upper() + words(word)[1:]
    if ep.method in ("PUT", "PATCH"):
        if parent and not ends_with_id:
            return f"Update {words(word)} of {parent}"
        return f"Update {singular(words(word))}"
    if ep.method == "DELETE":
        if parent and ends_with_id:
            return f"Remove {singular(words(word))} from {parent}"
        return f"Delete {singular(words(word))}"
    return f"{ep.method} {words(word)}"



SUMMARY = {
    "DELETE /api/account/mfa/totp": "Remove the authenticator app", "DELETE /api/account/sessions/{id}": "Sign out a session",
    "DELETE /api/admin/apps/{appId}/radius/clients/{clientId}": "Delete a RADIUS client (NAS)", "DELETE /api/admin/apps/{id}": "Delete application",
    "DELETE /api/admin/ldap/{id}": "Delete LDAP connector", "DELETE /api/admin/scim/clients/{id}": "Delete SCIM client", "DELETE /api/admin/sessions/{id}": "Revoke a session",
    "GET /api/account/approvals": "List approvals waiting for me", "GET /api/account/catalog": "List requestable groups and roles",
    "GET /api/account/entitlements": "List my groups and roles", "GET /api/account/me": "Get my profile", "GET /api/account/mfa/totp": "Get authenticator app status",
    "GET /api/account/password": "Get password status", "GET /api/account/privacy/export": "Download my data", "GET /api/account/privacy/requests": "List my privacy requests",
    "GET /api/account/reviews": "List review items assigned to me", "GET /api/account/sessions": "List my sessions", "GET /api/account/passkeys": "List my passkeys",
    "GET /api/admin/apps": "List applications", "GET /api/admin/apps/{appId}/assignments": "List assignments of application",
    "GET /api/admin/apps/{appId}/ldap": "Get LDAP settings", "GET /api/admin/apps/{appId}/oauth": "Get OAuth/OIDC client settings",
    "GET /api/admin/apps/{appId}/radius": "Get RADIUS settings", "GET /api/admin/apps/{appId}/roles": "List roles of application",
    "GET /api/admin/apps/{appId}/saml": "Get SAML service provider settings", "GET /api/admin/apps/{appId}/wsfed": "Get WS-Federation settings",
    "GET /api/admin/apps/{id}": "Get application", "GET /api/admin/audit": "Search the audit log", "GET /api/admin/audit/export": "Export the audit log",
    "GET /api/admin/audit/verify": "Verify the audit hash chain", "GET /api/admin/ldap": "List LDAP connectors", "GET /api/admin/privacy/requests": "List privacy requests",
    "GET /api/admin/privacy/requests/{id}": "Get privacy request", "GET /api/admin/privacy/requests/{id}/export": "Download the data export of a request",
    "GET /api/admin/reports/entitlements": "Entitlement report", "GET /api/admin/reports/inactive": "Inactive users report", "GET /api/admin/reports/no-mfa": "Users without MFA report",
    "GET /api/admin/reports/privileged": "Privileged access report", "GET /api/admin/reports/summary": "Compliance summary",
    "GET /api/admin/saml/endpoints": "Get Nexid SAML endpoints and metadata URLs", "GET /api/admin/scim/clients": "List SCIM clients",
    "GET /api/admin/tenant": "Get tenant settings", "GET /api/admin/tenant/children": "List child tenants", "GET /api/admin/tenant/license": "Get plan and license",
    "GET /api/admin/users/{id}/entitlements": "List entitlements of user", "GET /api/admin/webhooks/{id}/deliveries": "List deliveries of webhook",
    "GET /api/admin/kerberos/realms": "List Kerberos realms", "GET /api/admin/sessions": "List sessions",
    "GET /api/auth/external/callback": "Identity provider callback", "GET /api/auth/external/{providerId}": "Start sign-in with an identity provider",
    "POST /api/auth/external/callback": "Identity provider callback (form post)",
    "GET /connect/authorize": "Authorization endpoint", "POST /connect/authorize": "Authorization endpoint (form post)",
    "GET /connect/endsession": "End-session (logout) endpoint", "POST /connect/endsession": "End-session (logout) endpoint (form post)",
    "GET /connect/userinfo": "UserInfo endpoint", "POST /connect/userinfo": "UserInfo endpoint (form post)",
    "GET /connect/verify": "Device verification page", "POST /connect/verify": "Approve or deny a device code",
    "POST /connect/device": "Device authorization endpoint", "POST /connect/introspect": "Token introspection", "POST /connect/revoke": "Token revocation",
    "POST /connect/token": "Token endpoint",
    "GET /internal/applications/reference": "Get the tenant reference application", "POST /internal/applications/reference": "Create the tenant reference application",
    "GET /internal/applications/{id}": "Get application", "POST /internal/applications/{id}/decide": "Policy decision for an application",
    "POST /internal/applications/{id}/protocol-key": "Register the protocol key of an application", "GET /internal/catalog/{kind}/{id}": "Resolve a catalog item",
    "GET /internal/identity-providers/public": "List identity providers shown on the login page", "GET /internal/ldap/enabled": "Is an LDAP connector enabled",
    "GET /internal/passwords/{userId}/exists": "Does the user have a password", "GET /internal/privacy/export/{userId}": "Export a user's data from this service",
    "GET /internal/provisioning/groups/{id}": "Get group (SCIM)", "GET /internal/provisioning/users/{id}": "Get user (SCIM)",
    "GET /internal/reports/applications": "Applications report data", "GET /internal/reports/entitlements": "Entitlements report data",
    "GET /internal/reports/users": "Users report data", "GET /internal/sessions/{id}/active": "Is the session active",
    "GET /internal/tenants/{ancestorId}/descendants/{descendantId}": "Is a tenant a descendant", "GET /internal/tenants/{id}": "Get tenant",
    "GET /internal/tenants/{id}/children": "List child tenants", "GET /internal/totp/{userId}/enabled": "Is the authenticator app enabled",
    "GET /internal/users/lookup": "Look up a user by name or e-mail", "GET /internal/users/{id}": "Get user", "GET /internal/users/{id}/claims-data": "Get claim source data of user",
    "GET /saml/{tenant}/metadata": "IdP metadata", "GET /saml/{tenant}/slo": "Single logout (HTTP-Redirect)", "POST /saml/{tenant}/slo": "Single logout (HTTP-POST)",
    "GET /saml/{tenant}/slo/start": "Start IdP-initiated logout", "GET /saml/{tenant}/sp/metadata": "SP metadata (Nexid as service provider)",
    "GET /saml/{tenant}/sso": "Single sign-on (HTTP-Redirect)", "POST /saml/{tenant}/sso": "Single sign-on (HTTP-POST)",
    "GET /saml/{tenant}/sso/init/{appId}": "IdP-initiated single sign-on", "POST /saml/{tenant}/sp/acs": "Assertion consumer service",
    "GET /scim/v2/{tenant}/Groups": "List or filter groups", "GET /scim/v2/{tenant}/Groups/{id}": "Get group", "GET /scim/v2/{tenant}/ResourceTypes": "Resource types",
    "GET /scim/v2/{tenant}/Schemas": "Schemas", "GET /scim/v2/{tenant}/ServiceProviderConfig": "Service provider configuration",
    "GET /scim/v2/{tenant}/Users": "List or filter users", "GET /scim/v2/{tenant}/Users/{id}": "Get user",
    "PATCH /scim/v2/{tenant}/Groups/{id}": "Patch group", "PATCH /scim/v2/{tenant}/Users/{id}": "Patch user",
    "PUT /scim/v2/{tenant}/Groups/{id}": "Replace group", "PUT /scim/v2/{tenant}/Users/{id}": "Replace user",
    "POST /scim/v2/{tenant}/Groups": "Create group", "POST /scim/v2/{tenant}/Users": "Create user",
    "DELETE /scim/v2/{tenant}/Groups/{id}": "Delete group", "DELETE /scim/v2/{tenant}/Users/{id}": "Delete user",
    "GET /wsfed/{tenant}/FederationMetadata/2007-06/FederationMetadata.xml": "Federation metadata", "POST /wsfed/{tenant}": "Passive sign-in / sign-out (form post)",
    "GET /wsfed/{tenant}": "Passive sign-in / sign-out",
    "PATCH /api/account/passkeys/{id}": "Rename a passkey", "POST /api/account/approvals/{id}": "Approve or reject a request",
    "POST /api/account/mfa/totp/enable": "Confirm and enable the authenticator app", "POST /api/account/mfa/totp/setup": "Start authenticator app set-up",
    "POST /api/account/passkeys": "Register a passkey", "POST /api/account/passkeys/options": "Get passkey registration options",
    "POST /api/account/password": "Change my password", "POST /api/account/privacy/requests": "Submit a privacy request",
    "POST /api/account/reviews/items/{id}": "Decide a review item", "POST /api/account/sessions/revoke-others": "Sign out all other sessions",
    "PUT /api/account/me": "Update my profile", "POST /api/account/access-requests": "Request access", "GET /api/account/access-requests": "List my access requests",
    "POST /api/admin/access-requests/{id}/decision": "Approve or reject an access request", "POST /api/admin/apps": "Register application",
    "POST /api/admin/apps/{appId}/oauth": "Configure the OAuth/OIDC client", "POST /api/admin/apps/{appId}/oauth/secret": "Regenerate the client secret",
    "POST /api/admin/apps/{appId}/radius/clients": "Add a RADIUS client (NAS)", "POST /api/admin/apps/{appId}/radius/clients/{clientId}/rotate-secret": "Rotate a RADIUS shared secret",
    "PUT /api/admin/apps/{appId}/radius/clients/{clientId}": "Update a RADIUS client (NAS)",
    "POST /api/admin/apps/{appId}/saml/metadata": "Import SP metadata", "POST /api/admin/saml/identity-providers/metadata": "Import IdP metadata",
    "POST /api/admin/ldap": "Create LDAP connector", "POST /api/admin/ldap/{id}/sync": "Synchronise now", "POST /api/admin/ldap/{id}/test": "Test the connection",
    "PUT /api/admin/ldap/{id}": "Update LDAP connector",
    "POST /api/admin/privacy/requests/{id}/complete": "Complete a privacy request", "POST /api/admin/privacy/requests/{id}/erase": "Erase the subject's personal data",
    "POST /api/admin/privacy/requests/{id}/reject": "Reject a privacy request", "POST /api/admin/privacy/requests/{id}/start": "Start processing a privacy request",
    "POST /api/admin/privacy/requests": "Record a privacy request", "POST /api/admin/reviews": "Create an access review campaign",
    "POST /api/admin/reviews/items/{itemId}": "Decide a review item", "POST /api/admin/reviews/{id}/close": "Close a review campaign",
    "GET /api/admin/reviews": "List access review campaigns", "GET /api/admin/reviews/{id}": "Get access review campaign",
    "POST /api/admin/saml/signing-key/rotate": "Rotate the tenant SAML signing key", "POST /api/admin/scim/clients": "Create SCIM client and token",
    "POST /api/admin/scim/clients/{id}/disable": "Disable SCIM client", "POST /api/admin/scim/clients/{id}/enable": "Enable SCIM client",
    "POST /api/admin/sessions/revoke": "Revoke sessions in bulk", "POST /api/admin/tenant/children": "Create a child tenant",
    "POST /api/admin/users/{userId}/password/reset-email": "Send a password reset e-mail", "POST /api/admin/users/{userId}/password/unlock": "Unlock a locked-out account",
    "POST /api/admin/webhooks/deliveries/{deliveryId}/retry": "Retry a webhook delivery", "POST /api/admin/webhooks/{id}/rotate-secret": "Rotate webhook signing secret",
    "POST /api/admin/webhooks/{id}/test": "Send a test event", "POST /api/admin/kerberos/realms": "Add Kerberos realm", "PUT /api/admin/kerberos/realms/{id}": "Update Kerberos realm",
    "DELETE /api/admin/kerberos/realms/{id}": "Delete Kerberos realm",
    "PUT /api/admin/tenant/branding": "Update branding", "PUT /api/admin/tenant/name": "Rename tenant", "PUT /api/admin/tenant/registration": "Update self-registration settings",
    "POST /api/admin/users/{id}/roles": "Assign a role to user", "DELETE /api/admin/users/{id}/roles/{assignmentId}": "Remove a role from user",
    "POST /api/auth/passkey/mfa/options": "Get passkey options for step-up", "POST /api/auth/passkey/mfa/verify": "Verify passkey as second factor",
    "POST /api/auth/passkey/options": "Get passkey sign-in options", "POST /api/auth/passkey/verify": "Sign in with a passkey",
    "POST /api/auth/password/confirm-email": "Confirm e-mail address", "POST /api/auth/password/forgot": "Request a password reset e-mail",
    "POST /api/auth/password/register": "Self-register an account", "POST /api/auth/password/reset": "Reset password with a token",
    "POST /api/auth/password/verify": "Sign in with password", "POST /api/auth/totp/recovery": "Use a recovery code", "POST /api/auth/totp/verify": "Verify authenticator code",
    "POST /api/onboarding/signup": "Sign up a new organisation", "POST /api/session/establish": "Establish the session after authentication",
    "POST /api/session/logout": "Sign out", "POST /api/session/pending": "Get the pending sign-in state",
    "POST /internal/directory-sync": "Apply an LDAP synchronisation batch", "POST /internal/entitlements/grant": "Grant an entitlement",
    "POST /internal/entitlements/revoke": "Revoke an entitlement", "POST /internal/groups/existing": "Filter existing group ids",
    "POST /internal/ldap/authenticate": "Authenticate against an LDAP connector", "POST /internal/oauth/clients": "Create an OAuth client",
    "POST /internal/passwords/{userId}": "Set initial password", "POST /internal/passwords/{userId}/confirmation-email": "Send confirmation e-mail",
    "POST /internal/passwords/{userId}/invitation": "Send invitation e-mail", "POST /internal/provisioning/groups/query": "Query groups (SCIM filter)",
    "POST /internal/provisioning/groups/{id}/delete": "Delete group (SCIM)", "POST /internal/provisioning/groups/{id}/replace": "Replace group (SCIM)",
    "POST /internal/provisioning/users/query": "Query users (SCIM filter)", "POST /internal/provisioning/users/{id}/delete": "Delete user (SCIM)",
    "POST /internal/provisioning/users/{id}/replace": "Replace user (SCIM)", "POST /internal/provisioning/groups": "Create group (SCIM)",
    "POST /internal/provisioning/users": "Create user (SCIM)", "POST /internal/sessions/introspect": "Introspect a session cookie",
    "POST /internal/sessions/{id}/revoke": "Revoke a session", "POST /internal/totp/{userId}/verify": "Verify a TOTP code",
    "POST /internal/users": "Create user", "POST /internal/users/brief": "Get brief user records", "POST /internal/users/{id}/email-confirmed": "Mark e-mail as confirmed",
}


def summarize(ep: Endpoint) -> str:
    return SUMMARY.get(f"{ep.method} {ep.path}") or _summarize(ep)


# --------------------------------------------------------------------------- rendering
def anchor_for(ep: Endpoint) -> str:
    return (ep.method + "-" + re.sub(r"[^a-z0-9]+", "-", ep.path.lower())).strip("-")


def resource_of(ep: Endpoint, prefix: str) -> str:
    rest = ep.path[len(prefix):].strip("/").split("/")
    segs = [s for s in rest if s and not s.startswith("{")]
    if not segs:
        return "general"
    if segs[0] == "apps" and len(segs) > 1 and segs[1] in ("ldap", "oauth", "radius", "wsfed", "saml", "roles", "claims", "policy", "assignments"):
        return f"apps/{{appId}}/{segs[1]}"
    if segs[0] == "users" and len(segs) > 1 and segs[1] == "password":
        return "users/{userId}/password"
    if segs[0] == "saml" and len(segs) > 1 and segs[1] == "identity-providers":
        return "saml/identity-providers"
    return segs[0]


RESOURCE_TITLES = {
    "users": "Users", "groups": "Groups", "apps": "Applications", "apps/{appId}/ldap": "Application protocol: LDAP",
    "apps/{appId}/oauth": "Application protocol: OAuth / OIDC client", "apps/{appId}/radius": "Application protocol: RADIUS",
    "apps/{appId}/wsfed": "Application protocol: WS-Federation", "apps/{appId}/saml": "Application protocol: SAML service provider",
    "apps/{appId}/roles": "Application roles", "audit": "Audit log", "webhooks": "SIEM webhooks", "identity-providers": "Identity providers (social and OIDC)",
    "saml": "SAML signing keys", "saml/identity-providers": "SAML identity providers", "ldap": "LDAP / Active Directory connectors",
    "kerberos": "Kerberos realms", "scim": "SCIM clients", "sessions": "Sessions", "tenant": "Tenant settings", "tenants": "Tenants",
    "reports": "Compliance reports", "reviews": "Access reviews", "access-requests": "Access requests", "privacy": "Privacy (DSAR)",
    "users/{userId}/password": "User passwords", "radius": "RADIUS", "mfa": "MFA (authenticator app)", "passkeys": "Passkeys",
    "password": "Password", "external-logins": "Linked sign-in providers", "general": "Profile and general", "totp": "TOTP",
    "passkey": "Passkeys", "external": "External identity providers", "onboarding": "Onboarding", "session": "Session",
}


def md_table(rows: list[list[str]], head: list[str]) -> str:
    esc = lambda s: str(s).replace("|", "\\|").replace("\n", " ")
    return "| " + " | ".join(head) + " |\n|" + "|".join("---" for _ in head) + "|\n" + "".join("| " + " | ".join(esc(c) for c in r) + " |\n" for r in rows)


def render_endpoint(ep: Endpoint, used: set[str], auth_text: str) -> str:
    out = [f'### {summarize(ep)}\n', f'<a id="{anchor_for(ep)}"></a>\n', f"```http\n{ep.method} {ep.path}\n```\n"]
    if ep.doc:
        out.append(ep.doc + "\n")
    auth = auth_text(ep) if callable(auth_text) else auth_text
    meta = [["Authorization", "anonymous" if ep.anonymous else auth], ["Service", f"`{ep.service}`"]]
    if ep.rate_limit:
        meta.append(["Rate limit", f"`{ep.rate_limit}`"])
    out.append(md_table(meta, ["", ""]))
    rows = []
    for p in ep.path_params:
        used.update(inner_types(p.type))
        rows.append([f"`{p.name}`", "path", json_type({"guid": "Guid", "int": "int", "long": "long", "bool": "bool"}.get(p.type, p.type)), "yes"])
    for p in ep.query:
        rows.append([f"`{camel(p.name)}`", "query", json_type(p.type), "no" if (p.type.endswith("?") or p.default is not None) else "yes"])
        used.update(inner_types(p.type))
    for p in ep.form:
        rows.append([f"`{p.name}`", "form", json_type(p.type), "no" if p.type.endswith("?") else "yes"])
    if rows:
        out.append("**Parameters**\n\n" + md_table(rows, ["Name", "In", "Type", "Required"]))
    if ep.body:
        used.update(inner_types(ep.body.type))
        out.append(f"**Request body** `application/json`: {json_type(ep.body.type)}\n")
    resp = ep.response
    if resp:
        used.update(inner_types(resp))
        out.append(f"**Response** `{ep.status}`: {json_type(resp)}\n")
    else:
        out.append(f"**Response** `{ep.status}`\n")
    return "\n".join(out)


def render_schemas(used: set[str]) -> str:
    seen, queue, out = set(), sorted(used), []
    while queue:
        n = queue.pop(0)
        if n in seen or n not in TYPES:
            continue
        seen.add(n)
        for _, t, _ in TYPES[n].fields:
            for x in inner_types(t):
                if x not in seen:
                    queue.append(x)
    for n in sorted(seen):
        td = TYPES[n]
        out.append(f'### {td.wire}\n\n<a id="{schema_anchor(n)}"></a>\n')
        if td.wire != n:
            out.append(f"C# type `{n}`.\n")
        if td.doc:
            out.append(td.doc + "\n")
        if td.kind == "enum":
            out.append("Enumeration, serialised as a string: " + ", ".join(f"`{v}`" for v in td.values) + ".\n")
        elif td.fields:
            out.append(md_table([[f"`{camel(fn)}`", json_type(ft), "no" if ft.strip().endswith("?") or fd.startswith("Default ") else "yes", fd] for fn, ft, fd in td.fields],
                                ["Property", "Type", "Required", "Description"]))
        else:
            out.append("_No properties._\n")
    return "\n".join(out)


# Section titles of the protocol page: the first path segment there is a protocol, not an admin resource.
PROTOCOL_TITLES = {"connect": "OpenID Connect and OAuth 2.0", "saml": "SAML 2.0", "wsfed": "WS-Federation", "scim": "SCIM 2.0",
                   ".well-known": "Discovery"}


def write_api(filename: str, title: str, summary: str, intro: str, eps: list[Endpoint], prefix: str, auth_text: str,
              titles: dict[str, str] | None = None):
    titles = titles or RESOURCE_TITLES
    by_res: dict[str, list[Endpoint]] = defaultdict(list)
    for e in sorted(eps, key=lambda e: (resource_of(e, prefix), e.path, ["GET", "POST", "PUT", "PATCH", "DELETE"].index(e.method) if e.method in ["GET", "POST", "PUT", "PATCH", "DELETE"] else 9)):
        by_res[resource_of(e, prefix)].append(e)
    used: set[str] = set()
    lines = [f"---\ntitle: {title}\nsummary: {summary}\nkind: reference\n---\n", f"# {title}\n", intro.strip() + "\n",
             f"> [!NOTE]\n> This reference is generated from the source by `docs/tools/gen_reference.py`. It lists {len(eps)} endpoints.\n"]
    lines.append("## Overview\n")
    lines.append(md_table([[f"[{titles.get(r, r)}](#{re.sub(r'[^a-z0-9]+', '-', ('resource ' + r).lower()).strip('-')})",
                            ", ".join(sorted({e.method for e in v})), str(len(v))] for r, v in by_res.items()], ["Resource", "Methods", "Endpoints"]))
    for r, v in by_res.items():
        lines.append(f"## {titles.get(r, r)}\n")
        lines.append(f'<a id="{re.sub(r"[^a-z0-9]+", "-", ("resource " + r).lower()).strip("-")}"></a>\n')
        lines.append(md_table([[f"`{e.method}`", f"[`{e.path}`](#{anchor_for(e)})", summarize(e)] for e in v], ["Method", "Path", "Summary"]))
        for e in v:
            lines.append(render_endpoint(e, used, auth_text))
    schemas = render_schemas(used)
    if schemas:
        lines.append("## Schemas\n")
        lines.append(schemas)
    (OUT / filename).write_text("\n".join(lines), encoding="utf-8")
    return len(eps)


# --------------------------------------------------------------------------- authorization services (src/Services/Authz.*)
AUTHZ_SERVICES = {"Decision": "authz-decision", "Rbac": "authz-rbac", "Groups": "authz-groups", "Abac": "authz-abac", "Rebac": "authz-rebac"}
AUTHZ_POLICY = {
    "Management": lambda m: "`authz.read`" if m == "GET" else "`authz.admin` (or role `authz-admin`)",
    "Check": lambda m: "`authz.check` (or `authz.admin`)",
    "AuthZen": lambda m: "`authz.check` (or `authz.admin`)",
    "Entitlements": lambda m: "`authz.check` (or `authz.admin`)",
    "Explain": lambda m: "`authz.read`",
    "Self": lambda m: "any token of the tenant (audience `nexid-authz`)",
    "Internal": lambda m: "authorization service token (`Authz:Internal:SigningKey`)",
}
AUTHZ_TITLES = {"access": "AuthZEN access evaluation", "decision": "Decision point: bindings, settings, decision log, explain",
                "profile": "Access-control profile", "entitlements": "Entitlements", "rbac": "RBAC — roles, assignments, separation of duty",
                "groups": "Groups — groups, members, grants, sync", "abac": "ABAC — policies, settings, attributes",
                "rebac": "ReBAC — schema, relationships, check, expand, lookup", "internal": "Internal (service-to-service)",
                "metadata": "Metadata"}


def load_authz_types() -> dict[str, TypeDef]:
    """Types of the authorization platform only (names such as GroupView exist in both platforms)."""
    return load_types(authz=True)


def load_authz_requests() -> dict[str, str]:
    out = {}
    for f in authz_files():
        if "/obj/" in str(f):
            continue
        for m in re.finditer(r"public\s+sealed\s+record\s+(\w+)\b[^;{]*?:\s*(ICommandCqrs|IQueryCqrs)<(.+?)>\s*;", strip_comments(f.read_text(encoding="utf-8", errors="ignore")), re.S):
            out[m.group(1)] = m.group(3).strip()
    return out


def load_authz_endpoints() -> list[Endpoint]:
    requests = load_authz_requests()
    eps = []
    for folder, service in AUTHZ_SERVICES.items():
        for f in sorted((SRC / "Services" / f"Authz.{folder}").rglob("Endpoints/**/*.cs")):
            raw = f.read_text(encoding="utf-8", errors="ignore")
            head = re.search(r"/// <summary>(GET|POST|PUT|DELETE|PATCH) <c>([^<]+)</c>: (.+?)</summary>", raw)
            if not head:
                continue
            method, path, summary = head.group(1), head.group(2).split("?")[0], head.group(3).strip()
            code = strip_comments(raw)
            group = re.search(r"app\.(\w+)\(\)", code)
            kind = group.group(1) if group else "Anonymous"
            ep = Endpoint(method, normalize_route(path), kind, service, str(f.relative_to(REPO)), "inline",
                          anonymous=".AllowAnonymous()" in code, doc=summary.rstrip(".") + ".")
            mm = re.search(r"\.Map(?:Get|Post|Put|Delete|Patch)\(\s*\"[^\"]*\"\s*,", code)
            params = []
            if mm:
                lam = code.index("(", mm.end())
                inner, _ = balanced(code, lam)
                params = parse_params(inner)
            rp = route_params(path)
            for prm in params:
                t = bare(prm.type)
                if prm.name.lower() in rp:
                    ep.path_params.append(Param(bare(prm.type), prm.name))
                elif t in ("IDispatcherCqrs", "CancellationToken", "ICallerSecurity", "HttpRequest") or t.startswith("IOptions"):
                    continue
                elif t in TYPES and TYPES[t].kind != "enum" and method in ("POST", "PUT", "PATCH"):
                    ep.body = prm
                else:
                    ep.query.append(prm)
            for name in rp:
                if not any(x.name.lower() == name for x in ep.path_params):
                    ep.path_params.append(Param("string", name))
            dispatched = DISPATCH.search(code)
            if dispatched and dispatched.group(2) in requests:
                result = requests[dispatched.group(2)]
                if result != "OutcomeCqrs":
                    ep.response = response_type(f"Task<{result}>")
            elif "MapChanges" in code:
                ep.response = "PageContracts<ChangeViewPersistence>"
            elif "MapRevision" in code:
                ep.response = "WriteResultContracts"
            ep.status = "200"
            eps.append(ep)
    return eps


def authz_resource(ep: Endpoint) -> str:
    seg = ep.path.strip("/").split("/")
    if seg[0] == "internal":
        return "internal"
    if seg[0] == "access":
        return "access"
    if seg[0] == ".well-known":
        return "metadata"
    if seg[0] == "v1" and len(seg) > 2 and seg[1] == "decision" and seg[2] in ("profile", "entitlements"):
        return seg[2]
    return seg[1] if len(seg) > 1 else seg[0]


def write_authz_api() -> int:
    global TYPES
    nexid_types = dict(TYPES)
    TYPES.clear()
    TYPES.update(load_authz_types())
    try:
        eps = load_authz_endpoints()
        order = ["access", "metadata", "profile", "entitlements", "decision", "rbac", "groups", "abac", "rebac", "internal"]
        by_res: dict[str, list[Endpoint]] = defaultdict(list)
        for e in sorted(eps, key=lambda e: (order.index(authz_resource(e)) if authz_resource(e) in order else 99, e.path, e.method)):
            by_res[authz_resource(e)].append(e)
        used: set[str] = set()
        lines = ["---\ntitle: Authorization REST API\nsummary: AuthZEN decisions, access profile, entitlements and the RBAC, Groups, ABAC and ReBAC management APIs.\nkind: reference\n---\n",
                 "# Authorization REST API\n",
                 """The authorization services (`src/Services/Authz.*`) are reached through the gateway at the same origin as Nexid. They accept Nexid access
tokens with the audience `nexid-authz` (granted with the scopes `authz.check`, `authz.read`, `authz.admin`); the tenant is the token's
`tenant_id`. See the [Authorization Guide](../books/authorization.md).

**Conventions** JSON bodies use camelCase; enumerations are snake_case strings. Writes return `{ "revision": n }`, a consistency token
for later reads (`consistency: { "mode": "at_least_as_fresh", "atLeastRevision": n }`). Errors are RFC 9457 problem details with a
`code` (`validation`, `not_found`, `conflict`, `version_conflict`, `precondition_failed`, `model_disabled`, `unavailable`, …). The management
and check APIs of a model the tenant has not enabled answer `403 model_disabled`.
""",
                 f"> [!NOTE]\n> This reference is generated from the source by `docs/tools/gen_reference.py`. It lists {len(eps)} endpoints.\n",
                 "## Overview\n"]
        anchor = lambda r: re.sub(r"[^a-z0-9]+", "-", ("authz " + r).lower()).strip("-")
        lines.append(md_table([[f"[{AUTHZ_TITLES.get(r, r)}](#{anchor(r)})", f"`{v[0].service}`" if len({e.service for e in v}) == 1 else "several",
                                ", ".join(sorted({e.method for e in v})), str(len(v))] for r, v in by_res.items()],
                              ["Resource", "Service", "Methods", "Endpoints"]))
        for r, v in by_res.items():
            lines.append(f"## {AUTHZ_TITLES.get(r, r)}\n")
            lines.append(f'<a id="{anchor(r)}"></a>\n')
            lines.append(md_table([[f"`{e.method}`", f"[`{e.path}`](#{anchor_for(e)})", e.doc] for e in v], ["Method", "Path", "Summary"]))
            for e in v:
                rule = AUTHZ_POLICY.get(e.group_kind)
                text = render_endpoint(e, used, (lambda ep, rule=rule: rule(ep.method) if rule else "see the service"))
                # the generic summary heuristics do not know these routes: use the endpoint's own summary
                text = re.sub(r"^### .*\n", f"### {e.doc.rstrip('.')}\n", text, count=1)
                lines.append(text)
        schemas = render_schemas(used)
        if schemas:
            lines.append("## Schemas\n")
            lines.append(schemas)
        (OUT / "authorization-rest-api.md").write_text("\n".join(lines), encoding="utf-8")
        return len(eps)
    finally:
        TYPES.clear()
        TYPES.update(nexid_types)


CONFIG_DOCS = {
    "Nexid:PublicOrigin": "Externally visible origin of the gateway, for example `https://id.example.com`. Used as the token issuer, in metadata documents and in e-mail links. Must match what browsers use.",
    "Nexid:ProductName": "Product name shown on the login pages, in e-mails and as the TOTP issuer.",
    "Nexid:BaseDomain": "Parent domain for subdomain tenant routing. With `id.example.com`, a request to `acme.id.example.com` resolves tenant `acme`.",
    "Nexid:AllowPublicSignup": "Allows anyone to create a new organisation (tenant) from the sign-up page. Set to `false` for a private installation.",
    "Nexid:HibpFailClosed": "When the breached-password check (HIBP) cannot be reached, reject the password instead of accepting it.",
    "Nexid:AllowInsecureWebhooks": "Allows `http://` and private-network webhook URLs. Development only.",
    "Nexid:SessionCookieName": "Name of the session cookie set by the gateway.",
    "Nexid:Bootstrap:Slug": "Slug of the first tenant created on an empty installation.",
    "Nexid:Bootstrap:Name": "Display name of the first tenant.",
    "Nexid:Bootstrap:AdminEmail": "E-mail (user name) of the first tenant administrator.",
    "Nexid:Bootstrap:AdminPassword": "Password of the first tenant administrator. Bootstrap runs only when this is set and no tenant exists. Remove it after the first start.",
    "Nexid:Bootstrap:Plan": "Plan of the first tenant (`Free`, `Pro` or `Enterprise`).",
    "Nexid:Signing:SigningCertificatePath": "PKCS#12 file with the RSA key that signs ID and access tokens. Required outside Development; identical on every `oidc` and `oauth` replica.",
    "Nexid:Signing:SigningCertificatePassword": "Password of the signing certificate file.",
    "Nexid:Signing:EncryptionCertificatePath": "PKCS#12 file used to encrypt authorization codes and refresh tokens. Defaults to the signing certificate when not set.",
    "Nexid:Signing:EncryptionCertificatePassword": "Password of the encryption certificate file.",
    "Nexid:Smtp:Host": "SMTP relay host. Without it e-mails are written to the log (Development).",
    "Nexid:Smtp:Port": "SMTP port.", "Nexid:Smtp:EnableSsl": "Use STARTTLS/TLS to the relay.", "Nexid:Smtp:Username": "SMTP user name.",
    "Nexid:Smtp:Password": "SMTP password.", "Nexid:Smtp:From": "Sender address of every e-mail.",
    "Nexid:LdapServer:CertificatePath": "PKCS#12 certificate for LDAPS and StartTLS. Required when `RequireSecureBind` is `true`.",
    "Nexid:LdapServer:CertificatePassword": "Password of the LDAPS certificate file.",
    "Nexid:LdapServer:RequireSecureBind": "Refuse simple binds that are not protected by TLS (LDAPS or StartTLS).",
    "Nexid:LdapServer:Suffix": "Root of the directory tree. Tenants appear as `dc={tenant},{suffix}`.",
    "Nexid:LdapServer:MaxConnections": "Maximum concurrent LDAP connections per replica.",
    "Nexid:LdapServer:IdleTimeoutSeconds": "Idle connections are closed after this many seconds.",
    "Nexid:LdapServer:MaxMessageBytes": "Largest accepted LDAP message.",
    "Nexid:LdapServer:MaxSizeLimit": "Upper bound for the number of entries one search returns.",
    "Nexid:LdapServer:CacheSeconds": "How long a directory view is cached per application.",
    "Nexid:LdapServer:MaxFailedBinds": "Failed binds after which a connection is closed.",
    "Nexid:LdapServer:PublicPort": "Plain LDAP port shown to administrators (what clients connect to).",
    "Nexid:LdapServer:PublicTlsPort": "LDAPS port shown to administrators.",
    "Nexid:Radius:Port": "UDP port the RADIUS listener binds inside the container.",
    "Nexid:Radius:PublicHost": "Host name shown to administrators for NAS configuration.",
    "Nexid:Radius:PublicPort": "Port shown to administrators for NAS configuration.",
    "Nexid:WebAuthn:RelyingPartyName": "Name shown by the authenticator during passkey registration.",
    "Nexid:WebAuthn:Origins": "Every origin (scheme, host and port) the login pages are served from. Passkey ceremonies from other origins are rejected.",
    "Nexid:Retention:DeadLetterDays": "Days to keep events that failed processing (`bus.dead_letters`).",
}


# Defaults that each platform sets (DatabasePlatformPersistence) instead of the common options class.
PLATFORM_DEFAULTS = {
    "Database:ConnectionStringName": '`"Nexid"` (identity), `"Authz"` (authorization)',
    "Database:ReadConnectionStringName": '`"NexidRead"` (identity), `"AuthzRead"` (authorization)',
}


def collect_config_sections() -> list[tuple[str, str, object, str, list[str]]]:
    """Every class with a `Section` constant: (section, class, type, source file, services that read it)."""
    sections = []
    authz_types = load_authz_types()
    for f in sorted(SRC.rglob("*.cs")):
        if "/obj/" in str(f):
            continue
        code = f.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r'class\s+(\w+)[^{]*\{[^}]*?const\s+string\s+Section\s*=\s*"([^"]+)"', code, re.S)
        if not m:
            continue
        cls, section = m.group(1), m.group(2)
        authz = is_authz(f)
        td = (authz_types if authz else TYPES).get(cls)
        users = set()
        for g in (authz_files() if authz else SRC.rglob("*.cs")):
            if "/obj/" in str(g) or (not authz and is_authz(g)):
                continue
            if re.search(re.escape(cls) + r"\.Section", g.read_text(encoding="utf-8", errors="ignore")):
                users.add(service_of(g) if "SideCar" not in str(g) else ("all authorization services" if authz else "all services"))
        if COMMON in f.parents:
            users = {"all services", "all authorization services"}  # Nexid.Common.*: both platforms
        if authz and section == "Database":
            section = "Database (authorization services)"
        sections.append((section, cls, td, str(f.relative_to(REPO)), sorted(users)))
    return sorted(sections)


def config_rows(section: str, td) -> list[dict]:
    """The keys of one options section, nested option classes expanded: key, default (Markdown), raw default, type, doc."""
    rows: list[dict] = []

    def add_rows(prefix: str, owner, depth: int = 0):
        defaults = getattr(owner, "defaults", {}) if owner else {}
        for fn, ft, fd in (owner.fields if owner else []):
            if fn.endswith("Uri") and "=>" in fn:
                continue
            key = f"{prefix}:{fn}"
            et = TYPES.get(bare(ft))
            # A nested options class (Cache:AwsIam …): its properties are listed as keys of their own; this page has no schemas.
            if et is not None and et.kind == "class" and et.fields and depth < 3:
                add_rows(key, et, depth + 1)
                continue
            dv = defaults.get(fn, "")
            dv = re.sub(r"^\[(.*)\]$", r"\1", dv)
            if et is not None and et.kind == "enum":
                dv = re.sub(r"^[A-Z]\w*\.", "", dv)          # CacheKindConfiguration.Memory → Memory (bound by name)
            if re.fullmatch(r'"[^"\\]+"', dv):
                dv = dv[1:-1]                                  # "nexid-authz" → nexid-authz
            if not dv and bare(ft) == "bool" and not ft.endswith("?"):
                dv = "false"
            if not dv and bare(ft) in ("int", "long") and not ft.endswith("?"):
                dv = "0"
            fd = fd or CONFIG_DOCS.get(key, "")
            ty = json_type(ft).replace(", nullable", " (optional)")
            if et is not None and et.kind == "enum":
                ty = "one of " + ", ".join(f"`{v}`" for v in et.values)   # no schema section on this page
            elif et is not None:
                ty = re.sub(r"\[([^\]]+)\]\(#[^)]*\)", r"\1", ty)        # no schema section to link to
            shown = PLATFORM_DEFAULTS.get(key) or (f"`{dv}`" if dv else "—")
            rows.append({"key": key, "default": shown, "raw_default": dv, "type": ty, "doc": fd, "cs_type": ft})

    add_rows(section.replace(" (authorization services)", ""), td)
    return rows


def write_config():
    sections = collect_config_sections()
    lines = ["---\ntitle: All configuration\nsummary: Every configuration key, its default and the services that read it.\nkind: reference\n---\n",
             "# All configuration\n",
             "Nexid uses standard ASP.NET Core configuration. Every key can be set in `appsettings.json`, as an environment variable "
             "(replace `:` with `__`, for example `Nexid__LdapServer__Port`), or on the command line. Environment variables override files.\n",
             "> [!NOTE]\n> This reference is generated from the `*Options` classes by `docs/tools/gen_reference.py`. "
             "The [Configuration](../configuration/server.md) tab shows, for each key, its default in code, the values in the "
             "appsettings files and what the deployment files set.\n",
             "## Deployed modules\n",
             md_table([
                 ["`Nexid:Modules`", "empty (every module)", "all services, gateway, AppHost",
                  "The optional modules this installation runs, comma-separated (for example `oidc,totp,saml,authz-rbac`); `*` or `all` for every module. "
                  "The core (gateway, session, directory, tenant, appregistry, password, audit) always runs, a module brings what it requires (`oidc` → `oauth`, `authz-*` → `authz-decision`) "
                  "and `authz` selects every authorization module. Database profile names are ignored, so `COMPOSE_PROFILES` can be passed as is; an unknown name stops the service at start-up. "
                  "Set the same value on every service. On Kubernetes the Helm value `modules` or a Kustomize overlay sets it (ConfigMap `nexid-modules`). See [Deployment profiles](../guides/server/deployment-profiles.md)."],
             ], ["Key", "Default", "Read by", "Description"]),
             "## Connection strings and service addresses\n",
             md_table([
                 ["`ConnectionStrings:Nexid`", "—", "all services", "Primary database connection string for the engine selected by `Database:Provider`. In Swarm the password is injected from the `nexid_db_password` secret (`__FROM_FILE__` placeholder)."],
                 ["`ConnectionStrings:NexidRead`", "—", "all services", "Optional read replica used by query handlers (CQRS read side), for example an Always On secondary with `ApplicationIntent=ReadOnly`."],
                 ["`ConnectionStrings:Redis`", "—", "all services", "Legacy shortcut for a self-hosted Redis (`Cache:Kind=Redis`), used only when there is no `Cache` section. Prefer the `Cache` section, which also covers AWS, Azure, Google Cloud, Oracle Cloud and Memcached."],
                 ["`Services:{name}`", "`http://{name}:8080`", "callers", "Overrides the address of another service, for example `Services:directory`."],
                 ["`ConnectionStrings:Authz`", "—", "authorization services", "Database of the authorization services (normally Nexid's database; they use their own `authz_*` schemas)."],
                 ["`ConnectionStrings:AuthzRead`", "—", "authorization services", "Optional read replica for their query handlers and snapshot reads."],
                 ["`Services:{model}` (authorization)", "`http://authz-{model}:8080`", "authorization services", "Address of another authorization service, by model name: `decision`, `rbac`, `groups`, `abac`, `rebac`."],
             ], ["Key", "Default", "Read by", "Description"]),
             "## Environment variables\n",
             md_table([
                 ["`ASPNETCORE_ENVIRONMENT`", "`Production`", "`Development` enables development signing certificates, a development internal key and relaxed checks. Never use it outside a workstation."],
                 ["`NEXID_INTERNAL_KEY_FILE`", "—", "Path of a file holding the internal token key. `scripts/swarm-entrypoint.sh` exports it as `Nexid__Internal__SigningKey`."],
                 ["`NEXID_DB_PASSWORD_FILE`", "—", "Path of a file holding the database password, substituted for `__FROM_FILE__` in `ConnectionStrings__Nexid`."],
                 ["`AUTHZ_INTERNAL_KEY_FILE`", "—", "Path of a file holding the authorization services' internal key; exported as `Authz__Internal__SigningKey` (authorization services, and the `oauth` and `tenant` bridge)."],
                 ["`APP_DLL`", "set by the image", "Entry assembly started by the container entrypoint."],
                 ["`KRB5_KTNAME`, `KRB5_CONFIG`", "—", "Keytab and `krb5.conf` for the `kerberos` service."],
                 ["`COMPOSE_PROFILES`", "`postgres,all` (`.env`)", "Docker Compose: the database engine and the modules to start; passed to every service as `Nexid__Modules`."],
                 ["`NEXID_MODULES`", "—", "Docker Compose and Swarm: overrides the `Nexid__Modules` value (Compose otherwise uses `COMPOSE_PROFILES`)."],
             ], ["Variable", "Default", "Description"])]
    for section, cls, td, path, users in sections:
        lines.append(f"## {section}\n")
        if td and td.doc:
            lines.append(td.doc + "\n")
        lines.append(f"Read by: {', '.join(f'`{u}`' for u in users) or '—'}. Defined in `{path}`.\n")
        rows = [[f"`{r['key']}`", r["default"], r["type"], r["doc"]] for r in config_rows(section, td)]
        lines.append(md_table(rows, ["Key", "Default", "Type", "Description"]))
    (OUT / "all-configuration.md").write_text("\n".join(lines), encoding="utf-8")
    return len(sections)


def main():
    global TYPES
    TYPES = load_types()
    OUT.mkdir(parents=True, exist_ok=True)
    eps = load_endpoints()
    pick = lambda *pre: [e for e in eps if any(e.path == p or e.path.startswith(p + "/") for p in pre)]
    counts = {}
    counts["admin"] = write_api(
        "admin-rest-api.md", "Administration REST API", "Manage users, groups, applications, identity sources, governance and audit over HTTP.",
        """The Administration REST API is what the admin console uses. Every operation available in the console is available here.

**Base URL** `https://{host}/api/admin`. **Authentication** a signed-in administrator session (the `nexid_session` cookie) sent through the gateway.
The tenant is always taken from the session, never from the request. A tenant administrator can act on a child tenant by sending
`X-Nexid-Act-As: {childTenantId}`.

**Roles** `TenantAdmin` can call everything. `Auditor` can call every `GET` endpoint. Write operations by an auditor return `403`.

**Conventions** JSON bodies use camelCase. Enumerations are strings. Lists are paged with `page` (from 1) and `pageSize` (1–200, default 25) and
return `{ items, total, page, pageSize }`. Errors use RFC 7807 problem details (`400` validation, `403` forbidden, `404` not found, `409` conflict).""",
        pick("/api/admin"), "/api/admin", lambda e: "`TenantAdmin` or `Auditor`" if e.method == "GET" else "`TenantAdmin`")
    counts["account"] = write_api(
        "account-rest-api.md", "Account REST API", "Self-service endpoints used by the account console.",
        """The Account REST API backs the account console: profile, credentials, sessions, access requests and privacy requests of the signed-in user.

**Base URL** `https://{host}/api/account`. **Authentication** the user's session cookie. Every call acts on the caller only.""",
        pick("/api/account"), "/api/account", "signed-in user")
    counts["signin"] = write_api(
        "sign-in-api.md", "Sign-in API", "Browser sign-in, MFA, passkey, federation and onboarding flows.",
        """The Sign-in API is called by the login pages. It creates and steps up sessions. Most calls are anonymous and protected by rate limits,
lockout and anti-automation checks. Applications should not call it directly: integrate through a protocol (OIDC, SAML, WS-Fed) instead.""",
        pick("/api/auth", "/api/session", "/api/onboarding"), "/api", "anonymous or signed-in user")
    counts["protocol"] = write_api(
        "protocol-endpoints.md", "Protocol endpoints", "OpenID Connect, OAuth 2.0, SAML 2.0, WS-Federation and SCIM 2.0 endpoints.",
        """These endpoints implement the standards. Their behaviour is defined by the specifications; this page lists the routes Nexid exposes.
`{tenant}` is the tenant slug. For OIDC and OAuth the tenant is resolved from the `client_id`.
See the [Securing Applications and Services Guide](../books/securing-apps.md) for how to use them.

The discovery document (`GET /.well-known/openid-configuration`) and the signing keys (`GET /.well-known/jwks`) are served
by the OpenID Connect service itself and are not listed below. None of these endpoints sends CORS headers: browser
applications on another origin reach the back-channel endpoints through a same-origin proxy (see
[Single-page apps](../books/securing-apps.md#openid-connect)).""",
        pick("/connect", "/saml", "/wsfed", "/scim", "/.well-known"), "", "protocol-specific", PROTOCOL_TITLES)
    counts["internal"] = write_api(
        "internal-api.md", "Internal service API", "Service-to-service endpoints on the backend network.",
        """Services call each other on `http://{service}:8080/internal/...` with a short-lived service token. These routes are excluded from the
public API, blocked at NGINX (`location ^~ /internal/ { return 404; }`) and reachable only on the encrypted overlay network.
They are documented for developers working on Nexid itself and are not a stable contract.""",
        pick("/internal"), "/internal", "service token (`nexid:{service}`)")
    counts["authorization"] = write_authz_api()
    n = write_config()
    total = sum(counts.values())
    print(f"reference: {total} endpoints ({', '.join(f'{k} {v}' for k, v in counts.items())}), {n} configuration sections, {len(TYPES)} types")


if __name__ == "__main__":
    main()
