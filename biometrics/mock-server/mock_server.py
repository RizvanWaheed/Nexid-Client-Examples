#!/usr/bin/env python3
"""
Contract mock of the Nexid Biometrics gateway for client development and CI. Python 3.10+, standard library only.

    python3 mock_server.py --port 8080

Implements the public API with the same paths, JSON shapes (camelCase, string enums), multipart fields,
status codes and RFC 9457 problem details as the real services. Matching is deterministic: a capture matches
an enrolled template when its image bytes are identical (score 0.93), otherwise it does not (score 0.12).
Also serves an OAuth2 client-credentials token endpoint at POST /connect/token (client_id/secret: any).
Not a biometric engine and not for production.
"""
import argparse, email.parser, email.policy, hashlib, json, re, threading, uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODALITIES = {  # slug -> (enum name, allowed positions, category, threshold)
    "face": ("Face", ["Unspecified"], "Physiological", 0.40),
    "fingerprint": ("Fingerprint", [f"{s}{f}" for s in ("Right", "Left") for f in ("Thumb", "Index", "Middle", "Ring", "Little")], "Physiological", 40.0),
    "palm-print": ("PalmPrint", ["LeftHand", "RightHand"], "Physiological", 0.5),
    "iris": ("Iris", ["LeftEye", "RightEye"], "Physiological", 0.5),
    "retina": ("Retina", ["LeftEye", "RightEye"], "Physiological", 0.5),
    "finger-vein": ("FingerVein", [f"{s}{f}" for s in ("Right", "Left") for f in ("Thumb", "Index", "Middle", "Ring", "Little")], "Physiological", 0.5),
    "palm-vein": ("PalmVein", ["LeftHand", "RightHand"], "Physiological", 0.5),
    "hand-geometry": ("HandGeometry", ["LeftHand", "RightHand"], "Physiological", 0.5),
    "ear": ("Ear", ["LeftEar", "RightEar"], "Physiological", 0.5),
    "gait": ("Gait", ["Unspecified"], "Behavioral", 0.5),
}
SOURCES = {"Camera", "Scanner", "Upload", "Video"}
IMAGE_TYPES = {"image/jpeg", "image/png", "image/bmp", "image/webp", "image/x-ms-bmp"}
GUID = r"[0-9a-fA-F-]{36}"

lock = threading.Lock()
subjects: dict[str, dict] = {}
templates: dict[str, dict] = {}  # id -> {subjectId, slug, position, source, hashes, createdAt}


def now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class ApiError(Exception):
    def __init__(self, status, code, title, detail):
        super().__init__(detail)
        self.status, self.code, self.title, self.detail = status, code, title, detail


def not_found(code, detail): return ApiError(404, code, "Not found", detail)
def invalid(code, detail): return ApiError(400, code, "Invalid request", detail)


