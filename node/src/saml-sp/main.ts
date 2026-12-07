import '../shared/settings.js';
import { randomBytes } from 'node:crypto';
import express from 'express';
import session from 'express-session';
import { SAML, ValidateInResponseTo, type Profile } from '@node-saml/node-saml';
import { claimsTable, e, page } from '../shared/html.js';
import { required, settings } from '../shared/settings.js';
import { loadIdpMetadata } from './idp-metadata.js';

// SAML 2.0 service provider (http://localhost:7104), registered by the seed as "Examples · SAML SP (node)":
//   entity id urn:nexid:examples:saml:node, ACS http://localhost:7104/saml/acs (HTTP-POST), NameID e-mail, Basic attributes.
const port = 7104;
const spEntityId = required('NEXID_SAML_SP_ENTITY_ID_NODE');
const idp = await loadIdpMetadata(required('NEXID_SAML_IDP_METADATA'));

const saml = new SAML({
  issuer: spEntityId,
  audience: spEntityId,
  callbackUrl: `http://localhost:${port}/saml/acs`,
  entryPoint: idp.ssoRedirect,
  idpIssuer: idp.entityId,
  idpCert: idp.signingCertificates,       // all published signing certificates (rotation overlap)
  wantAuthnResponseSigned: true,          // Nexid signs the Response and the Assertion (RSA-SHA256)
  wantAssertionsSigned: true,
  signatureAlgorithm: 'sha256',
  identifierFormat: 'urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress',
  validateInResponseTo: ValidateInResponseTo.ifPresent, // SP-initiated responses must match a request; IdP-initiated have none
  acceptedClockSkewMs: 5_000,
});

const app = express();
app.use(express.urlencoded({ extended: false }));
app.use(session({
  name: 'nexid-example-node-saml', secret: process.env['SESSION_SECRET'] ?? randomBytes(32).toString('hex'),
  resave: false, saveUninitialized: false, cookie: { httpOnly: true, sameSite: 'lax', secure: !settings.issuerIsLocal },
}));

app.get('/', (req, res) => {
  const user = (req.session as typeof req.session & { saml?: Profile }).saml;
  res.send(user
    ? page('Nexid · SAML session', `<h1>Signed in with SAML as ${e(user.nameID)}</h1>
        <form method="post" action="/logout"><button>Sign out (local)</button></form>
        <p class="muted">NameID, session index and attributes (Basic profile):</p>${claimsTable(user as unknown as Record<string, unknown>)}`)
    : page('Nexid · Node SAML SP', `<h1>Nexid example · SAML 2.0 service provider (Node, node-saml)</h1>
        <p>AuthnRequest by HTTP-Redirect to ${e(idp.ssoRedirect)}; the signed Response is posted to /saml/acs.</p>
        <p><a href="/login"><button>Sign in with Nexid (SAML)</button></a></p>`));
});

app.get('/login', async (_req, res, next) => {
  try {
    res.redirect(await saml.getAuthorizeUrlAsync('/', undefined, {}));
  } catch (error) { next(error); }
});

// Assertion consumer service: the cross-site POST from Nexid (HTTP-POST binding).
app.post('/saml/acs', async (req, res) => {
  try {
    const { profile } = await saml.validatePostResponseAsync({ SAMLResponse: String(req.body?.SAMLResponse ?? '') });
    if (!profile) throw new Error('No profile in the SAML response.');
    req.session.regenerate(err => {
      if (err) { res.status(500).send('Session error'); return; }
      (req.session as typeof req.session & { saml?: Profile }).saml = profile;
      req.session.save(() => res.redirect('/'));
    });
  } catch (error) {
    res.status(400).send(page('SAML error', `<h1>SAML response rejected</h1><pre>${e(error instanceof Error ? error.message : error)}</pre><a href="/">Back</a>`));
  }
});

// Local sign-out. SAML Single Logout requires an SP signing certificate registered in Nexid (privateKey/publicCert).
app.post('/logout', (req, res) => req.session.destroy(() => res.redirect('/')));

app.listen(port, () => console.log(`SAML SP on http://localhost:${port} (IdP ${idp.entityId})`));
