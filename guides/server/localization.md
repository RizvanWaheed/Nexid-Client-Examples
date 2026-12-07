---
title: Configuring languages
summary: Offer the sign-in pages, consoles and e-mails in English and 25 more languages, and add or extend translations.
category: Server
order: 12
---

# Configuring languages

Nexid ships with **English as the source and default language** and the 25 community languages that Keycloak lists on its [translations page](https://www.keycloak.org/translations): Armenian, Catalan, Chinese (Simplified), Chinese (Traditional), Czech, Danish, Dutch, French, Georgian, German, Greek, Hungarian, Indonesian, Italian, Japanese, Persian, Portuguese (Brazil), Romanian, Russian, Slovenian, Spanish, Swedish, Turkish, Ukrainian and Vietnamese. Persian is laid out right-to-left.

Each organisation (tenant) chooses which of these languages it offers and which one is its default. Users choose a language with the selector at the bottom of the sign-in page, in the header of the account console or in the admin sidebar. They can also save a language in their profile. The [Translations](../../reference/translations.md) page lists how much of each language is translated.

## Supported languages

| Code | Language | Native name | Direction |
|---|---|---|---|
| `en` | English (default) | English | LTR |
| `hy` | Armenian | Հայերեն | LTR |
| `ca` | Catalan | Català | LTR |
| `zh-Hans` | Chinese (Simplified) | 简体中文 | LTR |
| `zh-Hant` | Chinese (Traditional) | 繁體中文 | LTR |
| `cs` | Czech | Čeština | LTR |
| `da` | Danish | Dansk | LTR |
| `nl` | Dutch | Nederlands | LTR |
| `fr` | French | Français | LTR |
| `ka` | Georgian | ქართული | LTR |
| `de` | German | Deutsch | LTR |
| `el` | Greek | Ελληνικά | LTR |
| `hu` | Hungarian | Magyar | LTR |
| `id` | Indonesian | Bahasa Indonesia | LTR |
| `it` | Italian | Italiano | LTR |
| `ja` | Japanese | 日本語 | LTR |
| `fa` | Persian | فارسی | RTL |
| `pt-BR` | Portuguese (Brazil) | Português (Brasil) | LTR |
| `ro` | Romanian | Română | LTR |
| `ru` | Russian | Русский | LTR |
| `sl` | Slovenian | Slovenščina | LTR |
| `es` | Spanish | Español | LTR |
| `sv` | Swedish | Svenska | LTR |
| `tr` | Turkish | Türkçe | LTR |
| `uk` | Ukrainian | Українська | LTR |
| `vi` | Vietnamese | Tiếng Việt | LTR |

Codes are BCP 47. Nexid also accepts the Java and Keycloak spellings, and maps regional tags to a shipped language: `pt_BR` and `pt-PT` become `pt-BR`; `zh_Hans`, `zh-CN` and `zh-SG` become `zh-Hans`; `zh-TW`, `zh-HK` and `zh-MO` become `zh-Hant`; `de-AT` becomes `de`.

## Choosing the languages of an organisation

In the admin console, open **Settings & branding → Languages**.

1. Select the **Default language**. It is used when nothing else selects a language the organisation offers.
2. Leave **Offer every available language** selected, or clear it and select the languages to offer. The default language is always offered.
3. Click **Save**. The sign-in pages pick up the change within a minute, because tenant settings are cached for 30–60 seconds.

The same setting is available through the Admin REST API:

```http
PUT /api/admin/tenant/localization
Content-Type: application/json

{ "defaultLocale": "pt-BR", "supportedLocales": ["pt-BR", "es", "en"] }
```

An empty `supportedLocales` list offers every shipped language. Codes are normalised (`pt_br` is stored as `pt-BR`). The request is rejected with `400` when a code is not a shipped language or when the default language is not in the list. `GET /api/admin/tenant` returns the current value in `localization`.

## How the language is chosen

```mermaid
flowchart TD
    A[Request] --> B{"kc_locale, lang or ui_locales<br/>on the page or in the OIDC returnUrl?"}
    B -- "offered" --> Z[Use it and remember it on this device]
    B -- "no" --> C{"Language chosen earlier<br/>on this device?"}
    C -- "offered" --> Y[Use it]
    C -- "no" --> D{"Browser language<br/>(navigator.languages)?"}
    D -- "offered" --> Y
    D -- "no" --> E[Organisation default]
    Y --> F{"Signed in and a<br/>profile language is set?"}
    E --> F
    F -- "offered" --> G[Use the profile language]
    F -- "no" --> H[Keep the current language]
```

* **OIDC `ui_locales`**: an application can request a language with the standard `ui_locales` parameter of the authorization request (space-separated, in order of preference), for example `/connect/authorize?…&ui_locales=de%20en`. `kc_locale` (Keycloak) and `lang` are also accepted.
* **Profile language**: when a user saves a language under **Account → Profile**, it applies at every sign-in and to the e-mails sent to that user. The `locale` claim in ID tokens and the SCIM `preferredLanguage` attribute carry the same value. Users whose profile is managed by LDAP can still change their language.
* **Right-to-left**: Nexid sets `lang` and `dir` on the `<html>` element. Layout uses logical CSS properties (`margin-inline-start`, `text-align: start`), so Persian mirrors correctly.
* **Dates and times** are formatted with the browser's `Intl` API in the selected language.

## E-mails

The confirmation, password-reset and invitation e-mails are sent in the recipient's language:

1. the user's profile language, if the organisation offers it;
2. otherwise the language the request was made in (the self-registration and forgot-password pages send it);
3. otherwise the organisation default.

The catalogs are embedded in `Nexid.Auth.Application` (`Email/Locales/<code>.json`) and are complete for every shipped language. Organisation and product names are HTML-encoded before they are inserted.

## What is translated

| Area | Coverage in 1.2.0 |
|---|---|
| Sign-in, registration, password reset, MFA and passkey pages; error messages; language selector; shared components | Complete in every language |
| E-mails | Complete in every language |
| Account console | Navigation, profile and common actions; other text in English |
| Admin console | Navigation and common actions; other text in English |
| Messages generated by the server (`title` of problem responses) | English |

Untranslated text always falls back to English, so a partly translated language is always usable.

## Adding or improving translations

The web app uses source-text keys (gettext style): the English text is the key, so the code is readable and a missing translation shows English.

* In templates: `{{ 'Sign in' | t }}`, with placeholders `{{ 'Not {name}?' | t: { name: tenant.name } }}`, and in attributes `[placeholder]="'e.g. acme' | t"`.
* In code: `t('Delete {name}?', { name })` translates now; `tk('Profile saved.')` only marks text that is translated where it is displayed (alerts and labels pipe their text through `t`).
* Catalogs: `web/public/i18n/<code>.json`, a flat object `{ "English text": "Translation" }`. English needs no file.

```bash
cd web
node scripts/i18n.mjs extract   # writes src/i18n/messages.en.json: every source message and where it is used
node scripts/i18n.mjs check     # coverage per language and area; fails on a placeholder mismatch
node scripts/i18n.mjs report    # writes public/i18n/coverage.json for the Translations page
```

To translate more of a language, add entries from `messages.en.json` to its catalog, keep every `{placeholder}` unchanged, and run `check`. To add a language that is not shipped, add it to `LOCALES` in `web/src/app/core/i18n/locales.ts` and to `Locales.All` in `Nexid.Auth.SharedKernel/Domain/LocalesDomain.cs`, then add `web/public/i18n/<code>.json` and `Email/Locales/<code>.json`. The unit tests check that every shipped language has a complete e-mail catalog.

> [!NOTE]
> Catalogs are fetched once per language and cached by the browser (`/i18n/<code>.json`). Serve `/i18n/` with a short cache lifetime, or add a version query string, when you change translations between releases.

## Additional resources

* [Translations](../../reference/translations.md): coverage per language.
* [Server Administration Guide](../../books/server-admin.md): organisation settings and branding.
* [Admin REST API](../../reference/admin-rest-api.md): `PUT /api/admin/tenant/localization`.
