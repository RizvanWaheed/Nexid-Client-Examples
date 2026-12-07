// Reads examples/.env (written by `python3 examples/seed/seed.py`) merged with the process environment.
// Shared by write-config.mjs and proxy.conf.mjs. No dependency: KEY=value lines, # comments, optional quotes.
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const file = resolve(import.meta.dirname, '../../.env');

/** @returns {Record<string, string>} */
export function exampleEnv() {
  /** @type {Record<string, string>} */
  const values = {};
  if (existsSync(file)) {
    for (const line of readFileSync(file, 'utf8').split(/\r?\n/)) {
      const match = /^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$/.exec(line);
      if (!match || line.trimStart().startsWith('#')) continue;
      values[match[1]] = match[2].replace(/^(['"])(.*)\1$/, '$2');
    }
  }
  return { ...values, ...Object.fromEntries(Object.entries(process.env).filter(([, v]) => v !== undefined)) };
}

/** @param {Record<string, string>} env @param {string} key */
export function need(env, key) {
  const value = env[key];
  if (!value) throw new Error(`${key} is not set. Run python3 examples/seed/seed.py first (it writes examples/.env).`);
  return value;
}
