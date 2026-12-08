package com.lmkr.nexid.biometrics.sample.api;

import java.util.List;

public final class IdentificationResult {
    public String decision;
    public String modality;
    public double threshold;
    public double quality;
    public Double liveness;
    public List<Candidate> candidates;
    public int gallerySize;
    public String reasonCode;
    public String reason;
}
