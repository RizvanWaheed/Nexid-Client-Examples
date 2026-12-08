package com.lmkr.nexid.biometrics;

import com.fasterxml.jackson.core.type.TypeReference;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/** API of one modality service. */
public final class ModalityClient {
    private final NexidBiometricsClient client;
    private final String prefix;

    ModalityClient(NexidBiometricsClient client, String prefix) {
        this.client = client;
        this.prefix = prefix;
    }

    public Capabilities capabilities() {
        return client.sendJson("GET", prefix + "/capabilities", null, new TypeReference<Capabilities>() { });
    }

    /** @param externalId registers the subject implicitly in Standalone deployments; may be null */
    public EnrollmentResult enroll(UUID subjectId, Capture capture, String externalId) {
        Map<String, String> fields = new HashMap<>();
        if (externalId != null) {
            fields.put("externalId", externalId);
        }
        return client.sendMultipart(prefix + "/subjects/" + subjectId + "/enrollments", capture, fields, new TypeReference<EnrollmentResult>() { });
    }

    /** 1:1. NoMatch and Rejected are results, not exceptions. */
    public VerificationResult verify(UUID subjectId, Capture capture) {
        return client.sendMultipart(prefix + "/subjects/" + subjectId + "/verifications", capture, Map.of(), new TypeReference<VerificationResult>() { });
    }

    /** 1:N. maxCandidates <= 0 uses the server default. */
    public IdentificationResult identify(Capture capture, int maxCandidates) {
        Map<String, String> fields = maxCandidates > 0 ? Map.of("maxCandidates", Integer.toString(maxCandidates)) : Map.of();
        return client.sendMultipart(prefix + "/identifications", capture, fields, new TypeReference<IdentificationResult>() { });
    }

    public List<TemplateSummary> templates(UUID subjectId) {
        return client.sendJson("GET", prefix + "/subjects/" + subjectId + "/templates", null, new TypeReference<List<TemplateSummary>>() { });
    }

    public void deleteTemplate(UUID subjectId, UUID templateId) {
        client.sendJson("DELETE", prefix + "/subjects/" + subjectId + "/templates/" + templateId, null, null);
    }

    public void eraseSubject(UUID subjectId) {
        client.sendJson("DELETE", prefix + "/subjects/" + subjectId, null, null);
    }
}
