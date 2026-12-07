import { ErrorResponse, InMemoryWebStorage, User, UserManager, WebStorageStateStore } from 'oidc-client-ts';
import { settings } from '../config/settings';
import { SessionEndedError, type AuthSnapshot, type SignInState, type TokenEvent } from './types';

/** sessionStorage marker (not a secret): the tab was signed in, so a reload signs in again without a click. */
const SIGNED_IN_MARKER = 'nexid.example.signed-in';
/** Minimum pause between two renewal attempts started by the timer, after a failure. */
const RETRY_AFTER_MS = 15_000;

/**
 * Sign-in and token lifetime for the SPA, on top of oidc-client-ts. A plain store (subscribe + getSnapshot) that React
 * reads with useSyncExternalStore, so the logic does not depend on component lifecycles or StrictMode double effects.
 *
 * Token expiry is handled in four places, all through one renewal at a time (`renew`):
 * 1. Ahead of expiry: oidc-client-ts raises "access token expiring" `renewBeforeSeconds` before `exp`; a one-second
 *    timer also catches it after the laptop slept or the tab was throttled, and retries after a network failure.
 * 2. Before each API call: `accessToken()` renews first when the token has less than `renewBeforeSeconds` left.
 * 3. After a 401 from the API: `apiFetch` renews once and repeats the request.
 * 4. When Nexid refuses the refresh token (`invalid_grant`): the sign-in session has ended, so the tokens are dropped
 *    and the page offers to sign in again. Nothing is retried.
 *
 * Why one renewal at a time: Nexid rotates refresh tokens, so every refresh returns a new one and the old one stops
 * working. Two parallel refreshes with the same token would make the second fail. That is also why
 * `automaticSilentRenew` is off: the library's own renewal would run beside ours.
 *
 * Tokens live in memory only (lost on reload; a reload signs in again through Nexid's session cookie, without a
 * prompt). Only the short-lived PKCE verifier and state use sessionStorage. Never put tokens in localStorage.
 */
class AuthClient {
  private readonly manager: UserManager;
  private readonly listeners = new Set<() => void>();
  private initializing?: Promise<void>;
  private completing?: Promise<string>;
  private renewing?: Promise<User>;
  private lastAttempt = 0;
  private redirecting?: Promise<void>;
  private snapshot: AuthSnapshot = {
    ready: false,
    user: null,
    status: 'signed-out',
    sessionEndReason: null,
    events: [],
    tokenLifetime: 0,
    secondsLeft: 0,
  };

  constructor() {
    const proxied = `${location.origin}${settings.issuerProxyPath}`;
    this.manager = new UserManager({
      authority: settings.issuer,
      // Endpoints given explicitly, so no discovery request is needed from the browser: front-channel endpoints at the
      // issuer, back-channel ones through the same-origin proxy. The ID token's iss is still checked against the issuer.
      metadata: {
        issuer: settings.issuer,
        authorization_endpoint: `${settings.issuer}/connect/authorize`,
        end_session_endpoint: `${settings.issuer}/connect/endsession`,
        token_endpoint: `${proxied}/connect/token`,
        userinfo_endpoint: `${proxied}/connect/userinfo`,
        revocation_endpoint: `${proxied}/connect/revoke`,
      },
      client_id: settings.clientId,
      redirect_uri: `${location.origin}/callback`,
      post_logout_redirect_uri: `${location.origin}/`,
      response_type: 'code',
      scope: settings.scope,
      userStore: new WebStorageStateStore({ store: new InMemoryWebStorage() }),
      stateStore: new WebStorageStateStore({ store: window.sessionStorage }),
      automaticSilentRenew: false,
      accessTokenExpiringNotificationTimeInSeconds: settings.renewBeforeSeconds,
      loadUserInfo: true,
    });
  }

  // ----- store (useSyncExternalStore)
  readonly subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  readonly getSnapshot = (): AuthSnapshot => this.snapshot;

  private set(change: Partial<AuthSnapshot>): void {
    const next = { ...this.snapshot, ...change };
    next.secondsLeft = Math.max(0, Math.floor((next.user?.expires_at ?? 0) - Date.now() / 1000));
    this.snapshot = next;
    for (const listener of this.listeners) listener();
  }

  // ----- lifecycle
  /** Runs once (AuthProvider); safe to call again. */
  init(): Promise<void> {
    this.initializing ??= this.start();
    return this.initializing;
  }

