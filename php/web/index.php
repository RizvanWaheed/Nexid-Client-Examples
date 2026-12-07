<?php

/*
 * Nexid example · OIDC web app in plain PHP (http://localhost:7601).
 *
 * Authorization code + PKCE (S256) with the confidential client "Examples · Orders web", ID token validated
 * (signature, issuer, audience, nonce), tokens kept in the server-side PHP session, renewal with the refresh token
 * before the access token expires, one retry after a 401, end of the Nexid session, revocation and RP-initiated logout.
 *
 *     composer install && composer web          # or: php -S localhost:7601 web/index.php
 */

declare(strict_types=1);

require dirname(__DIR__) . '/bootstrap.php';

use Nexid\Examples\Env;
use Nexid\Examples\Html;
use Nexid\Examples\Http;
use Nexid\Examples\Nexid;
use Nexid\Examples\OAuthError;
use Nexid\Examples\TokenValidator;

const PORT = 7601;
const BASE = 'http://localhost:' . PORT;
const SCOPE = 'openid profile email roles groups offline_access authz.entitlements';
/** Renew the access token when it has fewer seconds left than this. */
const RENEW_BEFORE = 60;

$clientId = Env::required('NEXID_WEB_CLIENT_ID');
$clientSecret = Env::required('NEXID_WEB_CLIENT_SECRET');

// Tokens live in the PHP session, which is stored on the server: the cookie carries only the session id. PHP's file
// session handler locks the session for the length of a request, so two parallel requests of one user cannot refresh
// with the same refresh token at once (Nexid rotates refresh tokens). Keep that lock (or add one) with another handler.
session_name('nexid-example-php');
session_set_cookie_params(['httponly' => true, 'samesite' => 'Lax', 'secure' => !Nexid::issuerIsLocal(), 'path' => '/']);
session_start();

$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

match (true) {
    $method === 'GET' && $path === '/' => home(),
    $method === 'GET' && $path === '/login' => login($clientId),
    $method === 'GET' && $path === '/callback' => callback($clientId, $clientSecret),
    $method === 'POST' && $path === '/call' => call($clientId, $clientSecret),
    $method === 'POST' && $path === '/renew' => renewNow($clientId, $clientSecret),
    $method === 'POST' && $path === '/expire' => expireNow(),
    $method === 'POST' && $path === '/logout' => logout($clientId, $clientSecret),
    default => notFound(),
};

function home(?string $result = null): never
{
    $tokens = $_SESSION['tokens'] ?? null;
    if ($tokens === null) {
        $ended = $_SESSION['ended'] ?? null;
        unset($_SESSION['ended']);
        Html::page('Nexid · PHP example', '<h1>Nexid example · OIDC web app in plain PHP</h1>'
            . '<p>Authorization code + PKCE, confidential client, tokens in the server-side session, refresh, RP-initiated logout.</p>'
            . ($ended ? '<p class="note"><strong>Your sign-in session has ended.</strong> ' . Html::e($ended) . '</p>' : '')
            . '<p><a href="/login"><button>Sign in with Nexid</button></a></p>');
    }
    $csrf = Html::e($_SESSION['csrf']);
    $form = static fn(string $action, string $label, array $fields = []): string => '<form method="post" action="' . $action
        . '" style="display:inline"><input type="hidden" name="csrf" value="' . $csrf . '">'
        . implode('', array_map(static fn($k, $v) => '<input type="hidden" name="' . Html::e($k) . '" value="' . Html::e($v) . '">', array_keys($fields), $fields))
        . '<button>' . Html::e($label) . '</button></form>';
    $calls = '';
    foreach ([['GET', '/me', 'GET /me'], ['GET', '/orders', 'GET /orders'], ['POST', '/orders/o-1001/approve', 'Approve o-1001'],
                 ['POST', '/orders/o-1002/approve', 'Approve o-1002'], ['GET', '/orders/o-1001/export', 'Export o-1001']] as [$m, $p, $label]) {
        $calls .= $form('/call', $label, ['method' => $m, 'path' => $p]);
    }
    $left = max(0, $tokens['expires_at'] - time());
    $user = $tokens['id_claims'];
    Html::page('Nexid · signed in', '<h1>Signed in as ' . Html::e($user['name'] ?? $user['email'] ?? $user['sub']) . '</h1>'
        . '<p>Access token expires in <strong>' . intdiv($left, 60) . ':' . sprintf('%02d', $left % 60) . '</strong>'
        . ' (renewed when under ' . RENEW_BEFORE . ' s at the next request) · refresh token: '
        . (isset($tokens['refresh_token']) ? 'yes, rotated at each renewal' : 'none') . '</p>'
        . "<p>{$calls}</p>"
        . '<p>' . $form('/renew', 'Renew now') . $form('/expire', 'Expire access token now') . $form('/logout', 'Sign out') . '</p>'
        . ($result !== null ? '<pre>' . Html::e($result) . '</pre>' : '')
        . '<h3>ID token claims</h3>' . Html::claims($user)
        . '<h3>Access token claims</h3>' . Html::claims(Nexid::jwtPayload($tokens['access_token'])));
}

