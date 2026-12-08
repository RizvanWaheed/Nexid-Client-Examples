# Nexid Biometrics client: Rust 1.75+

```bash
NEXID_URL=… NEXID_TOKEN_URL=… NEXID_CLIENT_ID=… NEXID_CLIENT_SECRET=… cargo run --example enroll_verify -- face.jpg
```

```rust
let client = Client::new(&url, Some(TokenSource::ClientCredentials(ClientCredentials::new(token_url, id, secret, &["biometrics.verify"]))))?;
let r = client.modality(modality::FACE).verify(&subject_id, &Capture { images: vec![Image::jpeg(bytes)], ..Default::default() }).await?;
```

`reqwest` with rustls, `serde` and `tokio`. API errors are `Error::Api(ApiProblem)`.
Not compiled in the authoring environment (no crate access); run `cargo build` first.

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
