import { Controller, Get, Req, UseGuards } from '@nestjs/common';
import type { Request } from 'express';
import { AuthGuard } from './auth.guard.js';
import { AuthzService } from './authz.service.js';
import { subjectOf, type Caller } from './caller.js';

@Controller('me')
@UseGuards(AuthGuard)
export class MeController {
  constructor(private readonly authz: AuthzService) {}

  @Get()
  async me(@Req() req: Request & { caller: Caller }): Promise<unknown> {
    return {
      subject: subjectOf(req.caller),
      client: req.caller.client_id ?? req.caller.azp,
      scopes: req.caller.scope,
      entitlements: await this.authz.entitlements(req.caller),
    };
  }
}
