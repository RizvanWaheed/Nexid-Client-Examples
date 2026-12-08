import Foundation

/// Returns the signed-in user's access token (AppAuth-iOS / ASWebAuthenticationSession: authorization code + PKCE).
/// Never embed a client secret in the app.
public typealias AccessTokenProvider = @Sendable () async throws -> String

/// async/await client for the Nexid Biometrics gateway.
public final class NexidBiometricsClient: Sendable {
    let baseURL: URL
    let accessToken: AccessTokenProvider
    let session: URLSession
    static func makeDecoder() -> JSONDecoder {
        let d = JSONDecoder()
        d.dateDecodingStrategy = .custom { decoder in
            let text = try decoder.singleValueContainer().decode(String.self)
            let f = ISO8601DateFormatter()
            f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
            if let date = f.date(from: text) { return date }
            f.formatOptions = [.withInternetDateTime]
            if let date = f.date(from: text) { return date }
            throw DecodingError.dataCorrupted(.init(codingPath: decoder.codingPath, debugDescription: "Invalid date \(text)"))
        }
        return d
    }

    /// - Parameter baseURL: gateway root, e.g. http://localhost:8080
    public init(baseURL: URL, accessToken: @escaping AccessTokenProvider, session: URLSession = .shared) {
        self.baseURL = baseURL
        self.accessToken = accessToken
        self.session = session
    }

    // MARK: subjects
    public func createSubject(externalId: String, displayName: String? = nil) async throws -> Subject {
        try await json("POST", "v1/biometrics/subjects", body: ["externalId": externalId, "displayName": displayName])
    }

    public func subject(id: UUID) async throws -> Subject {
        try await json("GET", "v1/biometrics/subjects/\(id.uuidString.lowercased())")
    }

    public func findSubject(externalId: String) async throws -> Subject {
        var c = URLComponents()
        c.queryItems = [URLQueryItem(name: "externalId", value: externalId)]
        return try await json("GET", "v1/biometrics/subjects/lookup?\(c.percentEncodedQuery ?? "")")
    }

    /// Pages through the organisation's subjects, newest first.
    public func listSubjects(_ query: SubjectQuery = SubjectQuery()) async throws -> SubjectPage {
        var items: [URLQueryItem] = []
        if let v = query.search, !v.isEmpty { items.append(URLQueryItem(name: "search", value: v)) }
        if let v = query.externalId, !v.isEmpty { items.append(URLQueryItem(name: "externalId", value: v)) }
        if let v = query.linkedToUser { items.append(URLQueryItem(name: "linkedToUser", value: v ? "true" : "false")) }
        if let v = query.skip { items.append(URLQueryItem(name: "skip", value: String(v))) }
        if let v = query.take { items.append(URLQueryItem(name: "take", value: String(v))) }
        var c = URLComponents()
        c.queryItems = items
        let qs = items.isEmpty ? "" : "?\(c.percentEncodedQuery ?? "")"
        return try await json("GET", "v1/biometrics/subjects\(qs)")
    }

    /// Renames, suspends or reactivates a subject; nil arguments are left unchanged (scope biometrics.admin).
    public func updateSubject(id: UUID, displayName: String? = nil, status: SubjectStatus? = nil) async throws -> Subject {
        var body: [String: String?] = [:]
        if let displayName { body["displayName"] = .some(displayName) }
        if let status { body["status"] = .some(status.rawValue) }
        return try await json("PATCH", "v1/biometrics/subjects/\(id.uuidString.lowercased())", body: body)
    }

    /// Scope biometrics.admin.
    public func setSubjectStatus(id: UUID, status: SubjectStatus) async throws -> Subject {
        try await json("PATCH", "v1/biometrics/subjects/\(id.uuidString.lowercased())/status", body: ["status": status.rawValue])
    }

    /// 202: every deployed modality erases the subject's templates asynchronously.
    public func deleteSubject(id: UUID) async throws {
        let _: Empty = try await json("DELETE", "v1/biometrics/subjects/\(id.uuidString.lowercased())")
    }

    // MARK: gateway aggregation
    public func modalities() async throws -> [Capabilities] {
        try await json("GET", "v1/biometrics/modalities")
    }

    public func subjectTemplates(subjectId: UUID) async throws -> SubjectTemplates {
        try await json("GET", "v1/biometrics/subjects/\(subjectId.uuidString.lowercased())/templates")
    }

