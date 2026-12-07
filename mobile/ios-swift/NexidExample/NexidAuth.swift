import CryptoKit
import Foundation

/// Tokens kept between launches (in the Keychain).
struct StoredTokens: Codable, Sendable {
    var accessToken: String
    var refreshToken: String?
    var idToken: String
    var expiresAt: Date
}

/// The parts of the discovery document the app uses.
struct Discovery: Decodable, Sendable {
    let issuer: String
    let authorizationEndpoint: URL
    let tokenEndpoint: URL
    let endSessionEndpoint: URL?
    let revocationEndpoint: URL?

    enum CodingKeys: String, CodingKey {
        case issuer
        case authorizationEndpoint = "authorization_endpoint"
        case tokenEndpoint = "token_endpoint"
        case endSessionEndpoint = "end_session_endpoint"
        case revocationEndpoint = "revocation_endpoint"
    }
}

/// A browser round trip: opens `url` in the system browser and returns the callback URL with the given scheme.
/// ContentView provides it from SwiftUI's WebAuthenticationSession (ASWebAuthenticationSession).
typealias BrowserSession = @MainActor (_ url: URL, _ callbackScheme: String) async throws -> URL

/// Sign-in, tokens and API calls.
///
/// - Authorization code + PKCE (S256) with the public client "Examples · Mobile", in the system browser: the app never
///   sees the password, and the browser's Nexid session gives single sign-on.
/// - The ID token comes straight from the token endpoint over TLS: its issuer, audience, expiry and nonce are checked,
///   its signature is not checked again (OpenID Connect Core §3.1.3.7).
/// - Tokens are kept in the Keychain. The access token is renewed within 60 seconds of its expiry, one renewal at a
///   time (`renewal`; Nexid rotates refresh tokens).
/// - A 401 from the API forces one renewal and one retry. invalid_grant ends the session.
@MainActor
final class NexidAuth: ObservableObject {
    @Published private(set) var tokens: StoredTokens?
    @Published var endedReason: String?

    let config: NexidConfig
    private var discovery: Discovery?
    private var renewal: Task<String, Error>?
    private static let renewBefore: TimeInterval = 60

    init(config: NexidConfig) {
        self.config = config
        if let data = Keychain.read() { tokens = try? JSONDecoder().decode(StoredTokens.self, from: data) }
    }

    var idClaims: [String: Any] { Self.jwtPayload(tokens?.idToken) }

    // MARK: Sign-in

    func signIn(browser: BrowserSession) async throws {
        let d = try await loadDiscovery()
        let state = Self.randomString(), nonce = Self.randomString(), verifier = Self.randomString(32)
        var components = URLComponents(url: d.authorizationEndpoint, resolvingAgainstBaseURL: false)!
        components.queryItems = [
            URLQueryItem(name: "response_type", value: "code"),
            URLQueryItem(name: "client_id", value: config.clientId),
            URLQueryItem(name: "redirect_uri", value: config.redirectUri.absoluteString),
            URLQueryItem(name: "scope", value: config.scope),
            URLQueryItem(name: "state", value: state),
            URLQueryItem(name: "nonce", value: nonce),
            URLQueryItem(name: "code_challenge", value: Self.pkceChallenge(verifier)), // PKCE S256: Nexid requires it
            URLQueryItem(name: "code_challenge_method", value: "S256"),
        ]
        let callback = try await browser(components.url!, config.callbackScheme)
        let query = Dictionary(uniqueKeysWithValues: (URLComponents(url: callback, resolvingAgainstBaseURL: false)?.queryItems ?? []).map { ($0.name, $0.value ?? "") })
        if let error = query["error"] { throw NexidError.oauth(error, query["error_description"]) }
        guard query["state"] == state, let code = query["code"] else { throw NexidError.message("Invalid sign-in response (state mismatch).") }

        let response = try await tokenRequest([
            "grant_type": "authorization_code", "code": code, "redirect_uri": config.redirectUri.absoluteString,
            "code_verifier": verifier, "client_id": config.clientId,
        ])
        guard let idToken = response.idToken else { throw NexidError.message("No ID token: request the openid scope.") }
        try validateIdToken(idToken, nonce: nonce, issuer: d.issuer)
        store(response, previous: nil)
    }

