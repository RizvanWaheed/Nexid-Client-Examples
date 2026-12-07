package com.nexid.examples.saml;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    /**
     * SP-initiated SSO: GET /saml2/authenticate/nexid sends a (unsigned) AuthnRequest by redirect; Nexid posts the signed
     * Response to the ACS, where Spring Security verifies the signatures against the metadata certificates, the issuer,
     * destination, audience, InResponseTo and the validity window. Sign-out is local: SAML Single Logout needs an SP signing
     * credential registered in Nexid (spring.security.saml2.relyingparty.registration.nexid.signing.credentials).
     */
    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(a -> a.requestMatchers("/", "/error").permitAll().anyRequest().authenticated())
            .saml2Login(s -> s.defaultSuccessUrl("/", true))
            .saml2Metadata(Customizer.withDefaults())   // GET /saml2/metadata: this SP's metadata
            .logout(l -> l.logoutSuccessUrl("/"))
            .build();
    }
}
