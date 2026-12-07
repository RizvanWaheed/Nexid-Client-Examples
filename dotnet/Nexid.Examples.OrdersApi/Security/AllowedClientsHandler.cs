using Microsoft.AspNetCore.Authorization;

namespace Nexid.Examples.OrdersApi.Security;

public sealed class AllowedClientsHandler : AuthorizationHandler<AllowedClientsRequirement>
{
    protected override Task HandleRequirementAsync(AuthorizationHandlerContext context, AllowedClientsRequirement requirement)
    {
        var client = context.User.FindFirst("client_id")?.Value ?? context.User.FindFirst("azp")?.Value;
        if (client is not null && requirement.ClientIds.Contains(client)) context.Succeed(requirement);
        return Task.CompletedTask;
    }
}
