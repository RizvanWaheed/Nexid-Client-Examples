/// RFC 9457 problem details. [code] is stable: subject.not_found, capture.quality_insufficient, ...
class NexidApiException implements Exception {
  const NexidApiException(this.status, this.code, this.title, this.detail, {this.traceId, this.retryAfter});
  final int status;
  final String code, title, detail;
  final String? traceId;
  final Duration? retryAfter;

  /// The subject should retake the capture (quality, liveness, position, no face...).
  bool get isCaptureRejected => status == 422;

  @override
  String toString() => 'NexidApiException($status $code: $detail)';
}
