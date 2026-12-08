package com.lmkr.nexid.biometrics;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/** Client for the Nexid Biometrics gateway. Thread-safe; create one and reuse it. */
public final class NexidBiometricsClient {
    private final String baseUrl;
    private final TokenProvider tokens;
    private final HttpClient http;
    private final Duration timeout;
    final ObjectMapper json = new ObjectMapper()
            .registerModule(new JavaTimeModule())
            .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false);

    public NexidBiometricsClient(String baseUrl, TokenProvider tokens) {
        this(baseUrl, tokens, HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(10)).build(), Duration.ofSeconds(60));
    }

    public NexidBiometricsClient(String baseUrl, TokenProvider tokens, HttpClient http, Duration timeout) {
        this.baseUrl = baseUrl.replaceAll("/+$", "");
        this.tokens = tokens;
        this.http = http;
        this.timeout = timeout;
    }

    // ------------------------------------------------------------ subjects
    public Subject createSubject(String externalId, String displayName) {
        Map<String, String> body = new HashMap<>();
        body.put("externalId", externalId);
        body.put("displayName", displayName);
        return sendJson("POST", "/v1/biometrics/subjects", body, new TypeReference<Subject>() { });
    }

    public Subject getSubject(UUID id) {
        return sendJson("GET", "/v1/biometrics/subjects/" + id, null, new TypeReference<Subject>() { });
    }

    public Subject findSubject(String externalId) {
        return sendJson("GET", "/v1/biometrics/subjects/lookup?externalId=" + URLEncoder.encode(externalId, StandardCharsets.UTF_8), null,
                new TypeReference<Subject>() { });
    }

    /** status: Active or Suspended (scope biometrics.admin). */
    /** Pages through the organisation's subjects, newest first. */
    public SubjectPage listSubjects(SubjectQuery query) {
        var q = new StringBuilder();
        java.util.function.BiConsumer<String, Object> add = (k, v) -> {
            if (v == null) return;
            q.append(q.isEmpty() ? '?' : '&').append(k).append('=').append(URLEncoder.encode(String.valueOf(v), StandardCharsets.UTF_8));
        };
        add.accept("search", query.search() == null || query.search().isBlank() ? null : query.search());
        add.accept("externalId", query.externalId() == null || query.externalId().isBlank() ? null : query.externalId());
        add.accept("linkedToUser", query.linkedToUser());
        add.accept("skip", query.skip() > 0 ? query.skip() : null);
        add.accept("take", query.take() > 0 ? query.take() : null);
        return sendJson("GET", "/v1/biometrics/subjects" + q, null, new TypeReference<SubjectPage>() { });
    }

    /** Renames, suspends or reactivates a subject; null arguments are left unchanged (scope biometrics.admin). */
    public Subject updateSubject(UUID id, String displayName, String status) {
        var body = new HashMap<String, String>();
        if (displayName != null) body.put("displayName", displayName);
        if (status != null) body.put("status", status);
        return sendJson("PATCH", "/v1/biometrics/subjects/" + id, body, new TypeReference<Subject>() { });
    }

    public Subject setSubjectStatus(UUID id, String status) {
        return sendJson("PATCH", "/v1/biometrics/subjects/" + id + "/status", Map.of("status", status), new TypeReference<Subject>() { });
    }

    /** 202: every deployed modality erases the subject's templates asynchronously. */
    public void deleteSubject(UUID id) {
        sendJson("DELETE", "/v1/biometrics/subjects/" + id, null, null);
    }

    // ------------------------------------------------------------ gateway aggregation
    public List<Capabilities> modalities() {
        return sendJson("GET", "/v1/biometrics/modalities", null, new TypeReference<List<Capabilities>>() { });
    }

    public SubjectTemplates subjectTemplates(UUID subjectId) {
        return sendJson("GET", "/v1/biometrics/subjects/" + subjectId + "/templates", null, new TypeReference<SubjectTemplates>() { });
    }

    /** One modality service, e.g. {@code client.modality(Modality.IRIS)}. */
    public ModalityClient modality(String slug) {
        return new ModalityClient(this, "/v1/biometrics/" + slug);
    }

    // ------------------------------------------------------------ transport
    <T> T sendJson(String method, String path, Object body, TypeReference<T> type) {
        try {
            HttpRequest.BodyPublisher publisher = body == null
                    ? HttpRequest.BodyPublishers.noBody()
                    : HttpRequest.BodyPublishers.ofByteArray(json.writeValueAsBytes(body));
            return send(method, path, publisher, body == null ? null : "application/json", type);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    <T> T sendMultipart(String path, Capture capture, Map<String, String> fields, TypeReference<T> type) {
        MultipartBody body = MultipartBody.of(capture, fields);
        return send("POST", path, HttpRequest.BodyPublishers.ofByteArray(body.bytes()), body.contentType(), type);
    }

    private <T> T send(String method, String path, HttpRequest.BodyPublisher body, String contentType, TypeReference<T> type) {
        HttpRequest.Builder request = HttpRequest.newBuilder(URI.create(baseUrl + path))
                .timeout(timeout)
                .header("Accept", "application/json")
                .method(method, body);
        if (contentType != null) {
            request.header("Content-Type", contentType);
        }
        if (tokens != null) {
            request.header("Authorization", "Bearer " + tokens.token());
        }
        try {
            HttpResponse<byte[]> response = http.send(request.build(), HttpResponse.BodyHandlers.ofByteArray());
            byte[] data = response.body();
            if (response.statusCode() >= 400) {
                throw problem(response, data);
            }
            return type == null || data.length == 0 ? null : json.readValue(data, type);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Request interrupted", e);
        }
    }

    private NexidApiException problem(HttpResponse<byte[]> response, byte[] data) {
        JsonNode p;
        try {
            p = json.readTree(data);
        } catch (IOException e) {
            p = json.createObjectNode();
        }
        int status = response.statusCode();
        Long retry = response.headers().firstValue("Retry-After").filter(v -> v.matches("\\d+")).map(Long::valueOf).orElse(null);
        return new NexidApiException(status, text(p, "code", "http." + status), text(p, "title", ""),
                text(p, "detail", text(p, "title", new String(data, StandardCharsets.UTF_8))), text(p, "traceId", null), retry);
    }

    private static String text(JsonNode node, String field, String fallback) {
        JsonNode v = node == null ? null : node.get(field);
        return v == null || v.isNull() ? fallback : v.asText();
    }
}
