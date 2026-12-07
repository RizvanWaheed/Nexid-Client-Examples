using Microsoft.AspNetCore.Antiforgery;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Nexid.Examples.Shared;
using Sustainsys.Saml2;
using Sustainsys.Saml2.AspNetCore2;
using Sustainsys.Saml2.Metadata;
using static Nexid.Examples.Shared.Web.HtmlPage;

// SAML 2.0 service provider (http://localhost:7004), registered by the seed as "Examples · SAML SP (dotnet)":
//   entity id urn:nexid:examples:saml:dotnet, ACS http://localhost:7004/Saml2/Acs (HTTP-POST), NameID e-mail, Basic attributes.
// Nexid's metadata (signing certificate, SSO/SLO endpoints) is loaded from NEXID_SAML_IDP_METADATA and refreshed.
DotEnv.Load();
var builder = WebApplication.CreateBuilder(args);
var settings = new ExampleSettings(builder.Configuration);
var baseUrl = builder.Configuration["SAML_SP_BASE_URL"] ?? "http://localhost:7004";

builder.Services.AddAuthentication(o =>
    {
        o.DefaultScheme = CookieAuthenticationDefaults.AuthenticationScheme;
        o.DefaultChallengeScheme = Saml2Defaults.Scheme;
    })
    .AddCookie(o => o.Cookie.Name = "nexid-example-saml")
    .AddSaml2(o =>
    {
        o.SPOptions.EntityId = new EntityId(settings.Required("NEXID_SAML_SP_ENTITY_ID_DOTNET"));
        o.SPOptions.ReturnUrl = new Uri(baseUrl + "/");
        o.SPOptions.PublicOrigin = new Uri(baseUrl + "/");
        // Nexid signs responses and assertions with RSA-SHA256; refuse anything weaker.
        o.SPOptions.MinIncomingSigningAlgorithm = "http://www.w3.org/2001/04/xmldsig-more#rsa-sha256";
        o.IdentityProviders.Add(new IdentityProvider(new EntityId(settings.Required("NEXID_SAML_IDP_ENTITY_ID")), o.SPOptions)
        {
            MetadataLocation = settings.Required("NEXID_SAML_IDP_METADATA"),
            LoadMetadata = true,
            // IdP-initiated launch (Nexid portal tile, /saml/{tenant}/sso/init/{applicationId}) is allowed for this SP.
            AllowUnsolicitedAuthnResponse = true,
        });
    });
builder.Services.AddAuthorization();
builder.Services.AddAntiforgery();

var app = builder.Build();
app.UseAuthentication();
app.UseAuthorization();
app.UseAntiforgery();

app.MapGet("/", (HttpContext http, IAntiforgery antiforgery) => http.User.Identity?.IsAuthenticated != true
    ? Page("Nexid · SAML SP", """
        <h1>Nexid example · SAML 2.0 service provider (.NET, Sustainsys.Saml2)</h1>
        <p>SP-initiated sign-in: an AuthnRequest (HTTP-Redirect) to Nexid, the signed Response comes back to /Saml2/Acs (HTTP-POST).</p>
        <p><a href="/signin"><button>Sign in with Nexid (SAML)</button></a></p>
        """)
    : Page("Nexid · SAML session", $"""
        <h1>Signed in with SAML as {E(http.User.Identity?.Name)}</h1>
        <form method="post" action="/signout"><input type="hidden" name="__RequestVerificationToken" value="{E(antiforgery.GetAndStoreTokens(http).RequestToken)}"><button>Sign out (local)</button></form>
        <p class="muted">NameID, attributes (Basic profile: email, name, given_name, family_name, role, groups) and the session index:</p>
        {Claims(http.User)}
        """));

app.MapGet("/signin", () => Results.Challenge(new AuthenticationProperties { RedirectUri = "/" }, [Saml2Defaults.Scheme]));

// Local sign-out. SAML Single Logout requires an SP signing certificate registered in Nexid (SPOptions.ServiceCertificates).
app.MapPost("/signout", () => Results.SignOut(new AuthenticationProperties { RedirectUri = "/" }, [CookieAuthenticationDefaults.AuthenticationScheme]))
    .WithMetadata(new RequireAntiforgeryTokenAttribute());

app.Run();
