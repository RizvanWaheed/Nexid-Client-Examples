package com.lmkr.nexid.biometrics;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

/** decision: Match, NoMatch or Rejected (see reasonCode). */
@JsonIgnoreProperties(ignoreUnknown = true)
public record VerificationResult(String decision, String modality, Double score, double threshold, double quality,
                                 Double liveness, String reasonCode, String reason) {

    public boolean isMatch() {
        return "Match".equals(decision);
    }
}
