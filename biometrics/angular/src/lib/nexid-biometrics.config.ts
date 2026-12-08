import { InjectionToken } from '@angular/core';

export interface NexidBiometricsConfig {
  /** Gateway root, e.g. http://localhost:8080 */
  baseUrl: string;
  /**
   * Returns the signed-in user's access token (authorization code + PKCE through your OIDC library,
   * e.g. angular-auth-oidc-client). Runs in the interceptor's injection context, so it may call inject().
   * Never put a client secret in a browser app.
   */
  accessToken: () => string | null | Promise<string | null>;
}

export const NEXID_BIOMETRICS_CONFIG = new InjectionToken<NexidBiometricsConfig>('NEXID_BIOMETRICS_CONFIG');
