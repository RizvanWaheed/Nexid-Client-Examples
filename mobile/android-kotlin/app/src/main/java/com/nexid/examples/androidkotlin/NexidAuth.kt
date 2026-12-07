package com.nexid.examples.androidkotlin

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.util.Base64
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import net.openid.appauth.AppAuthConfiguration
import net.openid.appauth.AuthState
import net.openid.appauth.AuthorizationException
import net.openid.appauth.AuthorizationRequest
import net.openid.appauth.AuthorizationResponse
import net.openid.appauth.AuthorizationService
import net.openid.appauth.AuthorizationServiceConfiguration
import net.openid.appauth.EndSessionRequest
import net.openid.appauth.ResponseTypeValues
import org.json.JSONObject
import java.io.IOException
import java.net.URLEncoder
import kotlin.coroutines.resume

/** The outcome of a call, for display. */
sealed interface Outcome {
    data class Answer(val status: Int, val body: String) : Outcome
    data class Failed(val message: String) : Outcome

    /** Nexid refused the refresh token: the user must sign in again. */
    data class SessionEnded(val reason: String) : Outcome
}

/**
 * Sign-in, tokens and API calls.
 *
 * - Authorization code + PKCE (S256) with the public client "Examples · Mobile", in a Custom Tab (the system
 *   browser): the app never sees the password, and the browser's Nexid session gives single sign-on.
 * - AppAuth exchanges the code and checks the ID token (issuer, audience, expiry, nonce). The token comes straight
 *   from the token endpoint over TLS, so its signature is not checked again (OpenID Connect Core §3.1.3.7).
 * - Tokens are kept encrypted ([SecureStore]). The access token is renewed within 60 seconds of its expiry, one
 *   renewal at a time ([renewal]; Nexid rotates refresh tokens).
 * - A 401 from the API forces one renewal and one retry. invalid_grant ends the session.
 */
class NexidAuth(context: Context, private val config: NexidConfig) {
    private val store = SecureStore(context)
    private val service = AuthorizationService(
        context,
        AppAuthConfiguration.Builder()
            .setConnectionBuilder(LoopbackConnectionBuilder)
            .setSkipIssuerHttpsCheck(config.issuerIsLocal) // the local stack runs on http://localhost:8080
            .build(),
    )
    private val renewal = Mutex()
    private var state: AuthState = store.read()?.let { runCatching { AuthState.jsonDeserialize(it) }.getOrNull() } ?: AuthState()

    val isSignedIn get() = state.isAuthorized
    val secondsLeft get() = ((state.accessTokenExpirationTime ?: 0L) - System.currentTimeMillis()).coerceAtLeast(0) / 1000
    val idClaims: JSONObject get() = jwtPayload(state.idToken)

    /** Fetches discovery and returns the Custom Tab intent to start. */
    suspend fun signInIntent(): Intent {
        val serviceConfig = suspendCancellableCoroutine { continuation ->
            AuthorizationServiceConfiguration.fetchFromIssuer(config.issuer, { result, ex ->
                if (result != null) continuation.resume(Result.success(result))
                else continuation.resume(Result.failure(IOException("Discovery failed: ${ex?.message}. Is Nexid running at ${config.issuer} and forwarded (adb reverse tcp:8080 tcp:8080)?")))
            }, LoopbackConnectionBuilder)
        }.getOrThrow()
        state = AuthState(serviceConfig)
        val request = AuthorizationRequest.Builder(serviceConfig, config.clientId, ResponseTypeValues.CODE, config.redirectUri)
            .setScope(config.scope) // AppAuth adds state, nonce and the PKCE S256 challenge
            .build()
        return service.getAuthorizationRequestIntent(request)
    }

    /** The result of the Custom Tab: exchanges the code for tokens. */
    suspend fun completeSignIn(data: Intent): Outcome {
        val response = AuthorizationResponse.fromIntent(data)
        val error = AuthorizationException.fromIntent(data)
        state.update(response, error)
        if (response == null) return Outcome.Failed("Sign-in failed: ${error?.errorDescription ?: error?.error ?: "cancelled"}")
        return suspendCancellableCoroutine { continuation ->
            service.performTokenRequest(response.createTokenExchangeRequest()) { tokens, ex ->
                state.update(tokens, ex)
                save()
                continuation.resume(if (tokens != null) Outcome.Answer(200, "Signed in.") else Outcome.Failed("Token request failed: ${ex?.message}"))
            }
        }
    }

    /** Calls the Orders API with a fresh access token; a 401 forces one renewal and one retry. */
    suspend fun callApi(method: String, path: String): Outcome {
        val token = freshToken(force = false).getOrElse { return it.toOutcome() }
        val first = send(method, path, token)
        if (first !is Outcome.Answer || first.status != 401) return first
        // Expired in flight, or the API's clock is ahead: renew once and repeat. A second 401 is shown as is.
        val renewed = freshToken(force = true).getOrElse { return it.toOutcome() }
        return send(method, path, renewed)
    }

