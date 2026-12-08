# Nexid Biometrics client: Go 1.22+

```bash
go test ./...
NEXID_URL=… NEXID_TOKEN_URL=… NEXID_CLIENT_ID=… NEXID_CLIENT_SECRET=… go run ./cmd/example face.jpg
```

```go
client := nexid.New(url, &nexid.ClientCredentials{TokenURL: tokenURL, ClientID: id, ClientSecret: secret, Scopes: []string{"biometrics.verify"}})
r, err := client.Modality(nexid.Face).Verify(ctx, subjectID, nexid.Capture{Images: []nexid.Image{{Data: jpeg, ContentType: "image/jpeg"}}})
```

Standard library only. Errors are `*nexid.APIError`; use `errors.As`.

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
