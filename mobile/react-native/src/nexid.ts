/**
 * Sign-in, tokens and API calls for the React Native example (Expo).
 *
 * - Authorization code + PKCE (S256) with the public client "Examples · Mobile", in the system browser
 *   (ASWebAuthenticationSession / Custom Tabs, via expo-auth-session): the app never sees the password.
 * - The ID token comes straight from the token endpoint over TLS: its issuer, audience, expiry and nonce are checked,
 *   its signature is not checked again (OpenID Connect Core §3.1.3.7).
 * - Tokens are kept in expo-secure-store (Keychain on iOS, Keystore-encrypted on Android). The access token is renewed
 *   within 60 seconds of its expiry, one renewal at a time (Nexid rotates refresh tokens).
 * - A 401 from the API forces one renewal and one retry. invalid_grant ends the session.
 */
import * as AuthSession from 'expo-auth-session';
import * as Crypto from 'expo-crypto';
import * as SecureStore from 'expo-secure-store';
import * as WebBrowser from 'expo-web-browser';
import config from '../nexid.json';

WebBrowser.maybeCompleteAuthSession();

const STORE_KEY = 'nexid-tokens';
const RENEW_BEFORE_MS = 60_000;

export interface Tokens {
  accessToken: string;
  refreshToken?: string;
  idToken: string;
  expiresAt: number; // epoch ms
}

/** Nexid refused the refresh token: the user must sign in again. */
export class SessionEndedError extends Error {}

let discovery: AuthSession.DiscoveryDocument | undefined;
let renewal: Promise<Tokens> | undefined;
let listener: ((tokens: Tokens | undefined, ended?: string) => void) | undefined;

/** Called when the tokens change (sign-in, renewal, end of session). */
export function onTokensChanged(callback: typeof listener) {
  listener = callback;
}

async function getDiscovery(): Promise<AuthSession.DiscoveryDocument> {
  discovery ??= await AuthSession.fetchDiscoveryAsync(config.issuer);
  return discovery;
}

export async function loadTokens(): Promise<Tokens | undefined> {
  const stored = await SecureStore.getItemAsync(STORE_KEY);
  return stored ? (JSON.parse(stored) as Tokens) : undefined;
}

async function saveTokens(tokens: Tokens | undefined, ended?: string) {
  if (tokens) {
    await SecureStore.setItemAsync(STORE_KEY, JSON.stringify(tokens), {
      keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY, // this device only, no backup
    });
  } else {
    await SecureStore.deleteItemAsync(STORE_KEY);
  }
  listener?.(tokens, ended);
}

function toTokens(response: AuthSession.TokenResponse, previous?: Tokens): Tokens {
  return {
    accessToken: response.accessToken,
    refreshToken: response.refreshToken ?? previous?.refreshToken, // a renewal returns a new one: rotation
    idToken: response.idToken ?? previous?.idToken ?? '',
    expiresAt: Date.now() + (response.expiresIn ?? 900) * 1000,
  };
}

export function jwtPayload(jwt: string | undefined): Record<string, unknown> {
  try {
    const part = jwt?.split('.')[1] ?? '';
    const base64 = part
      .replace(/-/g, '+')
      .replace(/_/g, '/')
      .padEnd(Math.ceil(part.length / 4) * 4, '=');
    const utf8 = Array.from(atob(base64), c => '%' + c.charCodeAt(0).toString(16).padStart(2, '0')).join('');
    return JSON.parse(decodeURIComponent(utf8));
  } catch {
    return {};
  }
}

/** Issuer, audience, authorized party, expiry and nonce (OpenID Connect Core §3.1.3.7). */
function validateIdToken(idToken: string, issuer: string, nonce: string) {
  const c = jwtPayload(idToken);
  const audience = Array.isArray(c.aud) ? (c.aud as string[]) : [String(c.aud ?? '')];
  if (c.iss !== issuer) throw new Error('ID token issuer mismatch');
  if (!audience.includes(config.clientId)) throw new Error('ID token audience is not this app');
  if (audience.length > 1 && c.azp !== config.clientId) throw new Error('ID token azp is not this app');
  if (typeof c.exp !== 'number' || (c.exp + 30) * 1000 < Date.now()) throw new Error('ID token expired');
  if (c.nonce !== nonce) throw new Error('ID token nonce mismatch');
}

