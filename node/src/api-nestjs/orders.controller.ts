import { Controller, ForbiddenException, Get, Header, InternalServerErrorException, NotFoundException, Param, Post, Req, UseGuards } from '@nestjs/common';
import type { Request } from 'express';
import { AccessGuard, Access } from './access.guard.js';
import { AuthGuard } from './auth.guard.js';
import { AuthzService } from './authz.service.js';
import type { Caller } from './caller.js';
import { OrderStore, type Order } from './order-store.service.js';
import { Permission, PermissionGuard } from './permission.guard.js';

type AuthedRequest = Request & { caller: Caller };

/** The caller's address for the decision context (context.ip); IPv4-mapped IPv6 becomes plain IPv4. */
function clientIp(req: Request): string | undefined {
  return req.ip?.replace(/^::ffff:/, '');
}

@Controller('orders')
@UseGuards(AuthGuard, PermissionGuard, AccessGuard)
export class OrdersController {
  constructor(private readonly store: OrderStore, private readonly authz: AuthzService) {}

  @Get()
  @Permission('order:read')
  list(): Order[] {
    return this.store.all();
  }

  @Get(':id')
  @Access('read', 'order')
  get(@Param('id') id: string): Order {
    const order = this.store.find(id);
    if (!order) throw new NotFoundException();
    return order;
  }

  /** RBAC role AND ABAC limit (binding "order-approval"): the resource properties go to the decision point. */
  @Post(':id/approve')
  async approve(@Param('id') id: string, @Req() req: AuthedRequest): Promise<Order> {
    const order = this.store.find(id);
    if (!order) throw new NotFoundException();
    const decision = await this.authz.evaluate(req.caller, 'approve', { type: 'order', id, properties: OrderStore.properties(order) }, { ip: clientIp(req) });
    if (!decision.decision) throw new ForbiddenException({ title: `Not allowed to approve order ${id}.`, reason: decision.context?.reason_admin?.['en'] ?? decision.context?.error, decisionId: decision.context?.id });
    return this.store.approve(order);
  }

  /**
   * What the caller may do with one order, decided by Nexid in one AuthZEN batch. Public clients (mobile apps, SPAs)
   * cannot ask Nexid themselves (authz.check is for confidential clients), so they ask the API. Hints for the UI only:
   * every action is decided again when it is called.
   */
  @Get(':id/actions')
  async actions(@Param('id') id: string, @Req() req: AuthedRequest): Promise<{ order: string; actions: { name: string; allowed: boolean; decisionId: string | null; obligations: string[] }[] }> {
    const order = this.store.find(id);
    if (!order) throw new NotFoundException();
    const detailed = { type: 'order', id, properties: OrderStore.properties(order) };
    const names = ['read', 'approve', 'export'];
    const decisions = await this.authz.evaluateMany(req.caller,
      [{ action: 'read', resource: { type: 'order', id } }, { action: 'approve', resource: detailed }, { action: 'export', resource: detailed }],
      { ip: clientIp(req) });
    return {
      order: id,
      actions: names.map((name, i) => ({
        name,
        allowed: decisions[i]?.decision === true,
        decisionId: decisions[i]?.context?.id ?? null,
        obligations: (decisions[i]?.context?.obligations ?? []).map(o => o.id),
      })),
    };
  }

  /** Obligations come with a permit and must be honoured (here: watermark), or the request refused. */
  @Get(':id/export')
  @Header('Content-Type', 'text/csv')
  async export(@Param('id') id: string, @Req() req: AuthedRequest): Promise<string> {
    const order = this.store.find(id);
    if (!order) throw new NotFoundException();
    const decision = await this.authz.evaluate(req.caller, 'export', { type: 'order', id, properties: OrderStore.properties(order) }, { ip: clientIp(req) });
    if (!decision.decision) throw new ForbiddenException({ title: `Not allowed to export order ${id}.`, decisionId: decision.context?.id });
    const lines: string[] = [];
    for (const obligation of decision.context?.obligations ?? []) {
      if (obligation.id !== 'watermark') throw new InternalServerErrorException(`Unsupported obligation ${obligation.id}.`);
      lines.push(`# ${String(obligation.arguments?.['text'] ?? 'Confidential')}`);
    }
    lines.push('id,customer,department,amount,status', `${order.id},${order.customer},${order.department},${order.amount},${order.status}`);
    return lines.join('\n') + '\n';
  }
}
