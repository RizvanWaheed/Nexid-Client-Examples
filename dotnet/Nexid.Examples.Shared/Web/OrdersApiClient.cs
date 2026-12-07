using System.Net.Http.Headers;
using System.Text.Json;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Http;

namespace Nexid.Examples.Shared.Web;

/// <summary>Calls the Orders API (<c>ORDERS_API_URL</c>, default http://localhost:7002) with the user's access token.</summary>
public sealed class OrdersApiClient(HttpClient http, IHttpContextAccessor accessor)
{
    public Task<ApiCallResult> GetAsync(string path, CancellationToken ct = default) => SendAsync(HttpMethod.Get, path, ct);

    public Task<ApiCallResult> PostAsync(string path, CancellationToken ct = default) => SendAsync(HttpMethod.Post, path, ct);

    private async Task<ApiCallResult> SendAsync(HttpMethod method, string path, CancellationToken ct)
    {
        var context = accessor.HttpContext ?? throw new InvalidOperationException("No HTTP request in progress.");
        var token = await context.GetTokenAsync("access_token");
        using var request = new HttpRequestMessage(method, path.TrimStart('/'));
        if (token is not null) request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
        try
        {
            using var response = await http.SendAsync(request, ct);
            var body = await response.Content.ReadAsStringAsync(ct);
            return new ApiCallResult(method.Method, path, (int)response.StatusCode, Pretty(body, response.Content.Headers.ContentType?.MediaType));
        }
        catch (HttpRequestException e)
        {
            return new ApiCallResult(method.Method, path, 0, $"The Orders API is not reachable at {http.BaseAddress}: {e.Message}");
        }
    }

    private static string Pretty(string body, string? mediaType)
    {
        if (mediaType is null || !mediaType.Contains("json", StringComparison.OrdinalIgnoreCase) || body.Length == 0) return body;
        try
        {
            using var doc = JsonDocument.Parse(body);
            return JsonSerializer.Serialize(doc.RootElement, Indented);
        }
        catch (JsonException)
        {
            return body;
        }
    }

    private static readonly JsonSerializerOptions Indented = new() { WriteIndented = true };
}
