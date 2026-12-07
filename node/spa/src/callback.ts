import { userManager } from './auth';

// Completes the authorization code flow (state, PKCE and nonce are checked by oidc-client-ts), then returns home.
// The in-memory user store does not survive the redirect, so the user is handed over through sessionStorage once.
try {
  const user = await userManager.signinRedirectCallback();
  sessionStorage.setItem('nexid-example-handoff', user.toStorageString());
  location.replace('/');
} catch (error) {
  document.body.textContent = `Sign-in failed: ${error instanceof Error ? error.message : String(error)}`;
}
