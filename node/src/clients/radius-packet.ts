import { createHash, createHmac, randomBytes, randomInt, timingSafeEqual } from 'node:crypto';

/** RADIUS (RFC 2865) packets with Message-Authenticator (RFC 3579 §3.2), as a NAS sends them. */
export const Code = { AccessRequest: 1, AccessAccept: 2, AccessReject: 3, AccessChallenge: 11, StatusServer: 12 } as const;
export const Attr = { UserName: 1, UserPassword: 2, FilterId: 11, ReplyMessage: 18, State: 24, Class: 25, NasIdentifier: 32, MessageAuthenticator: 80 } as const;

export interface Packet { code: number; identifier: number; authenticator: Buffer; attributes: { type: number; value: Buffer }[] }

export function newRequest(code: number): Packet {
  return { code, identifier: randomInt(256), authenticator: randomBytes(16), attributes: [] };
}

export function add(packet: Packet, type: number, value: string | Buffer): Packet {
  const buffer = typeof value === 'string' ? Buffer.from(value, 'utf8') : value;
  if (buffer.length > 253) throw new Error('A RADIUS attribute holds at most 253 bytes.');
  packet.attributes.push({ type, value: buffer });
  return packet;
}

/** User-Password hidden with the shared secret and the request authenticator (RFC 2865 §5.2). */
export function addPassword(packet: Packet, password: string, secret: Buffer): Packet {
  const plain = Buffer.from(password, 'utf8');
  if (plain.length > 128) throw new Error('A PAP password is at most 128 bytes.');
  const padded = Buffer.alloc(Math.max(16, Math.ceil(plain.length / 16) * 16));
  plain.copy(padded);
  const hidden = Buffer.alloc(padded.length);
  let previous = packet.authenticator;
  for (let offset = 0; offset < padded.length; offset += 16) {
    const b = createHash('md5').update(secret).update(previous).digest();
    for (let i = 0; i < 16; i++) hidden[offset + i] = padded[offset + i]! ^ b[i]!;
    previous = hidden.subarray(offset, offset + 16);
  }
  return add(packet, Attr.UserPassword, hidden);
}

/** Serialises with Message-Authenticator as the first attribute (BlastRADIUS, CVE-2024-3596), signed with HMAC-MD5. */
export function encode(packet: Packet, secret: Buffer): Buffer {
  const attributes = [{ type: Attr.MessageAuthenticator, value: Buffer.alloc(16) }, ...packet.attributes.filter(a => a.type !== Attr.MessageAuthenticator)];
  const body = Buffer.concat(attributes.map(a => Buffer.concat([Buffer.from([a.type, a.value.length + 2]), a.value])));
  const data = Buffer.concat([Buffer.from([packet.code, packet.identifier, 0, 0]), packet.authenticator, body]);
  if (data.length > 4096) throw new Error('RADIUS packets are at most 4096 bytes.');
  data.writeUInt16BE(data.length, 2);
  createHmac('md5', secret).update(data).digest().copy(data, 22);
  return data;
}

/** Parses a response and verifies its Response Authenticator and Message-Authenticator against the request. */
export function decodeResponse(data: Buffer, request: Packet, secret: Buffer): Packet {
  if (data.length < 20) throw new Error('RADIUS packet too short.');
  const length = data.readUInt16BE(2);
  if (length < 20 || length > data.length) throw new Error('Invalid RADIUS length.');
  if (data[1] !== request.identifier) throw new Error('identifier mismatch');
  const check = Buffer.from(data.subarray(0, length));
  request.authenticator.copy(check, 4);
  const expected = createHash('md5').update(check).update(secret).digest();
  if (!timingSafeEqual(expected, data.subarray(4, 20))) throw new Error('Response Authenticator mismatch: wrong shared secret?');

  const response: Packet = { code: data[0]!, identifier: data[1]!, authenticator: Buffer.from(data.subarray(4, 20)), attributes: [] };
  let macOffset = -1;
  for (let offset = 20; offset + 2 <= length;) {
    const type = data[offset]!, size = data[offset + 1]!;
    if (size < 2 || offset + size > length) throw new Error('Malformed attribute.');
    if (type === Attr.MessageAuthenticator) macOffset = offset + 2;
    response.attributes.push({ type, value: Buffer.from(data.subarray(offset + 2, offset + size)) });
    offset += size;
  }
  if (macOffset < 0) throw new Error('Response without Message-Authenticator.');
  const signed = Buffer.from(data.subarray(0, length));
  request.authenticator.copy(signed, 4);
  signed.fill(0, macOffset, macOffset + 16);
  if (!timingSafeEqual(createHmac('md5', secret).update(signed).digest(), data.subarray(macOffset, macOffset + 16))) throw new Error('Message-Authenticator mismatch.');
  return response;
}

export function strings(packet: Packet, type: number): string[] {
  return packet.attributes.filter(a => a.type === type).map(a => a.value.toString('utf8'));
}

export function bytes(packet: Packet, type: number): Buffer | undefined {
  return packet.attributes.find(a => a.type === type)?.value;
}
