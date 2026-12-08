import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { catchError, Observable, throwError } from 'rxjs';
import { NexidApiError } from './nexid-api-error';
import { NEXID_BIOMETRICS_CONFIG } from './nexid-biometrics.config';
import {
  Capabilities, Capture, EnrollmentResult, IdentificationResult, ModalitySlug, Subject, SubjectPage, SubjectQuery,
  SubjectStatus, SubjectTemplates, SubjectUpdate, TemplateSummary, VerificationResult,
} from './models';

/** Nexid Biometrics API. Errors arrive as NexidApiError. */
@Injectable({ providedIn: 'root' })
export class NexidBiometricsService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(NEXID_BIOMETRICS_CONFIG).baseUrl;

  // ---------------------------------------------------------------- subjects
  createSubject(externalId: string, displayName?: string): Observable<Subject> {
    return this.wrap(this.http.post<Subject>(`${this.base}/v1/biometrics/subjects`, { externalId, displayName }));
  }
  getSubject(id: string): Observable<Subject> {
    return this.wrap(this.http.get<Subject>(`${this.base}/v1/biometrics/subjects/${encodeURIComponent(id)}`));
  }
  /** Pages through the organisation's subjects, newest first. */
  listSubjects(query: SubjectQuery = {}): Observable<SubjectPage> {
    let params = new HttpParams();
    for (const [k, v] of Object.entries(query)) if (v !== undefined && v !== '') params = params.set(k, String(v));
    return this.wrap(this.http.get<SubjectPage>(`${this.base}/v1/biometrics/subjects`, { params }));
  }
  /** Renames, suspends or reactivates a subject (scope biometrics.admin). */
  updateSubject(id: string, update: SubjectUpdate): Observable<Subject> {
    return this.wrap(this.http.patch<Subject>(`${this.base}/v1/biometrics/subjects/${encodeURIComponent(id)}`, update));
  }
  findSubject(externalId: string): Observable<Subject> {
    return this.wrap(this.http.get<Subject>(`${this.base}/v1/biometrics/subjects/lookup`, { params: new HttpParams().set('externalId', externalId) }));
  }
  setSubjectStatus(id: string, status: SubjectStatus): Observable<Subject> {
    return this.wrap(this.http.patch<Subject>(`${this.base}/v1/biometrics/subjects/${encodeURIComponent(id)}/status`, { status }));
  }
  deleteSubject(id: string): Observable<void> {
    return this.wrap(this.http.delete<void>(`${this.base}/v1/biometrics/subjects/${encodeURIComponent(id)}`));
  }

  // ---------------------------------------------------------------- gateway aggregation
  modalities(): Observable<Capabilities[]> {
    return this.wrap(this.http.get<Capabilities[]>(`${this.base}/v1/biometrics/modalities`));
  }
  subjectTemplates(subjectId: string): Observable<SubjectTemplates> {
    return this.wrap(this.http.get<SubjectTemplates>(`${this.base}/v1/biometrics/subjects/${encodeURIComponent(subjectId)}/templates`));
  }

  // ---------------------------------------------------------------- one modality
  capabilities(slug: ModalitySlug): Observable<Capabilities> {
    return this.wrap(this.http.get<Capabilities>(`${this.mod(slug)}/capabilities`));
  }
  /** externalId registers the subject implicitly in Standalone deployments. */
  enroll(slug: ModalitySlug, subjectId: string, capture: Capture, externalId?: string): Observable<EnrollmentResult> {
    return this.wrap(this.http.post<EnrollmentResult>(`${this.mod(slug)}/subjects/${encodeURIComponent(subjectId)}/enrollments`, this.form(capture, { externalId })));
  }
  /** 1:1. NoMatch and Rejected are results, not errors. */
  verify(slug: ModalitySlug, subjectId: string, capture: Capture): Observable<VerificationResult> {
    return this.wrap(this.http.post<VerificationResult>(`${this.mod(slug)}/subjects/${encodeURIComponent(subjectId)}/verifications`, this.form(capture)));
  }
  identify(slug: ModalitySlug, capture: Capture, maxCandidates?: number): Observable<IdentificationResult> {
    return this.wrap(this.http.post<IdentificationResult>(`${this.mod(slug)}/identifications`, this.form(capture, { maxCandidates: maxCandidates?.toString() })));
  }
  templates(slug: ModalitySlug, subjectId: string): Observable<TemplateSummary[]> {
    return this.wrap(this.http.get<TemplateSummary[]>(`${this.mod(slug)}/subjects/${encodeURIComponent(subjectId)}/templates`));
  }
  deleteTemplate(slug: ModalitySlug, subjectId: string, templateId: string): Observable<void> {
    return this.wrap(this.http.delete<void>(`${this.mod(slug)}/subjects/${encodeURIComponent(subjectId)}/templates/${encodeURIComponent(templateId)}`));
  }
  /** Erases every template of the subject in this modality only (the subject itself stays). */
  eraseSubject(slug: ModalitySlug, subjectId: string): Observable<void> {
    return this.wrap(this.http.delete<void>(`${this.mod(slug)}/subjects/${encodeURIComponent(subjectId)}`));
  }

  // ---------------------------------------------------------------- helpers
  private mod(slug: ModalitySlug): string {
    return `${this.base}/v1/biometrics/${slug}`;
  }

  private form(capture: Capture, fields: Record<string, string | undefined> = {}): FormData {
    if (!capture.images.length) throw new Error('A capture needs at least one image.');
    const form = new FormData();
    if (capture.position) form.append('position', capture.position);
    if (capture.source) form.append('source', capture.source);
    for (const [k, v] of Object.entries(fields)) if (v !== undefined) form.append(k, v);
    capture.images.forEach((img, i) => img instanceof Blob
      ? form.append('images', img, (img as File).name ?? `frame-${i}.jpg`)
      : form.append('images', new Blob([new Uint8Array(img.data)], { type: img.contentType }), img.fileName ?? `frame-${i}`));
    return form;
  }

  private wrap<T>(source: Observable<T>): Observable<T> {
    return source.pipe(catchError((e: unknown) => throwError(() => e instanceof HttpErrorResponse ? NexidApiError.from(e) : e)));
  }
}
