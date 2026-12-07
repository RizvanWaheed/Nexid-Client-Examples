using System.Text;
using Microsoft.Extensions.Configuration;
using Nexid.Examples.RadiusClient;
using Nexid.Examples.Shared;
using static Nexid.Examples.RadiusClient.RadiusPacket;

// A NAS (VPN, Wi-Fi controller, firewall) authenticating users against Nexid RADIUS (UDP 1812, PAP).
//   dotnet run --project examples/dotnet/Nexid.Examples.RadiusClient [-- <login> <password>]
//   dotnet run --project examples/dotnet/Nexid.Examples.RadiusClient -- --status      Status-Server (RFC 5997)
// MFA: the application's MFA mode is Access-Challenge (seed default): the server asks for the 6-digit code after the password.
// Set RADIUS_OTP to answer it non-interactively. Accepted users get one Filter-Id per application role and Class "nexid:<user id>".
DotEnv.Load();
var configuration = new ConfigurationBuilder().AddEnvironmentVariables().Build();
var settings = new ExampleSettings(configuration);
var secret = Encoding.UTF8.GetBytes(settings.Required("NEXID_RADIUS_SECRET"));
var host = settings.Optional("NEXID_RADIUS_HOST") ?? "127.0.0.1";
var port = int.Parse(settings.Optional("NEXID_RADIUS_PORT") ?? "1812", System.Globalization.CultureInfo.InvariantCulture);
var radius = new RadiusTransport(host, port, secret, TimeSpan.FromSeconds(3));

try
{
    if (args.Contains("--status"))
    {
        var status = await radius.SendAsync(NewRequest(StatusServer).Add(NasIdentifier, "nexid-examples"));
        Console.WriteLine($"Status-Server → {Name(status.Code)}");
        return status.Code == AccessAccept ? 0 : 1;
    }

    var login = args.Length > 0 ? args[0] : "alice@acme.test";
    var password = args.Length > 1 ? args[1] : settings.Required("EXAMPLE_USER_PASSWORD");
    var request = NewRequest(AccessRequest).Add(UserName, login).Add(NasIdentifier, "nexid-examples");
    request.AddPassword(password, secret);
    Console.WriteLine($"Access-Request for {login} to {host}:{port}");
    var response = await radius.SendAsync(request);

    while (response.Code == AccessChallenge)
    {
        Console.WriteLine($"Access-Challenge: {string.Join(" ", response.Strings(ReplyMessage))}");
        var code = configuration["RADIUS_OTP"];
        if (code is null)
        {
            Console.Write("Code: ");
            code = Console.ReadLine()?.Trim() ?? "";
        }
        var next = NewRequest(AccessRequest).Add(UserName, login).Add(NasIdentifier, "nexid-examples");
        next.AddPassword(code, secret);
        if (response.Bytes(State) is { } state) next.Add(State, state); // ties the answer to the challenge
        response = await radius.SendAsync(next);
    }

    Console.WriteLine($"{Name(response.Code)}");
    foreach (var message in response.Strings(ReplyMessage)) Console.WriteLine($"  Reply-Message: {message}");
    foreach (var filter in response.Strings(FilterId)) Console.WriteLine($"  Filter-Id: {filter}   (application role → VPN group policy / VLAN)");
    foreach (var cls in response.Strings(Class)) Console.WriteLine($"  Class: {cls}");
    return response.Code == AccessAccept ? 0 : 1;
}
catch (Exception e) when (e is TimeoutException or IOException or InvalidDataException)
{
    Console.Error.WriteLine(e.Message);
    return 1;
}

static string Name(byte code) => code switch
{
    AccessAccept => "Access-Accept",
    AccessReject => "Access-Reject",
    AccessChallenge => "Access-Challenge",
    _ => $"code {code}",
};