    // MARK: API calls

    /// Calls the Orders API with a fresh access token; a 401 forces one renewal and one retry.
    func callApi(_ method: String, _ path: String) async throws -> (status: Int, body: String) {
        let first = try await send(method, path, token: try await freshToken(force: false))
        guard first.status == 401 else { return first }
        // Expired in flight, or the API's clock is ahead: renew once and repeat. A second 401 is shown as is.
        return try await send(method, path, token: try await freshToken(force: true))
    }

    func renewNow() async throws { _ = try await freshToken(force: true) }

    /// Treats the access token as expired, so the next call renews it first (testing).
    func expireNow() {
        guard var t = tokens else { return }
        t.expiresAt = .distantPast
        tokens = t
        save()
    }

    // MARK: Sign-out

    /// Revokes the refresh token (RFC 7009, public client), forgets the tokens and ends the browser's Nexid session
    /// (RP-initiated logout).
    func signOut(browser: BrowserSession) async {
        guard let ending = tokens else { return }
        tokens = nil
        Keychain.clear()
        guard let d = try? await loadDiscovery() else { return }
        if let revocation = d.revocationEndpoint, let refresh = ending.refreshToken {
            var request = URLRequest(url: revocation)
            request.httpMethod = "POST"
            request.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")
            request.httpBody = Self.form(["token": refresh, "token_type_hint": "refresh_token", "client_id": config.clientId])
            _ = try? await URLSession.shared.data(for: request) // best effort: end-session also ends the Nexid session
        }
        guard let endSession = d.endSessionEndpoint, var components = URLComponents(url: endSession, resolvingAgainstBaseURL: false) else { return }
        components.queryItems = [
            URLQueryItem(name: "id_token_hint", value: ending.idToken),
            URLQueryItem(name: "post_logout_redirect_uri", value: config.postLogoutRedirectUri.absoluteString),
            URLQueryItem(name: "client_id", value: config.clientId),
        ]
        _ = try? await browser(components.url!, config.callbackScheme)
    }

    // MARK: Internals

    /// An access token with more than 60 s left, renewing first if needed. Concurrent callers share one renewal.
    private func freshToken(force: Bool) async throws -> String {
        guard let t = tokens else { throw NexidError.sessionEnded("Not signed in.") }
        if !force, t.expiresAt.timeIntervalSinceNow > Self.renewBefore { return t.accessToken }
        if let running = renewal { return try await running.value }
        let task = Task { () throws -> String in
            defer { renewal = nil }
            guard let refresh = tokens?.refreshToken else {
                end("No refresh token: request offline_access and allow refresh tokens for the application.")
                throw NexidError.sessionEnded(endedReason ?? "")
            }
            do {
                let response = try await tokenRequest(["grant_type": "refresh_token", "refresh_token": refresh, "client_id": config.clientId])
                store(response, previous: tokens) // a new refresh token: rotation
                return response.accessToken
            } catch NexidError.oauth("invalid_grant", let description) {
                // The Nexid session was signed out, revoked or timed out; the account was disabled; the user lost the
                // application; or the refresh token expired or was already used.
                end(description ?? "The refresh token was refused.")
                throw NexidError.sessionEnded(endedReason ?? "")
            }
        }
        renewal = task
        return try await task.value
    }

    private func end(_ reason: String) {
        tokens = nil
        Keychain.clear()
        endedReason = reason
    }

    private struct TokenResponse: Decodable {
        let accessToken: String
        let refreshToken: String?
        let idToken: String?
        let expiresIn: Double?
        enum CodingKeys: String, CodingKey {
            case accessToken = "access_token", refreshToken = "refresh_token", idToken = "id_token", expiresIn = "expires_in"
        }
    }

    private struct OAuthErrorBody: Decodable {
        let error: String
        let error_description: String?
    }

    private func tokenRequest(_ fields: [String: String]) async throws -> TokenResponse {
        let d = try await loadDiscovery()
        var request = URLRequest(url: d.tokenEndpoint)
        request.httpMethod = "POST"
        request.setValue("application/x-www-form-urlencoded", forHTTPHeaderField: "Content-Type")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.httpBody = Self.form(fields)
        let (data, response) = try await URLSession.shared.data(for: request)
        guard (response as? HTTPURLResponse)?.statusCode == 200 else {
            let error = try? JSONDecoder().decode(OAuthErrorBody.self, from: data)
            throw NexidError.oauth(error?.error ?? "http_\((response as? HTTPURLResponse)?.statusCode ?? 0)", error?.error_description)
        }
        return try JSONDecoder().decode(TokenResponse.self, from: data)
    }

