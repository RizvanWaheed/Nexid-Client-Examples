package com.lmkr.nexid.biometrics;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.util.UUID;

@JsonIgnoreProperties(ignoreUnknown = true)
public record Candidate(UUID subjectId, String externalId, UUID userId, double score, String position) {
}
