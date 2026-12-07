namespace Nexid.Examples.Shared.OAuth;

/// <summary>An OAuth error response (<c>error</c>, <c>error_description</c>), e.g. <c>invalid_client</c> or <c>authorization_pending</c>.</summary>
public sealed class OAuthError(string error, string? description, int status) : Exception($"{error}: {description ?? "(no description)"} (HTTP {status})")
{
    public string Error { get; } = error;
    public string? Description { get; } = description;
    public int Status { get; } = status;
}
