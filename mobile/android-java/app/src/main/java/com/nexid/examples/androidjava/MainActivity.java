package com.nexid.examples.androidjava;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Typeface;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.util.Locale;

/**
 * Nexid example · Android app in Java. Sign in with the system browser (AppAuth), call the Orders API, ask it which
 * actions an order allows (GET /orders/{id}/actions: the API asks Nexid Authorization), and act on the answer.
 */
public final class MainActivity extends Activity {
    private static final int SIGN_IN = 1;
    private static final int SIGN_OUT = 2;
    private static final String[] ORDERS = {"o-1001", "o-1002", "o-1003"};

    private final Handler ticker = new Handler(Looper.getMainLooper());
    private NexidAuth auth;
    private LinearLayout content;
    private TextView status;
    private TextView output;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        ScrollView scroll = new ScrollView(this);
        content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (16 * getResources().getDisplayMetrics().density);
        content.setPadding(pad, pad, pad, pad);
        scroll.addView(content);
        setContentView(scroll);
        try {
            auth = new NexidAuth(this, NexidConfig.load(this));
        } catch (IOException e) {
            content.addView(text("assets/nexid.json is missing: run python3 examples/mobile/configure.py, then build again.\n\n" + e.getMessage()));
            return;
        }
        render();
    }

    @Override
    protected void onDestroy() {
        ticker.removeCallbacksAndMessages(null);
        if (auth != null) auth.dispose();
        super.onDestroy();
    }

    @Override
    @SuppressWarnings("deprecation") // startActivityForResult keeps the example free of AndroidX Activity
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == SIGN_IN && data != null) {
            auth.completeSignIn(data, result -> {
                render();
                show(result.body);
            });
        } else if (requestCode == SIGN_OUT) {
            render();
        }
    }

    @SuppressWarnings("deprecation")
    private void render() {
        ticker.removeCallbacksAndMessages(null);
        content.removeAllViews();
        TextView title = text("Nexid example · Android (Java)");
        title.setTextSize(20);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        content.addView(title);

        if (!auth.isSignedIn()) {
            String ended = auth.takeEndedReason();
            if (ended != null) content.addView(text("Your sign-in session has ended. " + ended));
            content.addView(text("Authorization code + PKCE in the system browser, public client, tokens encrypted with the Android Keystore."));
            content.addView(button("Sign in with Nexid", v -> auth.signIn(intent -> startActivityForResult(intent, SIGN_IN), this::show)));
            output = text("");
            content.addView(output);
            return;
        }

        JSONObject user = auth.idClaims();
        content.addView(text("Signed in as " + user.optString("name", user.optString("email", user.optString("sub")))));
        status = text("");
        content.addView(status);
        tick();

        content.addView(button("GET /me", v -> call("GET", "/me")));
        content.addView(button("GET /orders", v -> call("GET", "/orders")));
        for (String order : ORDERS) {
            LinearLayout row = new LinearLayout(this);
            row.setOrientation(LinearLayout.HORIZONTAL);
            Button approve = button("Approve", null);
            Button export = button("Export", null);
            approve.setEnabled(false);
            export.setEnabled(false);
            approve.setOnClickListener(v -> call("POST", "/orders/" + order + "/approve"));
            export.setOnClickListener(v -> call("GET", "/orders/" + order + "/export"));
            row.addView(button(order + ": what may I do?", v -> checkActions(order, approve, export)));
            row.addView(approve);
            row.addView(export);
            content.addView(row);
        }
        content.addView(button("Renew now", v -> auth.renewNow(this::showResult)));
        content.addView(button("Expire access token now", v -> {
            auth.expireNow();
            show("Access token marked as expired. The next API call renews it first.");
        }));
        content.addView(button("Sign out", v -> {
            Intent endSession = auth.signOut();
            if (endSession != null) startActivityForResult(endSession, SIGN_OUT);
            else render();
        }));
        output = text("");
        output.setTypeface(Typeface.MONOSPACE);
        content.addView(output);
        content.addView(text("ID token claims:\n" + pretty(user)));
    }

    /**
     * Asks the API what the user may do with the order: the buttons follow Nexid's decisions. Only a hint for the UI;
     * the API decides again when the action is called.
     */
    private void checkActions(String order, Button approve, Button export) {
        auth.callApi("GET", "/orders/" + order + "/actions", result -> {
            if (result.sessionEnded) {
                render();
                return;
            }
            StringBuilder summary = new StringBuilder(order).append(":");
            try {
                JSONArray actions = new JSONObject(result.body).getJSONArray("actions");
                for (int i = 0; i < actions.length(); i++) {
                    JSONObject a = actions.getJSONObject(i);
                    boolean allowed = a.optBoolean("allowed");
                    JSONArray obligations = a.optJSONArray("obligations");
                    summary.append(String.format(Locale.ROOT, "  %s %s", allowed ? "✔" : "✘", a.optString("name")));
                    if (obligations != null && obligations.length() > 0) summary.append(" (").append(obligations.join(",").replace("\"", "")).append(")");
                    if ("approve".equals(a.optString("name"))) approve.setEnabled(allowed);
                    if ("export".equals(a.optString("name"))) export.setEnabled(allowed);
                }
                show(summary.toString());
            } catch (JSONException e) {
                showResult(result);
            }
        });
    }

    private void call(String method, String path) {
        auth.callApi(method, path, result -> {
            if (result.sessionEnded) {
                render();
                return;
            }
            show(method + " " + path + " → " + result.status + "\n" + result.body);
        });
    }

    private void showResult(NexidAuth.Result result) {
        if (result.sessionEnded) render();
        else show(result.body);
    }

    private void show(String message) {
        if (output != null) output.setText(message);
    }

    /** Access-token countdown, refreshed every second. */
    private void tick() {
        long left = auth.secondsLeft();
        if (status != null) {
            status.setText(String.format(Locale.ROOT, "Access token expires in %d:%02d (renewed within 60 s of expiry, before an API call)", left / 60, left % 60));
        }
        ticker.postDelayed(this::tick, 1000);
    }

    private TextView text(String value) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextIsSelectable(true);
        view.setPadding(0, 8, 0, 8);
        return view;
    }

    private Button button(String label, View.OnClickListener onClick) {
        Button button = new Button(this);
        button.setText(label);
        button.setAllCaps(false);
        if (onClick != null) button.setOnClickListener(onClick);
        return button;
    }

    private static String pretty(JSONObject json) {
        try {
            return json.toString(2);
        } catch (JSONException e) {
            return json.toString();
        }
    }
}
