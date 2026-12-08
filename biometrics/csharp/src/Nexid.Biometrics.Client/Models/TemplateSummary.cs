namespace Nexid.Biometrics.Client.Models;

public sealed record TemplateSummary(Guid Id, Guid SubjectId, string Modality, BiometricPosition Position, CaptureSource Source, string Algorithm, double QualityScore, DateTimeOffset CreatedAt);
