---
title: Sign-in API
summary: Browser sign-in, MFA, passkey, federation and onboarding flows.
kind: reference
---

# Sign-in API

The Sign-in API is called by the login pages. It creates and steps up sessions. Most calls are anonymous and protected by rate limits,
lockout and anti-automation checks. Applications should not call it directly: integrate through a protocol (OIDC, SAML, WS-Fed) instead.

> [!NOTE]
> This reference is generated from the source by `docs/tools/gen_reference.py`. It lists 24 endpoints.

## Overview

| Resource | Methods | Endpoints |
|---|---|---|
| [auth](#resource-auth) | GET, POST | 17 |
| [Onboarding](#resource-onboarding) | GET, POST | 3 |
| [Session](#resource-session) | POST | 4 |

## auth

<a id="resource-auth"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/auth/context`](#GET--api-auth-context) | Get context |
| `GET` | [`/api/auth/external/callback`](#GET--api-auth-external-callback) | Identity provider callback |
| `POST` | [`/api/auth/external/callback`](#POST--api-auth-external-callback) | Identity provider callback (form post) |
| `GET` | [`/api/auth/external/{providerId}`](#GET--api-auth-external-providerid) | Start sign-in with an identity provider |
| `GET` | [`/api/auth/kerberos`](#GET--api-auth-kerberos) | List kerberos |
| `POST` | [`/api/auth/passkey/mfa/options`](#POST--api-auth-passkey-mfa-options) | Get passkey options for step-up |
| `POST` | [`/api/auth/passkey/mfa/verify`](#POST--api-auth-passkey-mfa-verify) | Verify passkey as second factor |
| `POST` | [`/api/auth/passkey/options`](#POST--api-auth-passkey-options) | Get passkey sign-in options |
| `POST` | [`/api/auth/passkey/verify`](#POST--api-auth-passkey-verify) | Sign in with a passkey |
| `POST` | [`/api/auth/password/confirm-email`](#POST--api-auth-password-confirm-email) | Confirm e-mail address |
| `POST` | [`/api/auth/password/forgot`](#POST--api-auth-password-forgot) | Request a password reset e-mail |
| `POST` | [`/api/auth/password/register`](#POST--api-auth-password-register) | Self-register an account |
| `POST` | [`/api/auth/password/reset`](#POST--api-auth-password-reset) | Reset password with a token |
| `POST` | [`/api/auth/password/verify`](#POST--api-auth-password-verify) | Sign in with password |
| `GET` | [`/api/auth/saml/{idpId}`](#GET--api-auth-saml-idpid) | Get SAML |
| `POST` | [`/api/auth/totp/recovery`](#POST--api-auth-totp-recovery) | Use a recovery code |
| `POST` | [`/api/auth/totp/verify`](#POST--api-auth-totp-verify) | Verify authenticator code |

### Get context

<a id="GET--api-auth-context"></a>

```http
GET /api/auth/context
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `tenant` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `returnUrl` | query | string, nullable | no |

**Response** `200`: [AuthContextResponse](#schema-authcontextresponsecontracts)

### Identity provider callback

<a id="GET--api-auth-external-callback"></a>

```http
GET /api/auth/external/callback
```

HTTP edge: reads the callback parameters and the one-time state cookie, then redirects to where the handler decides.

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `federation` |

**Response** `200`: string

### Identity provider callback (form post)

<a id="POST--api-auth-external-callback"></a>

```http
POST /api/auth/external/callback
```

HTTP edge: reads the callback parameters and the one-time state cookie, then redirects to where the handler decides.

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `federation` |

**Response** `200`: string

### Start sign-in with an identity provider

<a id="GET--api-auth-external-providerid"></a>

```http
GET /api/auth/external/{providerId}
```

HTTP edge: the handler builds the challenge; this stores it in the protected state cookie and redirects.

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `federation` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `providerId` | path | string (uuid) | yes |
| `returnUrl` | query | string, nullable | no |
| `mode` | query | string, nullable | no |

**Response** `200`: [ExternalLoginStart](#schema-externalloginstartexternallogins)

### List kerberos

<a id="GET--api-auth-kerberos"></a>

```http
GET /api/auth/kerberos
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `kerberos` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `returnUrl` | query | string, nullable | no |

**Response** `200`: [KerberosSignInResult](#schema-kerberossigninresultcontracts)

### Get passkey options for step-up

<a id="POST--api-auth-passkey-mfa-options"></a>

```http
POST /api/auth/passkey/mfa/options
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `passkey` |

**Request body** `application/json`: [PendingOptionsRequest](#schema-pendingoptionsrequestcontracts)

**Response** `200`: [CeremonyOptionsResponse](#schema-ceremonyoptionsresponsecontracts)

### Verify passkey as second factor

<a id="POST--api-auth-passkey-mfa-verify"></a>

```http
POST /api/auth/passkey/mfa/verify
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `passkey` |

**Request body** `application/json`: [PasskeyVerifyRequest](#schema-passkeyverifyrequestcontracts)

**Response** `200`

### Get passkey sign-in options

<a id="POST--api-auth-passkey-options"></a>

```http
POST /api/auth/passkey/options
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `passkey` |

**Request body** `application/json`: [PasskeyOptionsRequest](#schema-passkeyoptionsrequestcontracts)

**Response** `200`: [CeremonyOptionsResponse](#schema-ceremonyoptionsresponsecontracts)

### Sign in with a passkey

<a id="POST--api-auth-passkey-verify"></a>

```http
POST /api/auth/passkey/verify
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `passkey` |

**Request body** `application/json`: [PasskeyVerifyRequest](#schema-passkeyverifyrequestcontracts)

**Response** `200`

### Confirm e-mail address

<a id="POST--api-auth-password-confirm-email"></a>

```http
POST /api/auth/password/confirm-email
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `password` |

**Request body** `application/json`: [ConfirmEmailRequest](#schema-confirmemailrequestcontracts)

**Response** `200`

### Request a password reset e-mail

<a id="POST--api-auth-password-forgot"></a>

```http
POST /api/auth/password/forgot
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `password` |

**Request body** `application/json`: [ForgotPasswordRequest](#schema-forgotpasswordrequestcontracts)

**Response** `202`

### Self-register an account

<a id="POST--api-auth-password-register"></a>

```http
POST /api/auth/password/register
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `password` |

**Request body** `application/json`: [RegisterRequest](#schema-registerrequestcontracts)

**Response** `200`

### Reset password with a token

<a id="POST--api-auth-password-reset"></a>

```http
POST /api/auth/password/reset
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `password` |

**Request body** `application/json`: [ResetPasswordRequest](#schema-resetpasswordrequestcontracts)

**Response** `200`

### Sign in with password

<a id="POST--api-auth-password-verify"></a>

```http
POST /api/auth/password/verify
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `password` |

**Request body** `application/json`: [VerifyPasswordRequest](#schema-verifypasswordrequestcontracts)

**Response** `200`

### Get SAML

<a id="GET--api-auth-saml-idpid"></a>

```http
GET /api/auth/saml/{idpId}
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `saml` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `idpId` | path | string (uuid) | yes |
| `returnUrl` | query | string, nullable | no |

**Response** `200`: (SamlOutbound Outbound, SpChallengeState State)

### Use a recovery code

<a id="POST--api-auth-totp-recovery"></a>

```http
POST /api/auth/totp/recovery
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `totp` |

**Request body** `application/json`: [VerifyCodeRequest](#schema-verifycoderequestcontracts)

**Response** `200`

### Verify authenticator code

<a id="POST--api-auth-totp-verify"></a>

```http
POST /api/auth/totp/verify
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `totp` |

**Request body** `application/json`: [VerifyCodeRequest](#schema-verifycoderequestcontracts)

**Response** `200`

## Onboarding

<a id="resource-onboarding"></a>

| Method | Path | Summary |
|---|---|---|
| `GET` | [`/api/onboarding/reference-client`](#GET--api-onboarding-reference-client) | Get reference client |
| `POST` | [`/api/onboarding/signup`](#POST--api-onboarding-signup) | Sign up a new organisation |
| `GET` | [`/api/onboarding/slug-available`](#GET--api-onboarding-slug-available) | Get slug available |

### Get reference client

<a id="GET--api-onboarding-reference-client"></a>

```http
GET /api/onboarding/reference-client
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `appregistry` |

**Response** `200`: [ReferenceClientResponse](#schema-referenceclientresponsecontracts)

### Sign up a new organisation

<a id="POST--api-onboarding-signup"></a>

```http
POST /api/onboarding/signup
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `tenant` |

**Request body** `application/json`: [SignupRequest](#schema-signuprequestcontracts)

**Response** `200`

### Get slug available

<a id="GET--api-onboarding-slug-available"></a>

```http
GET /api/onboarding/slug-available
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `tenant` |

**Parameters**

| Name | In | Type | Required |
|---|---|---|---|
| `slug` | query | string, nullable | no |

**Response** `200`: [SlugAvailabilityResponse](#schema-slugavailabilityresponsecontracts)

## Session

<a id="resource-session"></a>

| Method | Path | Summary |
|---|---|---|
| `POST` | [`/api/session/establish`](#POST--api-session-establish) | Establish the session after authentication |
| `POST` | [`/api/session/logout`](#POST--api-session-logout) | Sign out |
| `POST` | [`/api/session/pending`](#POST--api-session-pending) | Get the pending sign-in state |
| `POST` | [`/api/session/step-up`](#POST--api-session-step-up) | Step up |

### Establish the session after authentication

<a id="POST--api-session-establish"></a>

```http
POST /api/session/establish
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `session` |

**Request body** `application/json`: [EstablishSessionRequest](#schema-establishsessionrequestcontracts)

**Response** `200`: [EstablishSessionResponse](#schema-establishsessionresponsecontracts)

### Sign out

<a id="POST--api-session-logout"></a>

```http
POST /api/session/logout
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `session` |

**Response** `200`

### Get the pending sign-in state

<a id="POST--api-session-pending"></a>

```http
POST /api/session/pending
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `session` |

**Request body** `application/json`: [PendingStatusRequest](#schema-pendingstatusrequestcontracts)

**Response** `200`: [PendingStatusResponse](#schema-pendingstatusresponsecontracts)

### Step up

<a id="POST--api-session-step-up"></a>

```http
POST /api/session/step-up
```

|  |  |
|---|---|
| Authorization | anonymous or signed-in user |
| Service | `session` |

**Response** `200`: [StepUpResponse](#schema-stepupresponsecontracts)

## Schemas

### AuthApplicationView

<a id="schema-authapplicationviewcontracts"></a>

C# type `AuthApplicationViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `displayName` | string | yes |  |
| `logoUrl` | string, nullable | no |  |
| `mfaRequired` | boolean | yes |  |

### AuthContextResponse

<a id="schema-authcontextresponsecontracts"></a>

C# type `AuthContextResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `tenant` | [AuthTenantView](#schema-authtenantviewcontracts) | yes |  |
| `branding` | [TenantBranding](#schema-tenantbrandingdomain) | yes |  |
| `methods` | [LoginMethodsView](#schema-loginmethodsviewcontracts) | yes |  |
| `selfRegistration` | boolean | yes |  |
| `passwordPolicy` | [PasswordPolicyView](#schema-passwordpolicyviewcontracts) | yes |  |
| `application` | [AuthApplicationView](#schema-authapplicationviewcontracts), nullable | no |  |
| `authenticated` | boolean | yes |  |
| `localization` | [AuthLocalizationView](#schema-authlocalizationviewcontracts) | yes |  |

### AuthLocalizationView

<a id="schema-authlocalizationviewcontracts"></a>

C# type `AuthLocalizationViewContracts`.

Languages the sign-in pages offer: the tenant default and the effective supported list (never empty).

| Property | Type | Required | Description |
|---|---|---|---|
| `defaultLocale` | string | yes |  |
| `supportedLocales` | array of string | yes |  |

### AuthTenantView

<a id="schema-authtenantviewcontracts"></a>

C# type `AuthTenantViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `slug` | string | yes |  |
| `name` | string | yes |  |

### CeremonyOptionsResponse

<a id="schema-ceremonyoptionsresponsecontracts"></a>

C# type `CeremonyOptionsResponseContracts`.

WebAuthn options serialised by Fido2NetLib (base64url binary fields) plus the ceremony id.

| Property | Type | Required | Description |
|---|---|---|---|
| `flowId` | string | yes |  |
| `options` | any JSON, nullable | no |  |

### ConfirmEmailRequest

<a id="schema-confirmemailrequestcontracts"></a>

C# type `ConfirmEmailRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `userId` | string (uuid) | yes |  |
| `token` | string | yes |  |

### EstablishSessionRequest

<a id="schema-establishsessionrequestcontracts"></a>

C# type `EstablishSessionRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `assertion` | string | yes |  |
| `rememberMe` | boolean | yes |  |

### EstablishSessionResponse

<a id="schema-establishsessionresponsecontracts"></a>

C# type `EstablishSessionResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `status` | string | yes |  |
| `pendingToken` | string, nullable | no |  |
| `methods` | array of string, nullable | no |  |

### ExternalChallengeState

<a id="schema-externalchallengestateservices"></a>

C# type `ExternalChallengeStateServices`.

Correlation state kept in an encrypted, short-lived cookie between challenge and callback.

| Property | Type | Required | Description |
|---|---|---|---|
| `providerId` | string (uuid) | yes |  |
| `tenantId` | string (uuid) | yes |  |
| `state` | string | yes |  |
| `codeVerifier` | string | yes |  |
| `nonce` | string | yes |  |
| `returnUrl` | string | yes |  |
| `mode` | string | yes |  |
| `linkUserId` | string (uuid), nullable | no |  |
| `expiresAt` | string (date-time) | yes |  |

### ExternalLoginStart

<a id="schema-externalloginstartexternallogins"></a>

C# type `ExternalLoginStartExternalLogins`.

Where to send the browser; `State` is set when a challenge was built and must be stored in the state cookie.

| Property | Type | Required | Description |
|---|---|---|---|
| `redirectUrl` | string | yes |  |
| `state` | [ExternalChallengeState](#schema-externalchallengestateservices), nullable | no |  |

### ForgotPasswordRequest

<a id="schema-forgotpasswordrequestcontracts"></a>

C# type `ForgotPasswordRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `email` | string | yes |  |
| `locale` | string, nullable | no |  |

### KerberosSignInResult

<a id="schema-kerberossigninresultcontracts"></a>

C# type `KerberosSignInResultContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `assertion` | string, nullable | no |  |
| `error` | string, nullable | no |  |

### LoginMethodsView

<a id="schema-loginmethodsviewcontracts"></a>

C# type `LoginMethodsViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `password` | boolean | yes |  |
| `passkey` | boolean | yes |  |
| `ldap` | boolean | yes |  |
| `kerberos` | boolean | yes | Windows integrated sign-in (SPNEGO) is configured for this tenant. |
| `providers` | array of [LoginProviderView](#schema-loginproviderviewcontracts) | yes |  |

### LoginProviderView

<a id="schema-loginproviderviewcontracts"></a>

C# type `LoginProviderViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `id` | string (uuid) | yes |  |
| `displayName` | string | yes |  |
| `kind` | string | yes |  |
| `startPath` | string | yes | Where the browser starts the redirect to the provider (Federation or SAML service). |

### PasskeyOptionsRequest

<a id="schema-passkeyoptionsrequestcontracts"></a>

C# type `PasskeyOptionsRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `username` | string, nullable | no |  |

### PasskeyVerifyRequest

<a id="schema-passkeyverifyrequestcontracts"></a>

C# type `PasskeyVerifyRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `flowId` | string | yes |  |
| `credential` | AuthenticatorAssertionRawResponse | yes |  |

### PasswordPolicyView

<a id="schema-passwordpolicyviewcontracts"></a>

C# type `PasswordPolicyViewContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `minLength` | integer | yes |  |
| `requireUppercase` | boolean | yes |  |
| `requireLowercase` | boolean | yes |  |
| `requireDigit` | boolean | yes |  |
| `requireSymbol` | boolean | yes |  |
| `hibpEnabled` | boolean | yes |  |

### PendingOptionsRequest

<a id="schema-pendingoptionsrequestcontracts"></a>

C# type `PendingOptionsRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `pendingToken` | string | yes |  |

### PendingStatusRequest

<a id="schema-pendingstatusrequestcontracts"></a>

C# type `PendingStatusRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `pendingToken` | string | yes |  |

### PendingStatusResponse

<a id="schema-pendingstatusresponsecontracts"></a>

C# type `PendingStatusResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `methods` | array of string | yes |  |
| `displayName` | string | yes |  |
| `email` | string, nullable | no |  |

### ReferenceClientResponse

<a id="schema-referenceclientresponsecontracts"></a>

C# type `ReferenceClientResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `tenant` | string | yes |  |
| `clientId` | string | yes |  |
| `authority` | string | yes |  |
| `redirectUri` | string | yes |  |
| `postLogoutRedirectUri` | string | yes |  |
| `scopes` | string | yes |  |

### RegisterRequest

<a id="schema-registerrequestcontracts"></a>

C# type `RegisterRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `email` | string | yes |  |
| `password` | string | yes |  |
| `displayName` | string, nullable | no |  |
| `acceptTerms` | boolean | yes |  |
| `locale` | string, nullable | no |  |

### ResetPasswordRequest

<a id="schema-resetpasswordrequestcontracts"></a>

C# type `ResetPasswordRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `userId` | string (uuid) | yes |  |
| `token` | string | yes |  |
| `password` | string | yes |  |

### SamlOutbound

<a id="schema-samloutboundcontracts"></a>

C# type `SamlOutboundContracts`.

An outbound message: a redirect URL, or an auto-posted form to `Url`.

| Property | Type | Required | Description |
|---|---|---|---|
| `isPost` | boolean | yes |  |
| `url` | string | yes |  |
| `fields` | map of string | yes |  |

### SignupRequest

<a id="schema-signuprequestcontracts"></a>

C# type `SignupRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `organisationName` | string | yes |  |
| `slug` | string | yes |  |
| `email` | string | yes |  |
| `password` | string | yes |  |
| `displayName` | string, nullable | no |  |
| `acceptTerms` | boolean | yes |  |

### SlugAvailabilityResponse

<a id="schema-slugavailabilityresponsecontracts"></a>

C# type `SlugAvailabilityResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `slug` | string | yes |  |
| `available` | boolean | yes |  |
| `error` | string, nullable | no |  |

### SpChallengeState

<a id="schema-spchallengestatecontracts"></a>

C# type `SpChallengeStateContracts`.

Outstanding AuthnRequest of the SP role, kept in an encrypted cookie until the IdP posts back.

| Property | Type | Required | Description |
|---|---|---|---|
| `tenantId` | string (uuid) | yes |  |
| `identityProviderId` | string (uuid) | yes |  |
| `requestId` | string | yes |  |
| `returnUrl` | string | yes |  |
| `expiresAt` | string (date-time) | yes |  |

### StepUpResponse

<a id="schema-stepupresponsecontracts"></a>

C# type `StepUpResponseContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `pendingToken` | string | yes |  |
| `methods` | array of string | yes |  |
| `alreadySatisfied` | boolean | yes |  |

### TenantBranding

<a id="schema-tenantbrandingdomain"></a>

C# type `TenantBrandingDomain`.

| Property | Type | Required | Description |
|---|---|---|---|
| `displayName` | string, nullable | no |  |
| `logoUrl` | string, nullable | no |  |
| `faviconUrl` | string, nullable | no |  |
| `primaryColor` | string | yes |  |
| `accentColor` | string | yes |  |
| `backgroundColor` | string | yes |  |
| `surfaceColor` | string | yes |  |
| `textColor` | string | yes |  |
| `loginTitle` | string, nullable | no |  |
| `loginSubtitle` | string, nullable | no |  |
| `privacyPolicyUrl` | string, nullable | no |  |
| `termsUrl` | string, nullable | no |  |
| `supportEmail` | string, nullable | no |  |

### VerifyCodeRequest

<a id="schema-verifycoderequestcontracts"></a>

C# type `VerifyCodeRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `pendingToken` | string | yes |  |
| `code` | string | yes |  |

### VerifyPasswordRequest

<a id="schema-verifypasswordrequestcontracts"></a>

C# type `VerifyPasswordRequestContracts`.

| Property | Type | Required | Description |
|---|---|---|---|
| `username` | string | yes |  |
| `password` | string | yes |  |
