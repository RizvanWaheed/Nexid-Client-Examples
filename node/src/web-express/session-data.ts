import 'express-session';

/** What the web example keeps in its server-side session (express-session, signed cookie). */
declare module 'express-session' {
  interface SessionData {
    login?: { codeVerifier: string; state: string; nonce: string; returnTo: string };
    tokens?: { idToken?: string; accessToken: string; refreshToken?: string; expiresAt: number };
    claims?: Record<string, unknown>;
  }
}
