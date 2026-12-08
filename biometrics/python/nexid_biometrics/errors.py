from __future__ import annotations

from typing import Optional


class NexidApiError(Exception):
    """RFC 9457 problem details. `code` is stable (subject.not_found, capture.quality_insufficient, ...)."""

    def __init__(self, status: int, code: str, title: str, detail: str, trace_id: Optional[str] = None,
                 retry_after: Optional[int] = None):
        super().__init__(f"{status} {code}: {detail}")
        self.status, self.code, self.title, self.detail = status, code, title, detail
        self.trace_id, self.retry_after = trace_id, retry_after

    @property
    def capture_rejected(self) -> bool:
        """The subject should retake the capture (quality, liveness, position, no face...)."""
        return self.status == 422
