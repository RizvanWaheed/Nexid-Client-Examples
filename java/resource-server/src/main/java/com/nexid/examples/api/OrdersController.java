package com.nexid.examples.api;

import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * GET /orders (permission order:read) · GET /orders/{id} (AuthZEN read) · POST /orders/{id}/approve (RBAC role AND ABAC
 * limit) · GET /orders/{id}/export (obligation watermark) · GET /orders/{id}/actions (AuthZEN batch, for UIs) ·
 * GET /documents/{id} (ReBAC view) · GET /me.
 */
@RestController
public class OrdersController {

    private final OrderStore store;
    private final AuthzClient authz;

    public OrdersController(OrderStore store, AuthzClient authz) {
        this.store = store;
        this.authz = authz;
    }

    @GetMapping("/orders")
    public ResponseEntity<?> list(@AuthenticationPrincipal Jwt caller) {
        var entitlements = authz.entitlements(caller);
        if (!entitlements.hasPermission("order:read", "/"))
            return forbidden("Permission order:read required (entitlements from " + entitlements.source() + ").", null);
        Collection<OrderStore.Order> all = store.all();
        return ResponseEntity.ok(all);
    }

    @GetMapping("/orders/{id}")
    public ResponseEntity<?> get(@PathVariable String id, @AuthenticationPrincipal Jwt caller) {
        var decision = authz.evaluate(caller, "read", Map.of("type", "order", "id", id), null);
        if (!decision.decision()) return forbidden("Not allowed to read order " + id + ".", decision);
        return store.find(id).<ResponseEntity<?>>map(ResponseEntity::ok).orElseGet(() -> ResponseEntity.notFound().build());
    }

    @PostMapping("/orders/{id}/approve")
    public ResponseEntity<?> approve(@PathVariable String id, @AuthenticationPrincipal Jwt caller, HttpServletRequest request) {
        var order = store.find(id).orElse(null);
        if (order == null) return ResponseEntity.notFound().build();
        var decision = authz.evaluate(caller, "approve", resource(order), Map.of("ip", request.getRemoteAddr()));
        if (!decision.decision()) return forbidden("Not allowed to approve order " + id + ".", decision);
        return ResponseEntity.ok(store.approve(order));
    }

    /** Obligations come with a permit and must be honoured (watermark), or the request refused. */
    @GetMapping("/orders/{id}/export")
    public ResponseEntity<?> export(@PathVariable String id, @AuthenticationPrincipal Jwt caller, HttpServletRequest request) {
        var order = store.find(id).orElse(null);
        if (order == null) return ResponseEntity.notFound().build();
        var decision = authz.evaluate(caller, "export", resource(order), Map.of("ip", request.getRemoteAddr()));
        if (!decision.decision()) return forbidden("Not allowed to export order " + id + ".", decision);
        var csv = new StringBuilder();
        for (var obligation : decision.obligations()) {
            if (!"watermark".equals(obligation.get("id")))
                return ResponseEntity.internalServerError().body(ProblemDetail.forStatusAndDetail(HttpStatus.INTERNAL_SERVER_ERROR, "Unsupported obligation " + obligation.get("id")));
            var text = obligation.get("arguments") instanceof Map<?, ?> args && args.get("text") != null ? args.get("text") : "Confidential";
            csv.append("# ").append(text).append('\n');
        }
        csv.append("id,customer,department,amount,status\n")
           .append(String.join(",", order.id(), order.customer(), order.department(), String.valueOf(order.amount()), order.status())).append('\n');
        return ResponseEntity.ok().contentType(MediaType.parseMediaType("text/csv")).body(csv.toString());
    }

    /**
     * What the caller may do with one order, decided by Nexid in one AuthZEN batch. Public clients (mobile apps, SPAs)
     * cannot ask Nexid themselves (authz.check is for confidential clients), so they ask the API. Hints for the UI only:
     * every action is decided again when it is called.
     */
    @GetMapping("/orders/{id}/actions")
    public ResponseEntity<?> actions(@PathVariable String id, @AuthenticationPrincipal Jwt caller, HttpServletRequest request) {
        var order = store.find(id).orElse(null);
        if (order == null) return ResponseEntity.notFound().build();
        var names = List.of("read", "approve", "export");
        var decisions = authz.evaluateMany(caller, List.of(
            new AuthzClient.Item("read", Map.of("type", "order", "id", id)),
            new AuthzClient.Item("approve", resource(order)),
            new AuthzClient.Item("export", resource(order))), Map.of("ip", request.getRemoteAddr()));
        var actions = new java.util.ArrayList<Map<String, Object>>();
        for (var i = 0; i < names.size(); i++) {
            var d = decisions.get(i);
            var action = new LinkedHashMap<String, Object>();
            action.put("name", names.get(i));
            action.put("allowed", d.decision());
            action.put("decisionId", d.id());
            action.put("obligations", d.obligations().stream().map(o -> String.valueOf(o.get("id"))).toList());
            actions.add(action);
        }
        var body = new LinkedHashMap<String, Object>();
        body.put("order", id);
        body.put("actions", actions);
        return ResponseEntity.ok(body);
    }

    /** ReBAC through the decision point: the action is the schema permission ("view"). */
    @GetMapping("/documents/{id}")
    public ResponseEntity<?> document(@PathVariable String id, @AuthenticationPrincipal Jwt caller) {
        var decision = authz.evaluate(caller, "view", Map.of("type", "document", "id", id), null);
        if (!decision.decision()) return forbidden("Not allowed to view document " + id + ".", decision);
        return ResponseEntity.ok(Map.of("id", id, "title", "Document " + id));
    }

    @GetMapping("/me")
    public Map<String, Object> me(@AuthenticationPrincipal Jwt caller) {
        var me = new LinkedHashMap<String, Object>();
        me.put("subject", AuthzClient.subject(caller));
        me.put("client", caller.hasClaim("client_id") ? caller.getClaimAsString("client_id") : caller.getClaimAsString("azp"));
        me.put("scopes", caller.getClaimAsString("scope"));
        me.put("entitlements", authz.entitlements(caller));
        return me;
    }

    private static Map<String, Object> resource(OrderStore.Order order) {
        return Map.of("type", "order", "id", order.id(), "properties", order.properties());
    }

    private static ResponseEntity<ProblemDetail> forbidden(String title, AuthzClient.Decision decision) {
        var problem = ProblemDetail.forStatus(HttpStatus.FORBIDDEN);
        problem.setTitle(title);
        if (decision != null && decision.id() != null) problem.setProperty("decisionId", decision.id());
        return ResponseEntity.status(HttpStatus.FORBIDDEN).body(problem);
    }
}
