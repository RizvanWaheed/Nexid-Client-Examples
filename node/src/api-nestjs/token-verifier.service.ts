import { Injectable, UnauthorizedException } from '@nestjs/common';
import { createRemoteJWKSet, jwtVerify, type JWTVerifyGetKey } from 'jose';
import { required, settings } from '../shared/settings.js';
import type { Caller } from './caller.js';

/**
 * Validates Nexid access tokens offline: signature against the published JWKS (cached, refreshed on unknown kid),
 * issuer, expiry, typ "at+jwt" (RFC 9068 — ID tokens are refused) and the calling client. Nexid user access tokens carry
 * no audience unless an authz.* scope was requested, so the API identifies its callers by client_id / azp.
 */
@Injectable()
export class TokenVerifier {
  private jwks?: JWTVerifyGetKey;
  private readonly allowedClients = new Set(required('ORDERS_API_ALLOWED_CLIENTS').split(',').map(s => s.trim()).filter(Boolean));

  async verify(token: string): Promise<Caller> {
    this.jwks ??= await this.loadJwks();
    try {
      const { payload } = await jwtVerify<Caller>(token, this.jwks, { issuer: settings.issuer, typ: 'at+jwt', clockTolerance: 30 });
      const client = payload.client_id ?? payload.azp;
      if (!client || !this.allowedClients.has(client)) throw new UnauthorizedException(`Client ${client ?? '(none)'} may not call this API.`);
      return payload;
    } catch (error) {
      if (error instanceof UnauthorizedException) throw error;
      throw new UnauthorizedException(error instanceof Error ? error.message : 'Invalid token.');
    }
  }

  private async loadJwks(): Promise<JWTVerifyGetKey> {
    const discovery = await fetch(`${settings.issuer}/.well-known/openid-configuration`);
    if (!discovery.ok) throw new UnauthorizedException(`OpenID discovery failed (${discovery.status}).`);
    const { jwks_uri } = (await discovery.json()) as { jwks_uri: string };
    return createRemoteJWKSet(new URL(jwks_uri), { cooldownDuration: 30_000, cacheMaxAge: 10 * 60_000 });
  }
}
