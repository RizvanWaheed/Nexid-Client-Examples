using Microsoft.Extensions.Configuration;
using Nexid.Examples.LdapClient;
using Nexid.Examples.Shared;
using Novell.Directory.Ldap;

// Nexid LDAP server (read-only LDAPv3). The seed registered the LDAP application "Examples · LDAP directory":
//   base DN o=orders,dc=acme,dc=nexid, service account cn=svc-orders,…, released attributes, users of the assigned groups.
//   dotnet run --project examples/dotnet/Nexid.Examples.LdapClient [-- <login> <password>]
// NEXID_LDAP_URL: ldap://localhost:3389 (Aspire, plain binds allowed), ldap://localhost:389 (Compose), ldaps://host:636.
// LDAP_STARTTLS=true upgrades a plain connection with StartTLS before binding (required by production listeners).
DotEnv.Load();
var configuration = new ConfigurationBuilder().AddEnvironmentVariables().Build();
var settings = new ExampleSettings(configuration);
var url = new Uri(settings.Required("NEXID_LDAP_URL"));
var ssl = url.Scheme == "ldaps";
var port = url.IsDefaultPort || url.Port <= 0 ? (ssl ? 636 : 389) : url.Port;
var baseDn = settings.Required("NEXID_LDAP_BASE_DN");
var login = args.Length > 0 ? args[0] : "alice@acme.test";
var password = args.Length > 1 ? args[1] : settings.Required("EXAMPLE_USER_PASSWORD");
var startTls = string.Equals(configuration["LDAP_STARTTLS"], "true", StringComparison.OrdinalIgnoreCase);

string[] userAttributes = ["uid", "cn", "mail", "displayName", "title", "departmentNumber", "memberOf", "nexidRole", "entryUUID"];

try
{
    using var connection = await ConnectAsync();

    // 1. Service account bind (simple bind; use LDAPS or StartTLS outside the local stack).
    await connection.BindAsync(settings.Required("NEXID_LDAP_BIND_DN"), settings.Required("NEXID_LDAP_BIND_PASSWORD"));
    Console.WriteLine($"Bound as {settings.Required("NEXID_LDAP_BIND_DN")} to {url}");

    // 2. Users of the application's subtree (only users assigned to the application are visible).
    var users = await SearchAsync(connection, $"ou=users,{baseDn}", LdapConnection.ScopeOne, "(objectClass=inetOrgPerson)", userAttributes);
    Console.WriteLine($"\n{users.Count} user(s) under ou=users,{baseDn}:");
    foreach (var entry in users) Print(entry);

    // 3. Groups and their members.
    var groups = await SearchAsync(connection, $"ou=groups,{baseDn}", LdapConnection.ScopeOne, "(objectClass=groupOfNames)", ["cn", "member"]);
    Console.WriteLine($"\n{groups.Count} group(s):");
    foreach (var entry in groups) Print(entry);

    // 4. Authenticate a user the way an LDAP-integrated application does: find the DN, then bind as the user.
    var filter = $"(&(objectClass=inetOrgPerson)(|(uid={LdapFilter.Escape(login)})(mail={LdapFilter.Escape(login)})))";
    var found = await SearchAsync(connection, baseDn, LdapConnection.ScopeSub, filter, ["uid", "mail"]);
    if (found.Count != 1)
    {
        Console.WriteLine($"\n{login}: {(found.Count == 0 ? "not found (is the user assigned to the LDAP application?)" : "ambiguous")}");
        return 1;
    }

    var userDn = found[0].Dn;
    using var userConnection = await ConnectAsync();
    try
    {
        // If the application requires MFA, the password is followed by the 6-digit code: "secret123456".
        await userConnection.BindAsync(userDn, password);
        Console.WriteLine($"\nPassword of {login} verified by a bind as {userDn}.");
    }
    catch (LdapException e) when (e.ResultCode == LdapException.InvalidCredentials)
    {
        Console.WriteLine($"\nBind as {userDn} refused: invalid credentials (wrong password, or the application requires MFA and the code was not appended).");
        return 1;
    }
    return 0;
}
catch (LdapException e)
{
    Console.Error.WriteLine($"LDAP error {e.ResultCode}: {e.LdapErrorMessage ?? e.Message}");
    if (e.ResultCode == LdapException.ConfidentialityRequired) Console.Error.WriteLine("The server requires TLS: use ldaps:// or LDAP_STARTTLS=true.");
    if (e.ResultCode == LdapException.ConnectError) Console.Error.WriteLine($"Is the LDAP listener running at {url}? (Aspire: 3389, Compose: 389)");
    return 1;
}

async Task<LdapConnection> ConnectAsync()
{
    var options = new LdapConnectionOptions();
    if (ssl) options = options.UseSsl();
    var connection = new LdapConnection(options) { ConnectionTimeout = 10_000 };
    await connection.ConnectAsync(url.Host, port);
    if (startTls && !ssl) await connection.StartTlsAsync();
    return connection;
}

static async Task<List<LdapEntry>> SearchAsync(LdapConnection connection, string searchBase, int scope, string filter, string[] attributes)
{
    // The server caps a search at 5 000 entries; for larger subtrees use the simple paged results control.
    var constraints = new LdapSearchConstraints { MaxResults = 5_000, TimeLimit = 30_000, ReferralFollowing = false };
    var results = await connection.SearchAsync(searchBase, scope, filter, attributes, false, constraints);
    var entries = new List<LdapEntry>();
    while (await results.HasMoreAsync())
    {
        try
        {
            entries.Add(await results.NextAsync());
        }
        catch (LdapReferralException)
        {
        }
    }
    return entries;
}

static void Print(LdapEntry entry)
{
    Console.WriteLine($"  {entry.Dn}");
    foreach (var attribute in entry.GetAttributeSet().Values.OrderBy(a => a.Name, StringComparer.OrdinalIgnoreCase))
        Console.WriteLine($"    {attribute.Name}: {string.Join(" | ", attribute.StringValueArray)}");
}
