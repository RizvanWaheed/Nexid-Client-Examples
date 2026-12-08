namespace Nexid.Biometrics.Client.Models;

/// <summary>
/// Filters of <see cref="NexidBiometricsClient.ListSubjectsAsync"/>. <see cref="Search"/> matches the exact external id or
/// the start of the display name; <see cref="Take"/> is 1-200 (null means the server default, 50).
/// </summary>
public sealed record SubjectQuery(string? Search = null, string? ExternalId = null, bool? LinkedToUser = null, int? Skip = null, int? Take = null);
