package com.lmkr.nexid.biometrics.sample.api;

public final class Subject {
    public String id;
    public String externalId;
    public String displayName;
    /** The linked Nexid user (biometric sign-in), or null for a standalone subject. */
    public String userId;
    public String status;
    public String createdAt;
    public String updatedAt;
}
