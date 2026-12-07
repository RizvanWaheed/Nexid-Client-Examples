// Writes public/config.json, the run-time configuration of the SPA, from examples/.env.
// Only public values go in: the issuer, the SPA's client id, the scopes and the API URL. The file is served next to
// index.html, so the same build can be deployed to any environment by replacing config.json (see README.md).
import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { exampleEnv, need } from './example-env.mjs';

const env = exampleEnv();
const config = {
  issuer: need(env, 'NEXID_ISSUER').replace(/\/$/, ''),
  clientId: need(env, 'NEXID_SPA_CLIENT_ID'),
  scope: 'openid profile email roles groups offline_access',
  apiUrl: (env['ORDERS_API_URL'] ?? 'http://localhost:7102').replace(/\/$/, ''),
  issuerProxyPath: '/nexid',
  renewBeforeSeconds: Number(env['SPA_RENEW_BEFORE_SECONDS'] ?? 60),
};
const target = resolve(import.meta.dirname, '../public/config.json');
writeFileSync(target, JSON.stringify(config, null, 2) + '\n');
console.log(`config.json → ${target}\n${JSON.stringify(config, null, 2)}`);
