namespace Nexid.Biometrics.Client;

internal sealed record ProblemPayload(string? Code, string? Title, string? Detail, string? TraceId);
