package com.lmkr.nexid.biometrics;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.util.List;

@JsonIgnoreProperties(ignoreUnknown = true)
public record Capabilities(
        String modality, String category, String slug, boolean enabled, boolean available, String algorithm,
        Double threshold, int minFrames, int maxFrames, boolean livenessAvailable, boolean livenessRequiredForEnrollment,
        boolean livenessRequiredForMatching, boolean requiresPosition, List<String> allowedPositions,
        double minQuality, int minWidth, int minHeight) {
}
