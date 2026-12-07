package com.nexid.examples.androidkotlin

import android.app.Activity
import android.content.Intent
import android.graphics.Typeface
import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import org.json.JSONObject

/**
 * Nexid example · Android app in Kotlin. Sign in with the system browser (AppAuth), call the Orders API, ask it which
 * actions an order allows (GET /orders/{id}/actions: the API asks Nexid Authorization), and act on the answer.
 */
class MainActivity : Activity() {
    private val scope = CoroutineScope(Dispatchers.Main + Job())
    private var auth: NexidAuth? = null
    private var ended: String? = null
    private lateinit var content: LinearLayout
    private var output: TextView? = null
    private var ticker: Job? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            val pad = (16 * resources.displayMetrics.density).toInt()
            setPadding(pad, pad, pad, pad)
        }
        setContentView(ScrollView(this).apply { addView(content) })
        auth = runCatching { NexidAuth(this, NexidConfig.load(this)) }.getOrElse {
            content.addView(text("assets/nexid.json is missing: run python3 examples/mobile/configure.py, then build again.\n\n${it.message}"))
            return
        }
        render()
    }

    override fun onDestroy() {
        scope.cancel()
        auth?.dispose()
        super.onDestroy()
    }

    @Deprecated("startActivityForResult keeps the example free of AndroidX Activity")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val auth = auth ?: return
        when {
            requestCode == SIGN_IN && data != null -> scope.launch {
                val outcome = auth.completeSignIn(data)
                render()
                show(outcome)
            }
            requestCode == SIGN_OUT -> render()
        }
    }

    @Suppress("DEPRECATION")
    private fun render() {
        val auth = auth ?: return
        ticker?.cancel()
        content.removeAllViews()
        content.addView(text("Nexid example · Android (Kotlin)").apply { textSize = 20f; setTypeface(typeface, Typeface.BOLD) })

        if (!auth.isSignedIn) {
            ended?.let { content.addView(text("Your sign-in session has ended. $it")) }
            ended = null
            content.addView(text("Authorization code + PKCE in the system browser, public client, tokens encrypted with the Android Keystore."))
            content.addView(button("Sign in with Nexid") {
                scope.launch {
                    runCatching { auth.signInIntent() }
                        .onSuccess { startActivityForResult(it, SIGN_IN) }
                        .onFailure { show(Outcome.Failed(it.message ?: "Sign-in failed")) }
                }
            })
            output = text("").also { content.addView(it) }
            return
        }

        val user = auth.idClaims
        content.addView(text("Signed in as ${user.optString("name").ifEmpty { user.optString("email").ifEmpty { user.optString("sub") } }}"))
        val status = text("").also { content.addView(it) }
        ticker = scope.launch {
            while (isActive) { // access-token countdown
                val left = auth.secondsLeft
                status.text = "Access token expires in %d:%02d (renewed within 60 s of expiry, before an API call)".format(left / 60, left % 60)
                delay(1000)
            }
        }
        content.addView(button("GET /me") { call("GET", "/me") })
        content.addView(button("GET /orders") { call("GET", "/orders") })
        for (order in listOf("o-1001", "o-1002", "o-1003")) {
            val approve = button("Approve") { call("POST", "/orders/$order/approve") }.apply { isEnabled = false }
            val export = button("Export") { call("GET", "/orders/$order/export") }.apply { isEnabled = false }
            content.addView(LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                addView(button("$order: what may I do?") { checkActions(order, approve, export) })
                addView(approve)
                addView(export)
            })
        }
        content.addView(button("Renew now") { scope.launch { show(auth.renewNow()) } })
        content.addView(button("Expire access token now") {
            auth.expireNow()
            show(Outcome.Answer(0, "Access token marked as expired. The next API call renews it first."))
        })
        content.addView(button("Sign out") {
            scope.launch {
                val endSession = auth.signOut()
                if (endSession != null) startActivityForResult(endSession, SIGN_OUT) else render()
            }
        })
        output = text("").apply { typeface = Typeface.MONOSPACE }.also { content.addView(it) }
        content.addView(text("ID token claims:\n${user.toString(2)}"))
    }

    /**
     * Asks the API what the user may do with the order: the buttons follow Nexid's decisions. Only a hint for the UI;
     * the API decides again when the action is called.
     */
    private fun checkActions(order: String, approve: Button, export: Button) = scope.launch {
        val outcome = auth?.callApi("GET", "/orders/$order/actions") ?: return@launch
        if (outcome !is Outcome.Answer || outcome.status != 200) return@launch show(outcome)
        val actions = runCatching { JSONObject(outcome.body).getJSONArray("actions") }.getOrNull() ?: return@launch show(outcome)
        val summary = (0 until actions.length()).joinToString("  ", prefix = "$order:  ") { i ->
            val a = actions.getJSONObject(i)
            val allowed = a.optBoolean("allowed")
            when (a.optString("name")) {
                "approve" -> approve.isEnabled = allowed
                "export" -> export.isEnabled = allowed
            }
            val obligations = a.optJSONArray("obligations")?.let { o -> (0 until o.length()).map(o::getString) }.orEmpty()
            "${if (allowed) "✔" else "✘"} ${a.optString("name")}" + if (obligations.isEmpty()) "" else " (${obligations.joinToString(",")})"
        }
        output?.text = summary
    }

    private fun call(method: String, path: String) = scope.launch {
        when (val outcome = auth?.callApi(method, path) ?: return@launch) {
            is Outcome.Answer -> output?.text = "$method $path → ${outcome.status}\n${outcome.body}"
            else -> show(outcome)
        }
    }

    private fun show(outcome: Outcome) {
        when (outcome) {
            is Outcome.SessionEnded -> {
                ended = outcome.reason
                render()
            }
            is Outcome.Answer -> output?.text = outcome.body
            is Outcome.Failed -> output?.text = outcome.message
        }
    }

    private fun text(value: String) = TextView(this).apply {
        text = value
        setTextIsSelectable(true)
        setPadding(0, 8, 0, 8)
    }

    private fun button(label: String, onClick: (View) -> Unit) = Button(this).apply {
        text = label
        isAllCaps = false
        setOnClickListener(onClick)
    }

    private companion object {
        const val SIGN_IN = 1
        const val SIGN_OUT = 2
    }
}
