package com.nexid.examples.androidjava;

import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;

import androidx.annotation.Nullable;

import net.openid.appauth.AppAuthConfiguration;
import net.openid.appauth.AuthState;
import net.openid.appauth.AuthorizationException;
import net.openid.appauth.AuthorizationRequest;
import net.openid.appauth.AuthorizationResponse;
import net.openid.appauth.AuthorizationService;
import net.openid.appauth.AuthorizationServiceConfiguration;
import net.openid.appauth.EndSessionRequest;
import net.openid.appauth.ResponseTypeValues;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Sign-in, tokens and API calls for the app.
 *
 * <ul>
 *   <li>Authorization code + PKCE (S256) with the public client "Examples · Mobile", in a Custom Tab (the system
 *       browser): the app never sees the password, and the browser's Nexid session gives single sign-on.</li>
 *   <li>AppAuth exchanges the code and checks the ID token (issuer, audience, expiry, nonce). The token comes straight
 *       from the token endpoint over TLS, so its signature is not checked again (OpenID Connect Core §3.1.3.7).</li>
 *   <li>Tokens are kept encrypted ({@link SecureStore}). AppAuth renews the access token within 60 seconds of its
 *       expiry and runs one renewal at a time, queueing other callers (Nexid rotates refresh tokens).</li>
 *   <li>A 401 from the API forces one renewal and one retry. invalid_grant ends the session: the user signs in again.</li>
 * </ul>
 */
final class NexidAuth {
    /** Result of an API call or a renewal, for display. */
    interface Callback {
        void done(Result result);
    }

    static final class Result {
        final int status;
        final String body;
        final boolean sessionEnded;

        Result(int status, String body, boolean sessionEnded) {
            this.status = status;
            this.body = body;
            this.sessionEnded = sessionEnded;
        }
    }

    private final NexidConfig config;
    private final SecureStore store;
    private final AuthorizationService service;
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private final Handler main = new Handler(Looper.getMainLooper());
    private AuthState state;
    private String endedReason;

    NexidAuth(Context context, NexidConfig config) {
        this.config = config;
        this.store = new SecureStore(context);
        this.service = new AuthorizationService(context, new AppAuthConfiguration.Builder()
                .setConnectionBuilder(LoopbackConnectionBuilder.INSTANCE)
                .setSkipIssuerHttpsCheck(config.issuerIsLocal()) // the local stack runs on http://localhost:8080
                .build());
        String saved = store.read();
        try {
            state = saved != null ? AuthState.jsonDeserialize(saved) : new AuthState();
        } catch (JSONException e) {
            state = new AuthState();
        }
    }

    boolean isSignedIn() {
        return state.isAuthorized();
    }

    /** Why the last session ended (once), or null. */
    @Nullable
    String takeEndedReason() {
        String reason = endedReason;
        endedReason = null;
        return reason;
    }

    /** Seconds until the access token expires (0 when expired). */
    long secondsLeft() {
        Long expires = state.getAccessTokenExpirationTime();
        return expires == null ? 0 : Math.max(0, (expires - System.currentTimeMillis()) / 1000);
    }

    /** The ID token claims, for display (AppAuth has checked the token). */
    JSONObject idClaims() {
        return jwtPayload(state.getIdToken());
    }

    @Nullable
    String accessToken() {
        return state.getAccessToken();
    }

    /** Fetches discovery, then hands the Custom Tab intent to the activity. */
    void signIn(java.util.function.Consumer<Intent> launch, java.util.function.Consumer<String> failed) {
        AuthorizationServiceConfiguration.fetchFromIssuer(config.issuer, (serviceConfig, ex) -> {
            if (serviceConfig == null) {
                failed.accept("Discovery failed: " + (ex != null ? ex.getMessage() : "?") + ". Is Nexid running at " + config.issuer
                        + " and forwarded (adb reverse tcp:8080 tcp:8080)?");
                return;
            }
            state = new AuthState(serviceConfig);
            AuthorizationRequest request = new AuthorizationRequest.Builder(serviceConfig, config.clientId, ResponseTypeValues.CODE, config.redirectUri)
                    .setScope(config.scope) // AppAuth adds state, nonce and the PKCE S256 challenge
                    .build();
            launch.accept(service.getAuthorizationRequestIntent(request));
        }, LoopbackConnectionBuilder.INSTANCE);
    }

    /** The result of the Custom Tab: exchanges the code for tokens. */
    void completeSignIn(Intent data, Callback done) {
        AuthorizationResponse response = AuthorizationResponse.fromIntent(data);
        AuthorizationException error = AuthorizationException.fromIntent(data);
        state.update(response, error);
        if (response == null) {
            done.done(new Result(0, "Sign-in failed: " + (error != null ? error.errorDescription != null ? error.errorDescription : error.error : "cancelled"), false));
            return;
        }
        service.performTokenRequest(response.createTokenExchangeRequest(), (tokens, ex) -> {
            state.update(tokens, ex);
            save();
            done.done(tokens != null ? new Result(200, "Signed in.", false)
                    : new Result(0, "Token request failed: " + (ex != null ? ex.getMessage() : "?"), false));
        });
    }

    /** Calls the Orders API with a fresh access token; a 401 forces one renewal and one retry. */
    void callApi(String method, String path, Callback done) {
        withFreshToken(false, token -> io.execute(() -> {
            Result first = send(method, path, token);
            if (first.status != 401) {
                post(done, first);
                return;
            }
            // Expired in flight, or the API's clock is ahead: renew once and repeat. A second 401 is shown as is.
            main.post(() -> withFreshToken(true, renewed -> io.execute(() -> post(done, send(method, path, renewed))), done));
        }), done);
    }

