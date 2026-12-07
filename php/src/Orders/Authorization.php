<?php

declare(strict_types=1);

namespace Nexid\Examples\Orders;

use Nexid\Examples\ClientCredentials;
use Nexid\Examples\Http;
use Nexid\Examples\Nexid;

/**
 * Decisions from Nexid Authorization: AuthZEN evaluations, and the caller's entitlements (from the token when the tenant
 * delivers them by token, otherwise from the entitlements API). The API calls them with its own client-credentials
 * token (scope authz.check). Every failure is a denial: the API fails closed.
 */
final class Authorization
{
    private static ?ClientCredentials $token = null;

    /** user:{sub} for user tokens, client:{client_id} for client-credentials tokens. */
    public static function subject(array $claims): array
    {
        $client = $claims['client_id'] ?? $claims['azp'] ?? null;
        if (isset($claims['sub']) && $claims['sub'] !== $client) {
            return ['type' => 'user', 'id' => (string) $claims['sub']];
        }
        return ['type' => 'client', 'id' => (string) $client];
    }

    /** AuthZEN 1.0 evaluation; on any failure {decision: false}. */
    public static function evaluate(array $claims, string $action, array $resource, array $context = []): array
    {
        $result = self::call('POST', '/access/v1/evaluation', [
            'subject' => self::subject($claims),
            'action' => ['name' => $action],
            'resource' => $resource,
            'context' => (object) $context,
        ]);
        return is_array($result) && array_key_exists('decision', $result)
            ? $result
            : ['decision' => false, 'context' => ['error' => 'decision point unavailable']];
    }

    /**
     * AuthZEN batch (POST /access/v1/evaluations): one decision per item, in order; any failure denies every item.
     *
     * @param list<array{string, array}> $items [action, resource]
     * @return list<array> decisions
     */
    public static function evaluateMany(array $claims, array $items, array $context = []): array
    {
        $result = self::call('POST', '/access/v1/evaluations', [
            'subject' => self::subject($claims),
            'context' => (object) $context,
            'evaluations' => array_map(static fn($i) => ['action' => ['name' => $i[0]], 'resource' => $i[1]], $items),
        ]);
        $evaluations = is_array($result) ? ($result['evaluations'] ?? []) : [];
        return array_map(static fn($i) => is_array($evaluations[$i] ?? null) && array_key_exists('decision', $evaluations[$i])
            ? $evaluations[$i]
            : ['decision' => false, 'context' => ['error' => 'decision point unavailable']], array_keys($items));
    }

    public static function entitlements(array $claims): array
    {
        if (($claims['authz_mode'] ?? null) === 'token') {
            $attributes = $claims['authz_attributes'] ?? [];
            return [
                'source' => 'token',
                'roles' => self::list($claims['authz_roles'] ?? null),
                'groups' => self::list($claims['authz_groups'] ?? null),
                'permissions' => self::list($claims['authz_permissions'] ?? null),
                'deniedPermissions' => self::list($claims['authz_denied'] ?? null),
                'attributes' => (object) (is_string($attributes) ? (json_decode($attributes, true) ?: []) : $attributes),
            ];
        }
        $s = self::subject($claims);
        $result = self::call('GET', '/v1/decision/entitlements/' . rawurlencode("{$s['type']}:{$s['id']}"));
        if (!is_array($result)) {
            return ['source' => 'unavailable', 'roles' => [], 'groups' => [], 'permissions' => [], 'deniedPermissions' => [], 'attributes' => new \stdClass()];
        }
        $e = ['source' => 'api'];
        foreach (['roles', 'groups', 'permissions', 'deniedPermissions'] as $key) {
            $e[$key] = $result[$key] ?? [];
        }
        $e['attributes'] = (object) ($result['attributes'] ?? []); // {} in JSON even when empty
        return $e;
    }

    /** Granted by a role or group grant that covers the scope, and not denied by a group grant that covers it. */
    public static function hasPermission(array $entitlements, string $permission, string $scope = '/'): bool
    {
        [$wantType, $wantAction] = explode(':', $permission, 2) + [1 => ''];
        $matches = static function (string $granted) use ($wantType, $wantAction, $scope): bool {
            [$pattern, $at] = explode('@', $granted, 2) + [1 => '/'];
            [$type, $action] = explode(':', $pattern, 2) + [1 => ''];
            $covers = $at === '/' || $scope === $at || str_starts_with($scope, rtrim($at, '/') . '/');
            return in_array($type, ['*', $wantType], true) && in_array($action, ['*', $wantAction], true) && $covers;
        };
        return array_filter($entitlements['permissions'], $matches) !== []
            && array_filter($entitlements['deniedPermissions'], $matches) === [];
    }

    public static function orderResource(array $order): array
    {
        $d = $order['department'];
        return ['type' => 'order', 'id' => $order['id'], 'properties' => ['department' => $d, 'amount' => $order['amount'], 'scope' => "/org/acme/{$d}"]];
    }

    private static function call(string $method, string $path, ?array $body = null): ?array
    {
        self::$token ??= new ClientCredentials('NEXID_API_CLIENT_ID', 'NEXID_API_CLIENT_SECRET', 'authz.check');
        try {
            $response = Http::request($method, Nexid::issuer() . $path, ['Authorization' => 'Bearer ' . self::$token->token()], $body, timeout: 2);
            if ($response->status === 401) {
                self::$token->forget(); // the cached token was refused (key rotation, revoked client): ask again next time
            }
            return $response->ok() ? $response->json() : null;
        } catch (\RuntimeException $error) {
            error_log("Nexid Authorization unavailable: {$error->getMessage()}");
            return null;
        }
    }

    /** @return list<string> a claim that may be a JSON array string, an array or a single value */
    private static function list(mixed $value): array
    {
        if ($value === null) {
            return [];
        }
        if (is_string($value) && str_starts_with($value, '[')) {
            $value = json_decode($value, true) ?? [];
        }
        return array_map('strval', (array) $value);
    }
}