class Handler(BaseHTTPRequestHandler):
    server_version = "NexidBiometricsMock/1.0"

    def log_message(self, fmt, *args):
        if not self.server.quiet:
            super().log_message(fmt, *args)

    # ---------------------------------------------------------------- plumbing
    def _send(self, status, body=None, content_type="application/json", headers=None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _problem(self, e: ApiError):
        self._send(e.status, {"type": f"urn:nexid:biometrics:error:{e.code}", "title": e.title, "status": e.status,
                              "detail": e.detail, "code": e.code, "traceId": uuid.uuid4().hex},
                   "application/problem+json", {"WWW-Authenticate": "Bearer"} if e.status == 401 else None)

    def _body(self) -> bytes:
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def _json(self):
        try:
            return json.loads(self._body() or b"{}")
        except json.JSONDecodeError:
            raise invalid("request.invalid", "Body is not valid JSON.")

    def _form(self):
        ctype = self.headers.get("Content-Type", "")
        if not ctype.startswith("multipart/form-data"):
            raise invalid("request.multipart_required", "Content-Type must be multipart/form-data.")
        msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
            b"Content-Type: " + ctype.encode() + b"\r\n\r\n" + self._body())
        fields, files = {}, []
        for part in msg.iter_parts():
            name = part.get_param("name", header="content-disposition")
            if part.get_filename() is not None or name == "images":
                files.append((name, part.get_content_type(), part.get_payload(decode=True) or b""))
            else:
                fields[name] = part.get_content().strip()
        return fields, files

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.end_headers()

    def do_GET(self): self._route("GET")
    def do_POST(self): self._route("POST")
    def do_PATCH(self): self._route("PATCH")
    def do_DELETE(self): self._route("DELETE")

    def _route(self, method):
        path, _, query = self.path.partition("?")
        try:
            if method == "POST" and path == "/connect/token":
                return self._token()
            if path in ("/health", "/alive"):
                return self._send(200, {"status": "Healthy"})
            if not self.headers.get("Authorization", "").startswith("Bearer "):
                raise ApiError(401, "auth.required", "Unauthorized", "A bearer token is required.")
            token = self.headers["Authorization"][len("Bearer "):].strip()
            for verb, pattern, fn, scope in ROUTES:
                m = re.fullmatch(pattern, path)
                if m and verb == method:
                    # Like the services: the route's scope, or biometrics.admin which includes all. Tokens this mock did
                    # not issue (e.g. a user token from a real Nexid in an app) are accepted with every scope.
                    granted = token_scopes.get(token)
                    if scope and granted is not None and scope not in granted and "biometrics.admin" not in granted:
                        raise ApiError(403, "auth.scope_missing", "Forbidden", f"This call needs the scope {scope}.")
                    return fn(self, *m.groups(), query=query)
            raise not_found("route.not_found", f"No route for {method} {path}.")
        except ApiError as e:
            self._problem(e)

    def _token(self):
        form = dict(p.split("=", 1) for p in self._body().decode().split("&") if "=" in p)
        if form.get("grant_type") != "client_credentials":
            return self._send(400, {"error": "unsupported_grant_type"})
        from urllib.parse import unquote_plus
        requested = unquote_plus(form.get("scope", "")).split()
        granted = [s for s in requested if s in ALL_SCOPES] or list(ALL_SCOPES)
        token = "mock-" + uuid.uuid4().hex
        with lock:
            token_scopes[token] = set(granted)
        self._send(200, {"access_token": token, "token_type": "Bearer", "expires_in": 3600, "scope": " ".join(granted)})

    # ---------------------------------------------------------------- subjects
    def create_subject(self, query):
        body = self._json()
        ext = (body.get("externalId") or "").strip()
        if not ext or len(ext) > 128:
            raise ApiError(422, "subject.external_id_invalid", "Business rule violated", "External id is required (max 128).")
        with lock:
            if any(s["externalId"] == ext for s in subjects.values()):
                raise ApiError(409, "subject.already_exists", "Conflict", "A subject with the same external id already exists.")
            t = now()
            s = {"id": str(uuid.uuid4()), "externalId": ext, "displayName": body.get("displayName") or None, "userId": None,
                 "status": "Active", "createdAt": t, "updatedAt": t}
            subjects[s["id"]] = s
        self._send(201, s, headers={"Location": f"/v1/biometrics/subjects/{s['id']}"})

    def find_subject(self, query):
        ext = dict(p.split("=", 1) for p in query.split("&") if "=" in p).get("externalId", "")
        from urllib.parse import unquote_plus
        ext = unquote_plus(ext)
        s = next((s for s in subjects.values() if s["externalId"] == ext), None)
        if not s:
            raise not_found("subject.not_found", f"No subject with external id '{ext}'.")
        self._send(200, s)

    def list_subjects(self, query):
        from urllib.parse import parse_qs
        q = {k: v[-1] for k, v in parse_qs(query).items()}
        try:
            skip, take = max(0, int(q.get("skip") or 0)), max(1, min(200, int(q.get("take") or 50)))
        except ValueError:
            raise invalid("request.invalid", "skip and take must be integers.")
        items = list(subjects.values())
        if q.get("externalId", "").strip():
            items = [s for s in items if s["externalId"] == q["externalId"].strip()]
        if q.get("search", "").strip():
            term = q["search"].strip()
            items = [s for s in items if s["externalId"] == term or (s["displayName"] or "").startswith(term)]
        if q.get("linkedToUser") in ("true", "false"):
            items = [s for s in items if (s["userId"] is not None) == (q["linkedToUser"] == "true")]
        items.sort(key=lambda s: (s["createdAt"], s["id"]), reverse=True)
        self._send(200, {"items": items[skip:skip + take], "total": len(items), "skip": skip, "take": take})

    def update_subject(self, sid, query):
        body = self._json()
        s = self._subject(sid)
        status = body.get("status")
        if status and status.capitalize() not in ("Active", "Suspended"):
            raise invalid("request.invalid", "Status must be Active or Suspended.")
        if body.get("displayName") is not None:
            s["displayName"] = body["displayName"].strip() or None
        if status:
            s["status"] = status.capitalize()
        s["updatedAt"] = now()
        self._send(200, s)

    def get_subject(self, sid, query):
        self._send(200, self._subject(sid))

    def set_status(self, sid, query):
        status = self._json().get("status")
        if status not in ("Active", "Suspended"):
            raise invalid("request.invalid", "status must be Active or Suspended.")
        s = self._subject(sid)
        s["status"], s["updatedAt"] = status, now()
        self._send(200, s)

    def delete_subject(self, sid, query):
        self._subject(sid)
        with lock:
            subjects.pop(sid, None)
            for k in [k for k, t in templates.items() if t["subjectId"] == sid]:
                templates.pop(k)
        self._send(202)

    def _subject(self, sid):
        s = subjects.get(sid.lower())
        if not s:
            raise not_found("subject.not_found", f"Subject '{sid}' was not found.")
        return s

    # ---------------------------------------------------------------- modality
    def _modality(self, slug):
        if slug not in MODALITIES:
            raise not_found("route.not_found", f"Unknown modality '{slug}'.")
        return MODALITIES[slug]

    def _capture(self, slug, fields, files):
        name, positions, _, _ = self._modality(slug)
        if fields.get("modality") and fields["modality"].lower() != name.lower():
            raise invalid("request.modality_mismatch", f"This endpoint accepts {name} captures only.")
        position = fields.get("position") or "Unspecified"
        canonical = next((p for p in positions + ["Unspecified"] if p.lower() == position.lower()), None)
        if canonical is None or canonical not in positions:
            raise ApiError(422, "capture.position_invalid", "Biometric capture rejected", f"Position '{position}' is not valid for {name}. Allowed: {', '.join(positions)}.")
        source = fields.get("source") or "Upload"
        if source.capitalize() not in SOURCES:
            raise invalid("request.field_invalid", f"'{source}' is not a valid source.")
        images = [f for f in files if f[0] == "images"]
        if not images:
            raise invalid("request.images_required", "At least one file in field 'images' is required.")
        if len(images) > 32:
            raise invalid("request.too_many_images", "At most 32 images are accepted per request.")
        for _, ctype, data in images:
            if ctype not in IMAGE_TYPES:
                raise invalid("request.image_type_invalid", f"Unsupported image type '{ctype}'. Use JPEG, PNG, BMP or WebP.")
            if not data or len(data) > 10 * 1024 * 1024:
                raise invalid("request.image_size_invalid", "Each image must be between 1 byte and 10 MB.")
        return name, canonical, source.capitalize(), {hashlib.sha256(d).hexdigest() for _, _, d in images}

    def capabilities(self, slug, query):
        name, positions, cat, thr = self._modality(slug)
        self._send(200, self._caps(slug))

    def _caps(self, slug):
        name, positions, cat, thr = MODALITIES[slug]
        return {"modality": name, "category": cat, "slug": slug, "enabled": True, "available": True,
                "algorithm": f"{slug}-mock-v1", "threshold": thr, "minFrames": 1, "maxFrames": 32 if slug == "gait" else 5,
                "livenessAvailable": slug == "face", "livenessRequiredForEnrollment": slug == "face",
                "livenessRequiredForMatching": slug == "face", "requiresPosition": "Unspecified" not in positions,
                "allowedPositions": positions, "minQuality": 45.0, "minWidth": 200, "minHeight": 200}

    def enroll(self, slug, sid, query):
        fields, files = self._form()
        s = subjects.get(sid.lower())
        if not s:
            ext = fields.get("externalId")
            if not ext:
                raise not_found("subject.not_found", f"Subject '{sid}' was not found.")
            t = now()  # Standalone mode: implicit registration on first enrollment
            s = {"id": sid.lower(), "externalId": ext, "displayName": None, "userId": None, "status": "Active", "createdAt": t, "updatedAt": t}
            subjects[s["id"]] = s
        if s["status"] != "Active":
            raise ApiError(422, "subject.inactive", "Business rule violated", "The subject is not active.")
        name, position, source, hashes = self._capture(slug, fields, files)
        with lock:
            dup = next((t for t in templates.values() if t["slug"] == slug and t["subjectId"] != s["id"] and t["hashes"] & hashes), None)
            if dup:
                raise ApiError(409, "enrollment.duplicate_identity", "Conflict", "This biometric is already enrolled for another subject.")
            same = sorted((t for t in templates.values() if t["slug"] == slug and t["subjectId"] == s["id"] and t["position"] == position), key=lambda t: t["createdAt"])
            replaced = [t["id"] for t in same[:max(0, len(same) - 2)]]
            for r in replaced:
                templates.pop(r)
            tid = str(uuid.uuid4())
            templates[tid] = {"id": tid, "subjectId": s["id"], "slug": slug, "position": position, "source": source,
                              "hashes": hashes, "createdAt": now()}
        self._send(201, {"templateId": tid, "modality": name, "position": position, "algorithm": f"{slug}-mock-v1",
                         "quality": 87.5, "liveness": 0.97 if slug == "face" else None, "replacedTemplateIds": replaced},
                   headers={"Location": f"/v1/biometrics/{slug}/subjects/{s['id']}/templates"})

    def verify(self, slug, sid, query):
        fields, files = self._form()
        name, position, source, hashes = self._capture(slug, fields, files)
        s = self._subject(sid)
        thr = MODALITIES[slug][3]
        base = {"modality": name, "threshold": thr, "quality": 87.5, "liveness": 0.97 if slug == "face" else None}
        if s["status"] != "Active":
            return self._send(200, {**base, "decision": "Rejected", "score": None, "reasonCode": "subject.inactive", "reason": "The subject is not active."})
        mine = [t for t in templates.values() if t["slug"] == slug and t["subjectId"] == s["id"]]
        if not mine:
            return self._send(200, {**base, "decision": "Rejected", "score": None, "reasonCode": "verification.not_enrolled", "reason": "The subject has no enrolled templates for this modality."})
        hit = any(t["hashes"] & hashes for t in mine)
        score = 0.93 if hit else 0.12
        self._send(200, {**base, "decision": "Match" if hit else "NoMatch", "score": score if thr < 1 else score * 100, "reasonCode": None, "reason": None})

    def identify(self, slug, query):
        fields, files = self._form()
        name, position, source, hashes = self._capture(slug, fields, files)
        try:
            limit = max(1, min(100, int(fields.get("maxCandidates") or 10)))
        except ValueError:
            limit = 10
        gallery = [t for t in templates.values() if t["slug"] == slug and subjects.get(t["subjectId"], {}).get("status") == "Active"]
        cands = [{"subjectId": t["subjectId"], "externalId": subjects[t["subjectId"]]["externalId"], "userId": subjects[t["subjectId"]]["userId"],
                  "score": 0.93, "position": t["position"]}
                 for t in gallery if t["hashes"] & hashes][:limit]
        self._send(200, {"decision": "Match" if cands else "NoMatch", "modality": name, "threshold": MODALITIES[slug][3],
                         "quality": 87.5, "liveness": 0.97 if slug == "face" else None, "candidates": cands,
                         "gallerySize": len({t["subjectId"] for t in gallery}), "reasonCode": None, "reason": None})

    def _summary(self, t):
        return {"id": t["id"], "subjectId": t["subjectId"], "modality": MODALITIES[t["slug"]][0], "position": t["position"],
                "source": t["source"], "algorithm": f"{t['slug']}-mock-v1", "qualityScore": 87.5, "createdAt": t["createdAt"]}

    def list_templates(self, slug, sid, query):
        self._modality(slug)
        self._send(200, [self._summary(t) for t in templates.values() if t["slug"] == slug and t["subjectId"] == sid.lower()])

    def delete_template(self, slug, sid, tid, query):
        t = templates.get(tid.lower())
        if not t or t["slug"] != slug or t["subjectId"] != sid.lower():
            raise not_found("template.not_found", f"Template '{tid}' was not found for this subject.")
        templates.pop(tid.lower())
        self._send(204)

    def erase(self, slug, sid, query):
        self._modality(slug)
        with lock:
            for k in [k for k, t in templates.items() if t["slug"] == slug and t["subjectId"] == sid.lower()]:
                templates.pop(k)
        self._send(204)

    def rewrap(self, slug, query):
        self._modality(slug)
        self._send(200, {"activeKeyId": f"{slug}-2026-12", "rewrapped": 0, "failed": 0, "remaining": 0})

    # ---------------------------------------------------------------- gateway aggregation
    def all_modalities(self, query):
        self._send(200, [self._caps(s) for s in MODALITIES])

    def subject_templates(self, sid, query):
        self._send(200, {"subjectId": sid.lower(), "templates": [self._summary(t) for t in templates.values() if t["subjectId"] == sid.lower()],
                         "unavailableModalities": []})


