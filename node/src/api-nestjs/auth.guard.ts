import { Injectable, UnauthorizedException, type CanActivate, type ExecutionContext } from '@nestjs/common';
import type { Request, Response } from 'express';
import type { Caller } from './caller.js';
import { TokenVerifier } from './token-verifier.service.js';

/**
 * Requires a valid Nexid access token (Authorization: Bearer …) and attaches it to the request as `caller`.
 * A 401 carries `WWW-Authenticate: Bearer` (RFC 6750), with `error="invalid_token"` when a token was sent but refused
 * (expired, wrong issuer or type, unknown client), so a client knows a new token may help.
 */
@Injectable()
export class AuthGuard implements CanActivate {
  constructor(private readonly verifier: TokenVerifier) {}

  async canActivate(context: ExecutionContext): Promise<boolean> {
    const http = context.switchToHttp();
    const request = http.getRequest<Request & { caller?: Caller }>();
    const response = http.getResponse<Response>();
    const [scheme, token] = (request.headers.authorization ?? '').split(' ');
    if (scheme?.toLowerCase() !== 'bearer' || !token) {
      response.setHeader('WWW-Authenticate', 'Bearer');
      throw new UnauthorizedException('Bearer token required.');
    }
    try {
      request.caller = await this.verifier.verify(token);
    } catch (error) {
      response.setHeader('WWW-Authenticate', 'Bearer error="invalid_token"');
      throw error;
    }
    return true;
  }
}