export async function signIn(): Promise<Tokens | undefined> {
  const d = await getDiscovery();
  const nonce = Crypto.randomUUID();
  const request = new AuthSession.AuthRequest({
    clientId: config.clientId,
    redirectUri: config.redirectUri,
    scopes: config.scope.split(' '),
    responseType: AuthSession.ResponseType.Code,
    usePKCE: true, // S256 challenge; expo-auth-session adds state and checks it on return
    extraParams: { nonce },
  });
  const result = await request.promptAsync(d, { preferEphemeralSession: false }); // share the browser's Nexid session
  if (result.type !== 'success') {
    if (result.type === 'error') throw new Error(result.error?.description ?? result.error?.code ?? 'Sign-in failed');
    return undefined; // cancelled
  }
  const response = await AuthSession.exchangeCodeAsync(
    { clientId: config.clientId, code: result.params.code, redirectUri: config.redirectUri, extraParams: { code_verifier: request.codeVerifier ?? '' } },
    d,
  );
  if (!response.idToken) throw new Error('No ID token: request the openid scope');
  const issuer = (d.discoveryDocument as { issuer?: string } | undefined)?.issuer ?? config.issuer;
  validateIdToken(response.idToken, issuer, nonce);
  const tokens = toTokens(response);
  await saveTokens(tokens);
  return tokens;
}

/** An access token with more than 60 s left, renewing first if needed. Concurrent callers share one renewal. */
export async function freshToken(force = false): Promise<string> {
  const tokens = await loadTokens();
  if (!tokens) throw new SessionEndedError('Not signed in.');
  if (!force && tokens.expiresAt - Date.now() > RENEW_BEFORE_MS) return tokens.accessToken;
  renewal ??= renew(tokens).finally(() => (renewal = undefined));
  return (await renewal).accessToken;
}

async function renew(tokens: Tokens): Promise<Tokens> {
  if (!tokens.refreshToken) {
    await saveTokens(undefined, 'No refresh token: request offline_access and allow refresh tokens for the application.');
    throw new SessionEndedError('No refresh token.');
  }
  try {
    const response = await AuthSession.refreshAsync({ clientId: config.clientId, refreshToken: tokens.refreshToken }, await getDiscovery());
    const renewed = toTokens(response, tokens);
    await saveTokens(renewed);
    return renewed;
  } catch (error) {
    if (error instanceof AuthSession.TokenError && error.code === 'invalid_grant') {
      // The Nexid session was signed out, revoked or timed out; the account was disabled; the user lost the
      // application; or the refresh token expired or was already used.
      const reason = error.description ?? 'The refresh token was refused.';
      await saveTokens(undefined, reason);
      throw new SessionEndedError(reason);
    }
    throw error; // Nexid unreachable: keep the tokens, the next call retries
  }
}

/** Treats the access token as expired, so the next call renews it first (testing). */
export async function expireNow() {
  const tokens = await loadTokens();
  if (tokens) await saveTokens({ ...tokens, expiresAt: 0 });
}

/** Calls the Orders API with a fresh access token; a 401 forces one renewal and one retry. */
export async function callApi(method: 'GET' | 'POST', path: string): Promise<{ status: number; body: string }> {
  const send = async (token: string) => {
    try {
      const response = await fetch(config.ordersApi + path, { method, headers: { Authorization: `Bearer ${token}`, Accept: 'application/json' } });
      return { status: response.status, body: await response.text() };
    } catch (error) {
      throw new Error(`Orders API not reachable at ${config.ordersApi} (${String(error)}). On Android: adb reverse its port.`);
    }
  };
  const first = await send(await freshToken());
  if (first.status !== 401) return first;
  // Expired in flight, or the API's clock is ahead: renew once and repeat. A second 401 is shown as is.
  return send(await freshToken(true));
}

/**
 * Revokes the refresh token (RFC 7009, public client), forgets the tokens and ends the browser's Nexid session
 * (RP-initiated logout).
 */
export async function signOut() {
  const tokens = await loadTokens();
  await saveTokens(undefined);
  if (!tokens) return;
  const d = await getDiscovery();
  if (tokens.refreshToken && d.revocationEndpoint) {
    await AuthSession.revokeAsync({ clientId: config.clientId, token: tokens.refreshToken, tokenTypeHint: AuthSession.TokenTypeHint.RefreshToken }, d).catch(
      () => undefined, // best effort: the end-session request also ends the Nexid session
    );
  }
  if (d.endSessionEndpoint) {
    const query = new URLSearchParams({ id_token_hint: tokens.idToken, post_logout_redirect_uri: config.postLogoutRedirectUri, client_id: config.clientId });
    await WebBrowser.openAuthSessionAsync(`${d.endSessionEndpoint}?${query}`, config.postLogoutRedirectUri);
  }
}
