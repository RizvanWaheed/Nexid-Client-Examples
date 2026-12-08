package com.lmkr.nexid.biometrics;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.util.List;
import java.util.UUID;

@JsonIgnoreProperties(ignoreUnknown = true)
public record EnrollmentResult(UUID templateId, String modality, String position, String algorithm, double quality,
                               Double liveness, List<UUID> replacedTemplateIds) {
}
