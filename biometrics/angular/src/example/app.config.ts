import { ApplicationConfig, inject, provideZonelessChangeDetection } from '@angular/core';
import { provideHttpClient, withFetch, withInterceptors } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';
import { OidcSecurityService, provideAuth } from 'angular-auth-oidc-client';
import { nexidAuthInterceptor, provideNexidBiometrics } from '../public-api';

export const appConfig: ApplicationConfig = {
  providers: [
    provideZonelessChangeDetection(),
    provideHttpClient(withFetch(), withInterceptors([nexidAuthInterceptor])),
    // Sign-in with the Nexid authorization server: authorization code + PKCE, public client (no secret).
    provideAuth({
      config: {
        authority: 'https://auth.nexid.local',
        clientId: 'nexid-biometrics-web',
        redirectUrl: window.location.origin,
        scope: 'openid profile biometrics.read biometrics.enroll biometrics.verify biometrics.identify',
        responseType: 'code',
        silentRenew: true,
        useRefreshToken: true,
      },
    }),
    provideNexidBiometrics({
      baseUrl: 'http://localhost:8080',
      // Called inside the interceptor's injection context, so inject() works here.
      accessToken: () => firstValueFrom(inject(OidcSecurityService).getAccessToken()),
    }),
  ],
};
