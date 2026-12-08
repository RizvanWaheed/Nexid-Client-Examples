package com.lmkr.nexid.biometrics.sample.api;

/**
 * Returns a fresh access token for the signed-in user (AppAuth: authorization code + PKCE).
 * Called on a background thread, so it may block while refreshing. Never embed a client secret.
 */
@FunctionalInterface
public interface AccessTokenProvider {
    String accessToken() throws Exception;
}
