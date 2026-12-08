package com.lmkr.nexid.biometrics;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.time.OffsetDateTime;
import java.util.UUID;

@JsonIgnoreProperties(ignoreUnknown = true)
public record TemplateSummary(UUID id, UUID subjectId, String modality, String position, String source, String algorithm,
                              double qualityScore, OffsetDateTime createdAt) {
}
