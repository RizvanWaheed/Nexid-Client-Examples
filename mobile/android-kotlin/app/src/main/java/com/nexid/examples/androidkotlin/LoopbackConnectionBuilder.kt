package com.nexid.examples.androidkotlin

import android.net.Uri
import net.openid.appauth.connectivity.ConnectionBuilder
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/**
 * AppAuth's default connection builder refuses plain HTTP. This one allows it for loopback hosts only (the local
 * development stack reached through adb reverse) and requires HTTPS everywhere else.
 */
object LoopbackConnectionBuilder : ConnectionBuilder {
    override fun openConnection(uri: Uri): HttpURLConnection {
        val allowed = uri.scheme == "https" || (uri.scheme == "http" && NexidConfig.isLoopback(uri.host))
        if (!allowed) throw IOException("HTTPS required: $uri")
        return (URL(uri.toString()).openConnection() as HttpURLConnection).apply {
            connectTimeout = 15_000
            readTimeout = 10_000
            instanceFollowRedirects = false
        }
    }
}
