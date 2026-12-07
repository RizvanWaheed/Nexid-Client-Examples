using System.Text;
using System.Text.Json;

namespace Nexid.Examples.Shared.Web;

/// <summary>
/// Decodes the payload of a JWT for display. This does not validate anything: the OIDC handler validated the ID token,
/// and the API validates the access token. Never make access decisions from a token you decoded this way.
/// </summary>
public static class JwtPayload
{
    public static string Decode(string? jwt)
    {
        if (jwt is null) return "(none)";
        var parts = jwt.Split('.');
        if (parts.Length < 2) return "(not a JWT)";
        var payload = parts[1].Replace('-', '+').Replace('_', '/');
        payload = payload.PadRight(payload.Length + (4 - payload.Length % 4) % 4, '=');
        using var doc = JsonDocument.Parse(Encoding.UTF8.GetString(Convert.FromBase64String(payload)));
        return JsonSerializer.Serialize(doc.RootElement, new JsonSerializerOptions { WriteIndented = true });
    }
}
