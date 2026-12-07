package com.nexid.examples.androidkotlin

import android.content.Context
import android.net.Uri
import org.json.JSONObject

/** Settings from assets/nexid.json, written by examples/mobile/configure.py from examples/.env. */
data class NexidConfig(
    val issuer: Uri,
    val clientId: String,
    val redirectUri: Uri,
    val postLogoutRedirectUri: Uri,
    val scope: String,
    val ordersApi: String,
) {
    /** Plain HTTP is accepted only for a loopback issuer (the local development stack). */
    val issuerIsLocal: Boolean get() = isLoopback(issuer.host)

    companion object {
        fun load(context: Context): NexidConfig {
            val json = JSONObject(context.assets.open("nexid.json").bufferedReader().use { it.readText() })
            return NexidConfig(
                issuer = Uri.parse(json.getString("issuer")),
                clientId = json.getString("clientId"),
                redirectUri = Uri.parse(json.getString("redirectUri")),
                postLogoutRedirectUri = Uri.parse(json.getString("postLogoutRedirectUri")),
                scope = json.optString("scope", "openid profile email offline_access"),
                ordersApi = json.optString("ordersApi", "http://localhost:7002").trimEnd('/'),
            )
        }

        fun isLoopback(host: String?) = host in setOf("localhost", "127.0.0.1", "::1", "[::1]")
    }
}
