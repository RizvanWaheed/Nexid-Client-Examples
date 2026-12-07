// Development proxy of `ng serve`. Nexid's endpoints send no CORS headers, so the browser cannot POST to
// {issuer}/connect/token from http://localhost:7403. The SPA reaches the back-channel endpoints (token, userinfo,
// revocation) through the same-origin path /nexid; authorize and end session are redirects and go to Nexid directly.
// In production, the reverse proxy in front of the SPA does the same (see docs: Configuring single-page applications).
import { exampleEnv, need } from './scripts/example-env.mjs';

const issuer = need(exampleEnv(), 'NEXID_ISSUER').replace(/\/$/, '');

export default {
  '/nexid': { target: issuer, changeOrigin: true, secure: issuer.startsWith('https://'), pathRewrite: { '^/nexid': '' } },
};
