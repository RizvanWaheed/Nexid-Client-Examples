using System.Globalization;
using System.Net.Http.Headers;
using System.Text.Json;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.Extensions.Logging;

namespace Nexid.Examples.Shared.Web;

/// <summary>
/// Keeps the access token of a cookie session fresh: when it expires within a minute, it is renewed with the refresh
/// token (grant <c>refresh_token</c>, scope <c>offline_access</c>) and the cookie is re-issued. If Nexid refuses the
/// refresh (session ended, user suspended, MFA newly required, application unassigned), the session is ended.
/// Register with <c>cookie.EventsType = typeof(TokenRefreshCookieEvents)</c>.
/// </summary>
public sealed class TokenRefreshCookieEvents(IHttpClientFactory http, OidcClientCredentials client, TimeProvider time,
    ILogger<TokenRefreshCookieEvents> logger) : CookieAuthenticationEvents
{
    private static readonly TimeSpan Skew = TimeSpan.FromMinutes(1);

    public override async Task ValidatePrincipal(CookieValidatePrincipalContext context)
    {
        var expiresAt = context.Properties.GetTokenValue("expires_at");
        var refreshToken = context.Properties.GetTokenValue("refresh_token");
        if (expiresAt is null || !DateTimeOffset.TryParse(expiresAt, CultureInfo.InvariantCulture, DateTimeStyles.None, out var expires)) return;
        if (expires - time.GetUtcNow() > Skew) return;
        if (refreshToken is null)
        {
            await Reject(context, "the access token expired and there is no refresh token");
            return;
        }

        using var request = new HttpRequestMessage(HttpMethod.Post, client.TokenEndpoint)
        {
            Content = new FormUrlEncodedContent(new Dictionary<string, string>
            {
                ["grant_type"] = "refresh_token",
                ["refresh_token"] = refreshToken,
                ["client_id"] = client.ClientId,
            }),
        };
        if (client.ClientSecret is not null)
            request.Headers.Authorization = new AuthenticationHeaderValue("Basic", client.BasicCredentials());

        using var response = await http.CreateClient(nameof(TokenRefreshCookieEvents)).SendAsync(request, context.HttpContext.RequestAborted);
        if (!response.IsSuccessStatusCode)
        {
            await Reject(context, $"refresh refused ({(int)response.StatusCode}: {await response.Content.ReadAsStringAsync()})");
            return;
        }

        using var json = JsonDocument.Parse(await response.Content.ReadAsStreamAsync());
        var root = json.RootElement;
        var tokens = new List<AuthenticationToken>
        {
            new() { Name = "access_token", Value = root.GetProperty("access_token").GetString() ?? "" },
            new() { Name = "token_type", Value = root.TryGetProperty("token_type", out var type) ? type.GetString() ?? "Bearer" : "Bearer" },
            new()
            {
                Name = "expires_at",
                Value = time.GetUtcNow().AddSeconds(root.GetProperty("expires_in").GetInt32()).ToString("o", CultureInfo.InvariantCulture),
            },
            // Nexid rotates refresh tokens: keep the new one (or the old one if the server did not return one).
            new() { Name = "refresh_token", Value = root.TryGetProperty("refresh_token", out var rt) ? rt.GetString() ?? refreshToken : refreshToken },
        };
        if (root.TryGetProperty("id_token", out var id) && id.GetString() is { } idToken) tokens.Add(new() { Name = "id_token", Value = idToken });
        else if (context.Properties.GetTokenValue("id_token") is { } previous) tokens.Add(new() { Name = "id_token", Value = previous });

        context.Properties.StoreTokens(tokens);
        context.ShouldRenew = true;
        logger.LogInformation("Access token refreshed for {User}", context.Principal?.Identity?.Name);
    }

    private async Task Reject(CookieValidatePrincipalContext context, string reason)
    {
        logger.LogWarning("Ending the session: {Reason}", reason);
        context.RejectPrincipal();
        await context.HttpContext.SignOutAsync(context.Scheme.Name);
    }
}
