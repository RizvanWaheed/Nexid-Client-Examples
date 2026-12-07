/** Where the user stands: signed out, signed in, renewing the access token, or the Nexid session has ended. */
export type AuthStatus = 'signed-out' | 'signed-in' | 'renewing' | 'session-ended';
