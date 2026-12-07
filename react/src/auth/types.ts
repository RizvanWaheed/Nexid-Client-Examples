import type { User } from 'oidc-client-ts';

/** Where the user stands: signed out, signed in, renewing the access token, or the Nexid session has ended. */
export type AuthStatus = 'signed-out' | 'signed-in' | 'renewing' | 'session-ended';

/** One line of the token log shown on the page. */
export interface TokenEvent {
  readonly at: Date;
  readonly kind: 'signed-in' | 'expiring' | 'renew' | 'renewed' | 'expired' | 'error' | 'ended' | 'restore' | 'api';
  readonly text: string;
}

/** What components read (useAuth). Replaced, never mutated, so React sees every change. */
export interface AuthSnapshot {
  readonly ready: boolean;
  readonly user: User | null;
  readonly status: AuthStatus;
  readonly sessionEndReason: string | null;
  readonly events: readonly TokenEvent[];
  /** Lifetime the current access token was issued with, in seconds (Nexid: 15 minutes). */
  readonly tokenLifetime: number;
  /** Seconds until the access token expires; updated every second. */
  readonly secondsLeft: number;
}

/** Carried through the authorization request and back. */
export interface SignInState {
  readonly returnUrl: string;
}

/** Thrown when no valid token can be had any more: the user must sign in again. */
export class SessionEndedError extends Error {
  constructor(reason: string) {
    super(reason);
    this.name = 'SessionEndedError';
  }
}
