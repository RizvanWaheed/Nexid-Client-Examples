package com.nexid.examples.cli;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.Map;

import tools.jackson.databind.JsonNode;

/** OAuth 2.0 against Nexid: endpoints from discovery, client credentials with a cached token, JWT payload decoding. */
public final class OAuth {
    private final Env env;
    private JsonNode discovery;

    public OAuth(Env env) { this.env = env; }

    public JsonNode discovery() throws IOException, InterruptedException {
        if (discovery == null) {
            var response = Http.send("GET", env.issuer() + "/.well-known/openid-configuration", null, null, null);
            if (!response.ok()) throw new IOException("OpenID discovery answered " + response.status());
            discovery = response.json();
        }
        return discovery;
    }

    public String endpoint(String name) throws IOException, InterruptedException {
        var value = discovery().path(name).asString();
        if (value == null || value.isEmpty()) throw new IOException("Discovery has no " + name);
        return value;
    }

    public JsonNode token(String clientId, String clientSecret, Map<String, String> fields) throws IOException, InterruptedException {
        var response = Http.form(endpoint("token_endpoint"), clientId, clientSecret, fields);
        var json = response.json();
        if (!response.ok()) throw new OAuthException(json.path("error").asString(), json.path("error_description").asString());
        return json;
    }

    public static final class OAuthException extends IOException {
        public final String error;
        public OAuthException(String error, String description) { super(error + (description == null || description.isEmpty() ? "" : ": " + description)); this.error = error; }
    }

    /** A client-credentials token reused until a minute before it expires. */
    public static final class CachedToken {
        private final OAuth oauth;
        private final String clientId;
        private final String clientSecret;
        private final String scope;
        private String token;
        private Instant renewAt = Instant.EPOCH;

        public CachedToken(OAuth oauth, String clientId, String clientSecret, String scope) {
            this.oauth = oauth; this.clientId = clientId; this.clientSecret = clientSecret; this.scope = scope;
        }

        public synchronized String get() throws IOException, InterruptedException {
            if (token != null && Instant.now().isBefore(renewAt)) return token;
            var fields = new LinkedHashMap<String, String>();
            fields.put("grant_type", "client_credentials");
            if (scope != null) fields.put("scope", scope);
            var response = oauth.token(clientId, clientSecret, fields);
            var lifetime = response.path("expires_in").asLong(900);
            token = response.path("access_token").asString();
            renewAt = Instant.now().plusSeconds(Math.max(lifetime - 60, lifetime / 2));
            return token;
        }
    }

    /** The payload of a JWT, for display only: the API validates the signature. */
    public static JsonNode payload(String jwt) {
        var parts = jwt.split("\\.");
        if (parts.length < 2) return Http.JSON.createObjectNode();
        return Http.JSON.readTree(new String(Base64.getUrlDecoder().decode(parts[1]), StandardCharsets.UTF_8));
    }
}
