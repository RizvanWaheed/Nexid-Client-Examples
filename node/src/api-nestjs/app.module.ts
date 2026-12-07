import { Module } from '@nestjs/common';
import { AccessGuard } from './access.guard.js';
import { AuthGuard } from './auth.guard.js';
import { AuthzService } from './authz.service.js';
import { DocumentsController } from './documents.controller.js';
import { MeController } from './me.controller.js';
import { OrderStore } from './order-store.service.js';
import { OrdersController } from './orders.controller.js';
import { PermissionGuard } from './permission.guard.js';
import { TokenVerifier } from './token-verifier.service.js';

@Module({
  controllers: [OrdersController, DocumentsController, MeController],
  providers: [OrderStore, TokenVerifier, AuthzService, AuthGuard, PermissionGuard, AccessGuard],
})
export class AppModule {}
