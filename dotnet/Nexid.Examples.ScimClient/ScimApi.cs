using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace Nexid.Examples.ScimClient;

/// <summary>Thin SCIM 2.0 client (RFC 7644): <c>application/scim+json</c>, bearer token, SCIM error responses.</summary>
public sealed class ScimApi(HttpClient http)
{
    public const string MediaType = "application/scim+json";
    public const string UserSchema = "urn:ietf:params:scim:schemas:core:2.0:User";
    public const string EnterpriseSchema = "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User";
    public const string GroupSchema = "urn:ietf:params:scim:schemas:core:2.0:Group";
    public const string PatchSchema = "urn:ietf:params:scim:api:messages:2.0:PatchOp";

    public Task<JsonNode> GetAsync(string path, CancellationToken ct = default) => SendAsync(HttpMethod.Get, path, null, ct);

    public Task<JsonNode> PostAsync(string path, JsonNode body, CancellationToken ct = default) => SendAsync(HttpMethod.Post, path, body, ct);

    public Task<JsonNode> PatchAsync(string path, params JsonObject[] operations) =>
        SendAsync(HttpMethod.Patch, path, new JsonObject { ["schemas"] = new JsonArray(PatchSchema), ["Operations"] = new JsonArray(operations) }, default);

    public Task<JsonNode> DeleteAsync(string path, CancellationToken ct = default) => SendAsync(HttpMethod.Delete, path, null, ct);

    /// <summary><c>GET /Users?filter=userName eq "…"</c> (filters: eq ne co sw ew pr, joined with <c>and</c>).</summary>
    public async Task<JsonNode?> FindUserAsync(string userName, CancellationToken ct = default)
    {
        var filter = Uri.EscapeDataString($"userName eq \"{userName.Replace("\"", "\\\"", StringComparison.Ordinal)}\"");
        var page = await GetAsync($"Users?filter={filter}&count=1", ct);
        return page["Resources"]?.AsArray().FirstOrDefault();
    }

    private async Task<JsonNode> SendAsync(HttpMethod method, string path, JsonNode? body, CancellationToken ct)
    {
        using var request = new HttpRequestMessage(method, path);
        request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue(MediaType));
        if (body is not null) request.Content = new StringContent(body.ToJsonString(), Encoding.UTF8, MediaType);
        using var response = await http.SendAsync(request, ct);
        var text = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
        {
            // SCIM error: { "schemas": [...Error], "status": "400", "scimType": "invalidFilter", "detail": "…" }
            var detail = text;
            try
            {
                var error = JsonNode.Parse(text);
                detail = $"{error?["scimType"]?.GetValue<string>()} {error?["detail"]?.GetValue<string>()}".Trim();
            }
            catch (JsonException)
            {
            }
            throw new HttpRequestException($"{method} {path} → {(int)response.StatusCode}: {detail}", null, response.StatusCode);
        }
        return text.Length == 0 ? new JsonObject() : JsonNode.Parse(text) ?? new JsonObject();
    }
}
