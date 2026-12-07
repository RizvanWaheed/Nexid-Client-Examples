using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Authentication.OpenIdConnect;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.IdentityModel.Protocols.OpenIdConnect;

namespace Nexid.Examples.Shared.Web;

public static class ExampleWebExtensions
{
    /// <summary>
    /// Cookie session + OpenID Connect sign-in with Nexid: authorization code + PKCE (+ client secret for confidential
    /// clients), claims kept as issued (<c>sub</c>, <c>role</c>, <c>groups</c>, <c>amr</c>, <c>authz_*</c>), tokens saved
    /// in the cookie and refreshed by <see cref="TokenRefreshCookieEvents"/>.
    /// </summary>
    public static AuthenticationBuilder AddNexidSignIn(this IServiceCollection services, ExampleSettings settings,
        OidcClientCredentials client, IEnumerable<string> extraScopes, Action<OpenIdConnectOptions>? configure = null)
    {
        services.AddSingleton(client);
        services.AddSingleton(TimeProvider.System);
        services.AddHttpClient(nameof(TokenRefreshCookieEvents));
        services.AddScoped<TokenRefreshCookieEvents>();

        return services.AddAuthentication(o =>
            {
                o.DefaultScheme = CookieAuthenticationDefaults.AuthenticationScheme;
                o.DefaultChallengeScheme = OpenIdConnectDefaults.AuthenticationScheme;
            })
            .AddCookie(o =>
            {
                o.Cookie.Name = "nexid-example";
                o.Cookie.SameSite = Microsoft.AspNetCore.Http.SameSiteMode.Lax;
                o.SlidingExpiration = true;
                o.ExpireTimeSpan = TimeSpan.FromHours(8);
                o.EventsType = typeof(TokenRefreshCookieEvents);
            })
            .AddOpenIdConnect(o =>
            {
                o.Authority = settings.Issuer;
                o.RequireHttpsMetadata = !settings.IssuerIsLocal;
                o.ClientId = client.ClientId;
                o.ClientSecret = client.ClientSecret;
                o.ResponseType = OpenIdConnectResponseType.Code; // code flow only; PKCE S256 is required by Nexid
                o.UsePkce = true;
                o.Scope.Clear();
                foreach (var scope in new[] { "openid", "profile", "email", "roles", "groups", "offline_access" }.Concat(extraScopes))
                    o.Scope.Add(scope);
                o.MapInboundClaims = false;
                o.GetClaimsFromUserInfoEndpoint = true;
                o.SaveTokens = true;
                o.TokenValidationParameters.NameClaimType = "name";
                o.TokenValidationParameters.RoleClaimType = "role";
                configure?.Invoke(o);
            });
    }
}
