package com.lmkr.nexid.biometrics.sample.api

import kotlinx.serialization.Serializable

/** Route slugs: /v1/biometrics/{slug}/... */
object Modality {
    const val FACE = "face"
    const val FINGERPRINT = "fingerprint"
    const val PALM_PRINT = "palm-print"
    const val IRIS = "iris"
    const val RETINA = "retina"
    const val FINGER_VEIN = "finger-vein"
    const val PALM_VEIN = "palm-vein"
    const val HAND_GEOMETRY = "hand-geometry"
    const val EAR = "ear"
    const val GAIT = "gait"
}

@Serializable
data class Subject(
    val id: String, val externalId: String, val displayName: String? = null,
    /** The linked Nexid user (biometric sign-in), or null for a standalone subject. */
    val userId: String? = null,
    val status: String, val createdAt: String, val updatedAt: String,
)

/** One page of GET /v1/biometrics/subjects, newest first. */
@Serializable
data class SubjectPage(val items: List<Subject>, val total: Int, val skip: Int, val take: Int)

/** PATCH /v1/biometrics/subjects/{id}: only non-null fields are sent and changed. */
@Serializable
data class UpdateSubjectRequest(val displayName: String? = null, val status: String? = null)

/** Every template of a subject across the deployed modalities. */
@Serializable
data class SubjectTemplates(val subjectId: String, val templates: List<TemplateSummary>, val unavailableModalities: List<String> = emptyList())

@Serializable
data class CreateSubjectRequest(val externalId: String, val displayName: String? = null)

@Serializable
data class Capabilities(
    val modality: String, val category: String, val slug: String, val enabled: Boolean, val available: Boolean,
    val algorithm: String? = null, val threshold: Double? = null, val minFrames: Int, val maxFrames: Int,
    val livenessAvailable: Boolean, val livenessRequiredForEnrollment: Boolean, val livenessRequiredForMatching: Boolean,
    val requiresPosition: Boolean, val allowedPositions: List<String>, val minQuality: Double, val minWidth: Int, val minHeight: Int,
)

@Serializable
data class EnrollmentResult(
    val templateId: String, val modality: String, val position: String, val algorithm: String,
    val quality: Double, val liveness: Double? = null, val replacedTemplateIds: List<String> = emptyList(),
)

/** decision: Match, NoMatch or Rejected (see reasonCode). */
@Serializable
data class VerificationResult(
    val decision: String, val modality: String, val score: Double? = null, val threshold: Double, val quality: Double,
    val liveness: Double? = null, val reasonCode: String? = null, val reason: String? = null,
) {
    val isMatch: Boolean get() = decision == "Match"
}

@Serializable
data class Candidate(val subjectId: String, val externalId: String, val userId: String? = null, val score: Double, val position: String)

@Serializable
data class IdentificationResult(
    val decision: String, val modality: String, val threshold: Double, val quality: Double, val liveness: Double? = null,
    val candidates: List<Candidate>, val gallerySize: Int, val reasonCode: String? = null, val reason: String? = null,
)

@Serializable
data class TemplateSummary(
    val id: String, val subjectId: String, val modality: String, val position: String, val source: String,
    val algorithm: String, val qualityScore: Double, val createdAt: String,
)

@Serializable
data class ProblemDetails(val status: Int? = null, val code: String? = null, val title: String? = null, val detail: String? = null, val traceId: String? = null)

/** A JPEG/PNG frame (max 10 MB). */
class CaptureImage(val bytes: ByteArray, val contentType: String = "image/jpeg")

/** position: RightIndex, LeftEye, RightHand... (null for face and gait). source: Camera, Scanner, Upload or Video. */
data class Capture(val images: List<CaptureImage>, val position: String? = null, val source: String? = "Camera")
