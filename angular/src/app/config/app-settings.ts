/** Run-time settings of the SPA, read from /config.json at start-up. Every value is public: no secret ever goes here. */
export interface AppSettings {
  /** Nexid issuer (authority), for example https://id.example.com. The ID token's `iss` must equal it. */
  readonly issuer: string;
  /** Client id of the application's OAuth client (type Single page). */
  readonly clientId: string;
  /** Scopes requested at sign-in. `offline_access` is needed for a refresh token. */
  readonly scope: string;
  /** Base URL of the API the SPA calls with the access token; only requests to it get the token. */
  readonly apiUrl: string;
  /** Same-origin path forwarded to the issuer, for the back-channel endpoints (token, userinfo, revocation). */
  readonly issuerProxyPath: string;
  /** Renew the access token when it has fewer seconds left than this (on a timer and before each API call). */
  readonly renewBeforeSeconds: number;
}
