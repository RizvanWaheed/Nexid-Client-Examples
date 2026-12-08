namespace Nexid.Biometrics.Client.Models;

public sealed record ModalityCapabilities(
    string Modality,
    string Category,
    string Slug,
    bool Enabled,
    bool Available,
    string? Algorithm,
    double? Threshold,
    int MinFrames,
    int MaxFrames,
    bool LivenessAvailable,
    bool LivenessRequiredForEnrollment,
    bool LivenessRequiredForMatching,
    bool RequiresPosition,
    IReadOnlyList<BiometricPosition> AllowedPositions,
    double MinQuality,
    int MinWidth,
    int MinHeight);
