import { Injectable } from '@angular/core';
import { AppSettings } from './app-settings';

const DEFAULTS = {
  scope: 'openid profile email roles groups offline_access',
  issuerProxyPath: '/nexid',
  renewBeforeSeconds: 60,
};

/**
 * Loads /config.json before the app starts (provideAppInitializer). Run-time configuration lets one build run in every
 * environment: the deployment writes config.json, nothing is compiled in. `npm run config` writes it from examples/.env.
 */
@Injectable({ providedIn: 'root' })
export class AppSettingsService {
  private settings?: AppSettings;

  get value(): AppSettings {
    if (!this.settings) throw new Error('config.json is not loaded yet.');
    return this.settings;
  }

  async load(): Promise<void> {
    const response = await fetch('/config.json', { cache: 'no-store' });
    if (!response.ok) throw new Error(`config.json: HTTP ${response.status}. Run "npm run config" (it reads examples/.env).`);
    const raw = (await response.json()) as Partial<AppSettings>;
    for (const key of ['issuer', 'clientId', 'apiUrl'] as const) {
      if (!raw[key]) throw new Error(`config.json: "${key}" is missing.`);
    }
    this.settings = { ...DEFAULTS, ...raw } as AppSettings;
  }
}
