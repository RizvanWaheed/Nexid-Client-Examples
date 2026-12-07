/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Nexid issuer (authority), e.g. https://id.example.com. */
  readonly VITE_NEXID_ISSUER: string;
  /** Client id of the application's OAuth client (type Single page). */
  readonly VITE_NEXID_CLIENT_ID: string;
  /** Scopes requested at sign-in; offline_access is needed for a refresh token. */
  readonly VITE_NEXID_SCOPE: string;
  /** Base URL of the API; only requests to it carry the access token. */
  readonly VITE_API_URL: string;
  /** Same-origin path forwarded to the issuer (token, userinfo, revocation). */
  readonly VITE_NEXID_PROXY_PATH: string;
  /** Renew the access token when it has fewer seconds left than this. */
  readonly VITE_RENEW_BEFORE_SECONDS: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
