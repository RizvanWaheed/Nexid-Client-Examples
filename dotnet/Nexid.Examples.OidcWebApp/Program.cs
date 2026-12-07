using Microsoft.AspNetCore.Antiforgery;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Authentication.OpenIdConnect;
using Microsoft.AspNetCore.Mvc;
using Nexid.Examples.OidcWebApp.Pages;
using Nexid.Examples.Shared;
using Nexid.Examples.Shared.Web;

// Server-side web app signing in with OpenID Connect.
//   EXAMPLE_CLIENT=web       http://localhost:7001  the "Examples · Orders web" client (all login methods)
//   EXAMPLE_CLIENT=kerberos  http://localhost:7006  the "Examples · Windows sign-in" client (Kerberos only)
DotEnv.Load();
var builder = WebApplication.CreateBuilder(args);
var settings = new ExampleSettings(builder.Configuration);
var client = (builder.Configuration["EXAMPLE_CLIENT"] ?? "web").ToLowerInvariant();
var prefix = client == "kerberos" ? "NEXID_KERBEROS" : "NEXID_WEB";
var credentials = new OidcClientCredentials(settings.TokenEndpoint, settings.Required($"{prefix}_CLIENT_ID"), settings.Required($"{prefix}_CLIENT_SECRET"));

// authz.entitlements: the tenant's access profile delivers authz_* claims to this client (token delivery).
string[] extraScopes = client == "kerberos" ? [] : ["authz.entitlements"];
builder.Services.AddNexidSignIn(settings, credentials, extraScopes, o =>
{
    if (client != "kerberos") return;
    // Defence in depth: the application policy already allows Kerberos only; refuse anything else here too.
    o.Events.OnTokenValidated = context =>
    {
        var amr = context.Principal?.FindAll("amr").Select(c => c.Value) ?? [];
        if (!amr.Contains("kerberos")) context.Fail("This application requires Windows (Kerberos) sign-in.");
        return Task.CompletedTask;
    };
});
builder.Services.AddAuthorization();
builder.Services.AddAntiforgery();
builder.Services.AddHttpContextAccessor();
builder.Services.AddHttpClient<OrdersApiClient>(c => c.BaseAddress = new Uri((builder.Configuration["ORDERS_API_URL"] ?? "http://localhost:7002").TrimEnd('/') + "/"));

var app = builder.Build();
app.UseAuthentication();
app.UseAuthorization();
app.UseAntiforgery();

app.MapGet("/", async (HttpContext http, IAntiforgery antiforgery) =>
{
    if (http.User.Identity?.IsAuthenticated != true) return HomePage.SignedOut(client);
    return HomePage.SignedIn(http.User, await http.GetTokenAsync("id_token"), await http.GetTokenAsync("access_token"),
        await http.GetTokenAsync("expires_at"), antiforgery.GetAndStoreTokens(http).RequestToken ?? "", call: null);
});

app.MapGet("/signin", () => Results.Challenge(new AuthenticationProperties { RedirectUri = "/" }, [OpenIdConnectDefaults.AuthenticationScheme]));

// Ends the local cookie and the Nexid session (end-session endpoint with id_token_hint and the registered post-logout URI).
app.MapPost("/signout", () => Results.SignOut(new AuthenticationProperties { RedirectUri = "/" },
        [CookieAuthenticationDefaults.AuthenticationScheme, OpenIdConnectDefaults.AuthenticationScheme]))
    .RequireAuthorization()
    .WithMetadata(new RequireAntiforgeryTokenAttribute()); // the form carries the token; no form fields are bound

app.MapPost("/call", async ([FromForm] string action, [FromForm] string? id, HttpContext http, IAntiforgery antiforgery, OrdersApiClient api,
    CancellationToken ct) =>
{
    var call = action switch
    {
        "orders" => await api.GetAsync("orders", ct),
        "order" => await api.GetAsync($"orders/{Uri.EscapeDataString(id ?? "")}", ct),
        "approve" => await api.PostAsync($"orders/{Uri.EscapeDataString(id ?? "")}/approve", ct),
        "export" => await api.GetAsync($"orders/{Uri.EscapeDataString(id ?? "")}/export", ct),
        "document" => await api.GetAsync($"documents/{Uri.EscapeDataString(id ?? "")}", ct),
        _ => await api.GetAsync("me", ct),
    };
    return HomePage.SignedIn(http.User, await http.GetTokenAsync("id_token"), await http.GetTokenAsync("access_token"),
        await http.GetTokenAsync("expires_at"), antiforgery.GetAndStoreTokens(http).RequestToken ?? "", call);
}).RequireAuthorization();

app.Run();
