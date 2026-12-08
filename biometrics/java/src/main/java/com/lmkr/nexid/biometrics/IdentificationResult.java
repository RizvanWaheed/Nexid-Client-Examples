package com.lmkr.nexid.biometrics;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.util.List;

@JsonIgnoreProperties(ignoreUnknown = true)
public record IdentificationResult(String decision, String modality, double threshold, double quality, Double liveness,
                                   List<Candidate> candidates, int gallerySize, String reasonCode, String reason) {
}
