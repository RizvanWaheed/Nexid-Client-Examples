package com.lmkr.nexid.biometrics.sample.api;

/** RFC 9457 problem details. code() is stable: subject.not_found, capture.quality_insufficient, ... */
public final class NexidApiException extends RuntimeException {
    private static final long serialVersionUID = 1L;

    private final int status;
    private final String code;
    private final String title;
    private final String detail;
    private final String traceId;

    public NexidApiException(int status, String code, String title, String detail, String traceId) {
        super(status + " " + code + ": " + detail);
        this.status = status;
        this.code = code;
        this.title = title;
        this.detail = detail;
        this.traceId = traceId;
    }

    public int status() { return status; }
    public String code() { return code; }
    public String title() { return title; }
    public String detail() { return detail; }
    public String traceId() { return traceId; }

    /** The subject should retake the capture (quality, liveness, position, no face...). */
    public boolean isCaptureRejected() { return status == 422; }
}
