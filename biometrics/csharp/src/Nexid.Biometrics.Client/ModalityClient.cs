using Nexid.Biometrics.Client.Models;

namespace Nexid.Biometrics.Client;

/// <summary>API of one modality service.</summary>
public sealed class ModalityClient
{
    private static readonly IReadOnlyDictionary<string, string?> NoFields = new Dictionary<string, string?>();

    private readonly NexidBiometricsClient _client;
    private readonly string _prefix;

    internal ModalityClient(NexidBiometricsClient client, string prefix)
    {
        _client = client;
        _prefix = prefix;
    }

    public Task<ModalityCapabilities> GetCapabilitiesAsync(CancellationToken ct = default) =>
        _client.SendJsonAsync<ModalityCapabilities>(HttpMethod.Get, $"{_prefix}/capabilities", null, ct);

    /// <param name="externalId">Registers the subject implicitly in Standalone deployments.</param>
    public Task<EnrollmentResult> EnrollAsync(Guid subjectId, Capture capture, string? externalId = null, CancellationToken ct = default) =>
        _client.SendMultipartAsync<EnrollmentResult>($"{_prefix}/subjects/{subjectId}/enrollments", capture,
            new Dictionary<string, string?> { ["externalId"] = externalId }, ct);

    /// <summary>1:1. NoMatch and Rejected are results, not exceptions.</summary>
    public Task<VerificationResult> VerifyAsync(Guid subjectId, Capture capture, CancellationToken ct = default) =>
        _client.SendMultipartAsync<VerificationResult>($"{_prefix}/subjects/{subjectId}/verifications", capture, NoFields, ct);

    public Task<IdentificationResult> IdentifyAsync(Capture capture, int? maxCandidates = null, CancellationToken ct = default) =>
        _client.SendMultipartAsync<IdentificationResult>($"{_prefix}/identifications", capture,
            new Dictionary<string, string?> { ["maxCandidates"] = maxCandidates?.ToString(System.Globalization.CultureInfo.InvariantCulture) }, ct);

    public Task<IReadOnlyList<TemplateSummary>> GetTemplatesAsync(Guid subjectId, CancellationToken ct = default) =>
        _client.SendJsonAsync<IReadOnlyList<TemplateSummary>>(HttpMethod.Get, $"{_prefix}/subjects/{subjectId}/templates", null, ct);

    public Task DeleteTemplateAsync(Guid subjectId, Guid templateId, CancellationToken ct = default) =>
        _client.SendJsonAsync<object>(HttpMethod.Delete, $"{_prefix}/subjects/{subjectId}/templates/{templateId}", null, ct);

    public Task EraseSubjectAsync(Guid subjectId, CancellationToken ct = default) =>
        _client.SendJsonAsync<object>(HttpMethod.Delete, $"{_prefix}/subjects/{subjectId}", null, ct);
}