    // MARK: one modality
    public func capabilities(_ modality: Modality) async throws -> Capabilities {
        try await json("GET", "v1/biometrics/\(modality.rawValue)/capabilities")
    }

    /// `externalId` registers the subject implicitly in Standalone deployments.
    public func enroll(_ modality: Modality, subjectId: UUID, capture: Capture, externalId: String? = nil) async throws -> EnrollmentResult {
        try await multipart("v1/biometrics/\(modality.rawValue)/subjects/\(subjectId.uuidString.lowercased())/enrollments", capture, ["externalId": externalId])
    }

    /// 1:1. `.noMatch` and `.rejected` are results, not errors.
    public func verify(_ modality: Modality, subjectId: UUID, capture: Capture) async throws -> VerificationResult {
        try await multipart("v1/biometrics/\(modality.rawValue)/subjects/\(subjectId.uuidString.lowercased())/verifications", capture, [:])
    }

    public func identify(_ modality: Modality, capture: Capture, maxCandidates: Int? = nil) async throws -> IdentificationResult {
        try await multipart("v1/biometrics/\(modality.rawValue)/identifications", capture, ["maxCandidates": maxCandidates.map(String.init)])
    }

    public func templates(_ modality: Modality, subjectId: UUID) async throws -> [TemplateSummary] {
        try await json("GET", "v1/biometrics/\(modality.rawValue)/subjects/\(subjectId.uuidString.lowercased())/templates")
    }

    public func deleteTemplate(_ modality: Modality, subjectId: UUID, templateId: UUID) async throws {
        let _: Empty = try await json("DELETE",
            "v1/biometrics/\(modality.rawValue)/subjects/\(subjectId.uuidString.lowercased())/templates/\(templateId.uuidString.lowercased())")
    }

    /// Erases every template of the subject in this modality only (the subject itself stays).
    public func eraseSubject(_ modality: Modality, subjectId: UUID) async throws {
        let _: Empty = try await json("DELETE", "v1/biometrics/\(modality.rawValue)/subjects/\(subjectId.uuidString.lowercased())")
    }

    // MARK: transport
    private struct Empty: Decodable {}

    private func json<T: Decodable>(_ method: String, _ path: String, body: [String: String?]? = nil) async throws -> T {
        var request = try await makeRequest(method, path)
        if let body {
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONSerialization.data(withJSONObject: body.mapValues { value -> Any in
                if let value { return value } else { return NSNull() }
            })
        }
        return try await send(request)
    }

    private func multipart<T: Decodable>(_ path: String, _ capture: Capture, _ fields: [String: String?]) async throws -> T {
        precondition(!capture.images.isEmpty, "A capture needs at least one image.")
        var form = MultipartFormData()
        form.field("position", capture.position)
        form.field("source", capture.source)
        for (k, v) in fields { form.field(k, v) }
        for (i, image) in capture.images.enumerated() {
            form.file("images", fileName: "frame-\(i).jpg", contentType: image.contentType, data: image.data)
        }
        var request = try await makeRequest("POST", path)
        request.setValue(form.contentType, forHTTPHeaderField: "Content-Type")
        request.httpBody = form.finish()
        return try await send(request)
    }

    private func makeRequest(_ method: String, _ path: String) async throws -> URLRequest {
        let root = baseURL.absoluteString.hasSuffix("/") ? String(baseURL.absoluteString.dropLast()) : baseURL.absoluteString
        guard let url = URL(string: root + "/" + path) else { throw URLError(.badURL) }
        let token = try await accessToken()
        var request = URLRequest(url: url, timeoutInterval: 60)
        request.httpMethod = method
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        return request
    }

    private func send<T: Decodable>(_ request: URLRequest) async throws -> T {
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else { throw URLError(.badServerResponse) }
        guard (200..<300).contains(http.statusCode) else {
            let p = try? Self.makeDecoder().decode(ProblemDetails.self, from: data)
            throw NexidAPIError(
                status: http.statusCode,
                code: p?.code ?? "http.\(http.statusCode)",
                title: p?.title ?? HTTPURLResponse.localizedString(forStatusCode: http.statusCode),
                detail: p?.detail ?? p?.title ?? String(decoding: data.prefix(500), as: UTF8.self),
                traceId: p?.traceId,
                retryAfter: http.value(forHTTPHeaderField: "Retry-After").flatMap(TimeInterval.init))
        }
        if data.isEmpty, let empty = Empty() as? T { return empty }
        return try Self.makeDecoder().decode(T.self, from: data)
    }
}
