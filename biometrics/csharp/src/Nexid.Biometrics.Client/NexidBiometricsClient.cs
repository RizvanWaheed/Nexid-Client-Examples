using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using Nexid.Biometrics.Client.Models;

namespace Nexid.Biometrics.Client;

/// <summary>Typed client for the gateway. Register with <c>services.AddNexidBiometricsClient(...)</c>.</summary>
public sealed class NexidBiometricsClient(HttpClient http)
{
    // ------------------------------------------------------------ subjects
    public Task<Subject> CreateSubjectAsync(string externalId, string? displayName = null, CancellationToken ct = default) =>
        SendJsonAsync<Subject>(HttpMethod.Post, "v1/biometrics/subjects", new { externalId, displayName }, ct);

    public Task<Subject> GetSubjectAsync(Guid id, CancellationToken ct = default) =>
        SendJsonAsync<Subject>(HttpMethod.Get, $"v1/biometrics/subjects/{id}", null, ct);

    /// <summary>Pages through the organisation's subjects, newest first.</summary>
    public Task<SubjectPage> ListSubjectsAsync(SubjectQuery? query = null, CancellationToken ct = default)
    {
        query ??= new SubjectQuery();
        var parameters = new List<string>();
        if (!string.IsNullOrWhiteSpace(query.Search)) parameters.Add($"search={Uri.EscapeDataString(query.Search)}");
        if (!string.IsNullOrWhiteSpace(query.ExternalId)) parameters.Add($"externalId={Uri.EscapeDataString(query.ExternalId)}");
        if (query.LinkedToUser is bool linked) parameters.Add($"linkedToUser={(linked ? "true" : "false")}");
        if (query.Skip is int skip) parameters.Add($"skip={skip}");
        if (query.Take is int take) parameters.Add($"take={take}");
        var path = parameters.Count == 0 ? "v1/biometrics/subjects" : "v1/biometrics/subjects?" + string.Join('&', parameters);
        return SendJsonAsync<SubjectPage>(HttpMethod.Get, path, null, ct);
    }

    /// <summary>Renames, suspends or reactivates a subject (scope biometrics.admin).</summary>
    public Task<Subject> UpdateSubjectAsync(Guid id, SubjectUpdate update, CancellationToken ct = default)
    {
        var body = new Dictionary<string, object>();
        if (update.DisplayName is not null) body["displayName"] = update.DisplayName;
        if (update.Status is { } status) body["status"] = status.ToString();
        return SendJsonAsync<Subject>(HttpMethod.Patch, $"v1/biometrics/subjects/{id}", body, ct);
    }

    public Task<Subject> FindSubjectAsync(string externalId, CancellationToken ct = default) =>
        SendJsonAsync<Subject>(HttpMethod.Get, $"v1/biometrics/subjects/lookup?externalId={Uri.EscapeDataString(externalId)}", null, ct);

    /// <summary>Scope biometrics.admin.</summary>
    public Task<Subject> SetSubjectStatusAsync(Guid id, SubjectStatus status, CancellationToken ct = default) =>
        SendJsonAsync<Subject>(HttpMethod.Patch, $"v1/biometrics/subjects/{id}/status", new { status }, ct);

    /// <summary>202: every deployed modality erases the subject's templates asynchronously.</summary>
    public Task DeleteSubjectAsync(Guid id, CancellationToken ct = default) =>
        SendJsonAsync<object>(HttpMethod.Delete, $"v1/biometrics/subjects/{id}", null, ct);

    // ------------------------------------------------------------ gateway aggregation
    public Task<IReadOnlyList<ModalityCapabilities>> GetModalitiesAsync(CancellationToken ct = default) =>
        SendJsonAsync<IReadOnlyList<ModalityCapabilities>>(HttpMethod.Get, "v1/biometrics/modalities", null, ct);

    public Task<SubjectTemplates> GetSubjectTemplatesAsync(Guid subjectId, CancellationToken ct = default) =>
        SendJsonAsync<SubjectTemplates>(HttpMethod.Get, $"v1/biometrics/subjects/{subjectId}/templates", null, ct);

    /// <summary>One modality service, e.g. <c>client.Modality(ModalitySlugs.Iris)</c>.</summary>
    public ModalityClient Modality(string slug) => new(this, $"v1/biometrics/{slug}");

    // ------------------------------------------------------------ transport
    internal async Task<T> SendJsonAsync<T>(HttpMethod method, string path, object? body, CancellationToken ct)
    {
        using var request = new HttpRequestMessage(method, path);
        if (body is not null)
        {
            request.Content = JsonContent.Create(body, options: NexidJson.Options);
        }

        return await SendAsync<T>(request, ct);
    }

    internal async Task<T> SendMultipartAsync<T>(string path, Capture capture, IReadOnlyDictionary<string, string?> fields, CancellationToken ct)
    {
        if (capture.Images.Count == 0)
        {
            throw new ArgumentException("A capture needs at least one image.", nameof(capture));
        }

        using var form = new MultipartFormDataContent();
        if (capture.Position is { } position)
        {
            form.Add(new StringContent(position.ToString()), "position");
        }

        if (capture.Source is { } source)
        {
            form.Add(new StringContent(source.ToString()), "source");
        }

        foreach (var (name, value) in fields)
        {
            if (value is not null)
            {
                form.Add(new StringContent(value), name);
            }
        }

        for (var i = 0; i < capture.Images.Count; i++)
        {
            var image = capture.Images[i];
            var part = new ReadOnlyMemoryContent(image.Data);
            part.Headers.ContentType = new MediaTypeHeaderValue(image.ContentType);
            form.Add(part, "images", image.FileName ?? $"frame-{i}");
        }

        using var request = new HttpRequestMessage(HttpMethod.Post, path) { Content = form };
        return await SendAsync<T>(request, ct);
    }

    private async Task<T> SendAsync<T>(HttpRequestMessage request, CancellationToken ct)
    {
        request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
        using var response = await http.SendAsync(request, ct);
        if (!response.IsSuccessStatusCode)
        {
            throw await ProblemAsync(response, ct);
        }

        if (response.StatusCode is HttpStatusCode.NoContent or HttpStatusCode.Accepted || response.Content.Headers.ContentLength == 0)
        {
            return default!;
        }

        return (await response.Content.ReadFromJsonAsync<T>(NexidJson.Options, ct))!;
    }

    private static async Task<NexidApiException> ProblemAsync(HttpResponseMessage response, CancellationToken ct)
    {
        var text = await response.Content.ReadAsStringAsync(ct);
        ProblemPayload? problem = null;
        try
        {
            problem = System.Text.Json.JsonSerializer.Deserialize<ProblemPayload>(text, NexidJson.Options);
        }
        catch (System.Text.Json.JsonException)
        {
            // Not problem+json (e.g. a proxy error page).
        }

        var retry = response.Headers.RetryAfter?.Delta;
        var status = (int)response.StatusCode;
        return new NexidApiException(response.StatusCode, problem?.Code ?? $"http.{status}", problem?.Title ?? response.ReasonPhrase ?? string.Empty,
            problem?.Detail ?? problem?.Title ?? text[..Math.Min(text.Length, 500)], problem?.TraceId, retry);
    }
}
