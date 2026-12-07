/** Build-time settings, from import.meta.env (vite.config.ts and .env files). All public: no secret ever goes here. */
export const settings = {
  issuer: import.meta.env.VITE_NEXID_ISSUER,
  clientId: import.meta.env.VITE_NEXID_CLIENT_ID,
  scope: import.meta.env.VITE_NEXID_SCOPE,
  apiUrl: import.meta.env.VITE_API_URL,
  issuerProxyPath: import.meta.env.VITE_NEXID_PROXY_PATH,
  renewBeforeSeconds: Number(import.meta.env.VITE_RENEW_BEFORE_SECONDS),
} as const;
