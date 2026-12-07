import '../shared/settings.js';
import { randomUUID } from 'node:crypto';
import { required } from '../shared/settings.js';

// SCIM 2.0 provisioning (joiner → mover → leaver) against {issuer}/scim/v2/{tenant} with the bearer token nxscim_….
//   npm run scim [-- --keep]
const base = required('NEXID_SCIM_URL').replace(/\/$/, '');
const token = required('NEXID_SCIM_TOKEN');
const USER = 'urn:ietf:params:scim:schemas:core:2.0:User';
const ENTERPRISE = 'urn:ietf:params:scim:schemas:extension:enterprise:2.0:User';
const GROUP = 'urn:ietf:params:scim:schemas:core:2.0:Group';
const PATCH = 'urn:ietf:params:scim:api:messages:2.0:PatchOp';

async function scim<T = Record<string, unknown>>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${base}/${path}`, {
    method,
    headers: { Authorization: `Bearer ${token}`, Accept: 'application/scim+json', ...(body ? { 'Content-Type': 'application/scim+json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await response.text();
  if (!response.ok) {
    const error = text ? JSON.parse(text) as { scimType?: string; detail?: string } : {};
    throw new Error(`${method} ${path} → ${response.status}: ${[error.scimType, error.detail].filter(Boolean).join(' ') || text}`);
  }
  return (text ? JSON.parse(text) : {}) as T;
}

const patch = (...Operations: object[]) => ({ schemas: [PATCH], Operations });
const userName = `scim.node.${randomUUID().slice(0, 8)}@acme.test`;

const config = await scim<{ patch?: { supported: boolean }; filter?: { supported: boolean; maxResults: number } }>('GET', 'ServiceProviderConfig');
console.log(`ServiceProviderConfig: patch=${config.patch?.supported}, filter=${config.filter?.supported} (max ${config.filter?.maxResults})`);

const created = await scim<{ id: string }>('POST', 'Users', {
  schemas: [USER, ENTERPRISE], userName, externalId: `HR-${Date.now() % 100000}`, active: true, displayName: 'Nico Node',
  name: { givenName: 'Nico', familyName: 'Node' }, emails: [{ value: userName, type: 'work', primary: true }],
  [ENTERPRISE]: { department: 'sales' },
});
console.log(`Created ${userName} (id ${created.id})`);

const found = await scim<{ Resources?: { id: string }[] }>('GET', `Users?filter=${encodeURIComponent(`userName eq "${userName}"`)}&count=1`);
console.log(`Filter userName eq → ${found.Resources?.[0]?.id}`);

await scim('PATCH', `Users/${created.id}`, patch({ op: 'replace', path: `${ENTERPRISE}:department`, value: 'finance' }));
console.log('Mover: department → finance');

const group = await scim<{ id: string; displayName: string }>('POST', 'Groups', { schemas: [GROUP], displayName: `scim-node-${randomUUID().slice(0, 6)}`, members: [{ value: created.id }] });
console.log(`Group ${group.displayName} with the user as member`);
await scim('PATCH', `Groups/${group.id}`, patch({ op: 'remove', path: `members[value eq "${created.id}"]` }));

await scim('PATCH', `Users/${created.id}`, patch({ op: 'replace', value: { active: false } }));
console.log('Leaver: active=false (suspended; sessions and grants revoked)');

if (!process.argv.includes('--keep')) {
  await scim('DELETE', `Groups/${group.id}`);
  await scim('DELETE', `Users/${created.id}`);
  console.log('Deleted the group and deprovisioned the user');
}
