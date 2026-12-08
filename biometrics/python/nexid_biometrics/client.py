from __future__ import annotations

from typing import Any, Optional
from urllib.parse import quote

import requests

from .errors import NexidApiError
from .models import Capture
from .tokens import TokenProvider


class NexidBiometricsClient:
    """Calls the Nexid Biometrics gateway. Responses are the API's JSON (camelCase dicts)."""

    def __init__(self, base_url: str, tokens: Optional[TokenProvider] = None, timeout: float = 60.0,
                 session: Optional[requests.Session] = None):
        self.base_url = base_url.rstrip("/")
        self.tokens, self.timeout = tokens, timeout
        self.session = session or requests.Session()

    # ------------------------------------------------------------ subjects
    def create_subject(self, external_id: str, display_name: str | None = None) -> dict:
        return self._request("POST", "/v1/biometrics/subjects", json={"externalId": external_id, "displayName": display_name})

    def get_subject(self, subject_id: str) -> dict:
        return self._request("GET", f"/v1/biometrics/subjects/{quote(subject_id)}")

    def list_subjects(self, search: str | None = None, external_id: str | None = None, linked_to_user: bool | None = None,
                      skip: int = 0, take: int = 50) -> dict:
        """Newest first; returns {"items", "total", "skip", "take"} (take 1-200)."""
        params = {"search": search, "externalId": external_id, "skip": skip, "take": take,
                  "linkedToUser": None if linked_to_user is None else str(linked_to_user).lower()}
        return self._request("GET", "/v1/biometrics/subjects", params={k: v for k, v in params.items() if v is not None})

    def update_subject(self, subject_id: str, display_name: str | None = None, status: str | None = None) -> dict:
        """Renames, suspends or reactivates; only the arguments given change (scope biometrics.admin)."""
        body = {k: v for k, v in {"displayName": display_name, "status": status}.items() if v is not None}
        return self._request("PATCH", f"/v1/biometrics/subjects/{quote(subject_id)}", json=body)

    def find_subject(self, external_id: str) -> dict:
        return self._request("GET", "/v1/biometrics/subjects/lookup", params={"externalId": external_id})

    def set_subject_status(self, subject_id: str, status: str) -> dict:
        """status: Active | Suspended (scope biometrics.admin)."""
        return self._request("PATCH", f"/v1/biometrics/subjects/{quote(subject_id)}/status", json={"status": status})

    def delete_subject(self, subject_id: str) -> None:
        """Every deployed modality erases the subject's templates asynchronously (202 Accepted)."""
        self._request("DELETE", f"/v1/biometrics/subjects/{quote(subject_id)}")

    # ------------------------------------------------------------ gateway aggregation
    def modalities(self) -> list[dict]:
        return self._request("GET", "/v1/biometrics/modalities")

    def subject_templates(self, subject_id: str) -> dict:
        return self._request("GET", f"/v1/biometrics/subjects/{quote(subject_id)}/templates")

    def modality(self, slug: str) -> "ModalityClient":
        return ModalityClient(self, slug)

    # ------------------------------------------------------------ transport
    def _request(self, method: str, path: str, *, capture: Capture | None = None, fields: dict | None = None, **kw) -> Any:
        headers = {"Accept": "application/json"}
        if self.tokens:
            headers["Authorization"] = f"Bearer {self.tokens.token()}"
        if capture is not None:
            if not capture.images:
                raise ValueError("A capture needs at least one image.")
            data = {k: v for k, v in {"position": capture.position, "source": capture.source, **(fields or {})}.items() if v is not None}
            files = [("images", (img.file_name or f"frame-{i}", img.data, img.content_type)) for i, img in enumerate(capture.images)]
            kw.update(data=data, files=files)
        r = self.session.request(method, self.base_url + path, headers=headers, timeout=self.timeout, **kw)
        if r.status_code >= 400:
            try:
                p = r.json()
            except ValueError:
                p = {}
            retry = r.headers.get("Retry-After")
            raise NexidApiError(r.status_code, p.get("code") or f"http.{r.status_code}", p.get("title") or r.reason,
                                p.get("detail") or p.get("title") or r.text[:500], p.get("traceId"), int(retry) if retry and retry.isdigit() else None)
        return r.json() if r.content else None


class ModalityClient:
    """One modality service, e.g. client.modality(Modality.IRIS)."""

    def __init__(self, client: NexidBiometricsClient, slug: str):
        self._c, self._p = client, f"/v1/biometrics/{slug}"

    def capabilities(self) -> dict:
        return self._c._request("GET", f"{self._p}/capabilities")

    def enroll(self, subject_id: str, capture: Capture, external_id: str | None = None) -> dict:
        """external_id registers the subject implicitly in Standalone deployments."""
        return self._c._request("POST", f"{self._p}/subjects/{quote(subject_id)}/enrollments", capture=capture,
                                fields={"externalId": external_id})

    def verify(self, subject_id: str, capture: Capture) -> dict:
        """1:1. decision is Match, NoMatch or Rejected (with reasonCode); none of these raise."""
        return self._c._request("POST", f"{self._p}/subjects/{quote(subject_id)}/verifications", capture=capture)

    def identify(self, capture: Capture, max_candidates: int | None = None) -> dict:
        return self._c._request("POST", f"{self._p}/identifications", capture=capture,
                                fields={"maxCandidates": str(max_candidates) if max_candidates else None})

    def templates(self, subject_id: str) -> list[dict]:
        return self._c._request("GET", f"{self._p}/subjects/{quote(subject_id)}/templates")

    def delete_template(self, subject_id: str, template_id: str) -> None:
        self._c._request("DELETE", f"{self._p}/subjects/{quote(subject_id)}/templates/{quote(template_id)}")

    def erase_subject(self, subject_id: str) -> None:
        self._c._request("DELETE", f"{self._p}/subjects/{quote(subject_id)}")
