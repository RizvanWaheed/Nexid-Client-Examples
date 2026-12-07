import { Injectable, Logger } from '@nestjs/common';
import { CachedClientCredentials } from '../shared/oauth.js';
import { settings } from '../shared/settings.js';
import { list, subjectOf, type Caller } from './caller.js';

export interface Decision {
  decision: boolean;
  context?: { id?: string; reason_admin?: Record<string, string>; obligations?: { id: string; arguments?: Record<string, unknown> }[]; error?: string };
}

export interface Entitlements {
  source: 'token' | 'api' | 'unavailable';
  roles: string[];
  groups: string[];
  permissions: string[];
  deniedPermissions: string[];
  attributes: Record<string, unknown>;
}

/**
 * Nexid Authorization from Node: AuthZEN decisions (POST /access/v1/evaluation) and entitlements (token claims when the
 * tenant delivers them by token, otherwise GET /v1/decision/entitlements/{subject}), with this API's own
 * client-credentials token (scope authz.check). Fails closed: any error is a deny / empty entitlements.
 */
@Injectable()
export class AuthzService {
  private readonly logger = new Logger(AuthzService.name);
  private readonly token = new CachedClientCredentials('NEXID_API_CLIENT_ID', 'NEXID_API_CLIENT_SECRET', 'authz.check');

  async evaluate(caller: Caller, action: string, resource: { type: string; id: string; properties?: Record<string, unknown> },
    context?: Record<string, unknown>): Promise<Decision> {
    try {
      const response = await this.call('/access/v1/evaluation', {
        method: 'POST',
        body: JSON.stringify({ subject: subjectOf(caller), action: { name: action }, resource, context }),
      });
      if (!response.ok) return { decision: false, context: { error: `decision point answered ${response.status}` } };
      return (await response.json()) as Decision;
    } catch (error) {
      this.logger.warn(`Decision failed (deny): ${error instanceof Error ? error.message : error}`);
      return { decision: false, context: { error: 'decision point unavailable' } };
    }
  }

  /** AuthZEN batch (POST /access/v1/evaluations): one decision per item, in order; any failure denies every item. */
  async evaluateMany(caller: Caller, items: { action: string; resource: { type: string; id: string; properties?: Record<string, unknown> } }[],
    context?: Record<string, unknown>): Promise<Decision[]> {
    const denied = (error: string) => items.map((): Decision => ({ decision: false, context: { error } }));
    try {
      const response = await this.call('/access/v1/evaluations', {
        method: 'POST',
        body: JSON.stringify({ subject: subjectOf(caller), context, evaluations: items.map(i => ({ action: { name: i.action }, resource: i.resource })) }),
      });
      if (!response.ok) return denied(`decision point answered ${response.status}`);
      const body = (await response.json()) as { evaluations?: Decision[] };
      return items.map((_, i) => body.evaluations?.[i] ?? { decision: false, context: { error: 'missing evaluation' } });
    } catch (error) {
      this.logger.warn(`Batch decision failed (deny): ${error instanceof Error ? error.message : error}`);
      return denied('decision point unavailable');
    }
  }

  async entitlements(caller: Caller): Promise<Entitlements> {
    if (caller.authz_mode === 'token') {
      return {
        source: 'token',
        roles: list(caller['authz_roles']), groups: list(caller['authz_groups']),
        permissions: list(caller['authz_permissions']), deniedPermissions: list(caller['authz_denied']),
        attributes: typeof caller['authz_attributes'] === 'string' ? JSON.parse(caller['authz_attributes'] as string) : (caller['authz_attributes'] as Record<string, unknown> ?? {}),
      };
    }
    const subject = subjectOf(caller);
    try {
      const response = await this.call(`/v1/decision/entitlements/${encodeURIComponent(`${subject.type}:${subject.id}`)}`);
      if (!response.ok) throw new Error(`entitlements API answered ${response.status}`);
      const e = (await response.json()) as Partial<Entitlements>;
      return { source: 'api', roles: e.roles ?? [], groups: e.groups ?? [], permissions: e.permissions ?? [], deniedPermissions: e.deniedPermissions ?? [], attributes: e.attributes ?? {} };
    } catch (error) {
      this.logger.warn(`Entitlements unavailable (empty set): ${error instanceof Error ? error.message : error}`);
      return { source: 'unavailable', roles: [], groups: [], permissions: [], deniedPermissions: [], attributes: {} };
    }
  }

  /** "order:read" (at scope "/"), granted by a role or group grant and not denied by a group grant. */
  static hasPermission(e: Entitlements, permission: string, scope = '/'): boolean {
    const [type, action] = permission.split(':');
    const matches = (granted: string) => {
      const [pattern = '', at = '/'] = granted.split('@');
      const [t, a] = pattern.split(':');
      return (t === '*' || t === type) && (a === '*' || a === action) && (at === '/' || at === scope || scope.startsWith(at.replace(/\/$/, '') + '/'));
    };
    return e.permissions.some(matches) && !e.deniedPermissions.some(matches);
  }

  private async call(path: string, init: RequestInit = {}): Promise<Response> {
    return fetch(settings.issuer + path, {
      ...init,
      headers: { Authorization: `Bearer ${await this.token.get()}`, 'Content-Type': 'application/json', Accept: 'application/json' },
      signal: AbortSignal.timeout(2000),
    });
  }
}
