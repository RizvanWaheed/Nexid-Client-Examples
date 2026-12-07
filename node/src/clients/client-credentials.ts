import '../shared/settings.js';
import { CachedClientCredentials } from '../shared/oauth.js';
import { decodePayload } from '../shared/jwt.js';
import { settings } from '../shared/settings.js';

// Machine-to-machine: client credentials (Machine client "Examples · Orders worker", subject client:{id}, role order_viewer).
//   npm run client-credentials
const token = await new CachedClientCredentials('NEXID_WORKER_CLIENT_ID', 'NEXID_WORKER_CLIENT_SECRET').get();
console.log('Access token claims:', JSON.stringify(decodePayload(token), null, 2));

for (const [method, path] of [['GET', '/me'], ['GET', '/orders'], ['POST', '/orders/o-1001/approve']] as const) {
  try {
    const response = await fetch(settings.ordersApi + path, { method, headers: { Authorization: `Bearer ${token}` } });
    // Expected: /me and /orders 200 (role order_viewer); approve 403 (no approver role for machines)
    console.log(`\n${method} ${path} → ${response.status}\n${await response.text()}`);
  } catch (error) {
    console.log(`\n${method} ${path} → Orders API not reachable at ${settings.ordersApi}: ${error instanceof Error ? error.message : error}`);
  }
}
