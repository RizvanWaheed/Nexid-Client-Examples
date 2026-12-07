/// Sign-in, tokens and API calls for the Flutter example.
///
/// - Authorization code + PKCE (S256) with the public client "Examples · Mobile", in the system browser (AppAuth): the
///   app never sees the password, and the browser's Nexid session gives single sign-on.
/// - AppAuth exchanges the code and checks the ID token (issuer, audience, expiry, nonce). The token comes straight
///   from the token endpoint over TLS, so its signature is not checked again (OpenID Connect Core §3.1.3.7).
/// - Tokens are kept in flutter_secure_storage (Keychain on iOS, Keystore-encrypted on Android). The access token is
///   renewed within 60 seconds of its expiry, one renewal at a time (Nexid rotates refresh tokens).
/// - A 401 from the API forces one renewal and one retry. invalid_grant ends the session.
library;

import 'dart:async';
import 'dart:convert';

import 'package:flutter/services.dart' show rootBundle;
import 'package:flutter_appauth/flutter_appauth.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

/// Settings from assets/nexid.json, written by examples/mobile/configure.py from examples/.env.
class NexidConfig {
  NexidConfig(Map<String, dynamic> json)
      : issuer = json['issuer'] as String,
        clientId = json['clientId'] as String,
        redirectUri = json['redirectUri'] as String,
        postLogoutRedirectUri = json['postLogoutRedirectUri'] as String,
        scopes = (json['scope'] as String).split(' '),
        ordersApi = json['ordersApi'] as String;

  final String issuer, clientId, redirectUri, postLogoutRedirectUri, ordersApi;
  final List<String> scopes;

  /// Plain HTTP only for a loopback issuer (the local development stack).
  bool get issuerIsLocal => const {'localhost', '127.0.0.1', '::1'}.contains(Uri.parse(issuer).host);

  static Future<NexidConfig> load() async => NexidConfig(jsonDecode(await rootBundle.loadString('assets/nexid.json')) as Map<String, dynamic>);
}

class Tokens {
  Tokens({required this.accessToken, this.refreshToken, required this.idToken, required this.expiresAt});

  factory Tokens.fromJson(Map<String, dynamic> j) => Tokens(
        accessToken: j['accessToken'] as String,
        refreshToken: j['refreshToken'] as String?,
        idToken: j['idToken'] as String,
        expiresAt: DateTime.fromMillisecondsSinceEpoch(j['expiresAt'] as int),
      );

  final String accessToken;
  final String? refreshToken;
  final String idToken;
  final DateTime expiresAt;

  Map<String, dynamic> toJson() =>
      {'accessToken': accessToken, 'refreshToken': refreshToken, 'idToken': idToken, 'expiresAt': expiresAt.millisecondsSinceEpoch};

  Map<String, dynamic> get idClaims => jwtPayload(idToken);
}

/// Nexid refused the refresh token: the user must sign in again.
class SessionEnded implements Exception {
  SessionEnded(this.reason);
  final String reason;
  @override
  String toString() => reason;
}

Map<String, dynamic> jwtPayload(String? jwt) {
  try {
    return jsonDecode(utf8.decode(base64Url.decode(base64Url.normalize(jwt!.split('.')[1])))) as Map<String, dynamic>;
  } catch (_) {
    return {};
  }
}

class Nexid {
  Nexid(this.config);

  final NexidConfig config;
  final _appAuth = const FlutterAppAuth();
  final _storage = const FlutterSecureStorage(
    iOptions: IOSOptions(accessibility: KeychainAccessibility.first_unlock_this_device), // this device only, no backup
  );
  static const _storeKey = 'nexid-tokens';
  static const _renewBefore = Duration(seconds: 60);

  Tokens? tokens;
  String? endedReason;
  Future<Tokens>? _renewal;
  final changes = StreamController<void>.broadcast();

  Future<void> load() async {
    final stored = await _storage.read(key: _storeKey);
    tokens = stored == null ? null : Tokens.fromJson(jsonDecode(stored) as Map<String, dynamic>);
  }

  Future<void> _save(Tokens? value) async {
    tokens = value;
    if (value == null) {
      await _storage.delete(key: _storeKey);
    } else {
      await _storage.write(key: _storeKey, value: jsonEncode(value.toJson()));
    }
    changes.add(null);
  }

