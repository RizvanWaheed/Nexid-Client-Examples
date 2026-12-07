import '../shared/settings.js';
import './session-data.js';
import { randomBytes } from 'node:crypto';
import express, { type Request, type Response, type NextFunction } from 'express';
import session from 'express-session';
import * as client from 'openid-client';
import { claimsTable, e, page } from '../shared/html.js';
import { decodePayload } from '../shared/jwt.js';
import { discover } from '../shared/oauth.js';
import { required, settings } from '../shared/settings.js';

// Server-side web app (http://localhost:7101) signing in with the "Examples · Orders web" client:
// authorization code + PKCE + client secret (openid-client), tokens in the server-side session, refresh before expiry,
// calls to the Orders API (NestJS on 7102 by default), RP-initiated logout.
const port = 7101;
const redirectUri = `http://localhost:${port}/callback`;
const config = await discover(required('NEXID_WEB_CLIENT_ID'), required('NEXID_WEB_CLIENT_SECRET'));
const scope = 'openid profile email roles groups offline_access authz.entitlements';

const app = express();
app.use(express.urlencoded({ extended: false }));
app.use(session({
  name: 'nexid-example-node',
  secret: process.env['SESSION_SECRET'] ?? randomBytes(32).toString('hex'), // set SESSION_SECRET to survive restarts
  resave: false,
  saveUninitialized: false,
  cookie: { httpOnly: true, sameSite: 'lax', secure: !settings.issuerIsLocal, maxAge: 8 * 3600_000 },
}));

/** Refreshes the access token a minute before it expires; ends the session if Nexid refuses. */
async function freshTokens(req: Request): Promise<boolean> {
  const tokens = req.session.tokens;
  if (!tokens) return false;
  if (Date.now() < tokens.expiresAt - 60_000) return true;
  if (!tokens.refreshToken) return false;
  try {
    const renewed = await client.refreshTokenGrant(config, tokens.refreshToken);
    req.session.tokens = {
      idToken: renewed.id_token ?? tokens.idToken,
      accessToken: renewed.access_token,
      refreshToken: renewed.refresh_token ?? tokens.refreshToken, // Nexid rotates refresh tokens
      expiresAt: Date.now() + (renewed.expires_in ?? 900) * 1000,
    };
    return true;
  } catch (error) {
    console.warn('Refresh refused, ending the session:', error instanceof Error ? error.message : error);
    delete req.session.tokens;
    delete req.session.claims;
    return false;
  }
}

function requireSignIn(req: Request, res: Response, next: NextFunction): void {
  freshTokens(req).then(ok => (ok ? next() : res.redirect('/login')), next);
}

/** Double-submit anti-forgery token for the POST forms, kept in the session. */
function csrfToken(req: Request): string {
  const s = req.session as typeof req.session & { csrf?: string };
  s.csrf ??= randomBytes(16).toString('hex');
  return s.csrf;
}

function checkCsrf(req: Request, res: Response, next: NextFunction): void {
  const expected = (req.session as typeof req.session & { csrf?: string }).csrf;
  if (!expected || req.body?.csrf !== expected) { res.status(400).send('Invalid anti-forgery token.'); return; }
  next();
}

app.get('/', async (req, res) => {
  if (!req.session.tokens || !(await freshTokens(req))) {
    res.send(page('Nexid · Node web app', `
      <h1>Nexid example · Express web app (openid-client)</h1>
      <p>Authorization code + PKCE + client secret; the tokens stay on the server.</p>
      <p><a href="/login"><button>Sign in with Nexid</button></a></p>
      <p class="muted">alice@acme.test, bob@acme.test or carol@acme.test — password EXAMPLE_USER_PASSWORD.</p>`));
    return;
  }
  res.send(signedIn(req));
});

app.get('/login', async (req, res) => {
  const codeVerifier = client.randomPKCECodeVerifier();
  const login = { codeVerifier, state: client.randomState(), nonce: client.randomNonce(), returnTo: '/' };
  req.session.login = login;
  const url = client.buildAuthorizationUrl(config, {
    redirect_uri: redirectUri,
    scope,
    code_challenge: await client.calculatePKCECodeChallenge(codeVerifier),
    code_challenge_method: 'S256',
    state: login.state,
    nonce: login.nonce,
  });
  req.session.save(() => res.redirect(url.href));
});

