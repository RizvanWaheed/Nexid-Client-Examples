<?php

/*
 * Nexid example · SAML 2.0 service provider with onelogin/php-saml (http://localhost:7604).
 *
 * Registered by the seed as "Examples · SAML SP (php)": entity id urn:nexid:examples:saml:php,
 * ACS http://localhost:7604/saml/acs (HTTP-POST), NameID e-mail, Basic attributes. The IdP's entity id, signing
 * certificates and SSO endpoint come from Nexid's metadata.
 *
 *     composer install && composer saml         # or: php -S localhost:7604 saml/index.php
 */

declare(strict_types=1);

require dirname(__DIR__) . '/bootstrap.php';

use Nexid\Examples\Env;
use Nexid\Examples\FileCache;
use Nexid\Examples\Html;
use Nexid\Examples\Nexid;
use OneLogin\Saml2\Auth;
use OneLogin\Saml2\Constants;
use OneLogin\Saml2\IdPMetadataParser;

const PORT = 7604;
const BASE = 'http://localhost:' . PORT;

// The ACS receives a POST from Nexid. Locally both run on "localhost" (same site: ports do not count), so a Lax cookie
// comes along; across sites the session cookie must be SameSite=None; Secure, or the InResponseTo check has no request id.
session_name('nexid-example-php-saml');
session_set_cookie_params(['httponly' => true, 'path' => '/',
    'samesite' => Nexid::issuerIsLocal() ? 'Lax' : 'None', 'secure' => !Nexid::issuerIsLocal()]);
session_start();

$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';

match (true) {
    $method === 'GET' && $path === '/' => home(),
    $method === 'GET' && $path === '/login' => login(),
    $method === 'POST' && $path === '/saml/acs' => acs(),
    $method === 'GET' && $path === '/saml/metadata' => metadata(),
    $method === 'POST' && $path === '/logout' => logout(),
    default => (static function (): never { http_response_code(404); exit('Not found'); })(),
};

/** php-saml settings: this SP, plus the IdP read from Nexid's metadata (cached for 10 minutes). */
function settings(): array
{
    $metadataUrl = Env::required('NEXID_SAML_IDP_METADATA');
    $idp = FileCache::remember('nexid-saml-idp-' . md5($metadataUrl), 600,
        static fn(): array => IdPMetadataParser::parseRemoteXML($metadataUrl, null, null, Constants::BINDING_HTTP_REDIRECT));
    return IdPMetadataParser::injectIntoSettings([
        'strict' => true, // validates destination, audience, recipient, timestamps and signatures
        'debug' => false,
        'baseurl' => BASE . '/saml/', // behind a proxy, the public URL (php-saml otherwise reads it from $_SERVER)
        'sp' => [
            'entityId' => Env::required('NEXID_SAML_SP_ENTITY_ID_PHP'),
            'assertionConsumerService' => ['url' => BASE . '/saml/acs', 'binding' => Constants::BINDING_HTTP_POST],
            'NameIDFormat' => Constants::NAMEID_EMAIL_ADDRESS,
        ],
        'security' => [
            'wantMessagesSigned' => true,    // Nexid signs the Response …
            'wantAssertionsSigned' => true,  // … and the Assertion (RSA-SHA256)
            'authnRequestsSigned' => false,  // the seed registers no SP certificate
            'rejectDeprecatedAlgorithm' => true,
            'allowRepeatAttributeName' => true,
        ],
    ], $idp);
}

function home(): never
{
    $user = $_SESSION['saml'] ?? null;
    if ($user === null) {
        Html::page('Nexid · PHP SAML SP', '<h1>Nexid example · SAML 2.0 service provider (php-saml)</h1>'
            . '<p>AuthnRequest by HTTP-Redirect; the signed Response is posted to /saml/acs.</p>'
            . '<p><a href="/login"><button>Sign in with Nexid (SAML)</button></a> · <a href="/saml/metadata">SP metadata</a></p>');
    }
    $rows = '';
    foreach ($user['attributes'] as $name => $values) {
        $rows .= '<tr><th>' . Html::e($name) . '</th><td>' . Html::e(implode(', ', $values)) . '</td></tr>';
    }
    Html::page('Nexid · SAML session', '<h1>Signed in with SAML as ' . Html::e($user['name_id']) . '</h1>'
        . '<form method="post" action="/logout"><input type="hidden" name="csrf" value="' . Html::e($_SESSION['csrf']) . '">'
        . '<button>Sign out (local)</button></form>'
        . '<p>NameID format ' . Html::e($user['name_id_format'] ?? '') . ', session index ' . Html::e($user['session_index'] ?? '') . '</p>'
        . "<table>{$rows}</table>");
}

function login(): never
{
    $auth = new Auth(settings());
    $url = $auth->login(BASE . '/', [], false, false, true); // stay: return the URL instead of redirecting
    $_SESSION['request_id'] = $auth->getLastRequestID();     // InResponseTo check at the ACS
    Html::redirect($url);
}

function acs(): never
{
    $auth = new Auth(settings());
    $requestId = $_SESSION['request_id'] ?? null;
    unset($_SESSION['request_id']);
    $auth->processResponse($requestId); // null: an IdP-initiated response is accepted
    if ($auth->getErrors() !== [] || !$auth->isAuthenticated()) {
        http_response_code(400);
        Html::page('SAML error', '<h1>SAML response rejected</h1><pre>' . Html::e(implode(', ', $auth->getErrors()) . "\n"
            . ($auth->getLastErrorReason() ?? '')) . '</pre><a href="/">Back</a>');
    }
    session_regenerate_id(true);
    $_SESSION = [
        'csrf' => bin2hex(random_bytes(32)),
        'saml' => [
            'name_id' => $auth->getNameId(),
            'name_id_format' => $auth->getNameIdFormat(),
            'session_index' => $auth->getSessionIndex(),
            'attributes' => $auth->getAttributes(),
        ],
    ];
    Html::redirect('/');
}

function metadata(): never
{
    $sp = (new Auth(settings()))->getSettings();
    $xml = $sp->getSPMetadata();
    $errors = $sp->validateMetadata($xml);
    if ($errors !== []) {
        http_response_code(500);
        exit(implode(', ', $errors));
    }
    header('Content-Type: application/samlmetadata+xml');
    echo $xml;
    exit;
}

function logout(): never
{
    // Local sign-out. SAML Single Logout requires an SP signing certificate registered in Nexid.
    if (!hash_equals($_SESSION['csrf'] ?? "\0", (string) ($_POST['csrf'] ?? ''))) {
        http_response_code(400);
        exit('CSRF token mismatch');
    }
    $_SESSION = [];
    session_destroy();
    Html::redirect('/');
}
