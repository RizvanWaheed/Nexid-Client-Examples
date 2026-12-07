using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;

namespace Nexid.Examples.Shared.OAuth;

/// <summary>
/// The OAuth 2.0 grants the examples use against Nexid (<c>{issuer}/connect/token</c>, <c>{issuer}/connect/device</c>):
/// client credentials, device authorization (RFC 8628) and refresh. Confidential clients authenticate with
/// <c>client_secret_basic</c>; public clients send only <c>client_id</c>.
/// </summary>
public sealed class TokenClient(HttpClient http, string issuer)
{
    public string TokenEndpoint => $"{issuer.TrimEnd('/')}/connect/token";

    public string DeviceEndpoint => $"{issuer.TrimEnd('/')}/connect/device";

    public string UserInfoEndpoint => $"{issuer.TrimEnd('/')}/connect/userinfo";

    public Task<TokenResponse> ClientCredentialsAsync(string clientId, string clientSecret, string? scope, CancellationToken ct = default) =>
        PostAsync<TokenResponse>(TokenEndpoint, clientId, clientSecret, new() { ["grant_type"] = "client_credentials", ["scope"] = scope }, ct);

    public Task<DeviceAuthorization> StartDeviceAuthorizationAsync(string clientId, string scope, CancellationToken ct = default) =>
        PostAsync<DeviceAuthorization>(DeviceEndpoint, clientId, null, new() { ["scope"] = scope }, ct);

    /// <summary>Polls until the user approves or denies, honouring <c>interval</c> and <c>slow_down</c> (RFC 8628 §3.5).</summary>
    public async Task<TokenResponse> WaitForDeviceTokenAsync(string clientId, DeviceAuthorization device, CancellationToken ct = default)
    {
        var interval = TimeSpan.FromSeconds(Math.Max(device.Interval ?? 5, 1));
        var deadline = DateTimeOffset.UtcNow.AddSeconds(device.ExpiresIn);
        while (DateTimeOffset.UtcNow < deadline)
        {
            await Task.Delay(interval, ct);
            try
            {
                return await PostAsync<TokenResponse>(TokenEndpoint, clientId, null, new()
                {
                    ["grant_type"] = "urn:ietf:params:oauth:grant-type:device_code",
                    ["device_code"] = device.DeviceCode,
                }, ct);
            }
            catch (OAuthError e) when (e.Error == "authorization_pending")
            {
            }
            catch (OAuthError e) when (e.Error == "slow_down")
            {
                interval += TimeSpan.FromSeconds(5);
            }
        }
        throw new OAuthError("expired_token", "The device code expired before it was approved.", 400);
    }

    public Task<TokenResponse> RefreshAsync(string clientId, string? clientSecret, string refreshToken, CancellationToken ct = default) =>
        PostAsync<TokenResponse>(TokenEndpoint, clientId, clientSecret, new() { ["grant_type"] = "refresh_token", ["refresh_token"] = refreshToken }, ct);

    public async Task<JsonElement> UserInfoAsync(string accessToken, CancellationToken ct = default)
    {
        using var request = new HttpRequestMessage(HttpMethod.Get, UserInfoEndpoint);
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", accessToken);
        using var response = await http.SendAsync(request, ct);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>(ct);
    }

    private async Task<T> PostAsync<T>(string endpoint, string clientId, string? clientSecret, Dictionary<string, string?> form, CancellationToken ct)
    {
        var fields = form.Where(f => f.Value is not null).ToDictionary(f => f.Key, f => f.Value!);
        if (clientSecret is null) fields["client_id"] = clientId; // public client
        using var request = new HttpRequestMessage(HttpMethod.Post, endpoint) { Content = new FormUrlEncodedContent(fields) };
        if (clientSecret is not null)
        {
            var basic = Convert.ToBase64String(Encoding.UTF8.GetBytes($"{Uri.EscapeDataString(clientId)}:{Uri.EscapeDataString(clientSecret)}"));
            request.Headers.Authorization = new AuthenticationHeaderValue("Basic", basic);
        }
        using var response = await http.SendAsync(request, ct);
        var body = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
        {
            string error = "server_error", description = body;
            try
            {
                using var doc = JsonDocument.Parse(body);
                error = doc.RootElement.TryGetProperty("error", out var e) ? e.GetString() ?? error : error;
                description = doc.RootElement.TryGetProperty("error_description", out var d) ? d.GetString() ?? "" : "";
            }
            catch (JsonException)
            {
            }
            throw new OAuthError(error, description, (int)response.StatusCode);
        }
        return JsonSerializer.Deserialize<T>(body) ?? throw new OAuthError("invalid_response", "Empty token response.", (int)response.StatusCode);
    }
}
