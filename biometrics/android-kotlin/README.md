# Nexid Biometrics client: Android (Kotlin)

Open in Android Studio and run. Retrofit and OkHttp with coroutines, kotlinx.serialization, CameraX in-memory JPEG
capture, Jetpack Compose UI and AppAuth sign-in (authorization code + PKCE).

```kotlin
val client = NexidBiometricsClient(BuildConfig.NEXID_URL) { auth.accessToken() }
val r = client.verify(Modality.FACE, subjectId, Capture(frames.map { CaptureImage(it) }))
```

`network_security_config.xml` blocks clear-text traffic. Register `com.lmkr.nexid.biometrics.sample:/oauth2redirect`
with the authorization server.

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
