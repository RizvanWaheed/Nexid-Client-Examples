using System.Text.Json;
using System.Text.Json.Nodes;
using Nexid.AspNetCore.ResourceServer;
using Nexid.Examples.Shared;

// MCP server protected by Nexid (http://localhost:7010/mcp), Streamable HTTP transport, stateless JSON responses.
//   POST /mcp                                      JSON-RPC: initialize, ping, tools/list, tools/call (scope mcp:tools)
//   GET  /.well-known/oauth-protected-resource/mcp RFC 9728 metadata: Nexid is the authorization server, mcp:tools the scope
// Tool "exchange" swaps the caller's token for one to call the Orders API on the user's behalf (RFC 8693, delegation): the
// new token's audience is the Orders API, its act claim names this server, and its scopes never exceed the caller's.
// An MCP client that knows only http://localhost:7010/mcp gets 401 with resource_metadata=…, reads the metadata, discovers
// Nexid (/.well-known/oauth-authorization-server), signs the user in with resource=http://localhost:7010/mcp and calls
// again with a token whose only audience is this server. A token for any other API is refused.
DotEnv.Load();
var builder = WebApplication.CreateBuilder(args);
var settings = new ExampleSettings(builder.Configuration);
var resource = settings.Optional("MCP_RESOURCE") ?? "http://localhost:7010/mcp";

builder.Services.AddNexidResourceServer(builder.Configuration, o =>
{
    o.Authority = settings.Issuer;
    o.Resource = resource;
    o.Scopes = ["mcp:tools"];
    o.ResourceName = "Examples · MCP server";
    o.RequireHttpsMetadata = !settings.IssuerIsLocal;
    // Serve the copy Nexid hosts (Admin → API resources), so name and scopes follow the console.
    o.Organisation = settings.Tenant;
});

builder.Services.AddHttpClient("nexid");
var exchangeClient = (Id: settings.Optional("NEXID_MCP_CLIENT_ID"), Secret: settings.Optional("NEXID_MCP_CLIENT_SECRET"));
var ordersResource = settings.Optional("ORDERS_RESOURCE") ?? "http://localhost:7002";

var app = builder.Build();
app.UseAuthentication();
app.UseAuthorization();
app.MapNexidProtectedResourceMetadata();

var tools = new JsonArray
{
    new JsonObject
    {
        ["name"] = "whoami",
        ["description"] = "Who the access token belongs to, its audience and scopes.",
        ["inputSchema"] = new JsonObject { ["type"] = "object", ["properties"] = new JsonObject() },
    },
    new JsonObject
    {
        ["name"] = "exchange",
        ["description"] = "Exchanges the caller's token for an Orders API token (RFC 8693) and shows its audience, scopes and actor chain.",
        ["inputSchema"] = new JsonObject { ["type"] = "object", ["properties"] = new JsonObject() },
    },
    new JsonObject
    {
        ["name"] = "echo",
        ["description"] = "Returns the text it is given.",
        ["inputSchema"] = new JsonObject
        {
            ["type"] = "object",
            ["properties"] = new JsonObject { ["text"] = new JsonObject { ["type"] = "string" } },
            ["required"] = new JsonArray("text"),
        },
    },
};

app.MapPost(new Uri(resource).AbsolutePath, async (HttpContext http) =>
{
    var request = await JsonNode.ParseAsync(http.Request.Body) as JsonObject;
    var id = request?["id"]?.DeepClone();
    var method = request?["method"]?.GetValue<string>();
    if (id is null) return Results.Accepted(); // notifications (notifications/initialized…) get no response body

    JsonNode? result = method switch
    {
        "initialize" => new JsonObject
        {
            ["protocolVersion"] = request?["params"]?["protocolVersion"]?.GetValue<string>() ?? "2025-06-18",
            ["capabilities"] = new JsonObject { ["tools"] = new JsonObject() },
            ["serverInfo"] = new JsonObject { ["name"] = "nexid-example-mcp", ["version"] = "1.0.0" },
        },
        "ping" => new JsonObject(),
        "tools/list" => new JsonObject { ["tools"] = tools.DeepClone() },
        "tools/call" => await CallAsync(http, request?["params"] as JsonObject),
        _ => null,
    };
    var response = result is null
        ? new JsonObject { ["jsonrpc"] = "2.0", ["id"] = id, ["error"] = new JsonObject { ["code"] = -32601, ["message"] = $"Unknown method '{method}'." } }
        : new JsonObject { ["jsonrpc"] = "2.0", ["id"] = id, ["result"] = result };
    return Results.Text(response.ToJsonString(), "application/json");
}).RequireAuthorization(p => p.RequireScope("mcp:tools"));

