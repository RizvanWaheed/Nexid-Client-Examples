using Microsoft.AspNetCore.Antiforgery;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Authentication.OpenIdConnect;
using Nexid.Examples.BlazorWebApp.Components;
using Nexid.Examples.Shared;
using Nexid.Examples.Shared.Web;

// Blazor Web App (http://localhost:7003) signing in with the "Examples · Orders web" client. Pages are rendered on the
// server (static SSR), so they can read the session's access token from HttpContext and call the Orders API with it.
DotEnv.Load();
var builder = WebApplication.CreateBuilder(args);
var settings = new ExampleSettings(builder.Configuration);
var credentials = new OidcClientCredentials(settings.TokenEndpoint, settings.Required("NEXID_WEB_CLIENT_ID"), settings.Required("NEXID_WEB_CLIENT_SECRET"));

builder.Services.AddNexidSignIn(settings, credentials, ["authz.entitlements"]);
builder.Services.AddAuthorization();
builder.Services.AddCascadingAuthenticationState();
builder.Services.AddRazorComponents();
builder.Services.AddHttpContextAccessor();
builder.Services.AddHttpClient<OrdersApiClient>(c => c.BaseAddress = new Uri((builder.Configuration["ORDERS_API_URL"] ?? "http://localhost:7002").TrimEnd('/') + "/"));

var app = builder.Build();
app.UseAuthentication();
app.UseAuthorization();
app.UseAntiforgery();

app.MapGet("/signin", (string? returnUrl) =>
    Results.Challenge(new AuthenticationProperties { RedirectUri = returnUrl is { Length: > 0 } && returnUrl.StartsWith('/') ? returnUrl : "/" },
        [OpenIdConnectDefaults.AuthenticationScheme]));
app.MapPost("/signout", () => Results.SignOut(new AuthenticationProperties { RedirectUri = "/" },
        [CookieAuthenticationDefaults.AuthenticationScheme, OpenIdConnectDefaults.AuthenticationScheme]))
    .WithMetadata(new RequireAntiforgeryTokenAttribute());

app.MapRazorComponents<App>();
app.Run();
