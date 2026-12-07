package com.nexid.examples.cli;

import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import tools.jackson.databind.JsonNode;

/** SCIM 2.0 provisioning (joiner → mover → leaver) against {issuer}/scim/v2/{tenant} with the bearer token nxscim_…. */
final class ScimExample {
    private static final String USER = "urn:ietf:params:scim:schemas:core:2.0:User";
    private static final String ENTERPRISE = "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User";
    private static final String GROUP = "urn:ietf:params:scim:schemas:core:2.0:Group";
    private static final String PATCH = "urn:ietf:params:scim:api:messages:2.0:PatchOp";

    static void run(Env env, String[] args) throws Exception {
        var base = env.required("NEXID_SCIM_URL").replaceAll("/$", "");
        var token = env.required("NEXID_SCIM_TOKEN");
        var keep = List.of(args).contains("--keep");
        var userName = "scim.java." + UUID.randomUUID().toString().substring(0, 8) + "@acme.test";

        var config = scim(base, token, "GET", "ServiceProviderConfig", null);
        System.out.println("ServiceProviderConfig: patch=" + config.path("patch").path("supported").asBoolean()
            + ", filter=" + config.path("filter").path("supported").asBoolean() + " (max " + config.path("filter").path("maxResults").asInt() + ")");

        var created = scim(base, token, "POST", "Users", Map.of(
            "schemas", List.of(USER, ENTERPRISE), "userName", userName, "externalId", "HR-" + (System.currentTimeMillis() % 100000),
            "active", true, "displayName", "Jana Java", "name", Map.of("givenName", "Jana", "familyName", "Java"),
            "emails", List.of(Map.of("value", userName, "type", "work", "primary", true)),
            ENTERPRISE, Map.of("department", "sales")));
        var id = created.path("id").asString();
        System.out.println("Created " + userName + " (id " + id + ")");

        var filter = URLEncoder.encode("userName eq \"" + userName + "\"", StandardCharsets.UTF_8);
        var found = scim(base, token, "GET", "Users?filter=" + filter + "&count=1", null);
        System.out.println("Filter userName eq → " + found.path("Resources").path(0).path("id").asString());

        scim(base, token, "PATCH", "Users/" + id, patch(Map.of("op", "replace", "path", ENTERPRISE + ":department", "value", "finance")));
        System.out.println("Mover: department → finance");

        var group = scim(base, token, "POST", "Groups", Map.of("schemas", List.of(GROUP),
            "displayName", "scim-java-" + UUID.randomUUID().toString().substring(0, 6), "members", List.of(Map.of("value", id))));
        var groupId = group.path("id").asString();
        System.out.println("Group " + group.path("displayName").asString() + " with the user as member");
        scim(base, token, "PATCH", "Groups/" + groupId, patch(Map.of("op", "remove", "path", "members[value eq \"" + id + "\"]")));

        scim(base, token, "PATCH", "Users/" + id, patch(Map.of("op", "replace", "value", Map.of("active", false))));
        System.out.println("Leaver: active=false (suspended; sessions and grants revoked)");

        if (!keep) {
            scim(base, token, "DELETE", "Groups/" + groupId, null);
            scim(base, token, "DELETE", "Users/" + id, null);
            System.out.println("Deleted the group and deprovisioned the user");
        }
    }

    private static Map<String, Object> patch(Map<String, Object> operation) {
        return Map.of("schemas", List.of(PATCH), "Operations", List.of(operation));
    }

    private static JsonNode scim(String base, String token, String method, String path, Object body) throws Exception {
        var response = Http.send(method, base + "/" + path, token, body == null ? null : "application/scim+json",
            body == null ? null : Http.JSON.writeValueAsString(body));
        if (!response.ok()) {
            var error = response.body() == null || response.body().isBlank() ? null : response.json();
            var detail = error == null ? "" : (error.path("scimType").asString() + " " + error.path("detail").asString()).strip();
            throw new IllegalStateException(method + " " + path + " → " + response.status() + ": " + (detail.isEmpty() ? response.body() : detail));
        }
        return response.json();
    }

    private ScimExample() {}
}
