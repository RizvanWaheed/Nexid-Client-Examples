import '../shared/settings.js';
import { CachedClientCredentials } from '../shared/oauth.js';
import { optional, required, settings } from '../shared/settings.js';

// Nexid Authorization from Node with plain fetch (any AuthZEN 1.0 client works):
//   decisions with authz.check (client "Examples · Orders API"), management reads with authz.read ("Examples · Authorization admin").
//   npm run authz
const check = new CachedClientCredentials('NEXID_API_CLIENT_ID', 'NEXID_API_CLIENT_SECRET', 'authz.check');
const read = new CachedClientCredentials('NEXID_AUTHZ_ADMIN_CLIENT_ID', 'NEXID_AUTHZ_ADMIN_CLIENT_SECRET', 'authz.read authz.check');

async function post(token: CachedClientCredentials, path: string, body: unknown): Promise<any> {
  const response = await fetch(settings.issuer + path, {
    method: 'POST', body: JSON.stringify(body),
    headers: { Authorization: `Bearer ${await token.get()}`, 'Content-Type': 'application/json' },
  });
  if (!response.ok) return { decision: false, status: response.status, error: await response.text() }; // fail closed
  return response.json();
}

const users = { alice: required('EXAMPLE_ALICE_ID'), bob: required('EXAMPLE_BOB_ID'), carol: required('EXAMPLE_CAROL_ID') };
const orders = [
  { id: 'o-1001', department: 'finance', amount: 2500 },
  { id: 'o-1002', department: 'finance', amount: 25000 },
  { id: 'o-1003', department: 'sales', amount: 800 },
];

console.log('AuthZEN /access/v1/evaluations — one batch per user (read · approve · export on each order)\n');
for (const [name, id] of Object.entries(users)) {
  const evaluations = orders.flatMap(o => ['read', 'approve', 'export'].map(action => ({
    action: { name: action },
    resource: { type: 'order', id: o.id, properties: { department: o.department, amount: o.amount, scope: `/org/acme/${o.department}` } },
  })));
  const batch = await post(check, '/access/v1/evaluations', { subject: { type: 'user', id }, context: { ip: '203.0.113.10' }, evaluations });
  const results: { decision: boolean; context?: { obligations?: { id: string }[] } }[] = batch.evaluations ?? [];
  const cells = orders.map((o, i) => `${o.id}: ${[0, 1, 2].map(j => {
    const r = results[i * 3 + j];
    return (r?.decision ? '✔' : '✘') + (r?.context?.obligations?.length ? '+' + r.context.obligations.map(x => x.id).join(',') : '');
  }).join(' ')}`);
  console.log(`${name.padEnd(6)} ${cells.join('   ')}`);
}

const revision = Number(optional('NEXID_AUTHZ_REBAC_REVISION', '0'));
const edit = await post(check, '/access/v1/evaluation', {
  subject: { type: 'user', id: users.alice }, action: { name: 'edit' }, resource: { type: 'document', id: 'q3-forecast' },
  options: { consistency: { mode: 'at_least_as_fresh', atLeastRevision: revision } },
});
console.log(`\nalice edit document q3-forecast (at least as fresh as revision ${revision}): ${edit.decision ? '✔' : '✘'}`);

const lookup = await post(read, '/v1/rebac/lookup-resources', { resourceType: 'document', permission: 'view', subject: `user:${users.bob}` });
console.log('\nReBAC lookup-resources — documents bob can view:', JSON.stringify(lookup));

const explain = await post(read, '/v1/decision/explain', {
  subject: { type: 'user', id: users.alice }, action: { name: 'approve' },
  resource: { type: 'order', id: 'o-1002', properties: { department: 'finance', amount: 25000, scope: '/org/acme/finance' } },
});
console.log('\nExplain — why may alice not approve o-1002 (25 000)?\n' + JSON.stringify(explain, null, 2));