app.MapGet(new Uri(resource).AbsolutePath, () => Results.StatusCode(StatusCodes.Status405MethodNotAllowed)); // no server-initiated stream

app.Run();

async Task<JsonObject> CallAsync(HttpContext http, JsonObject? parameters)
{
    var name = parameters?["name"]?.GetValue<string>();
    var text = name switch
    {
        "exchange" => await ExchangeAsync(http),
        "whoami" => JsonSerializer.Serialize(new
        {
            sub = http.User.FindFirst("sub")?.Value,
            client_id = http.User.FindFirst("client_id")?.Value,
            aud = http.User.FindAll("aud").Select(c => c.Value),
            scope = http.User.FindFirst("scope")?.Value,
        }),
        "echo" => parameters?["arguments"]?["text"]?.GetValue<string>() ?? "",
        _ => null,
    };
    return text is null
        ? new JsonObject { ["isError"] = true, ["content"] = new JsonArray(new JsonObject { ["type"] = "text", ["text"] = $"Unknown tool '{name}'." }) }
        : new JsonObject { ["content"] = new JsonArray(new JsonObject { ["type"] = "text", ["text"] = text }) };
}

// RFC 8693 token exchange with this server's own client credentials: subject_token is the caller's access token.
async Task<string> ExchangeAsync(HttpContext http)
{
    if (exchangeClient.Id is null || exchangeClient.Secret is null) return "Set NEXID_MCP_CLIENT_ID and NEXID_MCP_CLIENT_SECRET (examples/seed writes them).";
    var subjectToken = http.Request.Headers.Authorization.ToString()["Bearer ".Length..].Trim();
    using var form = new FormUrlEncodedContent(new Dictionary<string, string>
    {
        ["grant_type"] = "urn:ietf:params:oauth:grant-type:token-exchange",
        ["subject_token"] = subjectToken,
        ["subject_token_type"] = "urn:ietf:params:oauth:token-type:access_token",
        ["resource"] = ordersResource,
        ["scope"] = "orders.read",
    });
    var client = http.RequestServices.GetRequiredService<IHttpClientFactory>().CreateClient("nexid");
    using var request = new HttpRequestMessage(HttpMethod.Post, settings.TokenEndpoint) { Content = form };
    request.Headers.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic",
        Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes($"{Uri.EscapeDataString(exchangeClient.Id)}:{Uri.EscapeDataString(exchangeClient.Secret)}")));
    using var response = await client.SendAsync(request, http.RequestAborted);
    var body = await response.Content.ReadAsStringAsync(http.RequestAborted);
    if (!response.IsSuccessStatusCode) return $"Token exchange refused ({(int)response.StatusCode}): {body}";
    var token = JsonNode.Parse(body)?["access_token"]?.GetValue<string>() ?? "";
    var payload = token.Split('.') is { Length: >= 2 } parts ? Base64Url(parts[1]) : "{}";
    var claims = JsonNode.Parse(payload);
    return JsonSerializer.Serialize(new
    {
        issued_token_type = JsonNode.Parse(body)?["issued_token_type"]?.GetValue<string>(),
        aud = claims?["aud"]?.ToJsonString(),
        scope = claims?["scope"]?.ToJsonString(),
        act = claims?["act"]?.ToJsonString(),
        exp = claims?["exp"]?.ToJsonString(),
    });
}

static string Base64Url(string value)
{
    var padded = value.Replace('-', '+').Replace('_', '/');
    padded += new string('=', (4 - padded.Length % 4) % 4);
    return System.Text.Encoding.UTF8.GetString(Convert.FromBase64String(padded));
}
