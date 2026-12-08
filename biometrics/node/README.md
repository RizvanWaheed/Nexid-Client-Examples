# Nexid Biometrics client: Node.js 18+ and browsers (TypeScript)

```bash
npm install && npm run build
NEXID_URL=… NEXID_TOKEN_URL=… NEXID_CLIENT_ID=… NEXID_CLIENT_SECRET=… npm run example -- face.jpg
```

```ts
const client = new NexidBiometricsClient({ baseUrl, token: clientCredentials({ tokenUrl, clientId, clientSecret, scopes: ['biometrics.verify'] }) });
const r = await client.modality(Modality.Face).verify(subjectId, { images: [{ data: bytes, contentType: 'image/jpeg' }] });
```

No runtime dependencies: `fetch`, `FormData` and `Blob` are built in. In browsers, pass `token: () => userAccessToken`
and `Blob`/`File` images; [`../react`](../react) uses this package.

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
