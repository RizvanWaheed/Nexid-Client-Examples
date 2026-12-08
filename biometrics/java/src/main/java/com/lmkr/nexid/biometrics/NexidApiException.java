package com.lmkr.nexid.biometrics;

import java.util.OptionalLong;

/** RFC 9457 problem details. {@link #code()} is stable: subject.not_found, capture.quality_insufficient, ... */
public final class NexidApiException extends RuntimeException {
    private static final long serialVersionUID = 1L;

    private final int status;
    private final String code;
    private final String title;
    private final String detail;
    private final String traceId;
    private final Long retryAfterSeconds;

    public NexidApiException(int status, String code, String title, String detail, String traceId, Long retryAfterSeconds) {
        super(status + " " + code + ": " + detail);
        this.status = status;
        this.code = code;
        this.title = title;
        this.detail = detail;
        this.traceId = traceId;
        this.retryAfterSeconds = retryAfterSeconds;
    }

    public int status() { return status; }
    public String code() { return code; }
    public String title() { return title; }
    public String detail() { return detail; }
    public String traceId() { return traceId; }
    public OptionalLong retryAfterSeconds() { return retryAfterSeconds == null ? OptionalLong.empty() : OptionalLong.of(retryAfterSeconds); }

    /** The subject should retake the capture (quality, liveness, position, no face...). */
    public boolean isCaptureRejected() { return status == 422; }
}
