package com.nexid.examples.cli;

import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.Map;

/** examples/.env (written by examples/seed/seed.py) overlaid by the process environment. */
public final class Env {
    private final Map<String, String> values;

    private Env(Map<String, String> values) { this.values = values; }

    public static Env load() throws IOException {
        var values = new HashMap<String, String>();
        for (var dir = Path.of("").toAbsolutePath(); dir != null; dir = dir.getParent()) {
            for (var candidate : new Path[] { dir.resolve(".env"), dir.resolve("examples").resolve(".env") }) {
                if (Files.isRegularFile(candidate)) {
                    for (var line : Files.readAllLines(candidate)) {
                        var trimmed = line.strip();
                        var eq = trimmed.indexOf('=');
                        if (trimmed.isEmpty() || trimmed.startsWith("#") || eq <= 0) continue;
                        values.putIfAbsent(trimmed.substring(0, eq).strip(), trimmed.substring(eq + 1).strip());
                    }
                    values.putAll(System.getenv());
                    return new Env(values);
                }
            }
        }
        values.putAll(System.getenv());
        return new Env(values);
    }

    public String required(String key) {
        var value = values.get(key);
        if (value == null || value.isBlank())
            throw new IllegalStateException(key + " is not set. Run `python3 examples/seed/seed.py` against the running stack, or set it in the environment.");
        return value;
    }

    public String optional(String key, String fallback) {
        var value = values.get(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    public String issuer() { return required("NEXID_ISSUER").replaceAll("/$", ""); }

    public String ordersApi() { return optional("ORDERS_API_URL", "http://localhost:7202").replaceAll("/$", ""); }

    /** Plain HTTP is acceptable only for the local stack. */
    public boolean issuerIsLocal() {
        var host = URI.create(issuer()).getHost();
        return "localhost".equals(host) || "127.0.0.1".equals(host) || "[::1]".equals(host);
    }
}
