# Nexid Biometrics client: React 19

```bash
npm install && VITE_NEXID_URL=http://localhost:8080 npm run dev
```

`NexidProvider` puts one `@nexid/biometrics` client in context; `useCamera` captures JPEG frames from `getUserMedia`;
`useAsyncAction` tracks busy and error state; `FaceVerify` ties them together. Sign-in uses `react-oidc-context`
(authorization code + PKCE).

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
