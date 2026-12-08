package com.lmkr.nexid.biometrics;

/**
 * Filters of {@link NexidBiometricsClient#listSubjects}. {@code search} matches the exact external id or the start of the
 * display name; {@code take} is 1-200 (0 means the server default, 50). Null fields are not sent.
 */
public record SubjectQuery(String search, String externalId, Boolean linkedToUser, int skip, int take) {
    public static SubjectQuery all() {
        return new SubjectQuery(null, null, null, 0, 0);
    }

    public static SubjectQuery search(String term, int take) {
        return new SubjectQuery(term, null, null, 0, take);
    }
}