app.get('/callback', async (req, res, next) => {
  const login = req.session.login;
  if (!login) { res.redirect('/'); return; }
  try {
    const current = new URL(req.originalUrl, `http://localhost:${port}`);
    const tokens = await client.authorizationCodeGrant(config, current, {
      pkceCodeVerifier: login.codeVerifier, expectedState: login.state, expectedNonce: login.nonce, idTokenExpected: true,
    });
    const idClaims = tokens.claims() ?? {};
    const userInfo = await client.fetchUserInfo(config, tokens.access_token, String(idClaims.sub));
    delete req.session.login;
    req.session.regenerate(err => { // new session id after sign-in (session fixation)
      if (err) { next(err); return; }
      req.session.tokens = {
        idToken: tokens.id_token, accessToken: tokens.access_token, refreshToken: tokens.refresh_token,
        expiresAt: Date.now() + (tokens.expires_in ?? 900) * 1000,
      };
      req.session.claims = { ...idClaims, ...userInfo };
      req.session.save(() => res.redirect(login.returnTo));
    });
  } catch (error) {
    // e.g. access_denied "You are not assigned to this application", or a state mismatch
    res.status(400).send(page('Sign-in failed', `<h1>Sign-in failed</h1><pre>${e(error instanceof Error ? error.message : error)}</pre><a href="/">Back</a>`));
  }
});

app.post('/call', requireSignIn, checkCsrf, async (req, res) => {
  const action = String(req.body?.action ?? 'me');
  const id = encodeURIComponent(String(req.body?.id ?? ''));
  const [method, path] = ({
    orders: ['GET', '/orders'], order: ['GET', `/orders/${id}`], approve: ['POST', `/orders/${id}/approve`],
    export: ['GET', `/orders/${id}/export`], document: ['GET', `/documents/${id}`],
  } as Record<string, [string, string]>)[action] ?? ['GET', '/me'];
  let result: { status: number; body: string };
  try {
    const response = await fetch(settings.ordersApi + path, { method, headers: { Authorization: `Bearer ${req.session.tokens!.accessToken}` } });
    const text = await response.text();
    result = { status: response.status, body: response.headers.get('content-type')?.includes('json') ? JSON.stringify(JSON.parse(text || 'null'), null, 2) : text };
  } catch (error) {
    result = { status: 0, body: `The Orders API is not reachable at ${settings.ordersApi}: ${error instanceof Error ? error.message : error}` };
  }
  res.send(signedIn(req, { method, path, ...result }));
});

app.post('/logout', requireSignIn, checkCsrf, (req, res) => {
  const idToken = req.session.tokens?.idToken;
  req.session.destroy(() => {
    // Ends the Nexid session too; the post-logout URI is registered on the client.
    const url = client.buildEndSessionUrl(config, { post_logout_redirect_uri: `http://localhost:${port}/`, ...(idToken ? { id_token_hint: idToken } : {}) });
    res.redirect(url.href);
  });
});

function signedIn(req: Request, call?: { method: string; path: string; status: number; body: string }): string {
  const claims = req.session.claims ?? {};
  const csrf = csrfToken(req);
  const button = (action: string, label: string, id = '') =>
    `<form method="post" action="/call"><input type="hidden" name="csrf" value="${e(csrf)}"><input type="hidden" name="action" value="${e(action)}"><input type="hidden" name="id" value="${e(id)}"><button>${e(label)}</button></form>`;
  return page('Nexid · signed in', `
    <h1>Signed in as ${e(claims['name'])} <span class="muted">${e(claims['email'])}</span></h1>
    <form method="post" action="/logout"><input type="hidden" name="csrf" value="${e(csrf)}"><button>Sign out</button></form>
    <h2>Orders API (${e(settings.ordersApi)})</h2>
    ${button('orders', 'GET /orders')}${button('order', 'GET /orders/o-1001', 'o-1001')}
    ${button('approve', 'Approve o-1001 (2 500)', 'o-1001')}${button('approve', 'Approve o-1002 (25 000)', 'o-1002')}
    ${button('export', 'Export o-1001', 'o-1001')}${button('document', 'GET /documents/q3-forecast', 'q3-forecast')}${button('me', 'GET /me')}
    ${call ? `<h2>${e(call.method)} ${e(call.path)} → <span class="${call.status >= 200 && call.status < 300 ? 'ok' : 'err'}">${call.status || 'unreachable'}</span></h2><pre>${e(call.body)}</pre>` : ''}
    <h2>Claims (ID token + UserInfo)</h2>${claimsTable(claims)}
    <h2>Access token <span class="muted">(decoded; refreshed automatically)</span></h2><pre>${e(JSON.stringify(decodePayload(req.session.tokens?.accessToken), null, 2))}</pre>`);
}

app.listen(port, () => console.log(`Express web app on http://localhost:${port} (issuer ${settings.issuer})`));
