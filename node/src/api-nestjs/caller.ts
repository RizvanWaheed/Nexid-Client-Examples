import type { JWTPayload } from 'jose';

/** The validated access token of the caller, attached to the request by AuthGuard. */
export interface Caller extends JWTPayload {
  sub?: string;
  client_id?: string;
  azp?: string;
  scope?: string;
  tenant_id?: string;
  groups?: string | string[];
  authz_mode?: string;
  [claim: string]: unknown;
}

/** AuthZEN subject: user:{sub} for user tokens, client:{client_id} for client-credentials tokens. */
export function subjectOf(caller: Caller): { type: 'user' | 'client'; id: string; properties?: Record<string, unknown> } {
  const client = caller.client_id ?? caller.azp;
  const properties: Record<string, unknown> = {};
  if (caller.tenant_id) properties['tenant_id'] = caller.tenant_id;
  if (caller.groups) properties['groups'] = ([] as string[]).concat(caller.groups);
  const props = Object.keys(properties).length ? { properties } : {};
  if (caller.sub && caller.sub !== client) return { type: 'user', id: caller.sub, ...props };
  return { type: 'client', id: client ?? 'unknown', ...props };
}

export function list(value: unknown): string[] {
  if (value === undefined || value === null) return [];
  if (Array.isArray(value)) return value.map(String);
  if (typeof value === 'string') {
    try { const parsed = JSON.parse(value); if (Array.isArray(parsed)) return parsed.map(String); } catch { /* plain string */ }
    return [value];
  }
  return [String(value)];
}
