package com.nexid.examples.api;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Component;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.web.client.RestClient;
import org.springframework.web.util.UriUtils;

/**
 * Nexid Authorization from Java: AuthZEN decisions (POST /access/v1/evaluation) and entitlements (token claims when the
 * tenant delivers them by token, otherwise GET /v1/decision/entitlements/{subject}), with this API's own client-credentials
 * token (scope authz.check). Fails closed: any error is a deny / an empty set.
 */
@Component
public class AuthzClient {

    private static final Logger log = LoggerFactory.getLogger(AuthzClient.class);
    private static final ParameterizedTypeReference<Map<String, Object>> MAP = new ParameterizedTypeReference<>() {};

    private final RestClient http;
    private final String clientId;
    private final String clientSecret;
    private volatile String token;
    private volatile Instant renewAt = Instant.EPOCH;

    public AuthzClient(@Value("${nexid.issuer}") String issuer, @Value("${nexid.authz.client-id}") String clientId,
                       @Value("${nexid.authz.client-secret}") String clientSecret) {
        var timeouts = new SimpleClientHttpRequestFactory();
        timeouts.setConnectTimeout(Duration.ofSeconds(2));
        timeouts.setReadTimeout(Duration.ofSeconds(2));
        this.http = RestClient.builder().baseUrl(issuer.replaceAll("/$", "")).requestFactory(timeouts).build();
        this.clientId = clientId;
        this.clientSecret = clientSecret;
    }

    public record Decision(boolean decision, Map<String, Object> context) {
        @SuppressWarnings("unchecked")
        public List<Map<String, Object>> obligations() {
            return context != null && context.get("obligations") instanceof List<?> list ? (List<Map<String, Object>>) list : List.of();
        }
        public Object id() { return context == null ? null : context.get("id"); }
    }

    public record Entitlements(String source, List<String> roles, List<String> groups, List<String> permissions,
                               List<String> deniedPermissions, Map<String, Object> attributes) {
        static Entitlements none() { return new Entitlements("unavailable", List.of(), List.of(), List.of(), List.of(), Map.of()); }

        /** "order:read" at scope "/", granted by a role or group grant and not denied by a group grant. */
        public boolean hasPermission(String permission, String scope) {
            return permissions.stream().anyMatch(p -> matches(p, permission, scope))
                && deniedPermissions.stream().noneMatch(p -> matches(p, permission, scope));
        }

        private static boolean matches(String granted, String permission, String scope) {
            var at = granted.indexOf('@');
            var pattern = at < 0 ? granted : granted.substring(0, at);
            var grantScope = at < 0 ? "/" : granted.substring(at + 1);
            var g = pattern.split(":", 2);
            var w = permission.split(":", 2);
            if (g.length != 2 || w.length != 2) return false;
            var covers = grantScope.equals("/") || scope.equals(grantScope) || scope.startsWith(grantScope.replaceAll("/$", "") + "/");
            return (g[0].equals("*") || g[0].equals(w[0])) && (g[1].equals("*") || g[1].equals(w[1])) && covers;
        }
    }

    /** user:{sub} for user tokens, client:{client_id} for client-credentials tokens. */
    public static Map<String, Object> subject(Jwt jwt) {
        var client = jwt.hasClaim("client_id") ? jwt.getClaimAsString("client_id") : jwt.getClaimAsString("azp");
        var isUser = jwt.getSubject() != null && !jwt.getSubject().equals(client);
        var subject = new LinkedHashMap<String, Object>();
        subject.put("type", isUser ? "user" : "client");
        subject.put("id", isUser ? jwt.getSubject() : client);
        return subject;
    }

    public Decision evaluate(Jwt caller, String action, Map<String, Object> resource, Map<String, Object> context) {
        var body = new LinkedHashMap<String, Object>();
        body.put("subject", subject(caller));
        body.put("action", Map.of("name", action));
        body.put("resource", resource);
        if (context != null) body.put("context", context);
        try {
            var result = http.post().uri("/access/v1/evaluation").headers(h -> h.setBearerAuth(token()))
                .contentType(MediaType.APPLICATION_JSON).body(body).retrieve().body(MAP);
            if (result == null) return new Decision(false, Map.of("error", "empty response"));
            @SuppressWarnings("unchecked")
            var ctx = result.get("context") instanceof Map<?, ?> m ? (Map<String, Object>) m : Map.<String, Object>of();
            return new Decision(Boolean.TRUE.equals(result.get("decision")), ctx);
        } catch (Exception e) {
            log.warn("Decision failed (deny): {}", e.getMessage());
            return new Decision(false, Map.of("error", "decision point unavailable"));
        }
    }