    suspend fun renewNow(): Outcome =
        freshToken(force = true).fold({ Outcome.Answer(200, "Renewed: new access token and new refresh token.") }, { it.toOutcome() })

    /** Treats the access token as expired, so the next call renews it first (testing). */
    fun expireNow() {
        state.needsTokenRefresh = true
        save()
    }

    /**
     * Revokes the refresh token (RFC 7009, public client: client_id in the form), forgets the tokens, and returns the
     * end-session intent (RP-initiated logout) that also ends the browser's Nexid session, or null.
     */
    suspend fun signOut(): Intent? {
        val ending = state
        state = AuthState()
        store.clear()
        val serviceConfig = ending.authorizationServiceConfiguration ?: return null
        val revocation = serviceConfig.discoveryDoc?.docJson?.optString("revocation_endpoint").orEmpty()
        val refresh = ending.refreshToken
        if (revocation.isNotEmpty() && refresh != null) {
            withContext(Dispatchers.IO) {
                runCatching { // best effort: the end-session request also ends the Nexid session
                    val c = LoopbackConnectionBuilder.openConnection(Uri.parse(revocation))
                    c.requestMethod = "POST"
                    c.doOutput = true
                    c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded")
                    c.outputStream.use { it.write("token=${enc(refresh)}&token_type_hint=refresh_token&client_id=${enc(config.clientId)}".toByteArray()) }
                    c.responseCode
                    c.disconnect()
                }
            }
        }
        val idToken = ending.idToken ?: return null
        if (serviceConfig.endSessionEndpoint == null) return null
        val request = EndSessionRequest.Builder(serviceConfig).setIdTokenHint(idToken).setPostLogoutRedirectUri(config.postLogoutRedirectUri).build()
        return service.getEndSessionRequestIntent(request)
    }

    fun dispose() = service.dispose()

    // ------------------------------------------------------------------------------------------------- internals

    private class SessionEnded(val reason: String) : Exception(reason)

    private fun Throwable.toOutcome(): Outcome = when (this) {
        is SessionEnded -> Outcome.SessionEnded(reason)
        else -> Outcome.Failed("Renewal failed: $message")
    }

    /** An access token with more than 60 s left, renewing first if needed; one renewal at a time. */
    private suspend fun freshToken(force: Boolean): Result<String> = renewal.withLock {
        if (!state.isAuthorized) return@withLock Result.failure(SessionEnded("Not signed in."))
        if (force) state.needsTokenRefresh = true
        suspendCancellableCoroutine { continuation ->
            state.performActionWithFreshTokens(service) { accessToken, _, ex ->
                save() // a renewal rotated the refresh token: keep the new one
                continuation.resume(
                    when {
                        ex == null && accessToken != null -> Result.success(accessToken)
                        ex != null && AuthorizationException.TokenRequestErrors.INVALID_GRANT == ex -> {
                            // The Nexid session was signed out, revoked or timed out; the account was disabled; the
                            // user lost the application; or the refresh token expired or was already used.
                            state = AuthState()
                            store.clear()
                            Result.failure(SessionEnded(ex.errorDescription ?: "The refresh token was refused."))
                        }
                        // Nexid unreachable or another error: keep the tokens, the next call retries.
                        else -> Result.failure(IOException(ex?.message ?: "no access token"))
                    },
                )
            }
        }
    }

    private suspend fun send(method: String, path: String, token: String): Outcome = withContext(Dispatchers.IO) {
        try {
            val c = LoopbackConnectionBuilder.openConnection(Uri.parse(config.ordersApi + path))
            c.requestMethod = method
            c.setRequestProperty("Authorization", "Bearer $token")
            c.setRequestProperty("Accept", "application/json")
            if (method == "POST") {
                c.doOutput = true
                c.outputStream.close()
            }
            val status = c.responseCode
            val body = (if (status >= 400) c.errorStream else c.inputStream)?.bufferedReader()?.use { it.readText() }.orEmpty()
            c.disconnect()
            Outcome.Answer(status, body)
        } catch (e: IOException) {
            Outcome.Failed("Orders API not reachable at ${config.ordersApi} (${e.message}). adb reverse its port too.")
        }
    }

    private fun save() {
        if (state.isAuthorized) store.write(state.jsonSerializeString())
    }

    private fun enc(value: String) = URLEncoder.encode(value, "UTF-8")

    companion object {
        /** The payload of a JWT, for display only. */
        fun jwtPayload(jwt: String?): JSONObject = runCatching {
            JSONObject(String(Base64.decode(jwt!!.split('.')[1], Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP)))
        }.getOrDefault(JSONObject())
    }
}
