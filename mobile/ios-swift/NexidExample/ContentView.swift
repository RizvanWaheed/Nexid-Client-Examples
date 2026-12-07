import AuthenticationServices
import SwiftUI

struct ContentView: View {
    @Environment(\.webAuthenticationSession) private var webAuthenticationSession
    @State private var auth: NexidAuth?
    @State private var output = ""
    @State private var allowed: [String: Set<String>] = [:]
    @State private var configError: String?

    private let orders = ["o-1001", "o-1002", "o-1003"]

    var body: some View {
        NavigationStack {
            Group {
                if let auth {
                    MainView(auth: auth, orders: orders, output: $output, allowed: $allowed, browser: browser)
                } else {
                    Text(configError ?? "Loading…").padding()
                }
            }
            .navigationTitle("Nexid · Swift")
        }
        .task {
            do { auth = NexidAuth(config: try NexidConfig.load()) } catch { configError = error.localizedDescription }
        }
    }

    /// The system browser (ASWebAuthenticationSession) with the browser's shared cookies: single sign-on with Nexid.
    private func browser(_ url: URL, _ scheme: String) async throws -> URL {
        try await webAuthenticationSession.authenticate(using: url, callbackURLScheme: scheme, preferredBrowserSession: .shared)
    }
}

private struct MainView: View {
    @ObservedObject var auth: NexidAuth
    let orders: [String]
    @Binding var output: String
    @Binding var allowed: [String: Set<String>]
    let browser: BrowserSession

    var body: some View {
        List {
            if let tokens = auth.tokens {
                Section {
                    let user = auth.idClaims
                    Text("Signed in as \((user["name"] ?? user["email"] ?? user["sub"] ?? "") as? String ?? "")").font(.headline)
                    TimelineView(.periodic(from: .now, by: 1)) { _ in // access-token countdown
                        let left = max(0, Int(tokens.expiresAt.timeIntervalSinceNow))
                        Text(String(format: "Access token expires in %d:%02d (renewed within 60 s of expiry, before an API call)", left / 60, left % 60))
                            .font(.footnote)
                    }
                }
                Section("Orders API") {
                    Button("GET /me") { run("GET", "/me") }
                    Button("GET /orders") { run("GET", "/orders") }
                    ForEach(orders, id: \.self) { order in
                        HStack {
                            Button("\(order): what may I do?") { checkActions(order) }.buttonStyle(.bordered)
                            Spacer()
                            Button("Approve") { run("POST", "/orders/\(order)/approve") }
                                .disabled(!(allowed[order]?.contains("approve") ?? false))
                            Button("Export") { run("GET", "/orders/\(order)/export") }
                                .disabled(!(allowed[order]?.contains("export") ?? false))
                        }
                        .buttonStyle(.borderless)
                    }
                }
                Section("Session") {
                    Button("Renew now") { perform { try await auth.renewNow(); return "Renewed: new access token and new refresh token." } }
                    Button("Expire access token now") {
                        auth.expireNow()
                        output = "Access token marked as expired. The next API call renews it first."
                    }
                    Button("Sign out", role: .destructive) {
                        Task {
                            await auth.signOut(browser: browser)
                            allowed = [:]
                            output = ""
                        }
                    }
                }
            } else {
                Section {
                    if let reason = auth.endedReason { Text("Your sign-in session has ended. \(reason)").foregroundStyle(.orange) }
                    Text("Authorization code + PKCE in the system browser, public client, tokens in the Keychain.")
                    Button("Sign in with Nexid") {
                        perform {
                            auth.endedReason = nil
                            try await auth.signIn(browser: browser)
                            return "Signed in."
                        }
                    }
                }
            }
            if !output.isEmpty {
                Section("Result") { Text(output).font(.system(.footnote, design: .monospaced)).textSelection(.enabled) }
            }
        }
    }

    /// Asks the API what the user may do with the order: the buttons follow Nexid's decisions. Only a hint for the UI;
    /// the API decides again when the action is called.
    private func checkActions(_ order: String) {
        perform {
            let (status, body) = try await auth.callApi("GET", "/orders/\(order)/actions")
            guard status == 200, let json = try JSONSerialization.jsonObject(with: Data(body.utf8)) as? [String: Any],
                  let actions = json["actions"] as? [[String: Any]] else { return "GET /orders/\(order)/actions → \(status)\n\(body)" }
            allowed[order] = Set(actions.filter { $0["allowed"] as? Bool == true }.compactMap { $0["name"] as? String })
            return "\(order): " + actions.map { a in
                let obligations = (a["obligations"] as? [String]) ?? []
                return "\(a["allowed"] as? Bool == true ? "✔" : "✘") \(a["name"] as? String ?? "")" + (obligations.isEmpty ? "" : " (\(obligations.joined(separator: ",")))")
            }.joined(separator: "  ")
        }
    }

    private func run(_ method: String, _ path: String) {
        perform {
            let (status, body) = try await auth.callApi(method, path)
            return "\(method) \(path) → \(status)\n\(body)"
        }
    }

    private func perform(_ work: @escaping @MainActor () async throws -> String) {
        Task { @MainActor in
            do { output = try await work() } catch NexidError.sessionEnded { output = "" } catch { output = error.localizedDescription }
        }
    }
}
