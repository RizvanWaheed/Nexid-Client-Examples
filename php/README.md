# Nexid examples · PHP

PHP 8.3 clients of Nexid, written without a framework: the built-in web server, ext-curl, and two well-known libraries,
[firebase/php-jwt](https://github.com/firebase/php-jwt) for JWTs and [onelogin/php-saml](https://github.com/SAML-Toolkits/php-saml)
for SAML. They read `examples/.env`, written by `python3 examples/seed/seed.py`.

| Script | Protocol / grant | Port | Library |
|---|---|---|---|
| `web/index.php` | OIDC authorization code + PKCE (confidential), ID token validation, refresh before expiry, one retry after 401, end of session, revocation, RP-initiated logout | 7601 | ext-curl + php-jwt |
| `api/index.php` | Orders API: JWT `at+jwt` validated offline, `client_id` check, AuthZEN decisions, entitlements, obligations, CORS | 7602 | php-jwt |
| `saml/index.php` | SAML 2.0 SP: AuthnRequest (redirect), signed Response (POST), InResponseTo, SP metadata | 7604 | php-saml |
| `bin/client-credentials.php` | OAuth client credentials (Machine client), token cached until a minute before expiry | — | ext-curl |
| `bin/device.php` | Device authorization grant (RFC 8628), public Native client, refresh-token rotation | — | ext-curl |
| `bin/ldap.php` | LDAPv3 paged search (RFC 2696), user bind, RFC 4515 escaping, optional StartTLS | — | ext-ldap |
| `bin/radius.php` | RADIUS PAP with Message-Authenticator, Access-Challenge (MFA), Status-Server | — | none (sockets) |
| `bin/scim.php` | SCIM 2.0 joiner → mover → leaver, groups, PATCH, filter | — | ext-curl |
| `bin/authz.php` | AuthZEN batch evaluations, consistency, ReBAC lookup, explain | — | ext-curl |

## Run

PHP 8.3 or later with `curl`, `openssl`, `json` and `session` (and `ldap` for `bin/ldap.php`), and Composer 2.

```bash
python3 examples/seed/seed.py                 # once the stack runs
cd examples/php
composer install

composer api                                  # php -S localhost:7602 api/index.php
composer web                                  # http://localhost:7601
composer saml                                 # http://localhost:7604
php bin/client-credentials.php
php bin/device.php
php bin/ldap.php alice@acme.test 'Examples-Pa55phrase!'
php bin/radius.php alice@acme.test 'Examples-Pa55phrase!'
php bin/scim.php
php bin/authz.php
```

The clients call the PHP Orders API on 7602 by default; `ORDERS_API_URL=http://localhost:7002` targets the .NET API, and
the other web clients and SPAs can call this one. `bin/client-credentials.php`, `bin/device.php`, `bin/radius.php`,
`bin/scim.php` and `bin/authz.php` need no package and also run before `composer install`.

## Notes

* **Plain HTTP** only for a loopback issuer. The session cookies are `Secure` for every other issuer, and curl always
  verifies TLS certificates.
* **Tokens stay on the server.** The PHP session is stored server-side; the cookie carries only the session id.
* **Token expiry in the web app.** Before each API call the access token is renewed when it has less than 60 seconds
  left. A 401 from the API triggers one renewal and one retry. If Nexid refuses the refresh token (`invalid_grant`:
  sign-out, revoked or timed-out session, disabled account, …), the tokens are dropped and the page says the session
  has ended. *Expire access token now* and *Renew now* let you try each path.
* **One refresh at a time.** Nexid rotates refresh tokens, so two parallel refreshes with the same token would make the
  second fail. PHP's file session handler locks the session for the length of a request, which serialises them. If
  you move sessions to Redis or a database, keep a lock (phpredis: `redis.session.locking_enabled=1`).
* **Shared caches.** PHP starts fresh for every request, so discovery, the JWKS and client-credentials tokens are cached
  in files in the temporary directory (`src/FileCache.php`), with a lock so concurrent requests fetch them once. Use
  APCu, Redis or your framework's cache in production.
* **`typ` `at+jwt`**, the issuer, the audience and the nonce are checked in `src/TokenValidator.php`; php-jwt checks the
  signature and the time claims only.
* **Audience.** User access tokens carry no `aud` unless an `authz.*` scope was requested, so the API validates
  `client_id`/`azp` against `ORDERS_API_ALLOWED_CLIENTS`.
* **Authorization header.** The built-in server passes it to PHP. Behind Apache with PHP-FPM, pass it on explicitly
  (`SetEnvIf Authorization "(.*)" HTTP_AUTHORIZATION=$1`); NGINX with `fastcgi_params` passes it by default.
* **Approvals** are kept in a JSON file in the temporary directory; delete `nexid-examples-php-orders.json` to reset them.
* **SAML Single Logout** needs an SP signing certificate registered in Nexid; the example signs out locally.
