# Nexid examples · mobile apps

Five apps sign in to Nexid the way the OAuth guidance for native apps
([RFC 8252](https://www.rfc-editor.org/rfc/rfc8252), the OAuth 2.0 Security BCP) asks:

* The sign-in page opens in the **system browser**, never in a WebView: the app never sees the password, and the
  browser's Nexid session gives single sign-on.
* The flow is **authorization code + PKCE** with a **public client** (no secret in the app) and a **private-use URI
  scheme** per app.
* **Tokens are kept in the platform's secure storage** and renewed before they expire.

| App | Folder | Platform | Libraries | Redirect URI |
|---|---|---|---|---|
| Android (Java) | [android-java](android-java) | Android 8+ | AppAuth-Android 0.11, Android Keystore | `com.nexid.examples.androidjava:/oauth2redirect` |
| Android (Kotlin) | [android-kotlin](android-kotlin) | Android 8+ | AppAuth-Android 0.11, coroutines, Android Keystore | `com.nexid.examples.androidkotlin:/oauth2redirect` |
| iOS (Swift) | [ios-swift](ios-swift) | iOS 17+ | none: ASWebAuthenticationSession, CryptoKit, Keychain | `com.nexid.examples.iosswift:/oauth2redirect` |
| React Native | [react-native](react-native) | Android and iOS (Expo SDK 58) | expo-auth-session, expo-secure-store | `com.nexid.examples.reactnative:/oauth2redirect` |
| Flutter | [flutter](flutter) | Android and iOS | flutter_appauth, flutter_secure_storage | `com.nexid.examples.flutter:/oauth2redirect` |

All five apps do the same things:

* **Sign in** with the "Examples · Mobile" client. Nexid requires the S256 PKCE challenge. The apps check the ID token's
  issuer, audience, expiry and nonce.
* **Keep the tokens** in secure storage:
  * Android: an AES-GCM key in the Android Keystore;
  * iOS: the Keychain, `…AfterFirstUnlockThisDeviceOnly`;
  * React Native and Flutter: the same stores, through their plugins.

  Backups are off, so tokens never leave the device.
* **Renew** the access token within 60 seconds of its expiry, before an API call. Only one renewal runs at a time,
  because Nexid rotates refresh tokens. A 401 from the API triggers one renewal and one retry. `invalid_grant` ends the
  session, and the app says so.
* **Call the Orders API** of any stack (`GET /me`, `GET /orders`, approve, export).
* **Show what the user may do.** *what may I do?* calls `GET /orders/{id}/actions`. The API asks Nexid Authorization in
  one AuthZEN batch, and the Approve and Export buttons follow the answer.

  A public client must not hold the `authz.check` scope, because it could then ask about any user. So the app asks
  the API, and the API decides again when the action is called.
* **Sign out.** The app revokes the refresh token (RFC 7009), deletes the stored tokens and calls the end-session
  endpoint in the browser, so the browser's Nexid session ends too.
* **Testing buttons.** *Renew now* and *Expire access token now* let you try each renewal path.

## Run

1. Start Nexid and an Orders API, and seed the tenant (see [examples/README.md](../README.md)). The seed registers
   "Examples · Mobile" with the five redirect URIs and writes `NEXID_MOBILE_CLIENT_ID` to `examples/.env`.

2. Write each app's settings file. It holds the issuer, client id, redirect URIs and Orders API, and nothing secret:

   ```bash
   python3 examples/mobile/configure.py                                   # Orders API: .NET on 7002
   python3 examples/mobile/configure.py --orders-api http://localhost:7702   # or the Go API
   ```

3. Make `localhost` reach your computer from the app. The ID token's issuer must be the address Nexid calls itself
   (`http://localhost:8080`), so the apps use `localhost`, not your machine's IP address:

   * **Android emulator or USB device:** `adb reverse tcp:8080 tcp:8080 && adb reverse tcp:7002 tcp:7002`.
   * **iOS simulator:** nothing to do; it shares the Mac's network. On a physical iPhone, use an HTTPS issuer that
     the phone can reach.

4. Build and run the app:

   | App | Commands |
   |---|---|
   | Android (Java or Kotlin) | Open the folder in Android Studio (AGP 9.2, JDK 17), or `./gradlew installDebug` |
   | iOS (Swift) | `brew install xcodegen && cd ios-swift && xcodegen && open NexidExample.xcodeproj` (Xcode 16+) |
   | React Native | `cd react-native && npm run setup && npm run android` (or `npm run ios`): a development build, not Expo Go, because of the private-use scheme |
   | Flutter | `cd flutter && python3 tool/setup.py && flutter run` (`setup.py` creates the platform folders and adds AppAuth's redirect scheme) |

5. Sign in as `alice@acme.test` with the password `Examples-Pa55phrase!`. Tap *o-1001: what may I do?*: approve and
   export are allowed, and export carries the `watermark` obligation. bob may only read.

## Production notes

* **HTTPS everywhere.** The apps allow plain HTTP only to `localhost` (Android network security config, iOS
  `NSAllowsLocalNetworking`). Remove those exceptions in a release build.
* **Claimed HTTPS links.** Android App Links and iOS Universal Links are safer redirect URIs than a private-use scheme,
  because no other app can claim them. Register them in Nexid as the redirect URI and serve
  `assetlinks.json` / `apple-app-site-association`.
* **Session length.** A refresh token lasts as long as the Nexid session allows. After an idle timeout or a sign-out
  elsewhere, renewal fails with `invalid_grant`, and the app asks the user to sign in again. Refreshing tokens does
  not count as activity.
* **Biometrics.** To require Face ID or a fingerprint before the refresh token is used, add an access control to the
  Keychain item (`.userPresence`) or a Keystore key with `setUserAuthenticationRequired(true)`.