    /** Renews now (testing the refresh path). */
    void renewNow(Callback done) {
        withFreshToken(true, token -> done.done(new Result(200, "Renewed: new access token and new refresh token.", false)), done);
    }

    /** Treats the access token as expired, so the next call renews it first (testing). */
    void expireNow() {
        state.setNeedsTokenRefresh(true);
        save();
    }

    /**
     * Revokes the refresh token (RFC 7009, public client: client_id in the form), forgets the tokens, and returns the
     * end-session intent (RP-initiated logout) that also ends the browser's Nexid session, or null.
     */
    @Nullable
    Intent signOut() {
        AuthState ending = state;
        state = new AuthState();
        store.clear();
        AuthorizationServiceConfiguration serviceConfig = ending.getAuthorizationServiceConfiguration();
        String refresh = ending.getRefreshToken();
        if (serviceConfig != null && serviceConfig.discoveryDoc != null && refresh != null) {
            String revocation = serviceConfig.discoveryDoc.docJson.optString("revocation_endpoint", "");
            if (!revocation.isEmpty()) {
                io.execute(() -> {
                    try {
                        HttpURLConnection c = LoopbackConnectionBuilder.INSTANCE.openConnection(Uri.parse(revocation));
                        c.setRequestMethod("POST");
                        c.setDoOutput(true);
                        c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
                        String form = "token=" + enc(refresh) + "&token_type_hint=refresh_token&client_id=" + enc(config.clientId);
                        try (OutputStream out = c.getOutputStream()) {
                            out.write(form.getBytes(StandardCharsets.UTF_8));
                        }
                        c.getResponseCode();
                        c.disconnect();
                    } catch (IOException ignored) {
                        // best effort: the end-session request also ends the Nexid session
                    }
                });
            }
        }
        if (serviceConfig == null || serviceConfig.endSessionEndpoint == null || ending.getIdToken() == null) return null;
        EndSessionRequest request = new EndSessionRequest.Builder(serviceConfig)
                .setIdTokenHint(ending.getIdToken())
                .setPostLogoutRedirectUri(config.postLogoutRedirectUri)
                .build();
        return service.getEndSessionRequestIntent(request);
    }

    void dispose() {
        service.dispose();
        io.shutdown();
    }

    // ------------------------------------------------------------------------------------------------- internals

    private void withFreshToken(boolean force, java.util.function.Consumer<String> action, Callback failed) {
        if (!state.isAuthorized()) {
            failed.done(new Result(0, "Not signed in.", true));
            return;
        }
        if (force) state.setNeedsTokenRefresh(true);
        state.performActionWithFreshTokens(service, (accessToken, idToken, ex) -> {
            save(); // a renewal rotated the refresh token: keep the new one
            if (ex == null && accessToken != null) {
                action.accept(accessToken);
            } else if (ex != null && AuthorizationException.TokenRequestErrors.INVALID_GRANT.equals(ex)) {
                // The Nexid session was signed out, revoked or timed out; the account was disabled; the user lost
                // the application; or the refresh token expired or was already used.
                endedReason = ex.errorDescription != null ? ex.errorDescription : "The refresh token was refused.";
                state = new AuthState();
                store.clear();
                failed.done(new Result(0, endedReason, true));
            } else {
                // Nexid unreachable or another error: keep the tokens, the next call retries.
                failed.done(new Result(0, "Renewal failed: " + (ex != null ? ex.getMessage() : "no access token"), false));
            }
        });
    }

    private Result send(String method, String path, String token) {
        try {
            HttpURLConnection c = LoopbackConnectionBuilder.INSTANCE.openConnection(Uri.parse(config.ordersApi + path));
            c.setRequestMethod(method);
            c.setRequestProperty("Authorization", "Bearer " + token);
            c.setRequestProperty("Accept", "application/json");
            if ("POST".equals(method)) {
                c.setDoOutput(true);
                c.getOutputStream().close();
            }
            int status = c.getResponseCode();
            InputStream in = status >= 400 ? c.getErrorStream() : c.getInputStream();
            String body = in == null ? "" : readAll(in);
            c.disconnect();
            return new Result(status, body, false);
        } catch (IOException e) {
            return new Result(0, "Orders API not reachable at " + config.ordersApi + " (" + e.getMessage() + "). adb reverse its port too.", false);
        }
    }

    private void post(Callback done, Result result) {
        main.post(() -> done.done(result));
    }

    private void save() {
        if (state.isAuthorized()) store.write(state.jsonSerializeString());
    }

    private static String readAll(InputStream in) throws IOException {
        try (in) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[4096];
            for (int n; (n = in.read(buffer)) > 0; ) out.write(buffer, 0, n);
            return out.toString(StandardCharsets.UTF_8.name());
        }
    }

    private static String enc(String value) {
        try {
            return URLEncoder.encode(value, StandardCharsets.UTF_8.name());
        } catch (java.io.UnsupportedEncodingException e) {
            throw new IllegalStateException(e);
        }
    }

    /** The payload of a JWT, for display only. */
    static JSONObject jwtPayload(@Nullable String jwt) {
        try {
            String[] parts = jwt == null ? new String[0] : jwt.split("\\.");
            if (parts.length < 2) return new JSONObject();
            return new JSONObject(new String(Base64.decode(parts[1], Base64.URL_SAFE | Base64.NO_PADDING | Base64.NO_WRAP), StandardCharsets.UTF_8));
        } catch (IllegalArgumentException | JSONException e) {
            return new JSONObject();
        }
    }
}
