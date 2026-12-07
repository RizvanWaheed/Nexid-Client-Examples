import { Injectable } from '@nestjs/common';

export interface Order { id: string; customer: string; department: string; amount: number; status: string }

/** In-memory orders. The data is illustrative; the access decisions are real. */
@Injectable()
export class OrderStore {
  private readonly orders = new Map<string, Order>([
    ['o-1001', { id: 'o-1001', customer: 'Contoso', department: 'finance', amount: 2500, status: 'open' }],
    ['o-1002', { id: 'o-1002', customer: 'Fabrikam', department: 'finance', amount: 25000, status: 'open' }],
    ['o-1003', { id: 'o-1003', customer: 'Northwind', department: 'sales', amount: 800, status: 'open' }],
  ]);

  all(): Order[] { return [...this.orders.values()]; }

  find(id: string): Order | undefined { return this.orders.get(id); }

  approve(order: Order): Order { const approved = { ...order, status: 'approved' }; this.orders.set(order.id, approved); return approved; }

  /** Resource properties for ABAC (department, amount) and RBAC (scope /org/acme/{department}). */
  static properties(order: Order): Record<string, unknown> {
    return { department: order.department, amount: order.amount, scope: `/org/acme/${order.department}` };
  }
}
