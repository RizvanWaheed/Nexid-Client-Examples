import 'reflect-metadata';
import '../shared/settings.js';
import { NestFactory } from '@nestjs/core';
import { optional, settings } from '../shared/settings.js';
import { AppModule } from './app.module.js';

// Orders API in NestJS (http://localhost:7102) — same contract as the .NET Orders API (7002):
//   GET /orders (permission order:read) · GET /orders/:id (AuthZEN read) · POST /orders/:id/approve · GET /orders/:id/export
//   GET /documents/:id (ReBAC view) · GET /me
const app = await NestFactory.create(AppModule);
// The browser SPAs (examples/node/spa :7103, examples/angular :7403, examples/react :7503) call this API directly.
app.enableCors({ origin: optional('ORDERS_API_CORS_ORIGINS', 'http://localhost:7103,http://localhost:7403,http://localhost:7503')!.split(','), allowedHeaders: ['Authorization', 'Content-Type'] });
await app.listen(7102);
console.log(`NestJS Orders API on http://localhost:7102 (issuer ${settings.issuer})`);
