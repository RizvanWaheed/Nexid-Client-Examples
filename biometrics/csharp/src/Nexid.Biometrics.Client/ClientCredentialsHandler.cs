using System.Net.Http.Headers;

namespace Nexid.Biometrics.Client;

/// <summary>Adds the cached client-credentials bearer token to each request.</summary>
internal sealed class ClientCredentialsHandler(ClientCredentialsTokenCache tokens) : DelegatingHandler
{
    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", await tokens.GetTokenAsync(cancellationToken));
        return await base.SendAsync(request, cancellationToken);
    }
}
