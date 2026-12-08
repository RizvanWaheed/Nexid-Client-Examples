namespace Nexid.Biometrics.Client.Models;

/// <summary>One page of <c>GET /v1/biometrics/subjects</c>, newest first.</summary>
public sealed record SubjectPage(IReadOnlyList<Subject> Items, int Total, int Skip, int Take);
