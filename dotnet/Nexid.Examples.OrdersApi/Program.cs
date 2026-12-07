using System.Text;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Authorization;
using Nexid.Authz.Client;
using Nexid.Authz.Client.AspNetCore;
using Nexid.Examples.OrdersApi.Orders;
using Nexid.Examples.OrdersApi.Security;
using Nexid.Examples.Shared;

// Orders API — the resource server every client example calls (http://localhost:7002).
//   GET  /orders                 coarse: permission order:read from the caller's entitlements (token claims or API)
//   GET  /orders/{id}            fine-grained: AuthZEN "read" on order {id}
//   POST /orders/{id}/approve    AuthZEN "approve" with resource properties (RBAC role AND ABAC limit, binding "order-approval")
//   GET  /orders/{id}/export     AuthZEN "export"; honours the "watermark" obligation
//   GET  /orders/{id}/actions    AuthZEN batch: which of read / approve / export the caller may do (for UIs, e.g. the mobile apps)
//   GET  /documents/{id}         AuthZEN "view" on document {id} (ReBAC)
//   GET  /me                     the caller's subject, claims and entitlements
DotEnv.Load();
var builder = WebApplication.CreateBuilder(args);
var settings = new ExampleSettings(builder.Configuration);

builder.Services.AddSingleton<OrderStore>();
builder.Services.AddSingleton<IAuthorizationHandler, AllowedClientsHandler>();

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer(o =>
{
    o.Authority = settings.Issuer;                       // discovery + JWKS: offline validation, keys cached and refreshed
    o.RequireHttpsMetadata = !settings.IssuerIsLocal;    // the local stack runs on http://localhost:8080
    o.MapInboundClaims = false;                          // keep sub, role, client_id, authz_* as issued
    o.TokenValidationParameters.ValidTypes = ["at+jwt"]; // access tokens only (RFC 9068), never ID tokens
    o.TokenValidationParameters.ValidateAudience = false; // see AllowedClientsRequirement
    o.TokenValidationParameters.NameClaimType = "name";
    o.TokenValidationParameters.RoleClaimType = "role";
});

var allowed = settings.List("ORDERS_API_ALLOWED_CLIENTS").ToHashSet(StringComparer.Ordinal);
builder.Services.AddAuthorizationBuilder()
    .SetDefaultPolicy(new AuthorizationPolicyBuilder(JwtBearerDefaults.AuthenticationScheme)
        .RequireAuthenticatedUser()
        .AddRequirements(new AllowedClientsRequirement(allowed))
        .Build());

// Nexid Authorization client: AuthZEN evaluations with this API's own client-credentials token (scope authz.check).
builder.Services.AddNexidAuthz(builder.Configuration, o =>
{
    o.BaseAddress = new Uri(settings.Issuer);
    o.TokenEndpoint = new Uri(settings.TokenEndpoint);
    o.ClientId = settings.Required("NEXID_API_CLIENT_ID");
    o.ClientSecret = settings.Required("NEXID_API_CLIENT_SECRET");
});
builder.Services.AddProblemDetails();

// The browser SPAs (examples/node/spa :7103, examples/angular :7403, examples/react :7503) call this API directly with their access tokens.
string[] corsOrigins = (settings.Optional("ORDERS_API_CORS_ORIGINS") ?? "http://localhost:7103,http://localhost:7403,http://localhost:7503")
    .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
builder.Services.AddCors(o => o.AddDefaultPolicy(p => p
    .WithOrigins(corsOrigins)
    .WithHeaders("Authorization", "Content-Type")
    .WithMethods("GET", "POST")));

var app = builder.Build();
app.UseExceptionHandler();
app.UseCors();
app.UseAuthentication();
app.UseAuthorization();

var orders = app.MapGroup("/orders").RequireAuthorization();

orders.MapGet("/", (OrderStore store) => store.All())
    .RequirePermission("order:read"); // entitlements: authz_* claims (token delivery), Redis, or the entitlements API

orders.MapGet("/{id}", (string id, OrderStore store) => store.Find(id) is { } order ? Results.Ok(order) : Results.NotFound())
    .RequireAccess("read", "order"); // the route value "id" is the resource id

orders.MapPost("/{id}/approve", async (string id, HttpContext http, OrderStore store, IAuthzClient authz, CancellationToken ct) =>
{
    if (store.Find(id) is not { } order) return Results.NotFound();
    var decision = await authz.EvaluateAsync(new AccessRequestModel(
        CallerSubject.Of(http.User), new AccessActionModel("approve"), new ResourceModel("order", order.Id, order.Properties()),
        CallerSubject.Context(http)), ct);
    if (!decision.Decision) return Forbidden("approve", order.Id, decision);
    return Results.Ok(store.Approve(order));
});

