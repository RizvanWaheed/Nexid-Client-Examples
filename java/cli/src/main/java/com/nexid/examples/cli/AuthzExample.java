package com.nexid.examples.cli;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import tools.jackson.databind.JsonNode;

/**
 * Nexid Authorization from Java with plain HTTP (any AuthZEN 1.0 client works): decisions with authz.check
 * ("Examples · Orders API"), management reads with authz.read ("Examples · Authorization admin").
 */
final class AuthzExample {
    record Order(String id, String department, long amount) {
        Map<String, Object> resource() {
            return Map.of("type", "order", "id", id, "properties", Map.of("department", department, "amount", amount, "scope", "/org/acme/" + department));
        }
    }

    static void run(Env env) throws Exception {
        var oauth = new OAuth(env);
        var check = new OAuth.CachedToken(oauth, env.required("NEXID_API_CLIENT_ID"), env.required("NEXID_API_CLIENT_SECRET"), "authz.check");
        var read = new OAuth.CachedToken(oauth, env.required("NEXID_AUTHZ_ADMIN_CLIENT_ID"), env.required("NEXID_AUTHZ_ADMIN_CLIENT_SECRET"), "authz.read authz.check");
        var issuer = env.issuer();

        var users = new LinkedHashMap<String, String>();
        users.put("alice", env.required("EXAMPLE_ALICE_ID"));
        users.put("bob", env.required("EXAMPLE_BOB_ID"));
        users.put("carol", env.required("EXAMPLE_CAROL_ID"));
        var orders = List.of(new Order("o-1001", "finance", 2500), new Order("o-1002", "finance", 25000), new Order("o-1003", "sales", 800));
        var actions = List.of("read", "approve", "export");

        System.out.println("AuthZEN /access/v1/evaluations — one batch per user (read · approve · export on each order)\n");
        for (var user : users.entrySet()) {
            var evaluations = new ArrayList<Map<String, Object>>();
            for (var order : orders) for (var action : actions) evaluations.add(Map.of("action", Map.of("name", action), "resource", order.resource()));
            var batch = post(issuer + "/access/v1/evaluations", check.get(), Map.of(
                "subject", Map.of("type", "user", "id", user.getValue()), "context", Map.of("ip", "203.0.113.10"), "evaluations", evaluations));
            var line = new StringBuilder(String.format("%-6s", user.getKey()));
            for (var o = 0; o < orders.size(); o++) {
                line.append("   ").append(orders.get(o).id()).append(':');
                for (var a = 0; a < actions.size(); a++) {
                    var result = batch.path("evaluations").path(o * actions.size() + a);
                    line.append(' ').append(result.path("decision").asBoolean() ? "✔" : "✘");
                    var obligations = result.path("context").path("obligations");
                    for (var i = 0; i < obligations.size(); i++) line.append(i == 0 ? "+" : ",").append(obligations.path(i).path("id").asString());
                }
            }
            System.out.println(line);
        }

        var revision = Long.parseLong(env.optional("NEXID_AUTHZ_REBAC_REVISION", "0"));
        var edit = post(issuer + "/access/v1/evaluation", check.get(), Map.of(
            "subject", Map.of("type", "user", "id", users.get("alice")), "action", Map.of("name", "edit"),
            "resource", Map.of("type", "document", "id", "q3-forecast"),
            "options", Map.of("consistency", Map.of("mode", "at_least_as_fresh", "atLeastRevision", revision))));
        System.out.println("\nalice edit document q3-forecast (at least as fresh as revision " + revision + "): " + (edit.path("decision").asBoolean() ? "✔" : "✘"));

        var lookup = post(issuer + "/v1/rebac/lookup-resources", read.get(), Map.of(
            "resourceType", "document", "permission", "view", "subject", "user:" + users.get("bob")));
        System.out.println("\nReBAC lookup-resources — documents bob can view: " + lookup);

        var explain = post(issuer + "/v1/decision/explain", read.get(), Map.of(
            "subject", Map.of("type", "user", "id", users.get("alice")), "action", Map.of("name", "approve"), "resource", orders.get(1).resource()));
        System.out.println("\nExplain — why may alice not approve o-1002 (25 000)?\n" + Http.pretty(explain));
    }

    /** Fails closed: an error answer is shown and treated as a deny. */
    private static JsonNode post(String url, String token, Object body) throws Exception {
        var response = Http.json("POST", url, token, body);
        if (!response.ok()) {
            System.out.println("  " + url + " → " + response.status() + " " + response.body());
            return Http.JSON.createObjectNode().put("decision", false);
        }
        return response.json();
    }

    private AuthzExample() {}
}
