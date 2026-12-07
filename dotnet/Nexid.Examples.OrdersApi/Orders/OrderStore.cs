using System.Collections.Concurrent;

namespace Nexid.Examples.OrdersApi.Orders;

/// <summary>In-memory orders. The data is illustrative; the access decisions are real.</summary>
public sealed class OrderStore
{
    private readonly ConcurrentDictionary<string, Order> orders = new(new Dictionary<string, Order>
    {
        ["o-1001"] = new("o-1001", "Contoso", "finance", 2500m, "open"),
        ["o-1002"] = new("o-1002", "Fabrikam", "finance", 25000m, "open"),
        ["o-1003"] = new("o-1003", "Northwind", "sales", 800m, "open"),
    });

    public IReadOnlyList<Order> All() => [.. orders.Values.OrderBy(o => o.Id, StringComparer.Ordinal)];

    public Order? Find(string id) => orders.GetValueOrDefault(id);

    public Order Approve(Order order) => orders[order.Id] = order with { Status = "approved" };
}
