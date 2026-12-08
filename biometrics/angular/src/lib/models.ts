/** Route slugs: /v1/biometrics/{slug}/... */
export const Modality = {
  Face: 'face', Fingerprint: 'fingerprint', PalmPrint: 'palm-print', Iris: 'iris', Retina: 'retina',
  FingerVein: 'finger-vein', PalmVein: 'palm-vein', HandGeometry: 'hand-geometry', Ear: 'ear', Gait: 'gait',
} as const;
export type ModalitySlug = (typeof Modality)[keyof typeof Modality];

export type Decision = 'Match' | 'NoMatch' | 'Rejected';
export type SubjectStatus = 'Active' | 'Suspended';
export type CaptureSource = 'Camera' | 'Scanner' | 'Upload' | 'Video';
export type Position =
  | 'Unspecified'
  | 'RightThumb' | 'RightIndex' | 'RightMiddle' | 'RightRing' | 'RightLittle'
  | 'LeftThumb' | 'LeftIndex' | 'LeftMiddle' | 'LeftRing' | 'LeftLittle'
  | 'LeftEye' | 'RightEye' | 'LeftHand' | 'RightHand' | 'LeftEar' | 'RightEar';

export interface Subject {
  id: string; externalId: string; displayName: string | null;
  /** The Nexid user the subject is linked to (biometric sign-in), or null for a standalone subject. */
  userId: string | null;
  status: SubjectStatus; createdAt: string; updatedAt: string;
}

/** Filters of GET /v1/biometrics/subjects; newest first. */
export interface SubjectQuery {
  /** Exact external id, or the start of the display name. */
  search?: string; externalId?: string; linkedToUser?: boolean;
  /** Paging: skip (default 0) and take (1-200, default 50). */
  skip?: number; take?: number;
}

export interface SubjectPage { items: Subject[]; total: number; skip: number; take: number }

/** PATCH /v1/biometrics/subjects/{id}: only the fields given change. */
export interface SubjectUpdate { displayName?: string; status?: SubjectStatus }

/** One frame: a Blob/File (browser) or bytes (Node). JPEG, PNG, BMP or WebP, max 10 MB. */
export type CaptureImage = Blob | { data: Uint8Array; contentType: string; fileName?: string };

export interface Capture {
  images: CaptureImage[];
  /** Required for fingerprint, finger vein, iris, retina, palm, hand and ear; omit for face and gait. */
  position?: Position;
  source?: CaptureSource;
}

export interface Capabilities {
  modality: string; category: 'Physiological' | 'Behavioral'; slug: ModalitySlug; enabled: boolean; available: boolean;
  algorithm: string | null; threshold: number | null; minFrames: number; maxFrames: number;
  livenessAvailable: boolean; livenessRequiredForEnrollment: boolean; livenessRequiredForMatching: boolean;
  requiresPosition: boolean; allowedPositions: Position[]; minQuality: number; minWidth: number; minHeight: number;
}

export interface EnrollmentResult {
  templateId: string; modality: string; position: Position; algorithm: string; quality: number;
  liveness: number | null; replacedTemplateIds: string[];
}

export interface VerificationResult {
  decision: Decision; modality: string; score: number | null; threshold: number; quality: number;
  liveness: number | null; reasonCode: string | null; reason: string | null;
}

export interface Candidate { subjectId: string; externalId: string; userId: string | null; score: number; position: Position; }

export interface IdentificationResult {
  decision: Decision; modality: string; threshold: number; quality: number; liveness: number | null;
  candidates: Candidate[]; gallerySize: number; reasonCode: string | null; reason: string | null;
}

export interface TemplateSummary {
  id: string; subjectId: string; modality: string; position: Position; source: CaptureSource;
  algorithm: string; qualityScore: number; createdAt: string;
}

export interface SubjectTemplates { subjectId: string; templates: TemplateSummary[]; unavailableModalities: string[]; }
