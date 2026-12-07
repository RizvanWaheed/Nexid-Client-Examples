package com.nexid.examples.cli;

import java.util.Map;

/** Device authorization grant (RFC 8628) with the public Native client "Examples · Orders CLI". */
final class DeviceExample {
    static void run(Env env) throws Exception {
        var oauth = new OAuth(env);
        var clientId = env.required("NEXID_NATIVE_CLIENT_ID");
        var start = Http.form(oauth.endpoint("device_authorization_endpoint"), clientId, null,
            Map.of("client_id", clientId, "scope", "openid profile email roles groups offline_access authz.entitlements"));
        var device = start.json();
        if (!start.ok()) throw new IllegalStateException("Device authorization refused: " + start.body());

        System.out.println("\nTo sign in, open " + device.path("verification_uri").asString() + " and enter the code " + device.path("user_code").asString());
        if (!device.path("verification_uri_complete").asString().isEmpty())
            System.out.println("(or open " + device.path("verification_uri_complete").asString() + ")");
        System.out.println("Waiting for approval…");

        var interval = Math.max(device.path("interval").asLong(5), 1);
        var deadline = System.currentTimeMillis() + device.path("expires_in").asLong(600) * 1000;
        while (System.currentTimeMillis() < deadline) {
            Thread.sleep(interval * 1000);
            try {
                var tokens = oauth.token(clientId, null, Map.of(
                    "grant_type", "urn:ietf:params:oauth:grant-type:device_code", "device_code", device.path("device_code").asString(), "client_id", clientId));
                var access = tokens.path("access_token").asString();
                System.out.println("\nSigned in. Access token expires in " + tokens.path("expires_in").asLong() + " s.");
                System.out.println("ID token claims:\n" + Http.pretty(OAuth.payload(tokens.path("id_token").asString())));
                var userInfo = Http.send("GET", oauth.endpoint("userinfo_endpoint"), access, null, null);
                System.out.println("UserInfo:\n" + userInfo.body());
                ClientCredentialsExample.call(env, access, "GET", "/me");
                ClientCredentialsExample.call(env, access, "GET", "/orders");
                var refresh = tokens.path("refresh_token").asString();
                if (!refresh.isEmpty()) {
                    var renewed = oauth.token(clientId, null, Map.of("grant_type", "refresh_token", "refresh_token", refresh, "client_id", clientId));
                    System.out.println("\nRefreshed; refresh token rotated: " + !refresh.equals(renewed.path("refresh_token").asString()));
                }
                return;
            } catch (OAuth.OAuthException e) {
                switch (e.error) {
                    case "authorization_pending" -> { }
                    case "slow_down" -> interval += 5;                        // RFC 8628 §3.5
                    default -> throw e;                                        // access_denied, expired_token, …
                }
            }
        }
        throw new IllegalStateException("The device code expired before it was approved.");
    }

    private DeviceExample() {}
}
