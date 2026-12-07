import react from '@vitejs/plugin-react';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { defineConfig, loadEnv } from 'vite';

// Build-time configuration. The app reads import.meta.env.VITE_* (src/vite-env.d.ts). In your own app those come from
// .env files or the CI environment (see .env.example); here they are filled from examples/.env, which the seed writes,
// so the example runs without copying ids around. Only public values reach the bundle.
export default defineConfig(({ mode }) => {
  const examples = resolve(import.meta.dirname, '..');
  const env = {
    ...(existsSync(resolve(examples, '.env')) ? loadEnv(mode, examples, '') : {}),
    ...loadEnv(mode, import.meta.dirname, 'VITE_'),
    ...process.env,
  };
  /** First non-empty value among the keys (the VITE_* name, then the examples/.env name), else the fallback. */
  const pick = (keys: string[], fallback?: string) => {
    const value = keys.map(key => env[key]).find(Boolean) ?? fallback;
    if (!value) throw new Error(`${keys[0]} is not set. Run python3 examples/seed/seed.py first (it writes examples/.env).`);
    return value;
  };
  const issuer = pick(['VITE_NEXID_ISSUER', 'NEXID_ISSUER']).replace(/\/$/, '');
  const proxyPath = pick(['VITE_NEXID_PROXY_PATH'], '/nexid');
  const values: Record<string, string> = {
    VITE_NEXID_ISSUER: issuer,
    VITE_NEXID_CLIENT_ID: pick(['VITE_NEXID_CLIENT_ID', 'NEXID_SPA_CLIENT_ID']),
    VITE_NEXID_SCOPE: pick(['VITE_NEXID_SCOPE'], 'openid profile email roles groups offline_access'),
    VITE_API_URL: pick(['VITE_API_URL', 'ORDERS_API_URL'], 'http://localhost:7102').replace(/\/$/, ''),
    VITE_NEXID_PROXY_PATH: proxyPath,
    VITE_RENEW_BEFORE_SECONDS: pick(['VITE_RENEW_BEFORE_SECONDS', 'SPA_RENEW_BEFORE_SECONDS'], '60'),
  };

  // Nexid's endpoints send no CORS headers: token, userinfo and revocation go through this same-origin proxy.
  // Production: the reverse proxy in front of the SPA forwards the same path (docs: Configuring single-page applications).
  const proxy = {
    [proxyPath]: {
      target: issuer,
      changeOrigin: true,
      secure: issuer.startsWith('https://'),
      rewrite: (path: string) => path.slice(proxyPath.length),
    },
  };

  return {
    plugins: [react()],
    server: { port: 7503, strictPort: true, host: 'localhost', proxy },
    preview: { port: 7503, strictPort: true, host: 'localhost', proxy },
    define: Object.fromEntries(Object.entries(values).map(([k, v]) => [`import.meta.env.${k}`, JSON.stringify(v)])),
  };
});
