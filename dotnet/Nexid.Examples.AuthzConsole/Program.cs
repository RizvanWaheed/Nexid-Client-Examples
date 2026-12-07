using System.Globalization;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Nexid.Authz.Client;
using Nexid.Examples.Shared;
using Nexid.Examples.Shared.OAuth;

// Nexid Authorization from any service (not only ASP.NET Core endpoints):
//   1. IAuthzClient.EvaluateAsync — one AuthZEN decision (client "Examples · Orders API", scope authz.check)
//   2. EvaluateManyAsync — a batch with per-entry resources
//   3. consistency at_least_as_fresh — read your own ReBAC writes
//   4. ReBAC lookup-resources — which documents can a user view?
//   5. explain and entitlements — why, and what does a user hold (client "Examples · Authorization admin", authz.read)
DotEnv.Load();
var configuration = new ConfigurationBuilder().AddEnvironmentVariables().Build();
var settings = new ExampleSettings(configuration);

var services = new ServiceCollection();
services.AddLogging();
services.AddNexidAuthz(configuration, o =>
{
    o.BaseAddress = new Uri(settings.Issuer);
    o.TokenEndpoint = new Uri(settings.TokenEndpoint);
    o.ClientId = settings.Required("NEXID_API_CLIENT_ID");
    o.ClientSecret = settings.Required("NEXID_API_CLIENT_SECRET");
});
await using var provider = services.BuildServiceProvider();
var authz = provider.GetRequiredService<IAuthzClient>();

var users = new Dictionary<string, string>
{
    ["alice"] = settings.Required("EXAMPLE_ALICE_ID"),
    ["bob"] = settings.Required("EXAMPLE_BOB_ID"),
    ["carol"] = settings.Required("EXAMPLE_CAROL_ID"),
};
var orders = new (string Id, string Department, decimal Amount)[] { ("o-1001", "finance", 2500m), ("o-1002", "finance", 25000m), ("o-1003", "sales", 800m) };
var context = new Dictionary<string, object?> { ["ip"] = "203.0.113.10" }; // outside 10.0.0.0/8: exports get a watermark

// 1. Single decisions: order read / approve / export per user.
Console.WriteLine("1. AuthZEN /access/v1/evaluation — orders (read · approve · export)\n");
Console.WriteLine($"{"",-8}{string.Join("", orders.Select(o => $"{o.Id + " " + o.Amount.ToString("N0", CultureInfo.InvariantCulture),-28}"))}");
foreach (var (name, id) in users)
{
    Console.Write($"{name,-8}");
    foreach (var order in orders)
    {
        var resource = new ResourceModel("order", order.Id, new() { ["department"] = order.Department, ["amount"] = order.Amount, ["scope"] = $"/org/acme/{order.Department}" });
        var cells = new List<string>();
        foreach (var action in new[] { "read", "approve", "export" })
        {
            var decision = await authz.EvaluateAsync(new AccessRequestModel(SubjectModel.User(id), new AccessActionModel(action), resource, context));
            var obligations = decision.Context?.Obligations is { Count: > 0 } o ? "+" + string.Join(",", o.Select(x => x.Id)) : "";
            cells.Add((decision.Decision ? "✔" : "✘") + obligations);
        }
        Console.Write($"{string.Join(" ", cells),-28}");
    }
    Console.WriteLine();
}
Console.WriteLine("\n  read: role order_viewer (group sales) or order_approver (alice, /org/acme/finance)");
Console.WriteLine("  approve: binding order-approval = RBAC AND ABAC (same department, amount ≤ approval_limit)");
Console.WriteLine("  export: contractors are denied by a group grant; external IPs get the watermark obligation\n");

// 2. Batch: which documents may bob view? (ReBAC through the decision point)
var batch = await authz.EvaluateManyAsync(new BatchAccessRequestModel(
    SubjectModel.User(users["bob"]), new AccessActionModel("view"), Resource: null,
    Evaluations: [.. new[] { "q3-forecast", "price-list" }.Select(d => new AccessRequestModel(null, null, new ResourceModel("document", d)))],
    Options: new EvaluationOptionsModel(EvaluationsSemantic: "execute_all")));
Console.WriteLine("2. AuthZEN /access/v1/evaluations — bob view document q3-forecast, price-list: "
    + string.Join(", ", batch.Evaluations.Select(e => e.Decision ? "✔" : "✘")));

// 3. Consistency: decide at least as fresh as the revision returned by the seed's ReBAC write.
if (long.TryParse(settings.Optional("NEXID_AUTHZ_REBAC_REVISION"), out var revision))
{
    var fresh = await authz.EvaluateAsync(new AccessRequestModel(SubjectModel.User(users["alice"]), new AccessActionModel("edit"),
        new ResourceModel("document", "q3-forecast"), Options: new EvaluationOptionsModel(Consistency: ConsistencyModel.AtLeastAsFresh(revision))));
    Console.WriteLine($"3. alice edit document q3-forecast at revision ≥ {revision}: {(fresh.Decision ? "✔ (owner)" : "✘")}");
}

// 4 + 5: management/read APIs with the admin client's token (scope authz.read).
using var http = new HttpClient { BaseAddress = new Uri(settings.Issuer + "/") };
var tokens = new TokenClient(http, settings.Issuer);
var read = await tokens.ClientCredentialsAsync(settings.Required("NEXID_AUTHZ_ADMIN_CLIENT_ID"), settings.Required("NEXID_AUTHZ_ADMIN_CLIENT_SECRET"), "authz.read authz.check");
http.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", read.AccessToken);
var indented = new JsonSerializerOptions { WriteIndented = true };

var lookup = await http.PostAsJsonAsync("v1/rebac/lookup-resources", new { resourceType = "document", permission = "view", subject = $"user:{users["alice"]}" });
Console.WriteLine($"\n4. ReBAC lookup-resources (documents alice can view) → {(int)lookup.StatusCode}\n{await Pretty(lookup)}");

var explain = await http.PostAsJsonAsync("v1/decision/explain", new
{
    subject = new { type = "user", id = users["bob"] },
    action = new { name = "approve" },
    resource = new { type = "order", id = "o-1003", properties = new { department = "sales", amount = 800, scope = "/org/acme/sales" } },
});
Console.WriteLine($"\n5. Explain: why may bob not approve o-1003? → {(int)explain.StatusCode}\n{await Pretty(explain)}");

var entitlements = await http.GetAsync($"v1/decision/entitlements/{Uri.EscapeDataString($"user:{users["alice"]}")}");
Console.WriteLine($"\n   Entitlements of alice → {(int)entitlements.StatusCode}\n{await Pretty(entitlements)}");
return 0;

async Task<string> Pretty(HttpResponseMessage response)
{
    var text = await response.Content.ReadAsStringAsync();
    try
    {
        using var doc = JsonDocument.Parse(text);
        return JsonSerializer.Serialize(doc.RootElement, indented);
    }
    catch (JsonException)
    {
        return text;
    }
}
