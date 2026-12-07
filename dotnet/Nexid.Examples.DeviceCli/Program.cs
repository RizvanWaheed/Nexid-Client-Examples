using System.Net.Http.Headers;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Nexid.Examples.Shared;
using Nexid.Examples.Shared.OAuth;
using Nexid.Examples.Shared.Web;

// Device authorization grant (RFC 8628) with the public Native client "Examples · Orders CLI":
//   1. POST /connect/device → user_code + verification URI      3. GET /connect/userinfo, call the Orders API
//   2. the user approves in a browser; the CLI polls /connect/token 4. refresh_token grant (offline_access)
DotEnv.Load();
var configuration = new ConfigurationBuilder().AddEnvironmentVariables().Build();
var settings = new ExampleSettings(configuration);
var clientId = settings.Required("NEXID_NATIVE_CLIENT_ID");
var ordersApi = (configuration["ORDERS_API_URL"] ?? "http://localhost:7002").TrimEnd('/');
using var cts = new CancellationTokenSource();
Console.CancelKeyPress += (_, e) => { e.Cancel = true; cts.Cancel(); };

var indented = new JsonSerializerOptions { WriteIndented = true };
using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
var tokens = new TokenClient(http, settings.Issuer);

try
{
    var device = await tokens.StartDeviceAuthorizationAsync(clientId, "openid profile email roles groups offline_access authz.entitlements", cts.Token);
    Console.WriteLine($"""

        To sign in, open  {device.VerificationUri}
        and enter the code  {device.UserCode}
        {(device.VerificationUriComplete is { } complete ? $"(or open {complete})" : "")}
        Waiting for approval (expires in {device.ExpiresIn / 60} min, Ctrl+C to cancel)…
        """);

    var token = await tokens.WaitForDeviceTokenAsync(clientId, device, cts.Token);
    Console.WriteLine($"\nSigned in. Access token expires in {token.ExpiresIn} s; refresh token: {(token.RefreshToken is null ? "no" : "yes")}.");

    var user = await tokens.UserInfoAsync(token.AccessToken, cts.Token);
    Console.WriteLine($"\nUserInfo:\n{JsonSerializer.Serialize(user, indented)}");
    Console.WriteLine($"\nAccess token claims:\n{JwtPayload.Decode(token.AccessToken)}");

    foreach (var path in new[] { "/me", "/orders", "/orders/o-1001/approve" })
    {
        using var request = new HttpRequestMessage(path.EndsWith("/approve", StringComparison.Ordinal) ? HttpMethod.Post : HttpMethod.Get, ordersApi + path);
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token.AccessToken);
        try
        {
            using var response = await http.SendAsync(request, cts.Token);
            Console.WriteLine($"\n{request.Method} {path} → {(int)response.StatusCode}\n{await response.Content.ReadAsStringAsync(cts.Token)}");
        }
        catch (HttpRequestException e)
        {
            Console.WriteLine($"\n{request.Method} {path} → Orders API not reachable at {ordersApi}: {e.Message}");
        }
    }

    if (token.RefreshToken is { } refresh)
    {
        var renewed = await tokens.RefreshAsync(clientId, clientSecret: null, refresh, cts.Token);
        Console.WriteLine($"\nRefreshed: new access token (expires in {renewed.ExpiresIn} s), refresh token rotated: {renewed.RefreshToken != refresh}.");
    }
    return 0;
}
catch (OAuthError e)
{
    Console.Error.WriteLine($"\nNexid refused the request: {e.Message}");
    if (e.Error == "unauthorized_client") Console.Error.WriteLine("The client does not allow the device flow. Run examples/seed/seed.py again.");
    return 1;
}
catch (OperationCanceledException)
{
    Console.Error.WriteLine("\nCancelled.");
    return 2;
}
