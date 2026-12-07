import { InMemoryWebStorage, UserManager, WebStorageStateStore } from 'oidc-client-ts';

const proxied = `${location.origin}/nexid`; // vite.config.ts: same-origin proxy to the issuer

/**
 * The SPA's OIDC client. Tokens stay in memory (lost on reload, renewed silently with the refresh token while the page
 * lives); only the short-lived sign-in state (PKCE verifier, nonce) uses sessionStorage. Never store tokens in
 * localStorage: any script on the origin could read them.
 */
export const userManager = new UserManager({
  authority: __NEXID_ISSUER__,
  // Endpoints given explicitly (no discovery fetch): front-channel at the issuer, back-channel through the proxy.
  // oidc-client-ts still checks that the ID token's iss equals this issuer.
  metadata: {
    issuer: __NEXID_ISSUER__,
    authorization_endpoint: `${__NEXID_ISSUER__}/connect/authorize`,
    end_session_endpoint: `${__NEXID_ISSUER__}/connect/endsession`,
    token_endpoint: `${proxied}/connect/token`,
    userinfo_endpoint: `${proxied}/connect/userinfo`,
    revocation_endpoint: `${proxied}/connect/revoke`,
  },
  client_id: __NEXID_SPA_CLIENT_ID__,
  redirect_uri: `${location.origin}/callback.html`,
  post_logout_redirect_uri: `${location.origin}/`,
  response_type: 'code',
  scope: 'openid profile email roles groups offline_access',
  userStore: new WebStorageStateStore({ store: new InMemoryWebStorage() }),
  stateStore: new WebStorageStateStore({ store: window.sessionStorage }),
  automaticSilentRenew: true,      // refresh_token grant (Nexid rotates refresh tokens for public clients)
  loadUserInfo: true,
});
