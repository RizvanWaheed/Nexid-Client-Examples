package com.lmkr.nexid.biometrics;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.util.List;
import java.util.UUID;

@JsonIgnoreProperties(ignoreUnknown = true)
public record SubjectTemplates(UUID subjectId, List<TemplateSummary> templates, List<String> unavailableModalities) {
}
