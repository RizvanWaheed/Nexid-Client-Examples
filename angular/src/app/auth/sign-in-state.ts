/** Carried through the authorization request (oidc-client-ts keeps it with the PKCE verifier) and back. */
export interface SignInState {
  readonly returnUrl: string;
}
