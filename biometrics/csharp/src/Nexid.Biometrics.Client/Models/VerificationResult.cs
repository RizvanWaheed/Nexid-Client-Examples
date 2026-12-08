namespace Nexid.Biometrics.Client.Models;

/// <summary>1:1 outcome. <see cref="MatchDecision.Rejected"/> carries a <see cref="ReasonCode"/>.</summary>
public sealed record VerificationResult(MatchDecision Decision, string Modality, double? Score, double Threshold, double Quality, double? Liveness, string? ReasonCode, string? Reason)
{
    public bool IsMatch => Decision == MatchDecision.Match;
}
