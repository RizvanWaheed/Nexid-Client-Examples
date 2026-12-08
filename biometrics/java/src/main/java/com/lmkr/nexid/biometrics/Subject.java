package com.lmkr.nexid.biometrics;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.time.OffsetDateTime;
import java.util.UUID;

/** A biometric subject; {@code userId} is the linked Nexid user (biometric sign-in), or null for a standalone subject. */
@JsonIgnoreProperties(ignoreUnknown = true)
public record Subject(UUID id, String externalId, String displayName, UUID userId, String status, OffsetDateTime createdAt,
        OffsetDateTime updatedAt) {
}
