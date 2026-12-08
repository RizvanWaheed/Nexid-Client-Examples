/** Returns a bearer token. In browsers and apps, return the signed-in user's token from your OIDC library. */
export type TokenProvider = () => string | Promise<string>;

/**
 * OAuth 2.0 client credentials with caching, for server-to-server use only.
 * Never ship a client secret to a browser or mobile app.
 */
export function clientCredentials(options: {
  tokenUrl: string; clientId: string; clientSecret: string; scopes?: string[]; fetch?: typeof fetch;
}): TokenProvider {
  let token = '';
  let expires = 0;
  let pending: Promise<string> | null = null;
  const doFetch = options.fetch ?? fetch;

  const refresh = async (): Promise<string> => {
    const body = new URLSearchParams({ grant_type: 'client_credentials', client_id: options.clientId, client_secret: options.clientSecret });
    if (options.scopes?.length) body.set('scope', options.scopes.join(' '));
    const res = await doFetch(options.tokenUrl, { method: 'POST', body, headers: { 'Content-Type': 'application/x-www-form-urlencoded' } });
    if (!res.ok) throw new Error(`Token endpoint returned ${res.status}`);
    const json = (await res.json()) as { access_token: string; expires_in?: number };
    token = json.access_token;
    expires = Date.now() + (json.expires_in ?? 300) * 1000;
    return token;
  };

  return () => {
    if (token && expires - Date.now() > 60_000) return token;
    pending ??= refresh().finally(() => (pending = null));
    return pending;
  };
}
