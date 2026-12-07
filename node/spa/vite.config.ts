import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { defineConfig, loadEnv } from 'vite';

// Reads examples/.env (written by the seed) and exposes ONLY the public values to the browser bundle:
// the issuer, the SPA's client id and the Orders API URL. Secrets in that file never reach the browser.
export default defineConfig(({ mode }) => {
  const examples = resolve(import.meta.dirname, '../..');
  const env = { ...(existsSync(resolve(examples, '.env')) ? loadEnv(mode, examples, '') : {}), ...process.env };
  const need = (key: string) => {
    const value = env[key];
    if (!value) throw new Error(`${key} is not set. Run python3 examples/seed/seed.py first.`);
    return value;
  };
  const issuer = need('NEXID_ISSUER').replace(/\/$/, '');
  // Nexid's public endpoints send no CORS headers, so the browser cannot POST to {issuer}/connect/token from another
  // origin. The SPA reaches the back-channel endpoints (token, userinfo) through this same-origin proxy; the
  // front-channel ones (authorize, end session) are plain redirects and go to Nexid directly.
  const proxy = { '/nexid': { target: issuer, changeOrigin: true, rewrite: (path: string) => path.replace(/^\/nexid/, '') } };
  return {
    server: { port: 7103, strictPort: true, host: 'localhost', proxy },
    preview: { port: 7103, strictPort: true, host: 'localhost', proxy },
    define: {
      __NEXID_ISSUER__: JSON.stringify(issuer),
      __NEXID_SPA_CLIENT_ID__: JSON.stringify(need('NEXID_SPA_CLIENT_ID')),
      __ORDERS_API_URL__: JSON.stringify((env['ORDERS_API_URL'] ?? 'http://localhost:7102').replace(/\/$/, '')),
    },
    build: { rollupOptions: { input: { main: resolve(import.meta.dirname, 'index.html'), callback: resolve(import.meta.dirname, 'callback.html') } } },
  };
});
