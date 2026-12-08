namespace Nexid.Biometrics.Client.Models;

public sealed record IdentificationCandidate(Guid SubjectId, string ExternalId, Guid? UserId, double Score, BiometricPosition Position);
