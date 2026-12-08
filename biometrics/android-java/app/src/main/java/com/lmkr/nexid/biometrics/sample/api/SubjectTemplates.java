package com.lmkr.nexid.biometrics.sample.api;

import java.util.List;

/** Every template of a subject across the deployed modalities. */
public final class SubjectTemplates {
    public String subjectId;
    public List<TemplateSummary> templates;
    public List<String> unavailableModalities;
}
