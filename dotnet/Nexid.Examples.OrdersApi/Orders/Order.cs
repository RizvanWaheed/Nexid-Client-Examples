namespace Nexid.Examples.OrdersApi.Orders;

/// <summary>
/// An order. <see cref="Department"/> and <see cref="Amount"/> are sent to the decision point as resource properties
/// (ABAC policy <c>order_approval_limit</c>); <see cref="Scope"/> is the RBAC scope (<c>/org/acme/{department}</c>).
/// </summary>
public sealed record Order(string Id, string Customer, string Department, decimal Amount, string Status)
{
    public string Scope => $"/org/acme/{Department}";

    public Dictionary<string, object?> Properties() => new()
    {
        ["department"] = Department,
        ["amount"] = Amount,
        ["scope"] = Scope,
    };
}
