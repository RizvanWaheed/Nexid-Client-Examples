<?php

declare(strict_types=1);

namespace Nexid\Examples;

use Firebase\JWT\JWK;
use Firebase\JWT\Key;

/**
 * Nexid's signing keys (jwks_uri), cached for 10 minutes. A token signed with a key that is not in the cached set
 * (after a key rotation) triggers one fresh download.
 */
final class Jwks
{
    /** @return array<string, Key> keys by kid, for Firebase\JWT\JWT::decode */
    public static function keys(?string $kid = null): array
    {
        $cacheKey = 'nexid-jwks-' . md5(Nexid::issuer());
        $jwks = FileCache::remember($cacheKey, 600, self::download(...));
        if ($kid !== null && !self::has($jwks, $kid)) {
            FileCache::forget($cacheKey);
            $jwks = FileCache::remember($cacheKey, 600, self::download(...));
        }
        return JWK::parseKeySet($jwks, 'RS256'); // Nexid signs with RS256; a JWK's own "alg" wins
    }

    private static function download(): array
    {
        $response = Http::request('GET', Nexid::discovery()['jwks_uri']);
        if (!$response->ok()) {
            throw new \RuntimeException("JWKS download failed: HTTP {$response->status}");
        }
        return $response->json();
    }

    private static function has(array $jwks, string $kid): bool
    {
        foreach ($jwks['keys'] ?? [] as $key) {
            if (($key['kid'] ?? null) === $kid) {
                return true;
            }
        }
        return false;
    }
}
