import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:flutter_appauth/flutter_appauth.dart';
import 'package:nexid_biometrics/nexid_biometrics.dart';

// Add camera permissions (NSCameraUsageDescription on iOS, CAMERA on Android) and the AppAuth redirect scheme.
const nexidUrl = 'http://localhost:8080';

/// Authorization code + PKCE against the Nexid authorization server. Persist the refresh token with flutter_secure_storage.
class Auth {
  final _appAuth = const FlutterAppAuth();
  String? _accessToken, _refreshToken;
  DateTime _expires = DateTime.fromMillisecondsSinceEpoch(0);

  static const _clientId = 'nexid-biometrics-mobile';
  static const _redirect = 'com.lmkr.nexid.biometrics:/oauth2redirect';
  static const _issuer = 'https://auth.nexid.local';
  static const _scopes = ['openid', 'offline_access', 'biometrics.read', 'biometrics.enroll', 'biometrics.verify', 'biometrics.identify'];

  Future<void> signIn() async {
    final r = await _appAuth.authorizeAndExchangeCode(AuthorizationTokenRequest(_clientId, _redirect, issuer: _issuer, scopes: _scopes));
    _store(r.accessToken, r.refreshToken, r.accessTokenExpirationDateTime);
  }

  Future<String> accessToken() async {
    if (_accessToken == null) throw StateError('Not signed in');
    if (_expires.difference(DateTime.now()) < const Duration(minutes: 1) && _refreshToken != null) {
      final r = await _appAuth.token(TokenRequest(_clientId, _redirect, issuer: _issuer, refreshToken: _refreshToken, scopes: _scopes));
      _store(r.accessToken, r.refreshToken ?? _refreshToken, r.accessTokenExpirationDateTime);
    }
    return _accessToken!;
  }

  void _store(String? access, String? refresh, DateTime? expires) {
    _accessToken = access;
    _refreshToken = refresh;
    _expires = expires ?? DateTime.now().add(const Duration(minutes: 5));
  }
}

void main() => runApp(const MaterialApp(home: HomePage()));

class HomePage extends StatefulWidget {
  const HomePage({super.key});
  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  final auth = Auth();
  bool signedIn = false;

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Nexid Biometrics')),
        body: signedIn
            // The subject to verify, e.g. from a search screen or a scanned CNIC lookup.
            ? FaceVerifyPage(client: NexidBiometricsClient(nexidUrl, auth.accessToken), subjectId: '00000000-0000-0000-0000-000000000000')
            : Center(child: FilledButton(onPressed: () async { await auth.signIn(); setState(() => signedIn = true); }, child: const Text('Sign in'))),
      );
}

/// Front camera → 3 frames → 1:1 face verification.
class FaceVerifyPage extends StatefulWidget {
  const FaceVerifyPage({super.key, required this.client, required this.subjectId});
  final NexidBiometricsClient client;
  final String subjectId;
  @override
  State<FaceVerifyPage> createState() => _FaceVerifyPageState();
}

class _FaceVerifyPageState extends State<FaceVerifyPage> {
  CameraController? camera;
  bool busy = false;
  String? message;
  bool matched = false;

  @override
  void initState() {
    super.initState();
    _initCamera();
  }

  Future<void> _initCamera() async {
    final cameras = await availableCameras();
    final front = cameras.firstWhere((c) => c.lensDirection == CameraLensDirection.front, orElse: () => cameras.first);
    final controller = CameraController(front, ResolutionPreset.high, enableAudio: false, imageFormatGroup: ImageFormatGroup.jpeg);
    await controller.initialize();
    if (mounted) setState(() => camera = controller);
  }

  Future<void> _verify() async {
    final c = camera;
    if (c == null) return;
    setState(() => busy = true);
    try {
      // Several frames let the face service check liveness and frame consistency.
      final frames = <CaptureImage>[];
      for (var i = 0; i < 3; i++) {
        final file = await c.takePicture();
        frames.add(CaptureImage(await file.readAsBytes()));
      }
      final r = await widget.client.verify(Modality.face, widget.subjectId, Capture(frames));
      setState(() {
        matched = r.isMatch;
        message = '${r.decision} · score ${r.score?.toStringAsFixed(2) ?? '—'} / threshold ${r.threshold}${r.reason != null ? ' · ${r.reason}' : ''}';
      });
    } on NexidApiException catch (e) {
      setState(() { matched = false; message = e.isCaptureRejected ? 'Please retake: ${e.detail}' : '${e.title} (${e.code})'; });
    } catch (e) {
      setState(() { matched = false; message = 'Verification failed: $e'; });
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  void dispose() {
    camera?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final c = camera;
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Column(children: [
        AspectRatio(aspectRatio: 3 / 4, child: c == null ? const Center(child: CircularProgressIndicator()) : CameraPreview(c)),
        const SizedBox(height: 12),
        FilledButton(onPressed: busy || c == null ? null : _verify, child: Text(busy ? 'Verifying…' : 'Verify face')),
        if (message != null)
          Padding(
            padding: const EdgeInsets.only(top: 12),
            child: Semantics(liveRegion: true, child: Text(message!, style: TextStyle(fontSize: 18, color: matched ? Colors.green.shade800 : Colors.red.shade700))),
          ),
      ]),
    );
  }
}
