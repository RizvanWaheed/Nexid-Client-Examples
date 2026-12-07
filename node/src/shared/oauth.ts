import * as client from 'openid-client';
import { required, settings } from './settings.js';

/**
 * OpenID Connect discovery for a client of Nexid. Plain HTTP is allowed only for the local stack
 * (openid-client refuses http:// issuers unless told otherwise).
 */
export async function discover(clientId: string, clientSecret?: string): Promise<client.Configuration> {
  const options = settings.issuerIsLocal ? { execute: [client.allowInsecureRequests] } : undefined;
  return client.discovery(new URL(settings.issuer), clientId, clientSecret, undefined, options);
}

/** A client-credentials token reused until a minute before it expires (Nexid issues 15-minute access tokens). */
export class CachedClientCredentials {
  private token?: { value: string; renewAt: number };
  private pending?: Promise<string>;

  constructor(private readonly clientIdKey: string, private readonly clientSecretKey: string, private readonly scope?: string) {}

  async get(): Promise<string> {
    if (this.token && Date.now() < this.token.renewAt) return this.token.value;
    this.pending ??= this.fetch().finally(() => { this.pending = undefined; });
    return this.pending;
  }

  private async fetch(): Promise<string> {
    const config = await discover(required(this.clientIdKey), required(this.clientSecretKey));
    const response = await client.clientCredentialsGrant(config, this.scope ? { scope: this.scope } : {});
    const lifetime = (response.expires_in ?? 900) * 1000;
    this.token = { value: response.access_token, renewAt: Date.now() + Math.max(lifetime - 60_000, lifetime / 2) };
    return response.access_token;
  }
}
