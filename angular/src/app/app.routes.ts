import { Routes } from '@angular/router';
import { authGuard } from './auth/auth.guard';
import { CallbackPage } from './pages/callback-page/callback-page';
import { HomePage } from './pages/home-page/home-page';
import { OrdersPage } from './pages/orders-page/orders-page';

export const routes: Routes = [
  { path: '', component: HomePage, title: 'Nexid · Angular SPA' },
  { path: 'orders', component: OrdersPage, canActivate: [authGuard], title: 'Orders · Nexid Angular SPA' },
  { path: 'callback', component: CallbackPage, title: 'Signing in…' },
  { path: '**', redirectTo: '' },
];
