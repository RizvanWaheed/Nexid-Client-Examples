using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Nexid.Examples.Shared;
using Nexid.Examples.Shared.OAuth;
using Nexid.Examples.Worker;

// Machine-to-machine: OAuth 2.0 client credentials (Machine client "Examples · Orders worker").
//   dotnet run --project examples/dotnet/Nexid.Examples.Worker [-- --once]
DotEnv.Load();
var builder = Host.CreateApplicationBuilder(args);
var settings = new ExampleSettings(builder.Configuration);

builder.Services.AddSingleton(TimeProvider.System);
builder.Services.AddHttpClient("nexid");
builder.Services.AddHttpClient("orders", c => c.BaseAddress = new Uri((builder.Configuration["ORDERS_API_URL"] ?? "http://localhost:7002").TrimEnd('/') + "/"));
builder.Services.AddSingleton(sp => new TokenClient(sp.GetRequiredService<IHttpClientFactory>().CreateClient("nexid"), settings.Issuer));
// No scope: the worker calls the Orders API (not Nexid Authorization), so it needs no authz.* scope.
builder.Services.AddSingleton(sp => new CachedClientCredentials(sp.GetRequiredService<TokenClient>(),
    settings.Required("NEXID_WORKER_CLIENT_ID"), settings.Required("NEXID_WORKER_CLIENT_SECRET"), scope: null, TimeProvider.System));
builder.Services.AddHostedService<OrdersSyncWorker>();

await builder.Build().RunAsync();
