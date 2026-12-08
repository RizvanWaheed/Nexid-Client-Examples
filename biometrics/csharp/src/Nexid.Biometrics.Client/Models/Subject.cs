namespace Nexid.Biometrics.Client.Models;

/// <summary>A biometric subject; <see cref="UserId"/> is the linked Nexid user (biometric sign-in), or null for a standalone subject.</summary>
public sealed record Subject(Guid Id, string ExternalId, string? DisplayName, Guid? UserId, SubjectStatus Status, DateTimeOffset CreatedAt, DateTimeOffset UpdatedAt);
