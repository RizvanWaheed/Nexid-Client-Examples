# Nexid Biometrics client: React Native

```bash
npm install && npx pod-install && npx react-native run-ios   # or run-android
```

`src/nexid` is a React Native client that sends photos as file parts (`{ uri, type, name }`), so frames stream from disk
without base64. `FaceVerifyScreen` uses `react-native-vision-camera`; `src/auth.ts` uses `react-native-app-auth`.
Delete the photo files after upload if your camera library doesn't.

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
