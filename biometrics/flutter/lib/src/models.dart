import 'dart:typed_data';

/// Route slugs: /v1/biometrics/{slug}/...
class Modality {
  static const face = 'face';
  static const fingerprint = 'fingerprint';
  static const palmPrint = 'palm-print';
  static const iris = 'iris';
  static const retina = 'retina';
  static const fingerVein = 'finger-vein';
  static const palmVein = 'palm-vein';
  static const handGeometry = 'hand-geometry';
  static const ear = 'ear';
  static const gait = 'gait';
}

/// One frame: JPEG, PNG, BMP or WebP, at most 10 MB.
class CaptureImage {
  const CaptureImage(this.bytes, {this.contentType = 'image/jpeg'});
  final Uint8List bytes;
  final String contentType;
}

class Capture {
  const Capture(this.images, {this.position, this.source = 'Camera'});
  final List<CaptureImage> images;

  /// RightIndex, LeftEye, RightHand ...; null = Unspecified (face, gait).
  final String? position;

  /// Camera, Scanner, Upload or Video.
  final String? source;
}

double? _d(Object? v) => (v as num?)?.toDouble();

class Subject {
  Subject.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        externalId = j['externalId'] as String,
        displayName = j['displayName'] as String? ?? '',
        userId = j['userId'] as String?,
        status = j['status'] as String,
        createdAt = DateTime.parse(j['createdAt'] as String),
        updatedAt = DateTime.parse(j['updatedAt'] as String);
  final String id, externalId, displayName, status;

  /// The linked Nexid user (biometric sign-in), or null for a standalone subject.
  final String? userId;
  final DateTime createdAt, updatedAt;
}

/// One page of `GET /v1/biometrics/subjects`, newest first.
class SubjectPage {
  SubjectPage.fromJson(Map<String, dynamic> j)
      : items = (j['items'] as List).map((e) => Subject.fromJson(e as Map<String, dynamic>)).toList(),
        total = j['total'] as int,
        skip = j['skip'] as int,
        take = j['take'] as int;
  final List<Subject> items;
  final int total, skip, take;
}

class Capabilities {
  Capabilities.fromJson(Map<String, dynamic> j)
      : modality = j['modality'] as String,
        slug = j['slug'] as String,
        available = j['available'] as bool,
        threshold = _d(j['threshold']),
        minFrames = j['minFrames'] as int,
        maxFrames = j['maxFrames'] as int,
        livenessRequiredForMatching = j['livenessRequiredForMatching'] as bool,
        requiresPosition = j['requiresPosition'] as bool,
        allowedPositions = (j['allowedPositions'] as List).cast<String>(),
        minQuality = _d(j['minQuality'])!,
        minWidth = j['minWidth'] as int,
        minHeight = j['minHeight'] as int;
  final String modality, slug;
  final bool available, livenessRequiredForMatching, requiresPosition;
  final double? threshold;
  final int minFrames, maxFrames, minWidth, minHeight;
  final List<String> allowedPositions;
  final double minQuality;
}

class EnrollmentResult {
  EnrollmentResult.fromJson(Map<String, dynamic> j)
      : templateId = j['templateId'] as String,
        modality = j['modality'] as String,
        position = j['position'] as String,
        algorithm = j['algorithm'] as String,
        quality = _d(j['quality'])!,
        liveness = _d(j['liveness']),
        replacedTemplateIds = (j['replacedTemplateIds'] as List? ?? const []).cast<String>();
  final String templateId, modality, position, algorithm;
  final double quality;
  final double? liveness;
  final List<String> replacedTemplateIds;
}

/// decision: Match, NoMatch or Rejected (see reasonCode).
class VerificationResult {
  VerificationResult.fromJson(Map<String, dynamic> j)
      : decision = j['decision'] as String,
        modality = j['modality'] as String,
        score = _d(j['score']),
        threshold = _d(j['threshold'])!,
        quality = _d(j['quality'])!,
        liveness = _d(j['liveness']),
        reasonCode = j['reasonCode'] as String?,
        reason = j['reason'] as String?;
  final String decision, modality;
  final double? score, liveness;
  final double threshold, quality;
  final String? reasonCode, reason;
  bool get isMatch => decision == 'Match';
}

class Candidate {
  Candidate.fromJson(Map<String, dynamic> j)
      : subjectId = j['subjectId'] as String,
        externalId = j['externalId'] as String,
        userId = j['userId'] as String?,
        score = _d(j['score'])!,
        position = j['position'] as String;
  final String subjectId, externalId, position;
  final String? userId;
  final double score;
}

class IdentificationResult {
  IdentificationResult.fromJson(Map<String, dynamic> j)
      : decision = j['decision'] as String,
        threshold = _d(j['threshold'])!,
        candidates = (j['candidates'] as List).map((c) => Candidate.fromJson(c as Map<String, dynamic>)).toList(),
        gallerySize = j['gallerySize'] as int,
        reasonCode = j['reasonCode'] as String?;
  final String decision;
  final double threshold;
  final List<Candidate> candidates;
  final int gallerySize;
  final String? reasonCode;
}

class TemplateSummary {
  TemplateSummary.fromJson(Map<String, dynamic> j)
      : id = j['id'] as String,
        subjectId = j['subjectId'] as String,
        modality = j['modality'] as String,
        position = j['position'] as String,
        qualityScore = _d(j['qualityScore'])!,
        createdAt = DateTime.parse(j['createdAt'] as String);
  final String id, subjectId, modality, position;
  final double qualityScore;
  final DateTime createdAt;
}

/// Every template of a subject across the deployed modalities (`GET /v1/biometrics/subjects/{id}/templates`).
class SubjectTemplates {
  SubjectTemplates.fromJson(Map<String, dynamic> j)
      : subjectId = j['subjectId'] as String,
        templates = (j['templates'] as List).map((e) => TemplateSummary.fromJson(e as Map<String, dynamic>)).toList(),
        unavailableModalities = (j['unavailableModalities'] as List? ?? const []).cast<String>();
  final String subjectId;
  final List<TemplateSummary> templates;
  final List<String> unavailableModalities;
}
