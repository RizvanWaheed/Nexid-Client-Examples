import { ForbiddenException, Injectable, SetMetadata, type CanActivate, type ExecutionContext } from '@nestjs/common';
import { Reflector } from '@nestjs/core';
import type { Request } from 'express';
import { AuthzService } from './authz.service.js';
import type { Caller } from './caller.js';

const ACCESS = 'nexid:access';

/** Fine-grained AuthZEN check on the resource named by the route parameter `id`, e.g. @Access('view', 'document'). */
export const Access = (action: string, resourceType: string) => SetMetadata(ACCESS, { action, resourceType });

@Injectable()
export class AccessGuard implements CanActivate {
  constructor(private readonly reflector: Reflector, private readonly authz: AuthzService) {}

  async canActivate(context: ExecutionContext): Promise<boolean> {
    const access = this.reflector.get<{ action: string; resourceType: string } | undefined>(ACCESS, context.getHandler());
    if (!access) return true;
    const request = context.switchToHttp().getRequest<Request & { caller: Caller }>();
    const id = String(request.params['id'] ?? '*');
    const decision = await this.authz.evaluate(request.caller, access.action, { type: access.resourceType, id });
    if (!decision.decision) throw new ForbiddenException({ title: `Not allowed to ${access.action} ${access.resourceType} ${id}.`, decisionId: decision.context?.id });
    return true;
  }
}