ALL_SCOPES = ("biometrics.read", "biometrics.enroll", "biometrics.verify", "biometrics.identify", "biometrics.admin")
token_scopes: dict[str, set[str]] = {}
READ, ENROLL, VERIFY, IDENTIFY, ADMIN = ALL_SCOPES

SLUG = "(" + "|".join(re.escape(s) for s in MODALITIES) + ")"
ROUTES = [
    ("POST", r"/v1/biometrics/subjects", Handler.create_subject, ENROLL),
    ("GET", r"/v1/biometrics/subjects", Handler.list_subjects, READ),
    ("GET", r"/v1/biometrics/subjects/lookup", Handler.find_subject, READ),
    ("GET", rf"/v1/biometrics/subjects/({GUID})/templates", Handler.subject_templates, READ),
    ("GET", rf"/v1/biometrics/subjects/({GUID})", Handler.get_subject, READ),
    ("PATCH", rf"/v1/biometrics/subjects/({GUID})/status", Handler.set_status, ADMIN),
    ("PATCH", rf"/v1/biometrics/subjects/({GUID})", Handler.update_subject, ADMIN),
    ("DELETE", rf"/v1/biometrics/subjects/({GUID})", Handler.delete_subject, ADMIN),
    ("GET", r"/v1/biometrics/modalities", Handler.all_modalities, READ),
    ("GET", rf"/v1/biometrics/{SLUG}/capabilities", Handler.capabilities, READ),
    ("POST", rf"/v1/biometrics/{SLUG}/subjects/({GUID})/enrollments", Handler.enroll, ENROLL),
    ("POST", rf"/v1/biometrics/{SLUG}/subjects/({GUID})/verifications", Handler.verify, VERIFY),
    ("GET", rf"/v1/biometrics/{SLUG}/subjects/({GUID})/templates", Handler.list_templates, READ),
    ("DELETE", rf"/v1/biometrics/{SLUG}/subjects/({GUID})/templates/({GUID})", Handler.delete_template, ENROLL),
    ("DELETE", rf"/v1/biometrics/{SLUG}/subjects/({GUID})", Handler.erase, ADMIN),
    ("POST", rf"/v1/biometrics/{SLUG}/identifications", Handler.identify, IDENTIFY),
    ("POST", rf"/api/admin/biometrics/{SLUG}/keys/rewrap", Handler.rewrap, None),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    srv.quiet = a.quiet
    print(f"Nexid Biometrics mock gateway on http://{a.host}:{a.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
