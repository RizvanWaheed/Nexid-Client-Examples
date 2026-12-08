package com.lmkr.nexid.biometrics.sample.api;

import com.google.gson.Gson;
import com.google.gson.reflect.TypeToken;
import java.io.IOException;
import java.lang.reflect.Type;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import okhttp3.HttpUrl;
import okhttp3.MediaType;
import okhttp3.MultipartBody;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.RequestBody;
import okhttp3.Response;
import okhttp3.ResponseBody;

/** Nexid Biometrics gateway client. Every call runs off the main thread and returns a CompletableFuture. */
public final class NexidBiometricsClient {
    private static final MediaType JSON = MediaType.get("application/json");

    private final HttpUrl base;
    private final AccessTokenProvider tokens;
    private final OkHttpClient http;
    private final Gson gson = new Gson();
    private final ExecutorService executor = Executors.newFixedThreadPool(4);

    public NexidBiometricsClient(String baseUrl, AccessTokenProvider tokens) {
        this.base = HttpUrl.get(baseUrl.endsWith("/") ? baseUrl : baseUrl + "/");
        this.tokens = tokens;
        this.http = new OkHttpClient.Builder().callTimeout(60, TimeUnit.SECONDS).readTimeout(60, TimeUnit.SECONDS).build();
    }

    // ------------------------------------------------------------ subjects
    public CompletableFuture<Subject> createSubject(String externalId, String displayName) {
        // Map.of / List.copyOf need API 30; minSdk is 26.
        Map<String, String> fields = new HashMap<>();
        fields.put("externalId", externalId);
        fields.put("displayName", displayName);
        String body = gson.toJson(fields);
        return async(() -> execute(request("v1/biometrics/subjects").post(RequestBody.create(body, JSON)), Subject.class));
    }

    public CompletableFuture<Subject> getSubject(String id) {
        return async(() -> execute(request("v1/biometrics/subjects/" + id).get(), Subject.class));
    }

    public CompletableFuture<Subject> findSubject(String externalId) {
        HttpUrl url = base.newBuilder().addPathSegments("v1/biometrics/subjects/lookup").addQueryParameter("externalId", externalId).build();
        return async(() -> execute(authorized(new Request.Builder().url(url)).get(), Subject.class));
    }

    /**
     * Pages through the organisation's subjects, newest first. search is the exact external id or the start of the display
     * name; null arguments (and take <= 0) are not sent.
     */
    public CompletableFuture<SubjectPage> listSubjects(String search, String externalId, Boolean linkedToUser, int skip, int take) {
        HttpUrl.Builder url = base.newBuilder().addPathSegments("v1/biometrics/subjects");
        if (search != null && !search.trim().isEmpty()) url.addQueryParameter("search", search);
        if (externalId != null && !externalId.trim().isEmpty()) url.addQueryParameter("externalId", externalId);
        if (linkedToUser != null) url.addQueryParameter("linkedToUser", linkedToUser.toString());
        if (skip > 0) url.addQueryParameter("skip", Integer.toString(skip));
        if (take > 0) url.addQueryParameter("take", Integer.toString(take));
        HttpUrl built = url.build();
        return async(() -> execute(authorized(new Request.Builder().url(built)).get(), SubjectPage.class));
    }

    /** Renames, suspends or reactivates a subject; null arguments are left unchanged (scope biometrics.admin). */
    public CompletableFuture<Subject> updateSubject(String id, String displayName, String status) {
        Map<String, String> fields = new HashMap<>();
        if (displayName != null) fields.put("displayName", displayName);
        if (status != null) fields.put("status", status);
        String body = gson.toJson(fields);
        return async(() -> execute(request("v1/biometrics/subjects/" + id).patch(RequestBody.create(body, JSON)), Subject.class));
    }

    /** status: Active | Suspended (scope biometrics.admin). */
    public CompletableFuture<Subject> setSubjectStatus(String id, String status) {
        Map<String, String> fields = new HashMap<>();
        fields.put("status", status);
        String body = gson.toJson(fields);
        return async(() -> execute(request("v1/biometrics/subjects/" + id + "/status").patch(RequestBody.create(body, JSON)), Subject.class));
    }

    /** 202: every deployed modality erases the subject's templates asynchronously. */
    public CompletableFuture<Void> deleteSubject(String id) {
        return async(() -> execute(request("v1/biometrics/subjects/" + id).delete(), Void.class));
    }

    // ------------------------------------------------------------ gateway aggregation
    public CompletableFuture<List<Capabilities>> modalities() {
        Type type = new TypeToken<List<Capabilities>>() { }.getType();
        return async(() -> execute(request("v1/biometrics/modalities").get(), type));
    }

