using System.Net.Http.Json;
using Microsoft.Extensions.Options;

namespace Nexid.Biometrics.Client;

/// <summary>Singleton cache of the client-credentials token, shared by every handler instance.</summary>
internal sealed class ClientCredentialsTokenCache(IHttpClientFactory httpClientFactory, IOptions<NexidBiometricsOptions> options, TimeProvider time)
{
    public const string TokenClientName = "Nexid.Biometrics.Token";

    private readonly SemaphoreSlim _gate = new(1, 1);
    private string? _token;
    private DateTimeOffset _expires;

    public async Task<string> GetTokenAsync(CancellationToken cancellationToken)
    {
        if (_token is not null && _expires - time.GetUtcNow() > TimeSpan.FromMinutes(1))
        {
            return _token;
        }

        await _gate.WaitAsync(cancellationToken);
        try
        {
            if (_token is not null && _expires - time.GetUtcNow() > TimeSpan.FromMinutes(1))
            {
                return _token;
            }

            var o = options.Value;
            var form = new Dictionary<string, string>
            {
                ["grant_type"] = "client_credentials",
                ["client_id"] = o.ClientId ?? throw new InvalidOperationException("NexidBiometrics:ClientId is required."),
                ["client_secret"] = o.ClientSecret ?? throw new InvalidOperationException("NexidBiometrics:ClientSecret is required."),
                ["scope"] = string.Join(' ', o.Scopes)
            };
            using var response = await httpClientFactory.CreateClient(TokenClientName)
                .PostAsync(o.TokenEndpoint, new FormUrlEncodedContent(form), cancellationToken);
            response.EnsureSuccessStatusCode();
            var body = await response.Content.ReadFromJsonAsync<TokenResponse>(cancellationToken)
                ?? throw new InvalidOperationException("Empty token response.");
            _token = body.AccessToken;
            _expires = time.GetUtcNow().AddSeconds(body.ExpiresIn);
            return _token;
        }
        finally
        {
            _gate.Release();
        }
    }
}
