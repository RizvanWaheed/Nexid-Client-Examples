using System.Security.Claims;
using Nexid.Examples.Shared.Web;
using static Nexid.Examples.Shared.Web.HtmlPage;

namespace Nexid.Examples.OidcWebApp.Pages;

/// <summary>Signed-out and signed-in views: claims, decoded tokens, Orders API calls.</summary>
public static class HomePage
{
    public static IResult SignedOut(string client) => Page("Nexid · OIDC web app", $"""
        <h1>Nexid example · OIDC web app <span class="muted">({E(client)} client)</span></h1>
        <p>Signs in with OpenID Connect (authorization code + PKCE + client secret) and calls the Orders API with the access token.</p>
        <p><a href="/signin"><button>Sign in with Nexid</button></a></p>
        <p class="muted">Users: alice@acme.test, bob@acme.test, carol@acme.test — password EXAMPLE_USER_PASSWORD from examples/.env.</p>
        """);

    public static IResult SignedIn(ClaimsPrincipal user, string? idToken, string? accessToken, string? expiresAt, string antiforgery,
        ApiCallResult? call)
    {
        var result = call is null ? "" : $"""
            <h2>{E(call.Method)} {E(call.Path)} → <span class="{(call.Succeeded ? "ok" : "err")}">{(call.Status == 0 ? "unreachable" : call.Status.ToString())}</span></h2>
            <pre>{E(call.Body)}</pre>
            """;

        string Button(string action, string label, string? id = null) => $"""
            <form method="post" action="/call">
              <input type="hidden" name="__RequestVerificationToken" value="{E(antiforgery)}">
              <input type="hidden" name="action" value="{E(action)}"><input type="hidden" name="id" value="{E(id)}">
              <button>{E(label)}</button>
            </form>
            """;

        return Page("Nexid · signed in", $"""
            <h1>Signed in as {E(user.Identity?.Name)} <span class="muted">{E(user.FindFirst("email")?.Value)}</span></h1>
            <form method="post" action="/signout"><input type="hidden" name="__RequestVerificationToken" value="{E(antiforgery)}"><button>Sign out</button></form>

            <h2>Orders API (http://localhost:7002)</h2>
            {Button("orders", "GET /orders")}
            {Button("order", "GET /orders/o-1001", "o-1001")}
            {Button("approve", "Approve o-1001 (2 500)", "o-1001")}
            {Button("approve", "Approve o-1002 (25 000)", "o-1002")}
            {Button("approve", "Approve o-1003 (sales)", "o-1003")}
            {Button("export", "Export o-1001", "o-1001")}
            {Button("document", "GET /documents/q3-forecast", "q3-forecast")}
            {Button("me", "GET /me")}
            {result}

            <h2>Claims of the session</h2>
            {Claims(user)}

            <h2>ID token <span class="muted">(decoded, validated by the OIDC handler)</span></h2>
            <pre>{E(JwtPayload.Decode(idToken))}</pre>

            <h2>Access token <span class="muted">(decoded; expires {E(expiresAt)}, refreshed automatically)</span></h2>
            <pre>{E(JwtPayload.Decode(accessToken))}</pre>
            """);
    }
}
