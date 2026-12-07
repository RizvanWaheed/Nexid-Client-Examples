import { existsSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';

/**
 * Loads examples/.env (written by examples/seed/seed.py) into process.env without overriding variables that are
 * already set, then exposes typed accessors. Every example imports this module first.
 */
function findEnvFile(start: string): string | undefined {
  for (let dir = resolve(start); ; dir = dirname(dir)) {
    for (const candidate of [join(dir, '.env'), join(dir, 'examples', '.env')]) {
      if (existsSync(candidate)) return candidate;
    }
    if (dirname(dir) === dir) return undefined;
  }
}

const envFile = findEnvFile(process.cwd());
if (envFile) process.loadEnvFile(envFile); // Node >= 21.7; existing variables are kept

export function required(key: string): string {
  const value = process.env[key];
  if (!value) throw new Error(`${key} is not set. Run \`python3 examples/seed/seed.py\` against the running stack, or set it in the environment.`);
  return value;
}

export function optional(key: string, fallback?: string): string | undefined {
  return process.env[key] || fallback;
}

export const settings = {
  /** Public origin of Nexid: OIDC issuer and gateway of every API. */
  get issuer(): string { return required('NEXID_ISSUER').replace(/\/$/, ''); },
  get tenant(): string { return optional('NEXID_TENANT', 'acme')!; },
  /** Plain HTTP is accepted only for loopback hosts (the local development stack). */
  get issuerIsLocal(): boolean {
    const host = new URL(this.issuer).hostname;
    return host === 'localhost' || host === '127.0.0.1' || host === '[::1]';
  },
  /** Orders API of this stack (NestJS, port 7102). Set ORDERS_API_URL=http://localhost:7002 to use the .NET API. */
  get ordersApi(): string { return optional('ORDERS_API_URL', 'http://localhost:7102')!.replace(/\/$/, ''); },
  envFile,
};
