package com.lmkr.nexid.biometrics;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.util.List;

/** One page of {@code GET /v1/biometrics/subjects}, newest first. */
@JsonIgnoreProperties(ignoreUnknown = true)
public record SubjectPage(List<Subject> items, int total, int skip, int take) {
}
