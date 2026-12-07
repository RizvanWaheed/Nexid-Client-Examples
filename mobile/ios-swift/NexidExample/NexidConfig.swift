import Foundation

/// Settings from Nexid.json, written by examples/mobile/configure.py from examples/.env.
struct NexidConfig: Decodable, Sendable {
    let issuer: URL
    let clientId: String
    let redirectUri: URL
    let postLogoutRedirectUri: URL
    let scope: String
    let ordersApi: URL

    /// The private-use URI scheme the browser returns to (com.nexid.examples.iosswift).
    var callbackScheme: String { redirectUri.scheme ?? "" }

    static func load() throws -> NexidConfig {
        guard let url = Bundle.main.url(forResource: "Nexid", withExtension: "json") else {
            throw NexidError.message("Nexid.json is missing: run python3 examples/mobile/configure.py, then xcodegen and build again.")
        }
        return try JSONDecoder().decode(NexidConfig.self, from: Data(contentsOf: url))
    }
}

enum NexidError: LocalizedError {
    case message(String)
    /// Nexid refused the refresh token: the user must sign in again.
    case sessionEnded(String)
    case oauth(String, String?)

    var errorDescription: String? {
        switch self {
        case .message(let m), .sessionEnded(let m): m
        case .oauth(let error, let description): description.map { "\(error): \($0)" } ?? error
        }
    }
}
