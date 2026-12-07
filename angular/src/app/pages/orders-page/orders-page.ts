import { Component, inject, signal } from '@angular/core';
import { ApiResult } from '../../orders/api-result';
import { OrdersApiService } from '../../orders/orders-api.service';

/** Calls the Orders API; the interceptor takes care of the token. */
@Component({
  selector: 'app-orders-page',
  templateUrl: './orders-page.html',
  styleUrl: './orders-page.scss',
})
export class OrdersPage {
  private readonly api = inject(OrdersApiService);

  protected readonly calls = [
    { path: '/me', method: 'GET' },
    { path: '/orders', method: 'GET' },
    { path: '/orders/o-1001', method: 'GET' },
    { path: '/orders/o-1001/approve', method: 'POST' },
    { path: '/orders/o-1002/approve', method: 'POST' },
    { path: '/documents/q3-forecast', method: 'GET' },
  ] as const;

  protected readonly results = signal<readonly ApiResult[]>([]);

  protected call(path: string, method: 'GET' | 'POST'): void {
    this.api.call(path, method).subscribe(result => this.results.update(list => [result, ...list].slice(0, 10)));
  }
}
