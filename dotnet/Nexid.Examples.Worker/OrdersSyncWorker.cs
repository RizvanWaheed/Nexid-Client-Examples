using System.Net;
using System.Net.Http.Headers;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Nexid.Examples.Shared.OAuth;

namespace Nexid.Examples.Worker;

/// <summary>
/// Reads the orders every <c>WORKER_INTERVAL_SECONDS</c> (default 30; <c>--once</c> for a single run) as the machine
/// subject <c>client:{NEXID_WORKER_CLIENT_ID}</c>, which the seed assigned the RBAC role <c>order_viewer</c>.
/// </summary>
public sealed class OrdersSyncWorker(IHttpClientFactory http, CachedClientCredentials token, IConfiguration configuration,
    IHostApplicationLifetime lifetime, ILogger<OrdersSyncWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var once = Environment.GetCommandLineArgs().Contains("--once");
        var interval = TimeSpan.FromSeconds(configuration.GetValue("WORKER_INTERVAL_SECONDS", 30));
        do
        {
            try
            {
                await RunOnceAsync(stoppingToken);
            }
            catch (OAuthError e)
            {
                logger.LogError("Token request refused: {Error}. Check NEXID_WORKER_CLIENT_ID/SECRET (run the seed again).", e.Message);
            }
            catch (HttpRequestException e)
            {
                logger.LogError("Orders API not reachable: {Message}", e.Message);
            }
            if (once) break;
            await Task.Delay(interval, stoppingToken);
        } while (!stoppingToken.IsCancellationRequested);
        lifetime.StopApplication();
    }

    private async Task RunOnceAsync(CancellationToken ct)
    {
        var client = http.CreateClient("orders");
        foreach (var path in new[] { "me", "orders", "orders/o-1001", "orders/o-1001/approve" })
        {
            using var request = new HttpRequestMessage(path.EndsWith("/approve", StringComparison.Ordinal) ? HttpMethod.Post : HttpMethod.Get, path);
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", await token.GetAsync(ct));
            using var response = await client.SendAsync(request, ct);
            var body = await response.Content.ReadAsStringAsync(ct);
            // Expected: me/orders/read → 200 (role order_viewer); approve → 403 (machines hold no approver role).
            var level = response.StatusCode is HttpStatusCode.OK or HttpStatusCode.Forbidden ? LogLevel.Information : LogLevel.Warning;
            logger.Log(level, "{Method} /{Path} → {Status}\n{Body}", request.Method, path, (int)response.StatusCode, Indent(body));
        }
    }

    private static string Indent(string body)
    {
        try
        {
            using var doc = JsonDocument.Parse(body);
            return JsonSerializer.Serialize(doc.RootElement, new JsonSerializerOptions { WriteIndented = true });
        }
        catch (JsonException)
        {
            return body;
        }
    }
}
