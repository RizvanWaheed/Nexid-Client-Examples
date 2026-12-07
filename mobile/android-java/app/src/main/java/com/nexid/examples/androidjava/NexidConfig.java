package com.nexid.examples.androidjava;

import android.content.Context;
import android.net.Uri;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

/** Settings from assets/nexid.json, written by examples/mobile/configure.py from examples/.env. */
final class NexidConfig {
    final Uri issuer;
    final String clientId;
    final Uri redirectUri;
    final Uri postLogoutRedirectUri;
    final String scope;
    final String ordersApi;

    private NexidConfig(JSONObject json) {
        issuer = Uri.parse(json.optString("issuer"));
        clientId = json.optString("clientId");
        redirectUri = Uri.parse(json.optString("redirectUri"));
        postLogoutRedirectUri = Uri.parse(json.optString("postLogoutRedirectUri"));
        scope = json.optString("scope", "openid profile email offline_access");
        ordersApi = json.optString("ordersApi", "http://localhost:7002");
    }

    static NexidConfig load(Context context) throws IOException {
        try (InputStream in = context.getAssets().open("nexid.json")) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[4096];
            for (int n; (n = in.read(buffer)) > 0; ) out.write(buffer, 0, n);
            return new NexidConfig(new JSONObject(out.toString(StandardCharsets.UTF_8.name())));
        } catch (org.json.JSONException e) {
            throw new IOException("assets/nexid.json is not valid JSON", e);
        }
    }

    /** Plain HTTP is accepted only for a loopback issuer (the local development stack). */
    boolean issuerIsLocal() {
        return LoopbackConnectionBuilder.isLoopback(issuer.getHost());
    }
}
