import Foundation

/// Route slugs: /v1/biometrics/{slug}/...
public enum Modality: String, Sendable, CaseIterable {
    case face, fingerprint, iris, retina, ear, gait
    case palmPrint = "palm-print", fingerVein = "finger-vein", palmVein = "palm-vein", handGeometry = "hand-geometry"
}

public enum Decision: String, Codable, Sendable { case match = "Match", noMatch = "NoMatch", rejected = "Rejected" }
public enum SubjectStatus: String, Codable, Sendable { case active = "Active", suspended = "Suspended" }

public struct Subject: Codable, Sendable, Identifiable {
    public let id: UUID
    public let externalId: String
    public let displayName: String?
    /// The linked Nexid user (biometric sign-in), or nil for a standalone subject.
    public let userId: UUID?
    public let status: SubjectStatus
    public let createdAt: Date
    public let updatedAt: Date
}

/// One frame: JPEG, PNG, BMP or WebP, at most 10 MB.
public struct CaptureImage: Sendable {
    public let data: Data
    public let contentType: String
    public init(jpeg data: Data) { self.data = data; self.contentType = "image/jpeg" }
    public init(data: Data, contentType: String) { self.data = data; self.contentType = contentType }
}

public struct Capture: Sendable {
    public var images: [CaptureImage]
    /// RightIndex, LeftEye, RightHand ...; nil = Unspecified (face, gait).
    public var position: String?
    /// Camera, Scanner, Upload or Video; nil = Upload.
    public var source: String?
    public init(images: [CaptureImage], position: String? = nil, source: String? = "Camera") {
        self.images = images; self.position = position; self.source = source
    }
}

public struct Capabilities: Codable, Sendable {
    public let modality: String
    public let category: String
    public let slug: String
    public let enabled: Bool
    public let available: Bool
    public let algorithm: String?
    public let threshold: Double?
    public let minFrames: Int
    public let maxFrames: Int
    public let livenessAvailable: Bool
    public let livenessRequiredForEnrollment: Bool
    public let livenessRequiredForMatching: Bool
    public let requiresPosition: Bool
    public let allowedPositions: [String]
    public let minQuality: Double
    public let minWidth: Int
    public let minHeight: Int
}

public struct EnrollmentResult: Codable, Sendable {
    public let templateId: UUID
    public let modality: String
    public let position: String
    public let algorithm: String
    public let quality: Double
    public let liveness: Double?
    public let replacedTemplateIds: [UUID]
}

public struct VerificationResult: Codable, Sendable {
    public let decision: Decision
    public let modality: String
    public let score: Double?
    public let threshold: Double
    public let quality: Double
    public let liveness: Double?
    public let reasonCode: String?
    public let reason: String?
}

public struct Candidate: Codable, Sendable {
    public let subjectId: UUID
    public let externalId: String
    public let userId: UUID?
    public let score: Double
    public let position: String
}

public struct IdentificationResult: Codable, Sendable {
    public let decision: Decision
    public let modality: String
    public let threshold: Double
    public let quality: Double
    public let liveness: Double?
    public let candidates: [Candidate]
    public let gallerySize: Int
    public let reasonCode: String?
    public let reason: String?
}

public struct TemplateSummary: Codable, Sendable, Identifiable {
    public let id: UUID
    public let subjectId: UUID
    public let modality: String
    public let position: String
    public let source: String
    public let algorithm: String
    public let qualityScore: Double
    public let createdAt: Date
}

public struct SubjectTemplates: Codable, Sendable {
    public let subjectId: UUID
    public let templates: [TemplateSummary]
    public let unavailableModalities: [String]
}

/// One page of `GET /v1/biometrics/subjects`, newest first.
public struct SubjectPage: Codable, Sendable {
    public let items: [Subject]
    public let total: Int
    public let skip: Int
    public let take: Int
}

/// Filters of `listSubjects`. `search` matches the exact external id or the start of the display name; `take` is
/// 1-200 (nil means the server default, 50).
public struct SubjectQuery: Sendable {
    public var search: String?
    public var externalId: String?
    public var linkedToUser: Bool?
    public var skip: Int?
    public var take: Int?

    public init(search: String? = nil, externalId: String? = nil, linkedToUser: Bool? = nil, skip: Int? = nil, take: Int? = nil) {
        self.search = search
        self.externalId = externalId
        self.linkedToUser = linkedToUser
        self.skip = skip
        self.take = take
    }
}
