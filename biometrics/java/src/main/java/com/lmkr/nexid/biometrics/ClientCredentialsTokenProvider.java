package com.lmkr.nexid.biometrics;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;

/** OAuth 2.0 client credentials with caching. Server-to-server only: never ship a client secret in an app. */
public final class ClientCredentialsTokenProvider implements TokenProvider {
    private final URI tokenUri;
    private final String form;
    private final HttpClient http;
    private final ObjectMapper json = new ObjectMapper();
    private String token;
    private Instant expires = Instant.EPOCH;

    public ClientCredentialsTokenProvider(String tokenUrl, String clientId, String clientSecret, Collection<String> scopes) {
        this.tokenUri = URI.create(tokenUrl);
        this.form = "grant_type=client_credentials&client_id=" + enc(clientId) + "&client_secret=" + enc(clientSecret)
                + (scopes.isEmpty() ? "" : "&scope=" + enc(String.join(" ", scopes)));
        this.http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(10)).build();
    }

    @Override
    public synchronized String token() {
        if (token != null && Instant.now().plusSeconds(60).isBefore(expires)) {
            return token;
        }
        try {
            HttpRequest request = HttpRequest.newBuilder(tokenUri).timeout(Duration.ofSeconds(30))
                    .header("Content-Type", "application/x-www-form-urlencoded")
                    .POST(HttpRequest.BodyPublishers.ofString(form)).build();
            HttpResponse<String> response = http.send(request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() != 200) {
                throw new IllegalStateException("Token endpoint returned " + response.statusCode());
            }
            JsonNode body = json.readTree(response.body());
            token = body.get("access_token").asText();
            expires = Instant.now().plusSeconds(body.path("expires_in").asLong(300));
            return token;
        } catch (IOException e) {
            throw new IllegalStateException("Token request failed", e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Token request interrupted", e);
        }
    }

    private static String enc(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }
}
