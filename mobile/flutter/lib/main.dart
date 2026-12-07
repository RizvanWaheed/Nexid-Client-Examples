/// Nexid example · Flutter app for Android and iOS. Sign in with the system browser (AppAuth), call the Orders API,
/// ask it which actions an order allows (GET /orders/{id}/actions: the API asks Nexid Authorization), and act on the
/// answer.
library;

import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';

import 'nexid.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const NexidExampleApp());
}

class NexidExampleApp extends StatelessWidget {
  const NexidExampleApp({super.key});

  @override
  Widget build(BuildContext context) =>
      MaterialApp(title: 'Nexid · Flutter', theme: ThemeData(colorSchemeSeed: Colors.indigo), home: const HomePage());
}

class HomePage extends StatefulWidget {
  const HomePage({super.key});

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  static const orders = ['o-1001', 'o-1002', 'o-1003'];
  Nexid? nexid;
  String? configError;
  String output = '';
  final Map<String, Set<String>> allowed = {};
  Timer? ticker;
  StreamSubscription<void>? subscription;

  @override
  void initState() {
    super.initState();
    NexidConfig.load().then((config) async {
      final n = Nexid(config);
      await n.load();
      subscription = n.changes.stream.listen((_) => setState(() {}));
      setState(() => nexid = n);
    }).catchError((Object e) {
      setState(() => configError = 'assets/nexid.json is missing: run python3 examples/mobile/configure.py, then build again.\n\n$e');
    });
    ticker = Timer.periodic(const Duration(seconds: 1), (_) => setState(() {})); // access-token countdown
  }

  @override
  void dispose() {
    ticker?.cancel();
    subscription?.cancel();
    super.dispose();
  }

  Future<void> perform(Future<String?> Function() work) async {
    try {
      final text = await work();
      if (text != null) setState(() => output = text);
    } on SessionEnded {
      setState(() => output = '');
    } catch (e) {
      setState(() => output = '$e');
    }
  }

  void call(String method, String path) => perform(() async {
        final (status, body) = await nexid!.callApi(method, path);
        return '$method $path → $status\n$body';
      });

  /// The buttons follow Nexid's decisions. Only a hint for the UI: the API decides again when the action is called.
  void checkActions(String order) => perform(() async {
        final (status, body) = await nexid!.callApi('GET', '/orders/$order/actions');
        if (status != 200) return 'GET /orders/$order/actions → $status\n$body';
        final actions = ((jsonDecode(body) as Map<String, dynamic>)['actions'] as List).cast<Map<String, dynamic>>();
        setState(() => allowed[order] = {for (final a in actions) if (a['allowed'] == true) a['name'] as String});
        return '$order: ${actions.map((a) {
          final obligations = (a['obligations'] as List).cast<String>();
          return '${a['allowed'] == true ? '✔' : '✘'} ${a['name']}${obligations.isEmpty ? '' : ' (${obligations.join(',')})'}';
        }).join('  ')}';
      });

  @override
  Widget build(BuildContext context) {
    final n = nexid;
    return Scaffold(
      appBar: AppBar(title: const Text('Nexid · Flutter')),
      body: n == null
          ? Padding(padding: const EdgeInsets.all(16), child: Text(configError ?? 'Loading…'))
          : ListView(padding: const EdgeInsets.all(16), children: n.tokens == null ? signedOut(n) : signedIn(n, n.tokens!)),
    );
  }

  List<Widget> signedOut(Nexid n) => [
        if (n.endedReason != null) Text('Your sign-in session has ended. ${n.endedReason}', style: const TextStyle(color: Colors.orange)),
        const Text('Authorization code + PKCE in the system browser, public client, tokens in secure storage.'),
        const SizedBox(height: 8),
        FilledButton(
            onPressed: () => perform(() async {
                  await n.signIn();
                  return 'Signed in.';
                }),
            child: const Text('Sign in with Nexid')),
        SelectableText(output, style: const TextStyle(fontFamily: 'monospace')),
      ];

  List<Widget> signedIn(Nexid n, Tokens t) {
    final user = t.idClaims;
    final left = t.expiresAt.difference(DateTime.now()).inSeconds.clamp(0, 1 << 31);
    return [
      Text('Signed in as ${user['name'] ?? user['email'] ?? user['sub']}', style: Theme.of(context).textTheme.titleMedium),
      Text('Access token expires in ${left ~/ 60}:${(left % 60).toString().padLeft(2, '0')} (renewed within 60 s of expiry, before an API call)'),
      Wrap(spacing: 8, children: [
        OutlinedButton(onPressed: () => call('GET', '/me'), child: const Text('GET /me')),
        OutlinedButton(onPressed: () => call('GET', '/orders'), child: const Text('GET /orders')),
      ]),
      for (final order in orders)
        Wrap(spacing: 8, crossAxisAlignment: WrapCrossAlignment.center, children: [
          OutlinedButton(onPressed: () => checkActions(order), child: Text('$order: what may I do?')),
          FilledButton(
              onPressed: allowed[order]?.contains('approve') == true ? () => call('POST', '/orders/$order/approve') : null,
              child: const Text('Approve')),
          FilledButton(
              onPressed: allowed[order]?.contains('export') == true ? () => call('GET', '/orders/$order/export') : null,
              child: const Text('Export')),
        ]),
      Wrap(spacing: 8, children: [
        TextButton(
            onPressed: () => perform(() async {
                  await n.freshToken(force: true);
                  return 'Renewed: new access token and new refresh token.';
                }),
            child: const Text('Renew now')),
        TextButton(
            onPressed: () => perform(() async {
                  await n.expireNow();
                  return 'Access token marked as expired. The next API call renews it first.';
                }),
            child: const Text('Expire access token now')),
        TextButton(
            onPressed: () => perform(() async {
                  await n.signOut();
                  allowed.clear();
                  return '';
                }),
            child: const Text('Sign out')),
      ]),
      SelectableText(output, style: const TextStyle(fontFamily: 'monospace', fontSize: 12)),
      SelectableText('ID token claims: ${const JsonEncoder.withIndent('  ').convert(user)}', style: const TextStyle(fontFamily: 'monospace', fontSize: 12)),
    ];
  }
}
