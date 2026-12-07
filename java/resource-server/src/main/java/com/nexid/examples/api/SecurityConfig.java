package com.nexid.examples.api;

import java.time.Duration;
import java.util.Arrays;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtIssuerValidator;
import org.springframework.security.oauth2.jwt.JwtTimestampValidator;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(a -> a.anyRequest().authenticated())
            .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(c -> c.disable())   // bearer tokens only, no cookies: CSRF does not apply
            .cors(Customizer.withDefaults())
            .build();
    }

    /**
     * Offline validation against the issuer's JWKS: signature, issuer, expiry, typ "at+jwt" (RFC 9068 — ID tokens are refused)
     * and the calling client. Nexid user access tokens carry no audience unless an authz.* scope was requested, so the API
     * identifies its callers by client_id / azp.
     */
    @Bean
    JwtDecoder jwtDecoder(@Value("${nexid.issuer}") String issuer, @Value("${nexid.allowed-clients}") String allowedClients) {
        var decoder = NimbusJwtDecoder.withIssuerLocation(issuer).build();
        Set<String> allowed = Arrays.stream(allowedClients.split(",")).map(String::trim).filter(s -> !s.isEmpty()).collect(Collectors.toSet());
        OAuth2TokenValidator<Jwt> client = jwt -> {
            var id = jwt.hasClaim("client_id") ? jwt.getClaimAsString("client_id") : jwt.getClaimAsString("azp");
            return id != null && allowed.contains(id)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(new OAuth2Error("invalid_token", "Client " + id + " may not call this API.", null));
        };
        // RFC 9068 access tokens only. Spring Security 7's default typ check (JwtTypeValidator.jwt(), added by every
        // JwtValidators.createDefault… method) accepts only "JWT", so the validators are listed explicitly here.
        OAuth2TokenValidator<Jwt> accessTokenType = jwt -> {
            var typ = String.valueOf(jwt.getHeaders().get("typ")).toLowerCase(java.util.Locale.ROOT);
            return typ.equals("at+jwt") || typ.equals("application/at+jwt")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(new OAuth2Error("invalid_token", "typ must be at+jwt (got " + typ + ").", null));
        };
        List<OAuth2TokenValidator<Jwt>> validators = List.of(
            new JwtTimestampValidator(Duration.ofSeconds(30)), new JwtIssuerValidator(issuer), accessTokenType, client);
        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(validators));
        return decoder;
    }

    /** The browser SPAs (examples/node/spa :7103, examples/angular :7403, examples/react :7503) call this API directly. */
    @Bean
    CorsConfigurationSource cors(@Value("${nexid.cors-origins}") String origins) {
        var config = new CorsConfiguration();
        config.setAllowedOrigins(List.of(origins.split(",")));
        config.setAllowedMethods(List.of("GET", "POST"));
        config.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        var source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", config);
        return source;
    }
}
