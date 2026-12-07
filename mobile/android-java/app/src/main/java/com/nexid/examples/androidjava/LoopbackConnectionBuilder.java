package com.nexid.examples.androidjava;

import android.net.Uri;

import androidx.annotation.NonNull;

import net.openid.appauth.connectivity.ConnectionBuilder;

import java.io.IOException;
import java.net.HttpURLConnection;
import java.net.URL;

/**
 * AppAuth's default connection builder refuses plain HTTP. This one allows it for loopback hosts only (the local
 * development stack reached through adb reverse) and requires HTTPS everywhere else.
 */
final class LoopbackConnectionBuilder implements ConnectionBuilder {
    static final LoopbackConnectionBuilder INSTANCE = new LoopbackConnectionBuilder();

    static boolean isLoopback(String host) {
        return "localhost".equals(host) || "127.0.0.1".equals(host) || "::1".equals(host) || "[::1]".equals(host);
    }

    @NonNull
    @Override
    public HttpURLConnection openConnection(@NonNull Uri uri) throws IOException {
        if (!"https".equals(uri.getScheme()) && !("http".equals(uri.getScheme()) && isLoopback(uri.getHost()))) {
            throw new IOException("HTTPS required: " + uri);
        }
        HttpURLConnection connection = (HttpURLConnection) new URL(uri.toString()).openConnection();
        connection.setConnectTimeout(15_000);
        connection.setReadTimeout(10_000);
        connection.setInstanceFollowRedirects(false);
        return connection;
    }
}
