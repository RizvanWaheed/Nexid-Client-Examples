package com.lmkr.nexid.biometrics;

/** Supplies a bearer token. In apps, return the signed-in user's token from your OIDC library. */
@FunctionalInterface
public interface TokenProvider {
    String token();
}
