using Microsoft.AspNetCore.Antiforgery;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Authentication.WsFederation;
using Nexid.Examples.Shared;
using static Nexid.Examples.Shared.Web.HtmlPage;

// WS-Federation relying party (http://localhost:7005), registered by the seed as "Examples · WS-Federation RP (dotnet)":
//   realm urn:nexid:examples:wsfed:dotnet, reply URL http://localhost:7005/signin-wsfed, SAML 2.0 tokens, NameIdentifier = e-mail.
DotEnv.Load();
var builder = WebApplication.CreateBuilder(args);
var settings = new ExampleSettings(builder.Configuration);

builder.Services.AddAuthentication(o =>
    {
        o.DefaultScheme = CookieAuthenticationDefaults.AuthenticationScheme;
        o.DefaultChallengeScheme = WsFederationDefaults.AuthenticationScheme;
    })
    .AddCookie(o => o.Cookie.Name = "nexid-example-wsfed")
    .AddWsFederation(o =>
    {
        o.MetadataAddress = settings.Required("NEXID_WSFED_METADATA"); // issuer, passive endpoint and signing keys
        o.RequireHttpsMetadata = !settings.IssuerIsLocal;
        o.Wtrealm = settings.Required("NEXID_WSFED_REALM");
        // Claims arrive with WS-* URIs (…/claims/emailaddress, …/ws/2008/06/identity/claims/role); show the e-mail as the name.
        o.TokenValidationParameters.NameClaimType = System.Security.Claims.ClaimTypes.Email;
        // wauth=…/multipleauthn would request MFA: o.Events.OnRedirectToIdentityProvider = c => { c.ProtocolMessage.Wauth = "http://schemas.microsoft.com/claims/multipleauthn"; return Task.CompletedTask; };
    });
builder.Services.AddAuthorization();
builder.Services.AddAntiforgery();

var app = builder.Build();
app.UseAuthentication();
app.UseAuthorization();
app.UseAntiforgery();

app.MapGet("/", (HttpContext http, IAntiforgery antiforgery) => http.User.Identity?.IsAuthenticated != true
    ? Page("Nexid · WS-Federation RP", """
        <h1>Nexid example · WS-Federation relying party (.NET)</h1>
        <p>wsignin1.0 to Nexid's passive endpoint; the signed token is posted back to /signin-wsfed.</p>
        <p><a href="/signin"><button>Sign in with Nexid (WS-Federation)</button></a></p>
        """)
    : Page("Nexid · WS-Federation session", $"""
        <h1>Signed in with WS-Federation as {E(http.User.Identity?.Name)}</h1>
        <form method="post" action="/signout"><input type="hidden" name="__RequestVerificationToken" value="{E(antiforgery.GetAndStoreTokens(http).RequestToken)}"><button>Sign out (wsignout1.0)</button></form>
        {Claims(http.User)}
        """));

app.MapGet("/signin", () => Results.Challenge(new AuthenticationProperties { RedirectUri = "/" }, [WsFederationDefaults.AuthenticationScheme]));

// wsignout1.0: Nexid ends its session and sends wsignoutcleanup1.0 to the other relying parties of the session.
app.MapPost("/signout", () => Results.SignOut(new AuthenticationProperties { RedirectUri = "/" },
        [CookieAuthenticationDefaults.AuthenticationScheme, WsFederationDefaults.AuthenticationScheme]))
    .WithMetadata(new RequireAntiforgeryTokenAttribute());

app.Run();
