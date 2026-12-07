import SwiftUI

/// Nexid example · iOS app in Swift. Sign in with the system browser (ASWebAuthenticationSession), call the Orders
/// API, ask it which actions an order allows (GET /orders/{id}/actions: the API asks Nexid Authorization), and act on
/// the answer.
@main
struct NexidExampleApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
        }
    }
}
