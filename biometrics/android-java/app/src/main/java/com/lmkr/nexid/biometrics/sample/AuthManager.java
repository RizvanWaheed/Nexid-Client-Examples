package com.lmkr.nexid.biometrics.sample;

import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import net.openid.appauth.AuthState;
import net.openid.appauth.AuthorizationException;
import net.openid.appauth.AuthorizationRequest;
import net.openid.appauth.AuthorizationResponse;
import net.openid.appauth.AuthorizationService;
import net.openid.appauth.AuthorizationServiceConfiguration;
import net.openid.appauth.ResponseTypeValues;

/** AppAuth sign-in (authorization code + PKCE). Persist the AuthState securely in a real app. */
public final class AuthManager {
    static final String ISSUER = "https://auth.nexid.local";
    static final String CLIENT_ID = "nexid-biometrics-android";
    static final String REDIRECT_URI = "com.lmkr.nexid.biometrics.sample.java:/oauth2redirect";

    private final AuthorizationService service;
    private AuthState state = new AuthState();

    public AuthManager(Context context) {
        service = new AuthorizationService(context);
    }

    public CompletableFuture<Intent> signInIntent() {
        CompletableFuture<Intent> result = new CompletableFuture<>();
        AuthorizationServiceConfiguration.fetchFromIssuer(Uri.parse(ISSUER), (config, ex) -> {
            if (config == null) {
                result.completeExceptionally(ex != null ? ex : new IllegalStateException("OIDC discovery failed"));
                return;
            }
            AuthorizationRequest request = new AuthorizationRequest.Builder(config, CLIENT_ID, ResponseTypeValues.CODE, Uri.parse(REDIRECT_URI))
                    .setScopes("openid", "offline_access", "biometrics.read", "biometrics.enroll", "biometrics.verify", "biometrics.identify")
                    .build();
            result.complete(service.getAuthorizationRequestIntent(request));
        });
        return result;
    }

    public CompletableFuture<Void> handleResult(Intent data) {
        AuthorizationResponse response = AuthorizationResponse.fromIntent(data);
        AuthorizationException error = AuthorizationException.fromIntent(data);
        state = new AuthState(response, error);
        CompletableFuture<Void> done = new CompletableFuture<>();
        if (response == null) {
            done.completeExceptionally(error != null ? error : new IllegalStateException("Sign-in cancelled"));
            return done;
        }
        service.performTokenRequest(response.createTokenExchangeRequest(), (tokenResponse, ex) -> {
            state.update(tokenResponse, ex);
            if (tokenResponse != null) done.complete(null); else done.completeExceptionally(ex);
        });
        return done;
    }

    public boolean isSignedIn() {
        return state.isAuthorized();
    }

    /** Blocking; call from a background thread (the API client does). Refreshes when needed. */
    public String freshAccessToken() throws Exception {
        CompletableFuture<String> token = new CompletableFuture<>();
        state.performActionWithFreshTokens(service, (accessToken, idToken, ex) -> {
            if (accessToken != null) token.complete(accessToken); else token.completeExceptionally(ex != null ? ex : new IllegalStateException("Not signed in"));
        });
        return token.get(30, TimeUnit.SECONDS);
    }
}
