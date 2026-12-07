package com.nexid.examples.api;

import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.stereotype.Component;

/** In-memory orders. The data is illustrative; the access decisions are real. */
@Component
public class OrderStore {

    public record Order(String id, String customer, String department, long amount, String status) {
        /** Resource properties for ABAC (department, amount) and RBAC (scope /org/acme/{department}). */
        public Map<String, Object> properties() {
            var p = new LinkedHashMap<String, Object>();
            p.put("department", department);
            p.put("amount", amount);
            p.put("scope", "/org/acme/" + department);
            return p;
        }
    }

    private final Map<String, Order> orders = new ConcurrentHashMap<>(Map.of(
        "o-1001", new Order("o-1001", "Contoso", "finance", 2500, "open"),
        "o-1002", new Order("o-1002", "Fabrikam", "finance", 25000, "open"),
        "o-1003", new Order("o-1003", "Northwind", "sales", 800, "open")));

    public Collection<Order> all() { return orders.values().stream().sorted(java.util.Comparator.comparing(Order::id)).toList(); }

    public Optional<Order> find(String id) { return Optional.ofNullable(orders.get(id)); }

    public Order approve(Order order) {
        var approved = new Order(order.id(), order.customer(), order.department(), order.amount(), "approved");
        orders.put(order.id(), approved);
        return approved;
    }
}
