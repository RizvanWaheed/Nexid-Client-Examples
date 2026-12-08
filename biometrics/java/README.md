# Nexid Biometrics client: Java 17+

```bash
mvn -q package
NEXID_URL=… NEXID_TOKEN_URL=… NEXID_CLIENT_ID=… NEXID_CLIENT_SECRET=… \
  mvn -q exec:java -Dexec.mainClass=com.lmkr.nexid.biometrics.example.EnrollVerifyExample -Dexec.args=face.jpg
```

```java
var client = new NexidBiometricsClient(url, new ClientCredentialsTokenProvider(tokenUrl, id, secret, List.of("biometrics.verify")));
VerificationResult r = client.modality(Modality.FACE).verify(subjectId, Capture.of(CaptureImage.fromFile(Path.of("face.jpg"))));
```

`java.net.http` plus Jackson. The client is thread-safe; create one and reuse it. Errors are `NexidApiException`.

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
