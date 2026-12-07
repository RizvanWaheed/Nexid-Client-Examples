<?php

/*
 * Nexid example · Orders API in plain PHP (http://localhost:7602). Same contract as the .NET, NestJS, Spring and
 * FastAPI Orders APIs:
 *
 *     GET  /orders              permission order:read from the caller's entitlements
 *     GET  /orders/{id}         AuthZEN "read" on order {id}
 *     POST /orders/{id}/approve AuthZEN "approve" with resource properties (RBAC role AND ABAC limit)
 *     GET  /orders/{id}/export  AuthZEN "export"; honours the "watermark" obligation
 *     GET  /orders/{id}/actions AuthZEN batch: which of read / approve / export the caller may do (for UIs)
 *     GET  /documents/{id}      AuthZEN "view" on document {id} (ReBAC)
 *     GET  /me                  subject, client and entitlements
 *
 *     composer install && composer api          # or: php -S localhost:7602 api/index.php
 */

declare(strict_types=1);

require dirname(__DIR__) . '/bootstrap.php';

use Nexid\Examples\Env;
use Nexid\Examples\Orders\Authorization;
use Nexid\Examples\Orders\OrderStore;
use Nexid\Examples\TokenValidator;

$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';

// The browser SPAs (examples/node/spa :7103, examples/angular :7403, examples/react :7503) call this API directly.
$origins = array_map('trim', explode(',', Env::optional('ORDERS_API_CORS_ORIGINS', 'http://localhost:7103,http://localhost:7403,http://localhost:7503')));
$origin = $_SERVER['HTTP_ORIGIN'] ?? null;
if ($origin !== null && in_array($origin, $origins, true)) {
    header("Access-Control-Allow-Origin: {$origin}");
    header('Vary: Origin');
    if ($method === 'OPTIONS') {
        header('Access-Control-Allow-Methods: GET, POST');
        header('Access-Control-Allow-Headers: Authorization, Content-Type');
        header('Access-Control-Max-Age: 600');
        http_response_code(204);
        exit;
    }
}

$claims = caller();

match (true) {
    $method === 'GET' && $path === '/orders' => listOrders($claims),
    $method === 'GET' && $path === '/me' => me($claims),
    $method === 'GET' && (bool) preg_match('#^/orders/([\w-]+)$#', $path, $m) => getOrder($claims, $m[1]),
    $method === 'POST' && (bool) preg_match('#^/orders/([\w-]+)/approve$#', $path, $m) => approve($claims, $m[1]),
    $method === 'GET' && (bool) preg_match('#^/orders/([\w-]+)/export$#', $path, $m) => export($claims, $m[1]),
    $method === 'GET' && (bool) preg_match('#^/orders/([\w-]+)/actions$#', $path, $m) => actions($claims, $m[1]),
    $method === 'GET' && (bool) preg_match('#^/documents/([\w-]+)$#', $path, $m) => document($claims, $m[1]),
    default => problem(404, 'Not found.'),
};

/**
 * Offline validation: signature (JWKS), issuer, expiry, typ "at+jwt" (RFC 9068: ID tokens are refused), and the client.
 * Nexid user access tokens carry no audience unless an authz.* scope was requested, so callers are identified by
 * client_id / azp.
 */
function caller(): array
{
    $header = $_SERVER['HTTP_AUTHORIZATION'] ?? '';
    if (!preg_match('/^Bearer\s+(\S+)$/i', $header, $m)) {
        header('WWW-Authenticate: Bearer');
        problem(401, 'Bearer token required.');
    }
    try {
        $claims = TokenValidator::accessToken($m[1]);
    } catch (\Throwable $error) { // php-jwt throws several exception types (expired, signature, malformed …)
        header('WWW-Authenticate: Bearer error="invalid_token"');
        problem(401, "Invalid token: {$error->getMessage()}");
    }
    $allowed = array_filter(array_map('trim', explode(',', Env::required('ORDERS_API_ALLOWED_CLIENTS'))));
    $client = $claims['client_id'] ?? $claims['azp'] ?? null;
    if (!in_array($client, $allowed, true)) {
        header('WWW-Authenticate: Bearer error="invalid_token"');
        problem(401, "Client {$client} may not call this API.");
    }
    return $claims;
}

function listOrders(array $claims): never
{
    $e = Authorization::entitlements($claims);
    if (!Authorization::hasPermission($e, 'order:read')) {
        problem(403, "Permission order:read required (entitlements from {$e['source']}).");
    }
    json(OrderStore::all());
}

