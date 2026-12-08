package com.lmkr.nexid.biometrics.sample.api

/** RFC 9457 problem details. [code] is stable: subject.not_found, capture.quality_insufficient, ... */
class NexidApiException(
    val status: Int,
    val code: String,
    val title: String,
    val detail: String,
    val traceId: String?,
    val retryAfterSeconds: Long?,
) : Exception("$status $code: $detail") {
    /** The subject should retake the capture (quality, liveness, position, no face...). */
    val isCaptureRejected: Boolean get() = status == 422
}
