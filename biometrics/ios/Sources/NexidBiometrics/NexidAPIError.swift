import Foundation

/// RFC 9457 problem details. `code` is stable: subject.not_found, capture.quality_insufficient, ...
public struct NexidAPIError: Error, Sendable, LocalizedError {
    public let status: Int
    public let code: String
    public let title: String
    public let detail: String
    public let traceId: String?
    public let retryAfter: TimeInterval?

    /// The subject should retake the capture (quality, liveness, position, no face...).
    public var isCaptureRejected: Bool { status == 422 }
    public var errorDescription: String? { detail }
}

struct ProblemDetails: Decodable {
    let code: String?
    let title: String?
    let detail: String?
    let traceId: String?
}