function getOrder(array $claims, string $id): never
{
    $decision = Authorization::evaluate($claims, 'read', ['type' => 'order', 'id' => $id]);
    if (!$decision['decision']) {
        problem(403, "Not allowed to read order {$id}.", $decision);
    }
    json(OrderStore::find($id) ?? problem(404, 'Not found.'));
}

function approve(array $claims, string $id): never
{
    $order = OrderStore::find($id) ?? problem(404, 'Not found.');
    $decision = Authorization::evaluate($claims, 'approve', Authorization::orderResource($order), ['ip' => $_SERVER['REMOTE_ADDR'] ?? null]);
    if (!$decision['decision']) {
        problem(403, "Not allowed to approve order {$id}.", $decision);
    }
    json(OrderStore::approve($id));
}

function export(array $claims, string $id): never
{
    $order = OrderStore::find($id) ?? problem(404, 'Not found.');
    $decision = Authorization::evaluate($claims, 'export', Authorization::orderResource($order), ['ip' => $_SERVER['REMOTE_ADDR'] ?? null]);
    if (!$decision['decision']) {
        problem(403, "Not allowed to export order {$id}.", $decision);
    }
    $lines = [];
    foreach ($decision['context']['obligations'] ?? [] as $obligation) { // obligations must be honoured, or refuse
        if (($obligation['id'] ?? null) !== 'watermark') {
            problem(500, 'Unsupported obligation ' . ($obligation['id'] ?? '?') . '.');
        }
        $lines[] = '# ' . ($obligation['arguments']['text'] ?? 'Confidential');
    }
    $lines[] = 'id,customer,department,amount,status';
    $lines[] = implode(',', array_map(static fn($k) => $order[$k], ['id', 'customer', 'department', 'amount', 'status']));
    header('Content-Type: text/csv; charset=utf-8');
    echo implode("\n", $lines), "\n";
    exit;
}

/**
 * What the caller may do with one order, decided by Nexid in one AuthZEN batch. Public clients (mobile apps, SPAs) cannot
 * ask Nexid themselves (authz.check is for confidential clients), so they ask the API. Hints for the UI only: every
 * action is decided again when it is called.
 */
function actions(array $claims, string $id): never
{
    $order = OrderStore::find($id) ?? problem(404, 'Not found.');
    $items = [['read', ['type' => 'order', 'id' => $id]], ['approve', Authorization::orderResource($order)], ['export', Authorization::orderResource($order)]];
    $decisions = Authorization::evaluateMany($claims, $items, ['ip' => $_SERVER['REMOTE_ADDR'] ?? null]);
    $actions = [];
    foreach ($items as $i => [$name]) {
        $d = $decisions[$i];
        $actions[] = [
            'name' => $name,
            'allowed' => ($d['decision'] ?? false) === true,
            'decisionId' => $d['context']['id'] ?? null,
            'obligations' => array_map(static fn($o) => $o['id'] ?? null, $d['context']['obligations'] ?? []),
        ];
    }
    json(['order' => $id, 'actions' => $actions]);
}

function document(array $claims, string $id): never
{
    $decision = Authorization::evaluate($claims, 'view', ['type' => 'document', 'id' => $id]); // ReBAC: the schema permission
    if (!$decision['decision']) {
        problem(403, "Not allowed to view document {$id}.", $decision);
    }
    json(['id' => $id, 'title' => "Document {$id}"]);
}

function me(array $claims): never
{
    json([
        'subject' => Authorization::subject($claims),
        'client' => $claims['client_id'] ?? $claims['azp'] ?? null,
        'scopes' => $claims['scope'] ?? null,
        'entitlements' => Authorization::entitlements($claims),
    ]);
}

function json(mixed $data, int $status = 200): never
{
    http_response_code($status);
    header('Content-Type: application/json');
    echo json_encode($data, JSON_THROW_ON_ERROR | JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
    exit;
}

/** RFC 9457 problem details; a 403 carries the decision id, to look the decision up in the decision log. */
function problem(int $status, string $title, ?array $decision = null): never
{
    http_response_code($status);
    header('Content-Type: application/problem+json');
    $body = ['type' => 'about:blank', 'title' => $title, 'status' => $status];
    if ($decision !== null) {
        $body['decisionId'] = $decision['context']['id'] ?? null;
    }
    echo json_encode($body, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
    exit;
}
