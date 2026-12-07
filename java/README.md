# Nexid examples · Java / Spring Boot

Spring Boot 4.1 (Spring Security 7, Java 21) clients of Nexid, plus plain-Java command-line clients. They read
`examples/.env`, written by `python3 examples/seed/seed.py` (Spring imports it with
`spring.config.import: optional:file:../.env[.properties]`).

| Module | Protocol / grant | Port | Built on |
|---|---|---|---|
| `web-login` | OIDC authorization code + PKCE (confidential), refresh, RP-initiated logout, calls the API | 7201 | `spring-boot-starter-security-oauth2-client` |
| `resource-server` | Orders API: JWT `at+jwt` validated offline, `client_id` check, AuthZEN decisions, entitlements, CORS | 7202 | `spring-boot-starter-security-oauth2-resource-server`, `RestClient` |
| `saml-sp` | SAML 2.0 SP: AuthnRequest (redirect), signed Response (POST), SP metadata | 7204 | `spring-boot-starter-security-saml2` (OpenSAML 5) |
| `cli` | `client-credentials`, `device` (RFC 8628), `ldap` (JNDI, paged, StartTLS), `radius` (UDP, Message-Authenticator, challenge), `scim`, `authz` | — | JDK 21 + Jackson 3 |

## Run

```bash
python3 examples/seed/seed.py                 # once the stack runs (Aspire or docker compose)
cd examples/java
mvn -q package -DskipTests                    # downloads Spring Boot and OpenSAML (Shibboleth repository)

java -jar resource-server/target/resource-server-1.0.0.jar     # :7202
java -jar web-login/target/web-login-1.0.0.jar                 # http://localhost:7201
java -jar saml-sp/target/saml-sp-1.0.0.jar                     # http://localhost:7204

java -jar cli/target/cli.jar client-credentials
java -jar cli/target/cli.jar device
java -jar cli/target/cli.jar ldap alice@acme.test 'Examples-Pa55phrase!'
java -jar cli/target/cli.jar radius alice@acme.test 'Examples-Pa55phrase!'
java -jar cli/target/cli.jar radius --status
java -jar cli/target/cli.jar scim
java -jar cli/target/cli.jar authz
```

Run the jars from `examples/java` (or a module directory) so `../.env` resolves; environment variables override the file.
The clients call the Spring API on 7202 by default; `ORDERS_API_URL=http://localhost:7002` targets the .NET API.

## Notes

* **`at+jwt`**: Spring Security 7's default validators (`JwtValidators.createDefault…`) include
  `JwtTypeValidator.jwt()`, which accepts only `typ: JWT`. `resource-server` lists its validators explicitly — expiry,
  issuer, `typ: at+jwt` (RFC 9068, so ID tokens are refused) and the calling client.
* **Audience**: Nexid user access tokens carry no `aud` unless an `authz.*` scope was requested, so the API validates
  `client_id`/`azp` against `ORDERS_API_ALLOWED_CLIENTS` instead of an audience.
* **PKCE** is required by Nexid for every client; `web-login` adds it with `OAuth2AuthorizationRequestCustomizers.withPkce()`.
* **Entitlements**: claims when `authz_mode=token`, otherwise `GET /v1/decision/entitlements/{subject}`. Every error is a
  deny (fail closed).
* **SAML Single Logout** needs an SP signing credential registered in Nexid; the example signs out locally.
* **LDAP** URL: `ldap://localhost:3389` under Aspire, `ldap://localhost:389` under Compose. `LDAP_STARTTLS=true` upgrades
  the connection before the bind. JNDI escapes `{0}` filter arguments (RFC 4515).
