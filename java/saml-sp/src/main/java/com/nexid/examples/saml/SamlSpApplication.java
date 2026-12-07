package com.nexid.examples.saml;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/** Nexid example · SAML 2.0 service provider with Spring Security saml2Login (OpenSAML 5). */
@SpringBootApplication
public class SamlSpApplication {
    public static void main(String[] args) {
        SpringApplication.run(SamlSpApplication.class, args);
    }
}
