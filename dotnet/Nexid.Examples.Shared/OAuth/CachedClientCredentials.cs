namespace Nexid.Examples.Shared.OAuth;

/// <summary>
/// A client-credentials token reused until a minute before it expires (Nexid issues 15-minute access tokens). Thread-safe:
/// concurrent callers share one token request.
/// </summary>
public sealed class CachedClientCredentials(TokenClient tokens, string clientId, string clientSecret, string? scope, TimeProvider time)
{
    private readonly SemaphoreSlim gate = new(1, 1);
    private (string Token, DateTimeOffset RenewAt)? current;

    public async Task<string> GetAsync(CancellationToken ct = default)
    {
        if (current is { } c && time.GetUtcNow() < c.RenewAt) return c.Token;
        await gate.WaitAsync(ct);
        try
        {
            if (current is { } again && time.GetUtcNow() < again.RenewAt) return again.Token;
            var response = await tokens.ClientCredentialsAsync(clientId, clientSecret, scope, ct);
            var renewAt = time.GetUtcNow().AddSeconds(Math.Max(response.ExpiresIn - 60, response.ExpiresIn / 2));
            current = (response.AccessToken, renewAt);
            return response.AccessToken;
        }
        finally
        {
            gate.Release();
        }
    }
}
