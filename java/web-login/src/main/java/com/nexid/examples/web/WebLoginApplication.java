package com.nexid.examples.web;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/** Nexid example · OIDC web login with Spring Security (authorization code + PKCE, refresh, RP-initiated logout). */
@SpringBootApplication
public class WebLoginApplication {
    public static void main(String[] args) {
        SpringApplication.run(WebLoginApplication.class, args);
    }
}
