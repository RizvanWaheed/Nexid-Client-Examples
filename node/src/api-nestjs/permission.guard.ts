import { ForbiddenException, Injectable, SetMetadata, type CanActivate, type ExecutionContext } from '@nestjs/common';
import { Reflector } from '@nestjs/core';
import type { Request } from 'express';
import { AuthzService } from './authz.service.js';
import type { Caller } from './caller.js';

const PERMISSION = 'nexid:permission';

/** Coarse check from the caller's entitlements, e.g. @Permission('order:read'). */
export const Permission = (permission: string) => SetMetadata(PERMISSION, permission);

@Injectable()
export class PermissionGuard implements CanActivate {
  constructor(private readonly reflector: Reflector, private readonly authz: AuthzService) {}

  async canActivate(context: ExecutionContext): Promise<boolean> {
    const permission = this.reflector.get<string | undefined>(PERMISSION, context.getHandler());
    if (!permission) return true;
    const request = context.switchToHttp().getRequest<Request & { caller: Caller }>();
    const entitlements = await this.authz.entitlements(request.caller);
    if (!AuthzService.hasPermission(entitlements, permission)) throw new ForbiddenException(`Permission ${permission} required (entitlements from ${entitlements.source}).`);
    return true;
  }
}
