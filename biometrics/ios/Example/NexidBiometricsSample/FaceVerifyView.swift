import SwiftUI

struct FaceVerifyView: View {
    @State var model: FaceVerifyModel
    let subjectId: UUID

    var body: some View {
        VStack(spacing: 16) {
            CameraPreview(session: model.camera.session)
                .aspectRatio(3 / 4, contentMode: .fit)
                .clipShape(RoundedRectangle(cornerRadius: 16))
            Button(model.state == .busy ? "Verifying…" : "Verify face") {
                Task { await model.verify(subjectId: subjectId) }
            }
            .buttonStyle(.borderedProminent)
            .disabled(model.state == .busy)
            switch model.state {
            case let .done(text, matched): Text(text).foregroundStyle(matched ? .green : .red).accessibilityAddTraits(.updatesFrequently)
            case let .failed(message): Text(message).foregroundStyle(.red)
            default: EmptyView()
            }
        }
        .padding()
        .task { await model.start() }
        .onDisappear { model.camera.stop() }
    }
}
