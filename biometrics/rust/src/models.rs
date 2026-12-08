use serde::{Deserialize, Serialize};

/// Route slugs: `/v1/biometrics/{slug}/...`.
pub mod modality {
    pub const FACE: &str = "face";
    pub const FINGERPRINT: &str = "fingerprint";
    pub const PALM_PRINT: &str = "palm-print";
    pub const IRIS: &str = "iris";
    pub const RETINA: &str = "retina";
    pub const FINGER_VEIN: &str = "finger-vein";
    pub const PALM_VEIN: &str = "palm-vein";
    pub const HAND_GEOMETRY: &str = "hand-geometry";
    pub const EAR: &str = "ear";
    pub const GAIT: &str = "gait";
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum Decision {
    Match,
    NoMatch,
    Rejected,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum SubjectStatus {
    Active,
    Suspended,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Subject {
    pub id: String,
    pub external_id: String,
    pub display_name: Option<String>,
    /// The linked Nexid user (biometric sign-in), or `None` for a standalone subject.
    #[serde(default)]
    pub user_id: Option<String>,
    pub status: SubjectStatus,
    pub created_at: String,
    pub updated_at: String,
}

/// One frame: JPEG, PNG, BMP or WebP, at most 10 MB.
#[derive(Debug, Clone)]
pub struct Image {
    pub data: Vec<u8>,
    pub content_type: String,
    pub file_name: Option<String>,
}

impl Image {
    pub fn jpeg(data: Vec<u8>) -> Self {
        Self {
            data,
            content_type: "image/jpeg".into(),
            file_name: None,
        }
    }
}

/// Capture for enroll, verify and identify.
#[derive(Debug, Clone, Default)]
pub struct Capture {
    pub images: Vec<Image>,
    /// `RightIndex`, `LeftEye`, `RightHand`, ...; `None` = Unspecified (face, gait).
    pub position: Option<String>,
    /// `Camera`, `Scanner`, `Upload` or `Video`; `None` = Upload.
    pub source: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Capabilities {
    pub modality: String,
    pub category: String,
    pub slug: String,
    pub enabled: bool,
    pub available: bool,
    pub algorithm: Option<String>,
    pub threshold: Option<f64>,
    pub min_frames: u32,
    pub max_frames: u32,
    pub liveness_available: bool,
    pub liveness_required_for_enrollment: bool,
    pub liveness_required_for_matching: bool,
    pub requires_position: bool,
    pub allowed_positions: Vec<String>,
    pub min_quality: f64,
    pub min_width: u32,
    pub min_height: u32,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct EnrollmentResult {
    pub template_id: String,
    pub modality: String,
    pub position: String,
    pub algorithm: String,
    pub quality: f64,
    pub liveness: Option<f64>,
    pub replaced_template_ids: Vec<String>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct VerificationResult {
    pub decision: Decision,
    pub modality: String,
    pub score: Option<f64>,
    pub threshold: f64,
    pub quality: f64,
    pub liveness: Option<f64>,
    pub reason_code: Option<String>,
    pub reason: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Candidate {
    pub subject_id: String,
    pub external_id: String,
    #[serde(default)]
    pub user_id: Option<String>,
    pub score: f64,
    pub position: String,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct IdentificationResult {
    pub decision: Decision,
    pub modality: String,
    pub threshold: f64,
    pub quality: f64,
    pub liveness: Option<f64>,
    pub candidates: Vec<Candidate>,
    pub gallery_size: u32,
    pub reason_code: Option<String>,
    pub reason: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct TemplateSummary {
    pub id: String,
    pub subject_id: String,
    pub modality: String,
    pub position: String,
    pub source: String,
    pub algorithm: String,
    pub quality_score: f64,
    pub created_at: String,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SubjectTemplates {
    pub subject_id: String,
    pub templates: Vec<TemplateSummary>,
    pub unavailable_modalities: Vec<String>,
}

/// Filters of `GET /v1/biometrics/subjects` (newest first). `search` matches the exact external id or the start of
/// the display name; `take` is 1-200 (`None` means the server default, 50).
#[derive(Debug, Clone, Default)]
pub struct SubjectQuery {
    pub search: Option<String>,
    pub external_id: Option<String>,
    pub linked_to_user: Option<bool>,
    pub skip: Option<u32>,
    pub take: Option<u32>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SubjectPage {
    pub items: Vec<Subject>,
    pub total: u32,
    pub skip: u32,
    pub take: u32,
}

/// `PATCH /v1/biometrics/subjects/{id}`: only the fields that are `Some` change.
#[derive(Debug, Clone, Default, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SubjectUpdate {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub display_name: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub status: Option<SubjectStatus>,
}
