namespace Nexid.Biometrics.Client.Models;

public sealed record EnrollmentResult(Guid TemplateId, string Modality, BiometricPosition Position, string Algorithm, double Quality, double? Liveness, IReadOnlyList<Guid> ReplacedTemplateIds);