    public CompletableFuture<SubjectTemplates> subjectTemplates(String subjectId) {
        return async(() -> execute(request("v1/biometrics/subjects/" + subjectId + "/templates").get(), SubjectTemplates.class));
    }

    // ------------------------------------------------------------ one modality
    public CompletableFuture<Capabilities> capabilities(String modality) {
        return async(() -> execute(request("v1/biometrics/" + modality + "/capabilities").get(), Capabilities.class));
    }

    /** externalId registers the subject implicitly in Standalone deployments (may be null). */
    public CompletableFuture<EnrollmentResult> enroll(String modality, String subjectId, Capture capture, String externalId) {
        return async(() -> execute(request("v1/biometrics/" + modality + "/subjects/" + subjectId + "/enrollments")
                .post(multipart(capture, "externalId", externalId)), EnrollmentResult.class));
    }

    /** 1:1. NoMatch and Rejected are results, not exceptions. */
    public CompletableFuture<VerificationResult> verify(String modality, String subjectId, Capture capture) {
        return async(() -> execute(request("v1/biometrics/" + modality + "/subjects/" + subjectId + "/verifications")
                .post(multipart(capture, null, null)), VerificationResult.class));
    }

    public CompletableFuture<IdentificationResult> identify(String modality, Capture capture, int maxCandidates) {
        return async(() -> execute(request("v1/biometrics/" + modality + "/identifications")
                .post(multipart(capture, "maxCandidates", maxCandidates > 0 ? Integer.toString(maxCandidates) : null)), IdentificationResult.class));
    }

    public CompletableFuture<List<TemplateSummary>> templates(String modality, String subjectId) {
        Type type = new TypeToken<List<TemplateSummary>>() { }.getType();
        return async(() -> execute(request("v1/biometrics/" + modality + "/subjects/" + subjectId + "/templates").get(), type));
    }

    public CompletableFuture<Void> deleteTemplate(String modality, String subjectId, String templateId) {
        return async(() -> execute(request("v1/biometrics/" + modality + "/subjects/" + subjectId + "/templates/" + templateId).delete(), Void.class));
    }

    /** Erases every template of the subject in this modality only (the subject itself stays). */
    public CompletableFuture<Void> eraseSubject(String modality, String subjectId) {
        return async(() -> execute(request("v1/biometrics/" + modality + "/subjects/" + subjectId).delete(), Void.class));
    }

    public void shutdown() {
        executor.shutdown();
    }

    // ------------------------------------------------------------ transport
    private interface Call<T> {
        T run() throws Exception;
    }

    private <T> CompletableFuture<T> async(Call<T> call) {
        return CompletableFuture.supplyAsync(() -> {
            try {
                return call.run();
            } catch (RuntimeException e) {
                throw e;
            } catch (Exception e) {
                throw new IllegalStateException(e.getMessage(), e);
            }
        }, executor);
    }

    private Request.Builder request(String path) throws Exception {
        return authorized(new Request.Builder().url(base.resolve(path)));
    }

    private Request.Builder authorized(Request.Builder builder) throws Exception {
        return builder.header("Authorization", "Bearer " + tokens.accessToken()).header("Accept", "application/json");
    }

    private static RequestBody multipart(Capture capture, String extraName, String extraValue) {
        MultipartBody.Builder form = new MultipartBody.Builder().setType(MultipartBody.FORM);
        if (capture.position != null) form.addFormDataPart("position", capture.position);
        if (capture.source != null) form.addFormDataPart("source", capture.source);
        if (extraName != null && extraValue != null) form.addFormDataPart(extraName, extraValue);
        for (int i = 0; i < capture.jpegFrames.size(); i++) {
            form.addFormDataPart("images", "frame-" + i + ".jpg", RequestBody.create(capture.jpegFrames.get(i), MediaType.get("image/jpeg")));
        }
        return form.build();
    }

    private <T> T execute(Request.Builder builder, Type type) throws IOException {
        try (Response response = http.newCall(builder.build()).execute()) {
            ResponseBody body = response.body();
            String text = body == null ? "" : body.string();
            if (!response.isSuccessful()) {
                ProblemDetails p = null;
                try {
                    p = gson.fromJson(text, ProblemDetails.class);
                } catch (RuntimeException ignored) {
                    // not problem+json
                }
                int status = response.code();
                throw new NexidApiException(status, p != null && p.code != null ? p.code : "http." + status,
                        p != null && p.title != null ? p.title : response.message(),
                        p != null && p.detail != null ? p.detail : text.substring(0, Math.min(500, text.length())),
                        p != null ? p.traceId : null);
            }
            return text.isEmpty() ? null : gson.fromJson(text, type);
        }
    }
}