    /** One AuthZEN item of a batch: an action on a resource. */
    public record Item(String action, Map<String, Object> resource) {}

    /** AuthZEN batch (POST /access/v1/evaluations): one decision per item, in order; any failure denies every item. */
    public List<Decision> evaluateMany(Jwt caller, List<Item> items, Map<String, Object> context) {
        var body = new LinkedHashMap<String, Object>();
        body.put("subject", subject(caller));
        if (context != null) body.put("context", context);
        body.put("evaluations", items.stream().map(i -> Map.of("action", Map.of("name", i.action()), "resource", i.resource())).toList());
        var decisions = new ArrayList<Decision>();
        try {
            var result = http.post().uri("/access/v1/evaluations").headers(h -> h.setBearerAuth(token()))
                .contentType(MediaType.APPLICATION_JSON).body(body).retrieve().body(MAP);
            var evaluations = result != null && result.get("evaluations") instanceof List<?> list ? list : List.of();
            for (var i = 0; i < items.size(); i++) {
                if (i < evaluations.size() && evaluations.get(i) instanceof Map<?, ?> e) {
                    @SuppressWarnings("unchecked")
                    var ctx = e.get("context") instanceof Map<?, ?> m ? (Map<String, Object>) m : Map.<String, Object>of();
                    decisions.add(new Decision(Boolean.TRUE.equals(e.get("decision")), ctx));
                } else {
                    decisions.add(new Decision(false, Map.of("error", "missing evaluation")));
                }
            }
            return decisions;
        } catch (Exception e) {
            log.warn("Batch decision failed (deny): {}", e.getMessage());
            return items.stream().map(i -> new Decision(false, Map.of("error", "decision point unavailable"))).toList();
        }
    }

    public Entitlements entitlements(Jwt caller) {
        if ("token".equals(caller.getClaimAsString("authz_mode"))) {
            @SuppressWarnings("unchecked")
            var attributes = caller.getClaim("authz_attributes") instanceof Map<?, ?> m ? (Map<String, Object>) m : Map.<String, Object>of();
            return new Entitlements("token", list(caller.getClaim("authz_roles")), list(caller.getClaim("authz_groups")),
                list(caller.getClaim("authz_permissions")), list(caller.getClaim("authz_denied")), attributes);
        }
        var s = subject(caller);
        var key = UriUtils.encodePathSegment(s.get("type") + ":" + s.get("id"), StandardCharsets.UTF_8);
        try {
            var e = http.get().uri("/v1/decision/entitlements/" + key).headers(h -> h.setBearerAuth(token())).retrieve().body(MAP);
            if (e == null) return Entitlements.none();
            @SuppressWarnings("unchecked")
            var attributes = e.get("attributes") instanceof Map<?, ?> m ? (Map<String, Object>) m : Map.<String, Object>of();
            return new Entitlements("api", list(e.get("roles")), list(e.get("groups")), list(e.get("permissions")), list(e.get("deniedPermissions")), attributes);
        } catch (Exception ex) {
            log.warn("Entitlements unavailable (empty set): {}", ex.getMessage());
            return Entitlements.none();
        }
    }

    private static List<String> list(Object value) {
        if (value == null) return List.of();
        if (value instanceof Collection<?> c) return c.stream().map(String::valueOf).toList();
        var text = String.valueOf(value);
        if (text.startsWith("[")) { // one JSON-array claim
            var items = new ArrayList<String>();
            for (var part : text.substring(1, text.length() - 1).split(",")) {
                var item = part.trim().replaceAll("^\"|\"$", "");
                if (!item.isEmpty()) items.add(item);
            }
            return items;
        }
        return List.of(text);
    }

    /** Client-credentials token reused until a minute before it expires. */
    private String token() {
        if (token != null && Instant.now().isBefore(renewAt)) return token;
        synchronized (this) {
            if (token != null && Instant.now().isBefore(renewAt)) return token;
            var form = new LinkedMultiValueMap<String, String>();
            form.add("grant_type", "client_credentials");
            form.add("scope", "authz.check");
            var response = http.post().uri("/connect/token")
                .headers(h -> h.setBasicAuth(UriUtils.encode(clientId, StandardCharsets.UTF_8), UriUtils.encode(clientSecret, StandardCharsets.UTF_8)))
                .contentType(MediaType.APPLICATION_FORM_URLENCODED).body(form).retrieve().body(MAP);
            if (response == null || !(response.get("access_token") instanceof String value)) throw new IllegalStateException("No access token");
            var lifetime = response.get("expires_in") instanceof Number n ? n.longValue() : 900L;
            token = value;
            renewAt = Instant.now().plusSeconds(Math.max(lifetime - 60, lifetime / 2));
            return value;
        }
    }
}
