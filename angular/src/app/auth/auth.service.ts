import { Injectable, computed, inject, signal } from '@angular/core';
import { ErrorResponse, InMemoryWebStorage, User, UserManager, WebStorageStateStore } from 'oidc-client-ts';
import { AppSettingsService } from '../config/app-settings.service';
import { AuthStatus } from './auth-status';
import { SessionEndedError } from './session-ended-error';
import { SignInState } from './sign-in-state';
import { TokenEvent } from './token-event';

/** sessionStorage marker (not a secret): the tab was signed in, so a reload signs in again without a click. */
const SIGNED_IN_MARKER = 'nexid.example.signed-in';
/** Minimum pause between two renewal attempts started by the timer, after a failure. */
const RETRY_AFTER_MS = 15_000;

/**
 * Sign-in and token lifetime for the SPA, on top of oidc-client-ts.
 *
 * Token expiry is handled in four places, all through one renewal at a time (`renew`):
 * 1. Ahead of expiry: oidc-client-ts raises "access token expiring" `renewBeforeSeconds` before `exp`; a one-second
 *    timer also catches it after the laptop slept or the tab was throttled, and retries after a network failure.
 * 2. Before each API call: `accessToken()` renews first when the token has less than `renewBeforeSeconds` left.
 * 3. After a 401 from the API: the interceptor renews once and repeats the request.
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
@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly settings = inject(AppSettingsService);
  private manager?: UserManager;
  private renewing?: Promise<User>;
  private lastAttempt = 0;
  private redirecting?: Promise<void>;

  readonly user = signal<User | null>(null);
  readonly status = signal<AuthStatus>('signed-out');
  readonly sessionEndReason = signal<string | null>(null);
  readonly events = signal<readonly TokenEvent[]>([]);
  /** Lifetime the current access token was issued with, in seconds (Nexid: 15 minutes). */
  readonly tokenLifetime = signal(0);
  /** Current time, updated every second, for the countdown. */
  readonly now = signal(Date.now());

  readonly signedIn = computed(() => this.user() !== null);
  readonly secondsLeft = computed(() => Math.max(0, Math.floor((this.user()?.expires_at ?? 0) - this.now() / 1000)));

  private get um(): UserManager {
    if (!this.manager) throw new Error('AuthService.init() has not run.');
    return this.manager;
  }

  /** Runs once before the app starts (app.config.ts). */
  async init(): Promise<void> {
    const s = this.settings.value;
    const proxied = `${location.origin}${s.issuerProxyPath}`;
    this.manager = new UserManager({
      authority: s.issuer,
      // Endpoints given explicitly, so no discovery request is needed from the browser: front-channel endpoints at the
      // issuer, back-channel ones through the same-origin proxy. The ID token's iss is still checked against s.issuer.
      metadata: {
        issuer: s.issuer,
        authorization_endpoint: `${s.issuer}/connect/authorize`,
        end_session_endpoint: `${s.issuer}/connect/endsession`,
        token_endpoint: `${proxied}/connect/token`,
        userinfo_endpoint: `${proxied}/connect/userinfo`,
        revocation_endpoint: `${proxied}/connect/revoke`,
      },
      client_id: s.clientId,
      redirect_uri: `${location.origin}/callback`,
      post_logout_redirect_uri: `${location.origin}/`,
      response_type: 'code',
      scope: s.scope,
      userStore: new WebStorageStateStore({ store: new InMemoryWebStorage() }),
      stateStore: new WebStorageStateStore({ store: window.sessionStorage }),
      automaticSilentRenew: false,
      accessTokenExpiringNotificationTimeInSeconds: s.renewBeforeSeconds,
      loadUserInfo: true,
    });

    this.manager.events.addAccessTokenExpiring(() => {
      this.log('expiring', `Access token expires in under ${s.renewBeforeSeconds} s.`);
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
    }
  }

  /** Redirects to Nexid. Only the first call counts: the page is leaving anyway. */
  signIn(returnUrl = '/'): Promise<void> {
    if (this.redirecting) return this.redirecting;
    const state: SignInState = { returnUrl };
    this.redirecting = this.um.signinRedirect({ state }).catch((error: unknown) => {
      this.redirecting = undefined;
      throw error;
    });
    return this.redirecting;
  }

  /** Callback page: exchanges the code for tokens; returns where to go next. */
  async completeSignIn(): Promise<string> {
    const user = await this.um.signinRedirectCallback();
    sessionStorage.setItem(SIGNED_IN_MARKER, '1');
    this.accept(user, 'signed-in', `Signed in. Access token valid for ${user.expires_in ?? '?'} s.`);
    return (user.state as SignInState | undefined)?.returnUrl ?? '/';
  }

  /**
   * A valid access token for an API call: renews first when fewer than `minValidity` seconds are left.
   * Throws SessionEndedError when the user must sign in again.
   */
  async accessToken(minValidity = this.settings.value.renewBeforeSeconds): Promise<string> {
    const user = this.user();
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
    const current = this.user();
    if (!current) return;
    const copy = User.fromStorageString(current.toStorageString());
    copy.expires_at = Math.floor(Date.now() / 1000) - 1;
    await this.um.storeUser(copy);
    this.user.set(copy);
    this.log('expired', 'Access token marked as expired (test). The next API call renews it first.');
  }

  /** Revokes the refresh token, then ends the Nexid session (RP-initiated logout). */
  async signOut(): Promise<void> {
    const idToken = this.user()?.id_token;
    sessionStorage.removeItem(SIGNED_IN_MARKER);
    try {
      await this.um.revokeTokens(['refresh_token']);
    } catch {
      // Already expired or revoked: nothing to do.
    }
    await this.um.signoutRedirect({ id_token_hint: idToken });
  }

  log(kind: TokenEvent['kind'], text: string): void {
    this.events.update(list => [{ at: new Date(), kind, text }, ...list].slice(0, 40));
  }

  private tick(): void {
    this.now.set(Date.now());
    const user = this.user();
    if (!user || this.status() !== 'signed-in' || this.renewing) return;
    if ((user.expires_in ?? 0) <= this.settings.value.renewBeforeSeconds && Date.now() - this.lastAttempt > RETRY_AFTER_MS) {
      this.renewInBackground('timer');
    }
  }

  private renewInBackground(reason: string): void {
    this.renew(reason).catch(() => undefined); // failures are logged; SessionEndedError already updated the state
  }

  private async refresh(reason: string): Promise<User> {
    this.lastAttempt = Date.now();
    if (!this.user()?.refresh_token) {
      throw this.endSession('No refresh token. Request offline_access and allow refresh tokens for the application.');
    }
    this.status.set('renewing');
    this.log('renew', `Renewing the access token (${reason})…`);
    try {
      const user = await this.um.signinSilent(); // refresh_token grant, through the proxy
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
      this.status.set('signed-in');
      this.log('error', `Renewal failed: ${error instanceof Error ? error.message : String(error)}. Retrying shortly.`);
      throw error;
    }
  }

  private accept(user: User, kind: TokenEvent['kind'], text: string): void {
    this.user.set(user);
    this.tokenLifetime.set(user.expires_in ?? 0);
    this.status.set('signed-in');
    this.sessionEndReason.set(null);
    this.log(kind, text);
  }

  private endSession(reason: string): SessionEndedError {
    void this.um.removeUser();
    sessionStorage.removeItem(SIGNED_IN_MARKER);
    this.user.set(null);
    this.status.set('session-ended');
    this.sessionEndReason.set(reason);
    this.log('ended', `Session ended: ${reason}`);
    return new SessionEndedError(reason);
  }
}
