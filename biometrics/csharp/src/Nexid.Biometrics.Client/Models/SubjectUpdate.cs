namespace Nexid.Biometrics.Client.Models;

/// <summary><c>PATCH /v1/biometrics/subjects/{id}</c>: only the properties that are set change.</summary>
public sealed record SubjectUpdate(string? DisplayName = null, SubjectStatus? Status = null);
