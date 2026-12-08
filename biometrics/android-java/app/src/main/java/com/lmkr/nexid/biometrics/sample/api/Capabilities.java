package com.lmkr.nexid.biometrics.sample.api;

import java.util.List;

/** What one modality service accepts (GET /v1/biometrics/{modality}/capabilities). */
public final class Capabilities {
    public String modality;
    public String category;
    public String slug;
    public boolean enabled;
    public boolean available;
    public String algorithm;
    public Double threshold;
    public int minFrames;
    public int maxFrames;
    public boolean livenessAvailable;
    public boolean livenessRequiredForEnrollment;
    public boolean livenessRequiredForMatching;
    public boolean requiresPosition;
    public List<String> allowedPositions;
    public double minQuality;
    public int minWidth;
    public int minHeight;
}
