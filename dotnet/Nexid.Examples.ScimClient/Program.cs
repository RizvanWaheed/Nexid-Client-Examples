using System.Net.Http.Headers;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.Extensions.Configuration;
using Nexid.Examples.ScimClient;
using Nexid.Examples.Shared;
using static Nexid.Examples.ScimClient.ScimApi;

// SCIM 2.0 provisioning against Nexid (NEXID_SCIM_URL = {issuer}/scim/v2/{tenant}, bearer NEXID_SCIM_TOKEN "nxscim_…"):
// joiner → mover → leaver, as an HR system or Entra ID / Okta provisioning does it. Pass --keep to leave the user in place.
DotEnv.Load();
var configuration = new ConfigurationBuilder().AddEnvironmentVariables().Build();
var settings = new ExampleSettings(configuration);
var keep = args.Contains("--keep");

using var http = new HttpClient { BaseAddress = new Uri(settings.Required("NEXID_SCIM_URL").TrimEnd('/') + "/"), Timeout = TimeSpan.FromSeconds(30) };
http.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", settings.Required("NEXID_SCIM_TOKEN"));
var scim = new ScimApi(http);
var json = new JsonSerializerOptions { WriteIndented = true };
var userName = $"scim.demo.{Guid.NewGuid():N}"[..20] + "@acme.test";

try
{
    var config = await scim.GetAsync("ServiceProviderConfig");
    Console.WriteLine($"ServiceProviderConfig: patch={config["patch"]?["supported"]}, filter={config["filter"]?["supported"]} (max {config["filter"]?["maxResults"]})");

    // Joiner: POST /Users (core + enterprise extension). A deprovisioned user with the same userName is rehired.
    var created = await scim.PostAsync("Users", new JsonObject
    {
        ["schemas"] = new JsonArray(UserSchema, EnterpriseSchema),
        ["userName"] = userName,
        ["externalId"] = $"HR-{Random.Shared.Next(10000, 99999)}",
        ["active"] = true,
        ["name"] = new JsonObject { ["givenName"] = "Dana", ["familyName"] = "Demo" },
        ["displayName"] = "Dana Demo",
        ["emails"] = new JsonArray(new JsonObject { ["value"] = userName, ["type"] = "work", ["primary"] = true }),
        [EnterpriseSchema] = new JsonObject { ["department"] = "sales" },
    });
    var id = created["id"]!.GetValue<string>();
    Console.WriteLine($"\nCreated user {userName} (id {id}):\n{created.ToJsonString(json)}");

    var found = await scim.FindUserAsync(userName);
    Console.WriteLine($"\nFilter userName eq \"{userName}\" → {found?["id"]}");

    // Mover: department change (recorded as a mover event in Nexid).
    await scim.PatchAsync($"Users/{id}", new JsonObject { ["op"] = "replace", ["path"] = $"{EnterpriseSchema}:department", ["value"] = "finance" });
    Console.WriteLine("Mover: department → finance");

    // Group with the user as member, then remove the member.
    var group = await scim.PostAsync("Groups", new JsonObject
    {
        ["schemas"] = new JsonArray(GroupSchema),
        ["displayName"] = $"scim-demo-{Guid.NewGuid():N}"[..18],
        ["members"] = new JsonArray(new JsonObject { ["value"] = id }),
    });
    var groupId = group["id"]!.GetValue<string>();
    Console.WriteLine($"Group {group["displayName"]} created with the user as member");
    await scim.PatchAsync($"Groups/{groupId}", new JsonObject { ["op"] = "remove", ["path"] = $"members[value eq \"{id}\"]" });
    Console.WriteLine("Member removed");

    // Leaver: active=false suspends the user and revokes sessions and OAuth grants; DELETE deprovisions.
    await scim.PatchAsync($"Users/{id}", new JsonObject { ["op"] = "replace", ["value"] = new JsonObject { ["active"] = false } });
    Console.WriteLine("Leaver: active=false (suspended, sessions and grants revoked)");

    if (!keep)
    {
        await scim.DeleteAsync($"Groups/{groupId}");
        await scim.DeleteAsync($"Users/{id}");
        Console.WriteLine("Deleted the group and deprovisioned the user");
    }
    return 0;
}
catch (HttpRequestException e)
{
    Console.Error.WriteLine(e.Message);
    if (e.StatusCode == System.Net.HttpStatusCode.Unauthorized)
        Console.Error.WriteLine("The SCIM token is disabled, expired, or used on another tenant's URL. Run the seed with --rotate-secrets.");
    return 1;
}
