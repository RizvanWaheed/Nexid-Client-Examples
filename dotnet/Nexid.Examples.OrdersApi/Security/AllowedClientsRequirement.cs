using Microsoft.AspNetCore.Authorization;

namespace Nexid.Examples.OrdersApi.Security;

/// <summary>
/// The access token was issued to one of the clients this API serves. Nexid user access tokens carry no audience unless
/// the client requested an <c>authz.*</c> scope, so the API identifies its callers by <c>client_id</c> (RFC 9068) or
/// <c>azp</c> instead.
/// </summary>
public sealed record AllowedClientsRequirement(IReadOnlySet<string> ClientIds) : IAuthorizationRequirement;
