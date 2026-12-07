import '../shared/settings.js';
import { createSocket } from 'node:dgram';
import { createInterface } from 'node:readline/promises';
import { add, addPassword, Attr, bytes, Code, decodeResponse, encode, newRequest, strings, type Packet } from './radius-packet.js';
import { optional, required } from '../shared/settings.js';

// A NAS authenticating users against Nexid RADIUS (UDP 1812, PAP, Message-Authenticator, Access-Challenge for MFA).
//   npm run radius -- [login] [password]      npm run radius -- --status
const host = optional('NEXID_RADIUS_HOST', '127.0.0.1')!;
const port = Number(optional('NEXID_RADIUS_PORT', '1812'));
const secret = Buffer.from(required('NEXID_RADIUS_SECRET'), 'utf8');

/** Sends and waits for the matching response, retransmitting the same packet up to 3 times (3 s each). */
async function send(request: Packet): Promise<Packet> {
  const data = encode(request, secret);
  const socket = createSocket('udp4');
  try {
    for (let attempt = 1; attempt <= 3; attempt++) {
      const answer = new Promise<Packet | undefined>((resolve, reject) => {
        const timer = setTimeout(() => { socket.removeAllListeners('message'); resolve(undefined); }, 3000);
        socket.on('message', message => {
          try { const r = decodeResponse(message, request, secret); clearTimeout(timer); socket.removeAllListeners('message'); resolve(r); }
          catch (error) { if (!(error instanceof Error && error.message === 'identifier mismatch')) { clearTimeout(timer); reject(error); } }
        });
      });
      socket.send(data, port, host);
      const response = await answer;
      if (response) return response;
      console.log(`  no answer from ${host}:${port} (attempt ${attempt}/3)`);
    }
    throw new Error(`No answer from ${host}:${port}. Is this address registered as a RADIUS client (NAS) with the same secret?`);
  } finally {
    socket.close();
  }
}

const name = (code: number) => ({ [Code.AccessAccept]: 'Access-Accept', [Code.AccessReject]: 'Access-Reject', [Code.AccessChallenge]: 'Access-Challenge' } as Record<number, string>)[code] ?? `code ${code}`;

if (process.argv.includes('--status')) {
  const status = await send(add(newRequest(Code.StatusServer), Attr.NasIdentifier, 'nexid-examples'));
  console.log(`Status-Server → ${name(status.code)}`);
  process.exitCode = status.code === Code.AccessAccept ? 0 : 1;
} else {
  const login = process.argv[2] ?? 'alice@acme.test';
  const password = process.argv[3] ?? required('EXAMPLE_USER_PASSWORD');
  const request = add(add(newRequest(Code.AccessRequest), Attr.UserName, login), Attr.NasIdentifier, 'nexid-examples');
  addPassword(request, password, secret);
  console.log(`Access-Request for ${login} to ${host}:${port}`);
  let response = await send(request);

  while (response.code === Code.AccessChallenge) {
    console.log(`Access-Challenge: ${strings(response, Attr.ReplyMessage).join(' ')}`);
    let code = optional('RADIUS_OTP');
    if (!code) {
      const rl = createInterface({ input: process.stdin, output: process.stdout });
      code = (await rl.question('Code: ')).trim();
      rl.close();
    }
    const next = add(add(newRequest(Code.AccessRequest), Attr.UserName, login), Attr.NasIdentifier, 'nexid-examples');
    addPassword(next, code, secret);
    const state = bytes(response, Attr.State);
    if (state) add(next, Attr.State, state);
    response = await send(next);
  }

  console.log(name(response.code));
  for (const message of strings(response, Attr.ReplyMessage)) console.log(`  Reply-Message: ${message}`);
  for (const filter of strings(response, Attr.FilterId)) console.log(`  Filter-Id: ${filter}`);
  for (const cls of strings(response, Attr.Class)) console.log(`  Class: ${cls}`);
  process.exitCode = response.code === Code.AccessAccept ? 0 : 1;
}