function login(string $clientId): never
{
    $verifier = base64url(random_bytes(32));
    $pending = ['state' => base64url(random_bytes(24)), 'nonce' => base64url(random_bytes(24)), 'verifier' => $verifier, 'at' => time()];
    $_SESSION['pending'] = $pending;
    Html::redirect(Nexid::discovery()['authorization_endpoint'] . '?' . http_build_query([
        'response_type' => 'code',
        'client_id' => $clientId,
        'redirect_uri' => BASE . '/callback',
        'scope' => SCOPE,
        'state' => $pending['state'],
        'nonce' => $pending['nonce'],
        'code_challenge' => base64url(hash('sha256', $verifier, true)), // PKCE S256: Nexid requires it from every client
        'code_challenge_method' => 'S256',
    ], '', '&', PHP_QUERY_RFC3986));
}

function callback(string $clientId, string $clientSecret): never
{
    $pending = $_SESSION['pending'] ?? null;
    unset($_SESSION['pending']);
    if (isset($_GET['error'])) {
        Html::page('Sign-in failed', '<h1>Sign-in failed</h1><pre>' . Html::e($_GET['error'] . ': ' . ($_GET['error_description'] ?? '')) . '</pre><a href="/">Back</a>');
    }
    if ($pending === null || time() - $pending['at'] > 600 || !hash_equals($pending['state'], (string) ($_GET['state'] ?? ''))) {
        http_response_code(400);
        Html::page('Sign-in failed', '<h1>Invalid or expired sign-in request</h1><a href="/login">Try again</a>');
    }
    $tokens = Nexid::tokenRequest([
        'grant_type' => 'authorization_code',
        'code' => (string) ($_GET['code'] ?? ''),
        'redirect_uri' => BASE . '/callback',
        'code_verifier' => $pending['verifier'],
    ], $clientId, $clientSecret);
    $idClaims = TokenValidator::idToken($tokens['id_token'], $clientId, $pending['nonce']);

    session_regenerate_id(true); // new session id after sign-in (session fixation)
    $_SESSION = ['csrf' => base64url(random_bytes(32))];
    store($tokens, $idClaims);
    Html::redirect('/');
}

/**
 * The user's tokens, renewed with the refresh token when the access token has less than RENEW_BEFORE seconds left.
 * Returns null when the user must sign in again (no tokens, or Nexid refused the refresh token).
 */
function freshTokens(string $clientId, string $clientSecret, bool $force = false): ?array
{
    $tokens = $_SESSION['tokens'] ?? null;
    if ($tokens === null || (!$force && $tokens['expires_at'] - RENEW_BEFORE > time())) {
        return $tokens;
    }
    if (!isset($tokens['refresh_token'])) {
        endSession('No refresh token: request offline_access and allow refresh tokens for the application.');
        return null;
    }
    try {
        $renewed = Nexid::tokenRequest(['grant_type' => 'refresh_token', 'refresh_token' => $tokens['refresh_token']], $clientId, $clientSecret);
    } catch (OAuthError $error) {
        if ($error->error === 'invalid_grant') {
            // The Nexid session was signed out, revoked or timed out; the account was disabled; the user lost the
            // application; MFA is now required; or the refresh token expired or was already used.
            endSession($error->description ?? 'The refresh token was refused.');
            return null;
        }
        throw $error;
    } catch (\RuntimeException $error) {
        // Nexid unreachable: keep the current access token while it is still valid; the next request retries.
        if ($tokens['expires_at'] > time()) {
            return $tokens;
        }
        throw $error;
    }
    // A refresh returns a new refresh token (rotation) and a new ID token; keep the ID claims of the sign-in.
    store($renewed + ['refresh_token' => $tokens['refresh_token'], 'id_token' => $tokens['id_token']], $tokens['id_claims']);
    return $_SESSION['tokens'];
}

