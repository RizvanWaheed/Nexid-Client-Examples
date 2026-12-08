import AVFoundation
import UIKit

/// Front camera session with in-memory JPEG capture (frames never touch disk).
final class CameraController: NSObject, AVCapturePhotoCaptureDelegate, @unchecked Sendable {
    let session = AVCaptureSession()
    private let output = AVCapturePhotoOutput()
    private let queue = DispatchQueue(label: "nexid.camera")
    private var pending: CheckedContinuation<Data, Error>?

    func start() async throws {
        guard await AVCaptureDevice.requestAccess(for: .video) else { throw CameraError.permissionDenied }
        try await withCheckedThrowingContinuation { (cont: CheckedContinuation<Void, Error>) in
            queue.async { [self] in
                do {
                    session.beginConfiguration()
                    session.sessionPreset = .photo
                    guard let device = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .front) else { throw CameraError.unavailable }
                    let input = try AVCaptureDeviceInput(device: device)
                    if session.canAddInput(input) { session.addInput(input) }
                    if session.canAddOutput(output) { session.addOutput(output) }
                    session.commitConfiguration()
                    session.startRunning()
                    cont.resume()
                } catch {
                    session.commitConfiguration()
                    cont.resume(throwing: error)
                }
            }
        }
    }

    func stop() { queue.async { [session] in session.stopRunning() } }

    /// Several frames let the face service check liveness and frame consistency.
    func captureJPEGs(count: Int = 3, interval: Duration = .milliseconds(150)) async throws -> [Data] {
        var frames: [Data] = []
        for i in 0..<count {
            if i > 0 { try await Task.sleep(for: interval) }
            frames.append(try await captureJPEG())
        }
        return frames
    }

    private func captureJPEG() async throws -> Data {
        try await withCheckedThrowingContinuation { cont in
            queue.async { [self] in
                pending = cont
                output.capturePhoto(with: AVCapturePhotoSettings(format: [AVVideoCodecKey: AVVideoCodecType.jpeg]), delegate: self)
            }
        }
    }

    func photoOutput(_ output: AVCapturePhotoOutput, didFinishProcessingPhoto photo: AVCapturePhoto, error: Error?) {
        queue.async { [self] in
            let cont = pending
            pending = nil
            if let error { cont?.resume(throwing: error) }
            else if let data = photo.fileDataRepresentation() { cont?.resume(returning: data) }
            else { cont?.resume(throwing: CameraError.unavailable) }
        }
    }

    enum CameraError: LocalizedError {
        case permissionDenied, unavailable
        var errorDescription: String? { self == .permissionDenied ? "Camera permission is required." : "Camera is unavailable." }
    }
}