  private async start(): Promise<void> {
    this.manager.events.addAccessTokenExpiring(() => {
      this.log('expiring', `Access token expires in under ${settings.renewBeforeSeconds} s.`);
      this.renewInBackground('expiring');
    });
    this.manager.events.addAccessTokenExpired(() => this.log('expired', 'Access token expired.'));
    setInterval(() => this.tick(), 1000);
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') this.tick();
    });

    if (location.pathname !== '/callback' && sessionStorage.getItem(SIGNED_IN_MARKER)) {
      this.log('restore', 'Page reloaded: tokens were in memory only. Signing in again through the Nexid session.');
      await this.signIn(location.pathname + location.search);
      return;
    }
    this.set({ ready: true });
  }

  /** Redirects to Nexid. Only the first call counts: the page is leaving anyway. */
  signIn(returnUrl = '/'): Promise<void> {
    if (this.redirecting) return this.redirecting;
    const state: SignInState = { returnUrl };
    this.redirecting = this.manager.signinRedirect({ state }).catch((error: unknown) => {
      this.redirecting = undefined;
      throw error;
    });
    return this.redirecting;
  }

  /** Callback page: exchanges the code for tokens; returns where to go next. Runs once even under StrictMode. */
  completeSignIn(): Promise<string> {
    this.completing ??= (async () => {
      const user = await this.manager.signinRedirectCallback();
      sessionStorage.setItem(SIGNED_IN_MARKER, '1');
      this.accept(user, 'signed-in', `Signed in. Access token valid for ${user.expires_in ?? '?'} s.`);
      return (user.state as SignInState | undefined)?.returnUrl ?? '/';
    })();
    return this.completing;
  }

  /**
   * A valid access token for an API call: renews first when fewer than `minValidity` seconds are left.
   * Throws SessionEndedError when the user must sign in again.
   */
  async accessToken(minValidity = settings.renewBeforeSeconds): Promise<string> {
    const user = this.snapshot.user;
    if (!user) throw new SessionEndedError('Not signed in.');
    if ((user.expires_in ?? 0) > minValidity) return user.access_token;
    return (await this.renew('before an API call')).access_token;
  }

  /** Renews with the refresh token. Concurrent callers share one request. */
  renew(reason: string): Promise<User> {
    this.renewing ??= this.refresh(reason).finally(() => (this.renewing = undefined));
    return this.renewing;
  }

  /** For testing: treat the access token as expired now, so the next API call must renew first. */
  async expireNow(): Promise<void> {
    const current = this.snapshot.user;
    if (!current) return;
    const copy = User.fromStorageString(current.toStorageString());
    copy.expires_at = Math.floor(Date.now() / 1000) - 1;
    await this.manager.storeUser(copy);
    this.set({ user: copy });
    this.log('expired', 'Access token marked as expired (test). The next API call renews it first.');
  }

  /** Revokes the refresh token, then ends the Nexid session (RP-initiated logout). */
  async signOut(): Promise<void> {
    const idToken = this.snapshot.user?.id_token;
    sessionStorage.removeItem(SIGNED_IN_MARKER);
    try {
      await this.manager.revokeTokens(['refresh_token']);
    } catch {
      // Already expired or revoked: nothing to do.
    }
    await this.manager.signoutRedirect({ id_token_hint: idToken });
  }

  log(kind: TokenEvent['kind'], text: string): void {
    this.set({ events: [{ at: new Date(), kind, text }, ...this.snapshot.events].slice(0, 40) });
  }

  // ----- internals
  private tick(): void {
    this.set({}); // refreshes secondsLeft
    const { user, status } = this.snapshot;
    if (!user || status !== 'signed-in' || this.renewing) return;
    if ((user.expires_in ?? 0) <= settings.renewBeforeSeconds && Date.now() - this.lastAttempt > RETRY_AFTER_MS) {
      this.renewInBackground('timer');
    }
  }

  private renewInBackground(reason: string): void {
    this.renew(reason).catch(() => undefined); // failures are logged; SessionEndedError already updated the state
  }

  private async refresh(reason: string): Promise<User> {
    this.lastAttempt = Date.now();
    if (!this.snapshot.user?.refresh_token) {
      throw this.endSession('No refresh token. Request offline_access and allow refresh tokens for the application.');
    }
    this.set({ status: 'renewing' });
    this.log('renew', `Renewing the access token (${reason})…`);
    try {
      const user = await this.manager.signinSilent(); // refresh_token grant, through the proxy
      if (!user) throw new Error('No tokens returned.');
      this.accept(user, 'renewed', `Renewed: new access token valid for ${user.expires_in ?? '?'} s, new refresh token.`);
      return user;
    } catch (error) {
      if (error instanceof ErrorResponse && error.error === 'invalid_grant') {
        // Nexid's reasons: the session was signed out, revoked or timed out; the account was disabled; the user lost
        // the application; MFA is now required; or the refresh token expired or was already used.
        throw this.endSession(error.error_description ?? 'The refresh token was refused.');
      }
      // Network error or Nexid briefly unavailable: keep the current token while it lasts; the timer retries.
      this.set({ status: 'signed-in' });
      this.log('error', `Renewal failed: ${error instanceof Error ? error.message : String(error)}. Retrying shortly.`);
      throw error;
    }
  }

  private accept(user: User, kind: TokenEvent['kind'], text: string): void {
    this.set({ ready: true, user, tokenLifetime: user.expires_in ?? 0, status: 'signed-in', sessionEndReason: null });
    this.log(kind, text);
  }

  private endSession(reason: string): SessionEndedError {
    void this.manager.removeUser();
    sessionStorage.removeItem(SIGNED_IN_MARKER);
    this.set({ user: null, status: 'session-ended', sessionEndReason: reason });
    this.log('ended', `Session ended: ${reason}`);
    return new SessionEndedError(reason);
  }
}

/** The one client of the app. */
export const auth = new AuthClient();
