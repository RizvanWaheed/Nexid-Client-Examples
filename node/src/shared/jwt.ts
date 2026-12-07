/**
 * Decodes a JWT payload for display only. Nothing is validated here: the OIDC library validated the ID token and the
 * API validates access tokens. Never make access decisions from a token decoded this way.
 */
export function decodePayload(jwt: string | undefined): Record<string, unknown> {
  if (!jwt) return {};
  const part = jwt.split('.')[1];
  if (!part) return {};
  return JSON.parse(Buffer.from(part, 'base64url').toString('utf8')) as Record<string, unknown>;
}
