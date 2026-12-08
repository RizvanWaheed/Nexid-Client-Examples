# Nexid Biometrics client: iOS (Swift)

Add the package (`Package.swift`) to your app, then see `Example/NexidBiometricsSample` for a SwiftUI screen with
AVFoundation front-camera capture.

```swift
let client = NexidBiometricsClient(baseURL: url) { try await authState.freshAccessToken() }
let r = try await client.verify(.face, subjectId: id, capture: Capture(images: frames.map(CaptureImage.init(jpeg:))))
```

Add `NSCameraUsageDescription` to Info.plist. Sign in with AppAuth-iOS or `ASWebAuthenticationSession` (code + PKCE)
and keep tokens in the Keychain.

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
