using System.Security.Claims;
using Nexid.Authz.Client;
using Nexid.Authz.Client.AspNetCore;

namespace Nexid.Examples.OrdersApi.Security;

/// <summary>The AuthZEN subject of the caller: <c>user:{sub}</c> for user tokens, <c>client:{client_id}</c> for machines.</summary>
public static class CallerSubject
{
    public static SubjectModel? Of(ClaimsPrincipal user) => AccessSubjectsAspNetCore.From(user);

    /// <summary>The caller's address as the decision context (<c>context.ip</c>, used by the export watermark policy).</summary>
    public static Dictionary<string, object?> Context(HttpContext http) => new()
    {
        ["ip"] = http.Connection.RemoteIpAddress?.MapToIPv4().ToString(),
    };
}
