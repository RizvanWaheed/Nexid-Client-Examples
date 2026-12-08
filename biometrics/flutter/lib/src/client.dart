import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';

import 'errors.dart';
import 'models.dart';

/// Returns the signed-in user's access token (flutter_appauth: authorization code + PKCE). No client secrets in apps.
typedef AccessTokenProvider = Future<String> Function();

class NexidBiometricsClient {
  NexidBiometricsClient(String baseUrl, this._accessToken, {http.Client? httpClient, this.timeout = const Duration(seconds: 60)})
      : _base = baseUrl.replaceAll(RegExp(r'/+$'), ''),
        _http = httpClient ?? http.Client();

  final String _base;
  final AccessTokenProvider _accessToken;
  final http.Client _http;
  final Duration timeout;

  // ------------------------------------------------------------ subjects
  Future<Subject> createSubject(String externalId, {String? displayName}) async =>
      Subject.fromJson(await _json('POST', '/v1/biometrics/subjects', {'externalId': externalId, 'displayName': displayName}));

  Future<Subject> getSubject(String id) async => Subject.fromJson(await _json('GET', '/v1/biometrics/subjects/${Uri.encodeComponent(id)}'));

  Future<Subject> findSubject(String externalId) async =>
      Subject.fromJson(await _json('GET', '/v1/biometrics/subjects/lookup?externalId=${Uri.encodeQueryComponent(externalId)}'));

  /// Pages through the organisation's subjects, newest first. [search] matches the exact external id or the start of
  /// the display name; [take] is 1-200.
  Future<SubjectPage> listSubjects({String? search, String? externalId, bool? linkedToUser, int? skip, int? take}) async {
    final query = <String, String>{
      if (search != null && search.isNotEmpty) 'search': search,
      if (externalId != null && externalId.isNotEmpty) 'externalId': externalId,
      if (linkedToUser != null) 'linkedToUser': '$linkedToUser',
      if (skip != null) 'skip': '$skip',
      if (take != null) 'take': '$take',
    };
    final qs = query.isEmpty ? '' : '?${Uri(queryParameters: query).query}';
    return SubjectPage.fromJson(await _json('GET', '/v1/biometrics/subjects$qs'));
  }

  /// Renames, suspends or reactivates a subject; only the arguments given change (scope biometrics.admin).
  Future<Subject> updateSubject(String id, {String? displayName, String? status}) async =>
      Subject.fromJson(await _json('PATCH', '/v1/biometrics/subjects/${Uri.encodeComponent(id)}', {
        if (displayName != null) 'displayName': displayName,
        if (status != null) 'status': status,
      }));

  /// status: Active | Suspended (scope biometrics.admin).
  Future<Subject> setSubjectStatus(String id, String status) async =>
      Subject.fromJson(await _json('PATCH', '/v1/biometrics/subjects/${Uri.encodeComponent(id)}/status', {'status': status}));

  /// 202: every deployed modality erases the subject's templates asynchronously.
  Future<void> deleteSubject(String id) => _json('DELETE', '/v1/biometrics/subjects/${Uri.encodeComponent(id)}');

  // ------------------------------------------------------------ gateway aggregation
  Future<List<Capabilities>> modalities() async =>
      ((await _json('GET', '/v1/biometrics/modalities')) as List).map((e) => Capabilities.fromJson(e as Map<String, dynamic>)).toList();

  Future<SubjectTemplates> subjectTemplates(String subjectId) async =>
      SubjectTemplates.fromJson(await _json('GET', '/v1/biometrics/subjects/${Uri.encodeComponent(subjectId)}/templates'));

  // ------------------------------------------------------------ one modality
  Future<Capabilities> capabilities(String modality) async => Capabilities.fromJson(await _json('GET', '/v1/biometrics/$modality/capabilities'));

  /// [externalId] registers the subject implicitly in Standalone deployments.
  Future<EnrollmentResult> enroll(String modality, String subjectId, Capture capture, {String? externalId}) async =>
      EnrollmentResult.fromJson(await _multipart('/v1/biometrics/$modality/subjects/${Uri.encodeComponent(subjectId)}/enrollments', capture,
          {'externalId': externalId}));

  /// 1:1. NoMatch and Rejected are results, not exceptions.
  Future<VerificationResult> verify(String modality, String subjectId, Capture capture) async =>
      VerificationResult.fromJson(await _multipart('/v1/biometrics/$modality/subjects/${Uri.encodeComponent(subjectId)}/verifications', capture));

  Future<IdentificationResult> identify(String modality, Capture capture, {int? maxCandidates}) async =>
      IdentificationResult.fromJson(await _multipart('/v1/biometrics/$modality/identifications', capture, {'maxCandidates': maxCandidates?.toString()}));

  Future<List<TemplateSummary>> templates(String modality, String subjectId) async =>
      ((await _json('GET', '/v1/biometrics/$modality/subjects/${Uri.encodeComponent(subjectId)}/templates')) as List)
          .map((e) => TemplateSummary.fromJson(e as Map<String, dynamic>))
          .toList();

  Future<void> deleteTemplate(String modality, String subjectId, String templateId) =>
      _json('DELETE', '/v1/biometrics/$modality/subjects/${Uri.encodeComponent(subjectId)}/templates/${Uri.encodeComponent(templateId)}');

  /// Erases every template of the subject in this modality only (the subject itself stays).
  Future<void> eraseSubject(String modality, String subjectId) =>
      _json('DELETE', '/v1/biometrics/$modality/subjects/${Uri.encodeComponent(subjectId)}');

  void close() => _http.close();

  // ------------------------------------------------------------ transport
  Future<dynamic> _json(String method, String path, [Map<String, Object?>? body]) async {
    final request = http.Request(method, Uri.parse('$_base$path'));
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }
    return _send(request);
  }

  Future<dynamic> _multipart(String path, Capture capture, [Map<String, String?> fields = const {}]) async {
    if (capture.images.isEmpty) throw ArgumentError('A capture needs at least one image.');
    final request = http.MultipartRequest('POST', Uri.parse('$_base$path'));
    if (capture.position != null) request.fields['position'] = capture.position!;
    if (capture.source != null) request.fields['source'] = capture.source!;
    fields.forEach((k, v) {
      if (v != null) request.fields[k] = v;
    });
    for (var i = 0; i < capture.images.length; i++) {
      final image = capture.images[i];
      request.files.add(http.MultipartFile.fromBytes('images', image.bytes, filename: 'frame-$i.jpg', contentType: MediaType.parse(image.contentType)));
    }
    return _send(request);
  }

  Future<dynamic> _send(http.BaseRequest request) async {
    request.headers['Accept'] = 'application/json';
    request.headers['Authorization'] = 'Bearer ${await _accessToken()}';
    final response = await http.Response.fromStream(await _http.send(request).timeout(timeout));
    final text = response.body;
    if (response.statusCode >= 400) {
      Map<String, dynamic> p = const {};
      try {
        p = jsonDecode(text) as Map<String, dynamic>;
      } catch (_) {
        // not problem+json
      }
      final retry = int.tryParse(response.headers['retry-after'] ?? '');
      throw NexidApiException(response.statusCode, p['code'] as String? ?? 'http.${response.statusCode}', p['title'] as String? ?? '',
          p['detail'] as String? ?? p['title'] as String? ?? (text.length > 500 ? text.substring(0, 500) : text),
          traceId: p['traceId'] as String?, retryAfter: retry == null ? null : Duration(seconds: retry));
    }
    return text.isEmpty ? null : jsonDecode(text);
  }
}
