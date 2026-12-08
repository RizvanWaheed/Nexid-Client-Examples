# Nexid Biometrics client: C# / .NET 10

```bash
dotnet run --project examples/Nexid.Biometrics.Client.Example -- face.jpg
```

```csharp
builder.Services.AddNexidBiometricsClient(builder.Configuration);   // section "NexidBiometrics"
var face = client.Modality(ModalitySlugs.Face);
var result = await face.VerifyAsync(subjectId, Capture.Of(await CaptureImage.FromFileAsync("face.jpg"), source: CaptureSource.Camera));
```

With `TokenEndpoint`, `ClientId` and `ClientSecret` set, a client-credentials handler adds tokens (cached and shared by
all handler instances). Without them, add your own handler to the returned `IHttpClientBuilder`, for example one that
forwards the signed-in user's token. Keep `ClientSecret` in user secrets, Key Vault or environment variables.

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