function store(array $tokens, array $idClaims): void
{
    $_SESSION['tokens'] = [
        'access_token' => $tokens['access_token'],
        'refresh_token' => $tokens['refresh_token'] ?? null,
        'id_token' => $tokens['id_token'],
        'expires_at' => time() + (int) ($tokens['expires_in'] ?? 900),
        'id_claims' => $idClaims,
    ];
}

function endSession(string $reason): void
{
    unset($_SESSION['tokens']);
    $_SESSION['ended'] = $reason;
}

function call(string $clientId, string $clientSecret): never
{
    checkCsrf();
    $method = $_POST['method'] ?? 'GET';
    $path = (string) ($_POST['path'] ?? '/');
    if (!in_array($method, ['GET', 'POST'], true) || !str_starts_with($path, '/') || str_contains($path, '//')) {
        http_response_code(400);
        exit;
    }
    $tokens = freshTokens($clientId, $clientSecret) ?? Html::redirect('/');
    $response = Http::request($method, Nexid::ordersApi() . $path, ['Authorization' => "Bearer {$tokens['access_token']}"]);
    if ($response->status === 401) {
        // Expired in flight, or the API's clock is ahead: renew once and repeat. A second 401 is shown as is.
        $tokens = freshTokens($clientId, $clientSecret, force: true) ?? Html::redirect('/');
        $response = Http::request($method, Nexid::ordersApi() . $path, ['Authorization' => "Bearer {$tokens['access_token']}"]);
    }
    home("{$method} {$path} → {$response->status}\n{$response->body}");
}

function renewNow(string $clientId, string $clientSecret): never
{
    checkCsrf();
    freshTokens($clientId, $clientSecret, force: true) ?? Html::redirect('/');
    home('Renewed: new access token and new refresh token.');
}

/** For testing: treat the access token as expired, so the next API call renews it first. */
function expireNow(): never
{
    checkCsrf();
    if (isset($_SESSION['tokens'])) {
        $_SESSION['tokens']['expires_at'] = time() - 1;
    }
    home('Access token marked as expired. The next API call renews it first.');
}

function logout(string $clientId, string $clientSecret): never
{
    checkCsrf();
    $tokens = $_SESSION['tokens'] ?? null;
    $_SESSION = [];
    session_destroy();
    if ($tokens === null) {
        Html::redirect('/');
    }
    $discovery = Nexid::discovery();
    if (isset($tokens['refresh_token'], $discovery['revocation_endpoint'])) {
        try { // RFC 7009: the refresh token stops working at once
            Http::request('POST', $discovery['revocation_endpoint'],
                ['Authorization' => 'Basic ' . base64_encode(urlencode($clientId) . ':' . urlencode($clientSecret))],
                form: ['token' => $tokens['refresh_token'], 'token_type_hint' => 'refresh_token']);
        } catch (\RuntimeException) {
            // best effort: the end-session request below also ends the Nexid session
        }
    }
    Html::redirect($discovery['end_session_endpoint'] . '?' . http_build_query([
        'id_token_hint' => $tokens['id_token'],
        'post_logout_redirect_uri' => BASE . '/',
        'client_id' => $clientId,
    ], '', '&', PHP_QUERY_RFC3986));
}

function checkCsrf(): void
{
    if (!hash_equals($_SESSION['csrf'] ?? "\0", (string) ($_POST['csrf'] ?? ''))) {
        http_response_code(400);
        exit('CSRF token mismatch');
    }
}

function notFound(): never
{
    http_response_code(404);
    exit('Not found');
}

function base64url(string $bytes): string
{
    return rtrim(strtr(base64_encode($bytes), '+/', '-_'), '=');
}
