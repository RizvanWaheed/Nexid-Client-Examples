import '../shared/settings.js';
import * as client from 'openid-client';
import { decodePayload } from '../shared/jwt.js';
import { discover } from '../shared/oauth.js';
import { required, settings } from '../shared/settings.js';

// Device authorization grant (RFC 8628) with the public Native client "Examples · Orders CLI".
//   npm run device
const config = await discover(required('NEXID_NATIVE_CLIENT_ID'));
const device = await client.initiateDeviceAuthorization(config, { scope: 'openid profile email roles groups offline_access authz.entitlements' });
console.log(`\nTo sign in, open ${device.verification_uri} and enter the code ${device.user_code}`);
if (device.verification_uri_complete) console.log(`(or open ${device.verification_uri_complete})`);
console.log('Waiting for approval…');

const controller = new AbortController();
process.on('SIGINT', () => controller.abort());
const tokens = await client.pollDeviceAuthorizationGrant(config, device, undefined, { signal: controller.signal }); // honours interval and slow_down
console.log(`\nSigned in. Access token expires in ${tokens.expires_in} s.`);
console.log('ID token claims:', JSON.stringify(tokens.claims(), null, 2));
console.log('Access token claims:', JSON.stringify(decodePayload(tokens.access_token), null, 2));

const userInfo = await client.fetchUserInfo(config, tokens.access_token, client.skipSubjectCheck);
console.log('UserInfo:', JSON.stringify(userInfo, null, 2));

for (const path of ['/me', '/orders']) {
  try {
    const response = await fetch(settings.ordersApi + path, { headers: { Authorization: `Bearer ${tokens.access_token}` } });
    console.log(`\nGET ${path} → ${response.status}\n${await response.text()}`);
  } catch (error) {
    console.log(`\nGET ${path} → Orders API not reachable at ${settings.ordersApi}: ${error instanceof Error ? error.message : error}`);
  }
}

if (tokens.refresh_token) {
  const renewed = await client.refreshTokenGrant(config, tokens.refresh_token);
  console.log(`\nRefreshed (expires in ${renewed.expires_in} s); refresh token rotated: ${renewed.refresh_token !== tokens.refresh_token}`);
}