orders.MapGet("/{id}/export", async (string id, HttpContext http, OrderStore store, IAuthzClient authz, CancellationToken ct) =>
{
    if (store.Find(id) is not { } order) return Results.NotFound();
    var decision = await authz.EvaluateAsync(new AccessRequestModel(
        CallerSubject.Of(http.User), new AccessActionModel("export"), new ResourceModel("order", order.Id, order.Properties()),
        CallerSubject.Context(http)), ct);
    if (!decision.Decision) return Forbidden("export", order.Id, decision);

    // Obligations come with a permit and must be honoured, or the request refused.
    var csv = new StringBuilder();
    foreach (var obligation in decision.Context?.Obligations ?? [])
    {
        if (obligation.Id != "watermark") return Results.Problem(statusCode: 500, title: $"Unsupported obligation '{obligation.Id}'.");
        var text = obligation.Arguments?.TryGetValue("text", out var value) == true ? value.GetString() : "Confidential";
        csv.AppendLine($"# {text}");
    }
    csv.AppendLine("id,customer,department,amount,status");
    csv.AppendLine($"{order.Id},{order.Customer},{order.Department},{order.Amount},{order.Status}");
    return Results.Text(csv.ToString(), "text/csv");
});

// What the caller may do with one order, decided by Nexid in one AuthZEN batch. Public clients (mobile apps, SPAs) cannot
// ask Nexid themselves (authz.check is for confidential clients), so they ask the API. Hints for the UI only: every action
// is decided again when it is called.
orders.MapGet("/{id}/actions", async (string id, HttpContext http, OrderStore store, IAuthzClient authz, CancellationToken ct) =>
{
    if (store.Find(id) is not { } order) return Results.NotFound();
    var detailed = new ResourceModel("order", order.Id, order.Properties());
    string[] names = ["read", "approve", "export"];
    var batch = await authz.EvaluateManyAsync(new BatchAccessRequestModel(
        CallerSubject.Of(http.User), null, null,
        [
            new AccessRequestModel(null, new AccessActionModel("read"), new ResourceModel("order", order.Id)),
            new AccessRequestModel(null, new AccessActionModel("approve"), detailed),
            new AccessRequestModel(null, new AccessActionModel("export"), detailed),
        ],
        CallerSubject.Context(http)), ct);
    return Results.Ok(new
    {
        order = order.Id,
        actions = names.Select((name, i) => batch.Evaluations.ElementAtOrDefault(i) is { } d
            ? new { name, allowed = d.Decision, decisionId = d.Context?.Id, obligations = (d.Context?.Obligations ?? []).Select(o => o.Id).ToArray() }
            : new { name, allowed = false, decisionId = (string?)null, obligations = Array.Empty<string>() }), // fail closed
    });
});

app.MapGet("/documents/{id}", (string id) => Results.Ok(new { id, title = $"Document {id}" }))
    .RequireAuthorization()
    .RequireAccess("view", "document"); // ReBAC: the action is the permission of the schema

app.MapGet("/me", async (HttpContext http, IEntitlementsProvider entitlements, CancellationToken ct) =>
{
    var e = await entitlements.GetAsync(http.User, ct);
    return Results.Ok(new
    {
        subject = CallerSubject.Of(http.User),
        client = http.User.FindFirst("client_id")?.Value ?? http.User.FindFirst("azp")?.Value,
        scopes = http.User.FindFirst("scope")?.Value,
        entitlements = new { source = e.Source.ToString(), e.Roles, e.Groups, e.Permissions, e.DeniedPermissions, e.Attributes },
    });
}).RequireAuthorization();

app.MapGet("/", () => Results.Ok(new { service = "Nexid examples · Orders API", issuer = settings.Issuer }));
app.Run();

static IResult Forbidden(string action, string id, AccessDecisionModel decision) =>
    Results.Problem(statusCode: StatusCodes.Status403Forbidden, title: $"Not allowed to {action} order {id}.",
        extensions: new Dictionary<string, object?>
        {
            ["decisionId"] = decision.Context?.Id,
            ["reason"] = decision.Context?.ReasonAdmin?.GetValueOrDefault("en") ?? decision.Context?.Error,
        });
