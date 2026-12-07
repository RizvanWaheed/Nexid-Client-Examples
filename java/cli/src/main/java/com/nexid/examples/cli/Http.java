package com.nexid.examples.cli;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.Map;
import java.util.stream.Collectors;

import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** java.net.http with JSON (Jackson 3) and form helpers. */
public final class Http {
    public static final JsonMapper JSON = JsonMapper.builder().build();
    private static final HttpClient CLIENT = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();

    public record Response(int status, String body) {
        public JsonNode json() { return body == null || body.isBlank() ? JSON.createObjectNode() : JSON.readTree(body); }
        public boolean ok() { return status >= 200 && status < 300; }
    }

    public static Response send(String method, String url, String bearer, String contentType, String body) throws IOException, InterruptedException {
        var builder = HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(10)).header("Accept", "application/json, application/scim+json, */*");
        if (bearer != null) builder.header("Authorization", "Bearer " + bearer);
        if (contentType != null) builder.header("Content-Type", contentType);
        builder.method(method, body == null ? HttpRequest.BodyPublishers.noBody() : HttpRequest.BodyPublishers.ofString(body));
        var response = CLIENT.send(builder.build(), HttpResponse.BodyHandlers.ofString());
        return new Response(response.statusCode(), response.body());
    }

    public static Response json(String method, String url, String bearer, Object body) throws IOException, InterruptedException {
        return send(method, url, bearer, body == null ? null : "application/json", body == null ? null : JSON.writeValueAsString(body));
    }

    /** POST application/x-www-form-urlencoded, with HTTP Basic client authentication when an id is given (RFC 6749 §2.3.1). */
    public static Response form(String url, String clientId, String clientSecret, Map<String, String> fields) throws IOException, InterruptedException {
        var body = fields.entrySet().stream().map(e -> enc(e.getKey()) + "=" + enc(e.getValue())).collect(Collectors.joining("&"));
        var builder = HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(10))
            .header("Content-Type", "application/x-www-form-urlencoded").header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(body));
        if (clientSecret != null) {
            var basic = Base64.getEncoder().encodeToString((enc(clientId) + ":" + enc(clientSecret)).getBytes(StandardCharsets.UTF_8));
            builder.header("Authorization", "Basic " + basic);
        }
        var response = CLIENT.send(builder.build(), HttpResponse.BodyHandlers.ofString());
        return new Response(response.statusCode(), response.body());
    }

    public static String pretty(JsonNode node) { return JSON.writerWithDefaultPrettyPrinter().writeValueAsString(node); }

    private static String enc(String value) { return URLEncoder.encode(value, StandardCharsets.UTF_8); }

    private Http() {}
}
