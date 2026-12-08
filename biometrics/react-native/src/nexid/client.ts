import { NexidApiError } from './errors';
import type {
  Capabilities, Capture, EnrollmentResult, IdentificationResult, ModalitySlug, Subject, SubjectPage, SubjectQuery,
  SubjectStatus, SubjectTemplates, SubjectUpdate, TemplateSummary, VerificationResult,
} from './models';

/** Returns the signed-in user's access token (react-native-app-auth: authorization code + PKCE). No client secrets in apps. */
export type AccessTokenProvider = () => Promise<string>;

/** React Native client. Images are sent as file parts ({ uri, type, name }), which RN's FormData streams from disk. */
export class NexidBiometricsClient {
  private readonly baseUrl: string;

  constructor(baseUrl: string, private readonly accessToken: AccessTokenProvider, private readonly timeoutMs = 60_000) {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
  }

  createSubject(externalId: string, displayName?: string): Promise<Subject> {
    return this.json('POST', '/v1/biometrics/subjects', { externalId, displayName });
  }
  getSubject(id: string): Promise<Subject> {
    return this.json('GET', `/v1/biometrics/subjects/${encodeURIComponent(id)}`);
  }
  findSubject(externalId: string): Promise<Subject> {
    return this.json('GET', `/v1/biometrics/subjects/lookup?externalId=${encodeURIComponent(externalId)}`);
  }
  /** Pages through the organisation's subjects, newest first. */
  listSubjects(query: SubjectQuery = {}): Promise<SubjectPage> {
    const qs = Object.entries(query)
      .filter(([, v]) => v !== undefined && v !== '')
      .map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`)
      .join('&');
    return this.json('GET', `/v1/biometrics/subjects${qs ? `?${qs}` : ''}`);
  }
  /** Renames, suspends or reactivates a subject (scope biometrics.admin). */
  updateSubject(id: string, update: SubjectUpdate): Promise<Subject> {
    return this.json('PATCH', `/v1/biometrics/subjects/${encodeURIComponent(id)}`, update);
  }
  /** Scope biometrics.admin. */
  setSubjectStatus(id: string, status: SubjectStatus): Promise<Subject> {
    return this.json('PATCH', `/v1/biometrics/subjects/${encodeURIComponent(id)}/status`, { status });
  }
  /** 202: every deployed modality erases the subject's templates asynchronously. */
  deleteSubject(id: string): Promise<void> {
    return this.json('DELETE', `/v1/biometrics/subjects/${encodeURIComponent(id)}`);
  }
  modalities(): Promise<Capabilities[]> {
    return this.json('GET', '/v1/biometrics/modalities');
  }
  subjectTemplates(subjectId: string): Promise<SubjectTemplates> {
    return this.json('GET', `/v1/biometrics/subjects/${encodeURIComponent(subjectId)}/templates`);
  }
  capabilities(slug: ModalitySlug): Promise<Capabilities> {
    return this.json('GET', `/v1/biometrics/${slug}/capabilities`);
  }
  /** externalId registers the subject implicitly in Standalone deployments. */
  enroll(slug: ModalitySlug, subjectId: string, capture: Capture, externalId?: string): Promise<EnrollmentResult> {
    return this.multipart(`/v1/biometrics/${slug}/subjects/${encodeURIComponent(subjectId)}/enrollments`, capture, { externalId });
  }
  /** 1:1. NoMatch and Rejected are results, not errors. */
  verify(slug: ModalitySlug, subjectId: string, capture: Capture): Promise<VerificationResult> {
    return this.multipart(`/v1/biometrics/${slug}/subjects/${encodeURIComponent(subjectId)}/verifications`, capture);
  }
  identify(slug: ModalitySlug, capture: Capture, maxCandidates?: number): Promise<IdentificationResult> {
    return this.multipart(`/v1/biometrics/${slug}/identifications`, capture, { maxCandidates: maxCandidates?.toString() });
  }
  templates(slug: ModalitySlug, subjectId: string): Promise<TemplateSummary[]> {
    return this.json('GET', `/v1/biometrics/${slug}/subjects/${encodeURIComponent(subjectId)}/templates`);
  }
  deleteTemplate(slug: ModalitySlug, subjectId: string, templateId: string): Promise<void> {
    return this.json('DELETE', `/v1/biometrics/${slug}/subjects/${encodeURIComponent(subjectId)}/templates/${encodeURIComponent(templateId)}`);
  }
  /** Erases every template of the subject in this modality only (the subject itself stays). */
  eraseSubject(slug: ModalitySlug, subjectId: string): Promise<void> {
    return this.json('DELETE', `/v1/biometrics/${slug}/subjects/${encodeURIComponent(subjectId)}`);
  }

  private json<T>(method: string, path: string, body?: unknown): Promise<T> {
    return this.send(method, path, body === undefined ? undefined : JSON.stringify(body), { 'Content-Type': 'application/json' });
  }

  private multipart<T>(path: string, capture: Capture, fields: Record<string, string | undefined> = {}): Promise<T> {
    if (!capture.images.length) throw new Error('A capture needs at least one image.');
    const form = new FormData();
    if (capture.position) form.append('position', capture.position);
    if (capture.source) form.append('source', capture.source);
    for (const [k, v] of Object.entries(fields)) if (v !== undefined) form.append(k, v);
    capture.images.forEach((img, i) => {
      const uri = img.uri.startsWith('file://') || img.uri.startsWith('content://') ? img.uri : `file://${img.uri}`;
      // React Native's FormData accepts { uri, type, name } file descriptors.
      form.append('images', { uri, type: img.type ?? 'image/jpeg', name: img.name ?? `frame-${i}.jpg` } as unknown as Blob);
    });
    return this.send('POST', path, form, {});
  }

  private async send<T>(method: string, path: string, body: BodyInit | undefined, headers: Record<string, string>): Promise<T> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);
    try {
      const res = await fetch(this.baseUrl + path, {
        method, body, signal: controller.signal,
        headers: { ...headers, Accept: 'application/json', Authorization: `Bearer ${await this.accessToken()}` },
      });
      const text = await res.text();
      if (!res.ok) {
        let p: Record<string, unknown> = {};
        try { p = JSON.parse(text); } catch { /* not problem+json */ }
        const retry = Number(res.headers.get('Retry-After'));
        throw new NexidApiError(res.status, String(p.code ?? `http.${res.status}`), String(p.title ?? ''), String(p.detail ?? p.title ?? text.slice(0, 500)),
          p.traceId as string | undefined, retry > 0 ? retry : undefined);
      }
      return (text ? JSON.parse(text) : undefined) as T;
    } finally {
      clearTimeout(timer);
    }
  }
}
