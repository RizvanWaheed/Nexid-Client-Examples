# Nexid Biometrics client: Android (Java)

Open in Android Studio and run. OkHttp and Gson with `CompletableFuture`, CameraX in-memory JPEG capture, and
AppAuth sign-in. `minSdk` 26: the code avoids `List.of` and `Map.of`, which need API 30.

```java
NexidBiometricsClient client = new NexidBiometricsClient(BuildConfig.NEXID_URL, auth::freshAccessToken);
client.verify(Modality.FACE, subjectId, new Capture(frames, null, "Camera")).whenComplete((r, e) -> …);
```

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
