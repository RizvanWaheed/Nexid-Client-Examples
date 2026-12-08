# Nexid Biometrics client: Flutter / Dart

```bash
cd example && flutter run
```

```dart
final client = NexidBiometricsClient(nexidUrl, auth.accessToken);
final r = await client.verify(Modality.face, subjectId, Capture(frames));
```

`package:http` client in `lib/`; the example uses the `camera` plugin and `flutter_appauth`.

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
