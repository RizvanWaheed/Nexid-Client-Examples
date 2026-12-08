import NexidBiometrics
import SwiftUI

/// Add NSCameraUsageDescription to Info.plist. Use HTTPS only (App Transport Security defaults).
/// Sign the user in with AppAuth-iOS or ASWebAuthenticationSession (authorization code + PKCE) and store tokens in the Keychain.
@main
struct NexidBiometricsSampleApp: App {
    private let client = NexidBiometricsClient(baseURL: URL(string: "http://localhost:8080")!) {
        try await TokenStore.shared.freshAccessToken()
    }

    var body: some Scene {
        WindowGroup {
            // The subject to verify, e.g. from a search screen or a scanned CNIC lookup.
            FaceVerifyView(model: FaceVerifyModel(client: client), subjectId: UUID(uuidString: "00000000-0000-0000-0000-000000000000")!)
        }
    }
}

/// Replace with your AppAuth-iOS OIDAuthState: `performAction(freshTokens:)` refreshes as needed.
actor TokenStore {
    static let shared = TokenStore()
    private var accessToken: String?

    func set(_ token: String) { accessToken = token }

    func freshAccessToken() throws -> String {
        guard let accessToken else { throw URLError(.userAuthenticationRequired) }
        return accessToken
    }
}
