import { HttpErrorResponse } from '@angular/common/http';

/** RFC 9457 problem details. `code` is stable (subject.not_found, capture.quality_insufficient, ...). */
export class NexidApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly title: string,
    readonly detail: string,
    readonly traceId?: string,
    readonly retryAfter?: number,
  ) {
    super(`${status} ${code}: ${detail}`);
    this.name = 'NexidApiError';
  }

  /** The subject should retake the capture (quality, liveness, position, no face...). */
  get captureRejected(): boolean { return this.status === 422; }

  static from(e: HttpErrorResponse): NexidApiError {
    const p = (typeof e.error === 'object' && e.error) ? e.error as Record<string, unknown> : {};
    const retry = Number(e.headers?.get('Retry-After'));
    return new NexidApiError(e.status, String(p['code'] ?? `http.${e.status || 0}`), String(p['title'] ?? e.statusText),
      String(p['detail'] ?? p['title'] ?? e.message), p['traceId'] as string | undefined, retry > 0 ? retry : undefined);
  }
}
