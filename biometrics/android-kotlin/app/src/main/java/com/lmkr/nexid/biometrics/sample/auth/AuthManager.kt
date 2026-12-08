package com.lmkr.nexid.biometrics.sample.auth

import android.content.Context
import android.content.Intent
import android.net.Uri
import kotlinx.coroutines.suspendCancellableCoroutine
import net.openid.appauth.AuthState
import net.openid.appauth.AuthorizationException
import net.openid.appauth.AuthorizationRequest
import net.openid.appauth.AuthorizationResponse
import net.openid.appauth.AuthorizationService
import net.openid.appauth.AuthorizationServiceConfiguration
import net.openid.appauth.ResponseTypeValues
import net.openid.appauth.TokenResponse
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/**
 * Sign-in with the Nexid authorization server using AppAuth (authorization code + PKCE, public client).
 * Persist [state] with EncryptedSharedPreferences in a real app.
 */
class AuthManager(context: Context) {
    private val service = AuthorizationService(context)
    var state = AuthState()
        private set

    suspend fun signInIntent(): Intent {
        val config = suspendCancellableCoroutine<AuthorizationServiceConfiguration> { cont ->
            AuthorizationServiceConfiguration.fetchFromIssuer(Uri.parse(ISSUER)) { cfg, ex ->
                if (cfg != null) cont.resume(cfg) else cont.resumeWithException(ex ?: IllegalStateException("OIDC discovery failed"))
            }
        }
        val request = AuthorizationRequest.Builder(config, CLIENT_ID, ResponseTypeValues.CODE, Uri.parse(REDIRECT_URI))
            .setScopes("openid", "offline_access", "biometrics.read", "biometrics.enroll", "biometrics.verify", "biometrics.identify")
            .build()
        return service.getAuthorizationRequestIntent(request)
    }

    /** Call with the result of the sign-in activity. */
    suspend fun handleResult(data: Intent) {
        val response = AuthorizationResponse.fromIntent(data)
        val error = AuthorizationException.fromIntent(data)
        state = AuthState(response, error)
        if (response == null) throw error ?: IllegalStateException("Sign-in cancelled")
        val tokenResponse = suspendCancellableCoroutine<TokenResponse> { cont ->
            service.performTokenRequest(response.createTokenExchangeRequest()) { tr, ex ->
                if (tr != null) cont.resume(tr) else cont.resumeWithException(ex ?: IllegalStateException("Token exchange failed"))
            }
        }
        state.update(tokenResponse, null)
    }

    /** A fresh access token; refreshes with the refresh token when needed. */
    suspend fun accessToken(): String = suspendCancellableCoroutine { cont ->
        state.performActionWithFreshTokens(service) { token, _, ex ->
            if (token != null) cont.resume(token) else cont.resumeWithException(ex ?: IllegalStateException("Not signed in"))
        }
    }

    val isSignedIn: Boolean get() = state.isAuthorized

    companion object {
        const val ISSUER = "https://auth.nexid.local"
        const val CLIENT_ID = "nexid-biometrics-android"
        const val REDIRECT_URI = "com.lmkr.nexid.biometrics.sample:/oauth2redirect"
    }
}
