import { authorize, refresh, type AuthConfiguration, type AuthorizeResult } from 'react-native-app-auth';

/** Nexid authorization server, authorization code + PKCE (public client, no secret). */
const config: AuthConfiguration = {
  issuer: 'https://auth.nexid.local',
  clientId: 'nexid-biometrics-mobile',
  redirectUrl: 'com.lmkr.nexid.biometrics:/oauth2redirect',
  scopes: ['openid', 'offline_access', 'biometrics.read', 'biometrics.enroll', 'biometrics.verify', 'biometrics.identify'],
  usePKCE: true,
};

// Keep tokens in memory here; persist the refresh token with react-native-keychain in a real app.
let session: Pick<AuthorizeResult, 'accessToken' | 'accessTokenExpirationDate' | 'refreshToken'> | null = null;

export async function signIn(): Promise<void> {
  session = await authorize(config);
}

export async function accessToken(): Promise<string> {
  if (!session) throw new Error('Not signed in');
  if (Date.parse(session.accessTokenExpirationDate) - Date.now() < 60_000 && session.refreshToken) {
    const r = await refresh(config, { refreshToken: session.refreshToken });
    session = { accessToken: r.accessToken, accessTokenExpirationDate: r.accessTokenExpirationDate, refreshToken: r.refreshToken ?? session.refreshToken };
  }
  return session.accessToken;
}
