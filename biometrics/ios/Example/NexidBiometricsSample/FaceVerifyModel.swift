import Foundation
import NexidBiometrics
import Observation

@MainActor @Observable
final class FaceVerifyModel {
    enum State: Equatable { case idle, busy, done(String, matched: Bool), failed(String) }

    private(set) var state: State = .idle
    let camera = CameraController()
    private let client: NexidBiometricsClient

    init(client: NexidBiometricsClient) { self.client = client }

    func start() async {
        do { try await camera.start() } catch { state = .failed(error.localizedDescription) }
    }

    func verify(subjectId: UUID) async {
        state = .busy
        do {
            let frames = try await camera.captureJPEGs(count: 3).map(CaptureImage.init(jpeg:))
            let r = try await client.verify(.face, subjectId: subjectId, capture: Capture(images: frames, source: "Camera"))
            let score = r.score.map { String(format: "%.2f", $0) } ?? "—"
            state = .done("\(r.decision.rawValue) · score \(score) / threshold \(r.threshold)" + (r.reason.map { " · \($0)" } ?? ""),
                          matched: r.decision == .match)
        } catch let e as NexidAPIError {
            state = .failed(e.isCaptureRejected ? "Please retake: \(e.detail)" : "\(e.title) (\(e.code))")
        } catch {
            state = .failed(error.localizedDescription)
        }
    }
}
