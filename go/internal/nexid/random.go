package nexid

import (
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
)

// RandomString is n random bytes, base64url without padding (state, nonce, PKCE verifier, session ids).
func RandomString(n int) string {
	b := make([]byte, n)
	if _, err := rand.Read(b); err != nil {
		panic(err) // crypto/rand does not fail on supported platforms
	}
	return base64.RawURLEncoding.EncodeToString(b)
}

// PKCEChallenge is the S256 code challenge of a verifier (RFC 7636): Nexid requires PKCE from every client.
func PKCEChallenge(verifier string) string {
	sum := sha256.Sum256([]byte(verifier))
	return base64.RawURLEncoding.EncodeToString(sum[:])
}
