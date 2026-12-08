package com.lmkr.nexid.biometrics.sample.api;

/** decision: Match, NoMatch or Rejected (see reasonCode). */
public final class VerificationResult {
    public String decision;
    public String modality;
    public Double score;
    public double threshold;
    public double quality;
    public Double liveness;
    public String reasonCode;
    public String reason;

    public boolean isMatch() {
        return "Match".equals(decision);
    }
}
