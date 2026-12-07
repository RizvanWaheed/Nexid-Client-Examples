<?php

declare(strict_types=1);

namespace Nexid\Examples;

use Firebase\JWT\JWT;

/**
 * Validates Nexid JWTs offline with firebase/php-jwt: signature (JWKS), expiry (30 s leeway), issuer, and the token
 * type. php-jwt does not check `typ`, the issuer or the audience itself, so they are checked here.
 */
final class TokenValidator
{
    private const ALGORITHMS = ['RS256', 'PS256', 'ES256'];

    /**
     * An access token (RFC 9068): `typ` must be at+jwt, so an ID token is refused.
     *
     * @return array<string, mixed> the claims
     * @throws \UnexpectedValueException when the token is not acceptable
     */
    public static function accessToken(string $token): array
    {
        $header = self::header($token);
        if (!in_array(strtolower((string) ($header['typ'] ?? '')), ['at+jwt', 'application/at+jwt'], true)) {
            throw new \UnexpectedValueException('typ must be at+jwt');
        }
        $claims = self::verify($token, $header);
        foreach (['exp', 'iat', 'sub'] as $required) {
            if (!isset($claims[$required])) {
                throw new \UnexpectedValueException("{$required} claim missing");
            }
        }
        return $claims;
    }

    /**
     * An ID token for this client: issuer, audience, authorized party and nonce (OpenID Connect Core §3.1.3.7).
     *
     * @return array<string, mixed>
     */
    public static function idToken(string $token, string $clientId, string $nonce): array
    {
        $claims = self::verify($token, self::header($token));
        $audience = (array) ($claims['aud'] ?? []);
        if (!in_array($clientId, $audience, true)) {
            throw new \UnexpectedValueException('ID token audience is not this client');
        }
        if (count($audience) > 1 && ($claims['azp'] ?? null) !== $clientId) {
            throw new \UnexpectedValueException('ID token azp is not this client');
        }
        if (!hash_equals($nonce, (string) ($claims['nonce'] ?? ''))) {
            throw new \UnexpectedValueException('ID token nonce mismatch');
        }
        return $claims;
    }

    /** @return array<string, mixed> */
    private static function verify(string $token, array $header): array
    {
        if (!in_array($header['alg'] ?? '', self::ALGORITHMS, true)) {
            throw new \UnexpectedValueException('Unsupported alg ' . ($header['alg'] ?? 'none'));
        }
        JWT::$leeway = 30;
        $claims = json_decode(json_encode(JWT::decode($token, Jwks::keys($header['kid'] ?? null)), JSON_THROW_ON_ERROR), true);
        if (($claims['iss'] ?? null) !== Nexid::issuer()) {
            throw new \UnexpectedValueException('Wrong issuer ' . ($claims['iss'] ?? '(none)'));
        }
        return $claims;
    }

    /** @return array<string, mixed> */
    private static function header(string $token): array
    {
        $part = explode('.', $token)[0];
        $json = base64_decode(strtr($part, '-_', '+/'), true);
        $header = $json === false ? null : json_decode($json, true);
        if (!is_array($header)) {
            throw new \UnexpectedValueException('Malformed JWT');
        }
        return $header;
    }
}
