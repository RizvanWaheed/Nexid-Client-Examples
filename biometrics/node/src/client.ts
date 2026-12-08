import { NexidApiError } from './errors.js';
import type {
  Capabilities, Capture, EnrollmentResult, IdentificationResult, ModalitySlug, Subject, SubjectPage, SubjectQuery,
  SubjectStatus, SubjectTemplates, SubjectUpdate, TemplateSummary, VerificationResult,
} from './models.js';
import type { TokenProvider } from './tokens.js';

export interface ClientOptions {
  /** Gateway root, e.g. http://localhost:8080 */
  baseUrl: string;
  token?: TokenProvider;
  /** Per-request timeout in ms (default 60000; multi-frame matching can take seconds). */
  timeoutMs?: number;
  fetch?: typeof fetch;
}

export class NexidBiometricsClient {
  private readonly baseUrl: string;

  constructor(private readonly options: ClientOptions) {
    this.baseUrl = options.baseUrl.replace(/\/+$/, '');
  }

  // ---------------------------------------------------------------- subjects
  createSubject(externalId: string, displayName?: string): Promise<Subject> {
    return this.json('POST', '/v1/biometrics/subjects', { externalId, displayName });
  }
  getSubject(id: string): Promise<Subject> {
    return this.json('GET', `/v1/biometrics/subjects/${encodeURIComponent(id)}`);
  }
  /** Pages through the organisation's subjects, newest first. */
  listSubjects(query: SubjectQuery = {}): Promise<SubjectPage> {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(query)) if (v !== undefined && v !== '') q.set(k, String(v));
    const qs = q.toString();
    return this.json('GET', `/v1/biometrics/subjects${qs ? `?${qs}` : ''}`);
  }
  /** Renames, suspends or reactivates a subject (scope biometrics.admin). */
  updateSubject(id: string, update: SubjectUpdate): Promise<Subject> {
    return this.json('PATCH', `/v1/biometrics/subjects/${encodeURIComponent(id)}`, update);
  }
  findSubject(externalId: string): Promise<Subject> {
    return this.json('GET', `/v1/biometrics/subjects/lookup?externalId=${encodeURIComponent(externalId)}`);
  }
  /** Scope biometrics.admin. */
  setSubjectStatus(id: string, status: SubjectStatus): Promise<Subject> {
    return this.json('PATCH', `/v1/biometrics/subjects/${encodeURIComponent(id)}/status`, { status });
  }
  /** 202: every deployed modality erases the subject's templates asynchronously. */
  deleteSubject(id: string): Promise<void> {
    return this.json('DELETE', `/v1/biometrics/subjects/${encodeURIComponent(id)}`);
  }

  // ---------------------------------------------------------------- gateway aggregation
  modalities(): Promise<Capabilities[]> {
    return this.json('GET', '/v1/biometrics/modalities');
  }
  subjectTemplates(subjectId: string): Promise<SubjectTemplates> {
    return this.json('GET', `/v1/biometrics/subjects/${encodeURIComponent(subjectId)}/templates`);
  }

  modality(slug: ModalitySlug): ModalityClient {
    return new ModalityClient(this, `/v1/biometrics/${slug}`);
  }

  // ---------------------------------------------------------------- transport
  /** @internal */
  json<T>(method: string, path: string, body?: unknown): Promise<T> {
    return this.send<T>(method, path, body === undefined ? undefined : JSON.stringify(body), 'application/json');
  }

  /** @internal */
  multipart<T>(path: string, capture: Capture, fields: Record<string, string | undefined> = {}): Promise<T> {
    if (!capture.images.length) throw new Error('A capture needs at least one image.');
    const form = new FormData();
    if (capture.position) form.append('position', capture.position);
    if (capture.source) form.append('source', capture.source);
    for (const [k, v] of Object.entries(fields)) if (v !== undefined) form.append(k, v);
    capture.images.forEach((img, i) => {
      if (img instanceof Blob) {
        form.append('images', img, (img as File).name ?? `frame-${i}`);
      } else {
        form.append('images', new Blob([new Uint8Array(img.data)], { type: img.contentType }), img.fileName ?? `frame-${i}`);
      }
    });
    return this.send<T>('POST', path, form);
  }

  private async send<T>(method: string, path: string, body?: BodyInit, contentType?: string): Promise<T> {
    const headers: Record<string, string> = { Accept: 'application/json' };
    if (contentType && body !== undefined) headers['Content-Type'] = contentType;
    if (this.options.token) headers.Authorization = `Bearer ${await this.options.token()}`;
    const res = await (this.options.fetch ?? fetch)(this.baseUrl + path, {
      method, headers, body, signal: AbortSignal.timeout(this.options.timeoutMs ?? 60_000),
    });
    const text = await res.text();
    if (!res.ok) {
      let p: Record<string, unknown> = {};
      try { p = JSON.parse(text); } catch { /* not problem+json */ }
      const retry = Number(res.headers.get('Retry-After'));
      throw new NexidApiError(res.status, String(p.code ?? `http.${res.status}`), String(p.title ?? res.statusText),
        String(p.detail ?? p.title ?? text.slice(0, 500)), p.traceId as string | undefined, Number.isFinite(retry) && retry > 0 ? retry : undefined);
    }
    return (text ? JSON.parse(text) : undefined) as T;
  }
}

/** One modality service, e.g. client.modality(Modality.Iris). */
export class ModalityClient {
  constructor(private readonly c: NexidBiometricsClient, private readonly prefix: string) {}

  capabilities(): Promise<Capabilities> {
    return this.c.json('GET', `${this.prefix}/capabilities`);
  }
  /** externalId registers the subject implicitly in Standalone deployments. */
  enroll(subjectId: string, capture: Capture, externalId?: string): Promise<EnrollmentResult> {
    return this.c.multipart(`${this.prefix}/subjects/${encodeURIComponent(subjectId)}/enrollments`, capture, { externalId });
  }
  /** 1:1. NoMatch and Rejected are results, not errors. */
  verify(subjectId: string, capture: Capture): Promise<VerificationResult> {
    return this.c.multipart(`${this.prefix}/subjects/${encodeURIComponent(subjectId)}/verifications`, capture);
  }
  identify(capture: Capture, maxCandidates?: number): Promise<IdentificationResult> {
    return this.c.multipart(`${this.prefix}/identifications`, capture, { maxCandidates: maxCandidates?.toString() });
  }
  templates(subjectId: string): Promise<TemplateSummary[]> {
    return this.c.json('GET', `${this.prefix}/subjects/${encodeURIComponent(subjectId)}/templates`);
  }
  deleteTemplate(subjectId: string, templateId: string): Promise<void> {
    return this.c.json('DELETE', `${this.prefix}/subjects/${encodeURIComponent(subjectId)}/templates/${encodeURIComponent(templateId)}`);
  }
  eraseSubject(subjectId: string): Promise<void> {
    return this.c.json('DELETE', `${this.prefix}/subjects/${encodeURIComponent(subjectId)}`);
  }
}
