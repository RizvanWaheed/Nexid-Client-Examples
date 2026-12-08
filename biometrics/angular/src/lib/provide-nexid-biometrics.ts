import { EnvironmentProviders, makeEnvironmentProviders } from '@angular/core';
import { NEXID_BIOMETRICS_CONFIG, NexidBiometricsConfig } from './nexid-biometrics.config';

/**
 * app.config.ts:
 *   provideHttpClient(withFetch(), withInterceptors([nexidAuthInterceptor])),
 *   provideNexidBiometrics({ baseUrl: environment.biometricsUrl, accessToken: () => inject(OidcSecurityService)... })
 */
export function provideNexidBiometrics(config: NexidBiometricsConfig): EnvironmentProviders {
  return makeEnvironmentProviders([
    { provide: NEXID_BIOMETRICS_CONFIG, useValue: { ...config, baseUrl: config.baseUrl.replace(/\/+$/, '') } },
  ]);
}
