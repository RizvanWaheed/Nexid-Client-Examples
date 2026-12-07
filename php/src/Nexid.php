<?php

declare(strict_types=1);

namespace Nexid\Examples;

/** The issuer, its discovery document, the token endpoint and the Orders API, as every example uses them. */
final class Nexid
{
    private static ?array $discovery = null;

    public static function issuer(): string
    {
        return rtrim(Env::required('NEXID_ISSUER'), '/');
    }

    /** Plain HTTP is accepted only for a loopback issuer (the local development stack). */
    public static function issuerIsLocal(): bool
    {
        return in_array(parse_url(self::issuer(), PHP_URL_HOST), ['localhost', '127.0.0.1', '[::1]', '::1'], true);
    }

    public static function ordersApi(): string
    {
        return rtrim(Env::optional('ORDERS_API_URL', 'http://localhost:7602'), '/');
    }

    /** /.well-known/openid-configuration, cached for the request (and for 10 minutes in a temporary file). */
    public static function discovery(): array
    {
        return self::$discovery ??= FileCache::remember('nexid-discovery-' . md5(self::issuer()), 600, static function (): array {
            $response = Http::request('GET', self::issuer() . '/.well-known/openid-configuration');
            if (!$response->ok()) {
                throw new \RuntimeException("Discovery failed: HTTP {$response->status}. Is Nexid running at " . self::issuer() . '?');
            }
            return $response->json();
        });
    }

    /**
     * POST to the token endpoint. Confidential clients authenticate with HTTP Basic (client_secret_basic, the id and the
     * secret form-encoded first, RFC 6749 §2.3.1); public clients send client_id in the body.
     *
     * @param array<string, string> $fields
     * @return array<string, mixed>
     */
    public static function tokenRequest(array $fields, ?string $clientId = null, ?string $clientSecret = null): array
    {
        $headers = [];
        if ($clientId !== null && $clientSecret !== null) {
            $headers['Authorization'] = 'Basic ' . base64_encode(urlencode($clientId) . ':' . urlencode($clientSecret));
        }
        $response = Http::request('POST', self::discovery()['token_endpoint'], $headers, form: $fields);
        $body = $response->json();
        if (!$response->ok()) {
            throw new OAuthError((string) ($body['error'] ?? $response->status), $body['error_description'] ?? null);
        }
        return $body;
    }

    /** Calls the Orders API with a bearer token; returns the status line and the body, for display. */
    public static function callApi(string $token, string $method, string $path): string
    {
        try {
            $response = Http::request($method, self::ordersApi() . $path, ['Authorization' => "Bearer {$token}"]);
            return "{$method} {$path} → {$response->status}\n{$response->body}";
        } catch (\RuntimeException $error) {
            return "{$method} {$path} → Orders API not reachable at " . self::ordersApi() . " ({$error->getMessage()})";
        }
    }

    /** The payload of a JWT, for display only: APIs validate the signature (AccessTokenValidator). */
    public static function jwtPayload(string $token): array
    {
        $parts = explode('.', $token);
        if (count($parts) < 2) {
            return [];
        }
        $json = base64_decode(strtr($parts[1], '-_', '+/'), true);
        $data = $json === false ? null : json_decode($json, true);
        return is_array($data) ? $data : [];
    }
}
