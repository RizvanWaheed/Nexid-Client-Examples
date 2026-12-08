# Nexid Biometrics client: Angular 22

Copy `src/lib` into your workspace (or publish it as a library), then in `app.config.ts`:

```ts
provideHttpClient(withFetch(), withInterceptors([nexidAuthInterceptor])),
provideNexidBiometrics({ baseUrl: 'http://localhost:8080',
  accessToken: () => firstValueFrom(inject(OidcSecurityService).getAccessToken()) }),
```

`NexidBiometricsService` returns Observables and maps errors to `NexidApiError`. The interceptor adds the token only for
the gateway's origin. `src/example/face-verify.component.ts` is a signals-based webcam verify component.
The web client in `web/nexid-biometrics-web` is a complete application built the same way.

See [../README.md](../README.md) for the shared contract, authentication rules and the mock gateway.
