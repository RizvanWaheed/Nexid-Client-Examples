<?php

declare(strict_types=1);

namespace Nexid\Examples;

/**
 * A client-credentials access token reused until a minute before it expires (Nexid issues 15-minute access tokens).
 * Shared by all PHP workers through FileCache, so a busy API asks Nexid for a token about once every 14 minutes.
 */
final class ClientCredentials
{
    public function __construct(
        private readonly string $clientIdKey,
        private readonly string $clientSecretKey,
        private readonly ?string $scope = null,
    ) {
    }

    public function token(): string
    {
        $clientId = Env::required($this->clientIdKey);
        $key = 'nexid-cc-' . md5($clientId . '|' . $this->scope);
        $cached = FileCache::get($key);
        if (is_string($cached)) {
            return $cached;
        }
        $fields = ['grant_type' => 'client_credentials'];
        if ($this->scope !== null) {
            $fields['scope'] = $this->scope;
        }
        $body = Nexid::tokenRequest($fields, $clientId, Env::required($this->clientSecretKey));
        $lifetime = (int) ($body['expires_in'] ?? 900);
        FileCache::put($key, $body['access_token'], time() + max($lifetime - 60, intdiv($lifetime, 2)));
        return $body['access_token'];
    }

    /** Drops the cached token, for example after the API answered 401. */
    public function forget(): void
    {
        FileCache::forget('nexid-cc-' . md5(Env::required($this->clientIdKey) . '|' . $this->scope));
    }
}
