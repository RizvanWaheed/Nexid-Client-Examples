// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "NexidBiometrics",
    platforms: [.iOS(.v16), .macOS(.v13)],
    products: [.library(name: "NexidBiometrics", targets: ["NexidBiometrics"])],
    targets: [.target(name: "NexidBiometrics")]
)
