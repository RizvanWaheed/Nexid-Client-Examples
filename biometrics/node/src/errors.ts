/** RFC 9457 problem details. `code` is stable (subject.not_found, capture.quality_insufficient, ...). */
export class NexidApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly title: string,
    readonly detail: string,
    readonly traceId?: string,
    /** Seconds, from Retry-After on 429/503. */
    readonly retryAfter?: number,
  ) {
    super(`${status} ${code}: ${detail}`);
    this.name = 'NexidApiError';
  }

  /** The subject should retake the capture (quality, liveness, position, no face...). */
  get captureRejected(): boolean { return this.status === 422; }
}
