using System.Text;

namespace Nexid.Examples.Shared.Web;

/// <summary>The confidential (or public) client a web example signs in with.</summary>
public sealed record OidcClientCredentials(string TokenEndpoint, string ClientId, string? ClientSecret)
{
    /// <summary><c>client_secret_basic</c>: both parts form-url-encoded (RFC 6749 §2.3.1), then Base64.</summary>
    public string BasicCredentials() =>
        Convert.ToBase64String(Encoding.UTF8.GetBytes($"{Uri.EscapeDataString(ClientId)}:{Uri.EscapeDataString(ClientSecret ?? "")}"));
}
