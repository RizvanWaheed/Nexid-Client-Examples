namespace Nexid.Biometrics.Client.Models;

public sealed record IdentificationResult(MatchDecision Decision, string Modality, double Threshold, double Quality, double? Liveness, IReadOnlyList<IdentificationCandidate> Candidates, int GallerySize, string? ReasonCode, string? Reason);
