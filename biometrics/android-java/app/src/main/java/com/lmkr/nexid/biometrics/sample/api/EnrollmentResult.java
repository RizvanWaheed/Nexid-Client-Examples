package com.lmkr.nexid.biometrics.sample.api;

import java.util.List;

public final class EnrollmentResult {
    public String templateId;
    public String modality;
    public String position;
    public String algorithm;
    public double quality;
    public Double liveness;
    public List<String> replacedTemplateIds;
}
