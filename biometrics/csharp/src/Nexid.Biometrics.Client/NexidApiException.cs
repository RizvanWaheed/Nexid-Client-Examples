using System.Net;

namespace Nexid.Biometrics.Client;

/// <summary>RFC 9457 problem details. <see cref="Code"/> is stable: subject.not_found, capture.quality_insufficient, …</summary>
public sealed class NexidApiException(HttpStatusCode status, string code, string title, string detail, string? traceId, TimeSpan? retryAfter)
    : Exception($"{(int)status} {code}: {detail}")
{
    public HttpStatusCode Status { get; } = status;

    public string Code { get; } = code;

    public string Title { get; } = title;

    public string Detail { get; } = detail;

    public string? TraceId { get; } = traceId;

    /// <summary>From Retry-After on 429 / 503.</summary>
    public TimeSpan? RetryAfter { get; } = retryAfter;

    /// <summary>The subject should retake the capture (quality, liveness, position, no face…).</summary>
    public bool IsCaptureRejected => Status == HttpStatusCode.UnprocessableEntity;
}