    private func store(_ response: TokenResponse, previous: StoredTokens?) {
        tokens = StoredTokens(
            accessToken: response.accessToken,
            refreshToken: response.refreshToken ?? previous?.refreshToken,
            idToken: response.idToken ?? previous?.idToken ?? "",
            expiresAt: Date().addingTimeInterval(response.expiresIn ?? 900))
        save()
    }

    private func save() {
        if let tokens, let data = try? JSONEncoder().encode(tokens) { Keychain.write(data) }
    }

    private func send(_ method: String, _ path: String, token: String) async throws -> (status: Int, body: String) {
        var request = URLRequest(url: URL(string: config.ordersApi.absoluteString + path)!)
        request.httpMethod = method
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        do {
            let (data, response) = try await URLSession.shared.data(for: request)
            return ((response as? HTTPURLResponse)?.statusCode ?? 0, String(decoding: data, as: UTF8.self))
        } catch {
            throw NexidError.message("Orders API not reachable at \(config.ordersApi) (\(error.localizedDescription)).")
        }
    }

    private func loadDiscovery() async throws -> Discovery {
        if let discovery { return discovery }
        let url = config.issuer.appendingPathComponent(".well-known/openid-configuration")
        do {
            let (data, _) = try await URLSession.shared.data(from: url)
            let d = try JSONDecoder().decode(Discovery.self, from: data)
            discovery = d
            return d
        } catch {
            throw NexidError.message("Discovery failed: \(error.localizedDescription). Is Nexid running at \(config.issuer)?")
        }
    }

    /// Issuer, audience, authorized party, expiry and nonce (OpenID Connect Core §3.1.3.7).
    private func validateIdToken(_ token: String, nonce: String, issuer: String) throws {
        let claims = Self.jwtPayload(token)
        guard claims["iss"] as? String == issuer else { throw NexidError.message("ID token issuer mismatch.") }
        let audience = (claims["aud"] as? [String]) ?? [(claims["aud"] as? String) ?? ""]
        guard audience.contains(config.clientId) else { throw NexidError.message("ID token audience is not this app.") }
        if audience.count > 1, claims["azp"] as? String != config.clientId { throw NexidError.message("ID token azp is not this app.") }
        guard let exp = claims["exp"] as? Double, Date(timeIntervalSince1970: exp + 30) > Date() else { throw NexidError.message("ID token expired.") }
        guard claims["nonce"] as? String == nonce else { throw NexidError.message("ID token nonce mismatch.") }
    }

    static func jwtPayload(_ jwt: String?) -> [String: Any] {
        guard let part = jwt?.split(separator: ".").dropFirst().first else { return [:] }
        var base64 = part.replacingOccurrences(of: "-", with: "+").replacingOccurrences(of: "_", with: "/")
        base64 += String(repeating: "=", count: (4 - base64.count % 4) % 4)
        guard let data = Data(base64Encoded: base64), let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return [:] }
        return object
    }

    private static func randomString(_ count: Int = 24) -> String {
        var bytes = [UInt8](repeating: 0, count: count)
        _ = SecRandomCopyBytes(kSecRandomDefault, count, &bytes)
        return base64url(Data(bytes))
    }

    private static func pkceChallenge(_ verifier: String) -> String {
        base64url(Data(SHA256.hash(data: Data(verifier.utf8))))
    }

    private static func base64url(_ data: Data) -> String {
        data.base64EncodedString().replacingOccurrences(of: "+", with: "-").replacingOccurrences(of: "/", with: "_").replacingOccurrences(of: "=", with: "")
    }

    private static func form(_ fields: [String: String]) -> Data {
        var allowed = CharacterSet.alphanumerics
        allowed.insert(charactersIn: "-._~")
        return fields.map { "\($0.key)=\($0.value.addingPercentEncoding(withAllowedCharacters: allowed) ?? "")" }.joined(separator: "&").data(using: .utf8)!
    }
}