  Future<void> signIn() async {
    endedReason = null;
    final r = await _appAuth.authorizeAndExchangeCode(AuthorizationTokenRequest(
      config.clientId,
      config.redirectUri,
      issuer: config.issuer, // discovery; AppAuth adds state, nonce and the PKCE S256 challenge
      scopes: config.scopes,
      allowInsecureConnections: config.issuerIsLocal, // the local stack runs on http://localhost:8080
    ));
    await _save(Tokens(
      accessToken: r.accessToken!,
      refreshToken: r.refreshToken,
      idToken: r.idToken!,
      expiresAt: r.accessTokenExpirationDateTime ?? DateTime.now().add(const Duration(minutes: 15)),
    ));
  }

  /// An access token with more than 60 s left, renewing first if needed. Concurrent callers share one renewal.
  Future<String> freshToken({bool force = false}) async {
    final t = tokens;
    if (t == null) throw SessionEnded('Not signed in.');
    if (!force && t.expiresAt.difference(DateTime.now()) > _renewBefore) return t.accessToken;
    _renewal ??= _renew(t).whenComplete(() => _renewal = null);
    return (await _renewal!).accessToken;
  }

  Future<Tokens> _renew(Tokens t) async {
    if (t.refreshToken == null) {
      await _end('No refresh token: request offline_access and allow refresh tokens for the application.');
    }
    try {
      final r = await _appAuth.token(TokenRequest(
        config.clientId,
        config.redirectUri,
        issuer: config.issuer,
        refreshToken: t.refreshToken,
        scopes: config.scopes,
        allowInsecureConnections: config.issuerIsLocal,
      ));
      final renewed = Tokens(
        accessToken: r.accessToken!,
        refreshToken: r.refreshToken ?? t.refreshToken, // a new refresh token: rotation
        idToken: r.idToken ?? t.idToken,
        expiresAt: r.accessTokenExpirationDateTime ?? DateTime.now().add(const Duration(minutes: 15)),
      );
      await _save(renewed);
      return renewed;
    } on FlutterAppAuthPlatformException catch (e) {
      if (e.platformErrorDetails.error == 'invalid_grant') {
        // The Nexid session was signed out, revoked or timed out; the account was disabled; the user lost the
        // application; or the refresh token expired or was already used.
        await _end(e.platformErrorDetails.errorDescription ?? 'The refresh token was refused.');
      }
      rethrow; // Nexid unreachable or another error: keep the tokens, the next call retries
    }
  }

  Future<Never> _end(String reason) async {
    endedReason = reason;
    await _save(null);
    throw SessionEnded(reason);
  }

  /// Treats the access token as expired, so the next call renews it first (testing).
  Future<void> expireNow() async {
    final t = tokens;
    if (t != null) {
      await _save(Tokens(accessToken: t.accessToken, refreshToken: t.refreshToken, idToken: t.idToken, expiresAt: DateTime.now()));
    }
  }

  /// Calls the Orders API with a fresh access token; a 401 forces one renewal and one retry.
  Future<(int, String)> callApi(String method, String path) async {
    Future<(int, String)> send(String token) async {
      try {
        final request = http.Request(method, Uri.parse('${config.ordersApi}$path'))
          ..headers.addAll({'Authorization': 'Bearer $token', 'Accept': 'application/json'});
        final response = await http.Response.fromStream(await request.send().timeout(const Duration(seconds: 15)));
        return (response.statusCode, response.body);
      } catch (e) {
        throw Exception('Orders API not reachable at ${config.ordersApi} ($e). On Android: adb reverse its port.');
      }
    }

    final first = await send(await freshToken());
    if (first.$1 != 401) return first;
    // Expired in flight, or the API's clock is ahead: renew once and repeat. A second 401 is shown as is.
    return send(await freshToken(force: true));
  }

  /// Revokes the refresh token (RFC 7009, public client), forgets the tokens and ends the browser's Nexid session
  /// (RP-initiated logout).
  Future<void> signOut() async {
    final t = tokens;
    await _save(null);
    if (t == null) return;
    try {
      final discovery = jsonDecode((await http.get(Uri.parse('${config.issuer}/.well-known/openid-configuration'))).body) as Map<String, dynamic>;
      final revocation = discovery['revocation_endpoint'] as String?;
      if (revocation != null && t.refreshToken != null) {
        await http.post(Uri.parse(revocation), body: {'token': t.refreshToken!, 'token_type_hint': 'refresh_token', 'client_id': config.clientId});
      }
    } catch (_) {
      // best effort: the end-session request also ends the Nexid session
    }
    await _appAuth.endSession(EndSessionRequest(
      idTokenHint: t.idToken,
      postLogoutRedirectUrl: config.postLogoutRedirectUri,
      issuer: config.issuer,
      allowInsecureConnections: config.issuerIsLocal,
    ));
  }
}
