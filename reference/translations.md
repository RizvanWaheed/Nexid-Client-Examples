---
title: Translations
summary: Languages Nexid ships, and how much of each is translated.
kind: reference
---

# Translations

Nexid is written in English, the default language, and ships the 25 community languages listed on Keycloak's [translations page](https://www.keycloak.org/translations). This page is generated from `web/public/i18n/coverage.json` (`node scripts/i18n.mjs report`). See [Configuring languages](../guides/server/localization.md) to choose the languages of an organisation and to contribute translations.

## Source messages

| Area | Messages | What it covers |
|---|---|---|
| Sign-in | 107 | Sign-in, registration, password reset, MFA and passkey pages, error messages, shared components |
| E-mails | 12 | Confirmation, password reset and invitation e-mails |
| Account console | 135 | Profile, security, devices and sessions, access, privacy |
| Admin console | 787 | Every admin page |

## Coverage

| Language | Native name | Code | Sign-in | E-mails | Account console | Admin console | Overall (web) |
|---|---|---|---|---|---|---|---|
| English | English | `en` | 100% | 100% | 100% | 100% | 100% |
| Armenian | Հայերեն | `hy` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Catalan | Català | `ca` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Chinese (Simplified) | 简体中文 | `zh-Hans` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Chinese (Traditional) | 繁體中文 | `zh-Hant` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Czech | Čeština | `cs` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Danish | Dansk | `da` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Dutch | Nederlands | `nl` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| French | Français | `fr` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Georgian | ქართული | `ka` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| German | Deutsch | `de` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Greek | Ελληνικά | `el` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Hungarian | Magyar | `hu` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Indonesian | Bahasa Indonesia | `id` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Italian | Italiano | `it` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Japanese | 日本語 | `ja` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Persian | فارسی | `fa` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Portuguese (Brazil) | Português (Brasil) | `pt-BR` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Romanian | Română | `ro` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Russian | Русский | `ru` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Slovenian | Slovenščina | `sl` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Spanish | Español | `es` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Swedish | Svenska | `sv` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Turkish | Türkçe | `tr` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Ukrainian | Українська | `uk` | 100% | 100% | 14.1% | 1.4% | 13.3% |
| Vietnamese | Tiếng Việt | `vi` | 100% | 100% | 14.1% | 1.4% | 13.3% |

Text that is not translated is shown in English. Persian (`fa`) is laid out right-to-left.

## Contributing

1. `cd web && node scripts/i18n.mjs extract` lists every source message, with the files that use it, in `src/i18n/messages.en.json`.
2. Add translations to `web/public/i18n/<code>.json` (`{ "English text": "Translation" }`). Keep `{placeholders}` unchanged.
3. `node scripts/i18n.mjs check` must pass, then `node scripts/i18n.mjs report` refreshes this page's data.
