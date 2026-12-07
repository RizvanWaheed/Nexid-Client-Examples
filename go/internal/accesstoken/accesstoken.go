// Package accesstoken validates Nexid JWTs offline with github.com/coreos/go-oidc: the signature against the JWKS
// (keys cached and refreshed on an unknown kid), the issuer and the expiry. go-oidc does not look at the JOSE "typ"
// header, so Access checks it here: an ID token is never accepted as an access token (RFC 9068).
package accesstoken

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"sync"
	"time"

	"github.com/coreos/go-oidc/v3/oidc"

	"github.com/nexid/nexid/examples/go/internal/nexid"
)

// Algorithms Nexid signs with.
var Algorithms = []string{oidc.RS256, oidc.PS256, oidc.ES256}

var (
	mu       sync.Mutex
	provider *oidc.Provider
)

// Provider is the issuer's discovery and key set, created on first use and retried after a failure (Nexid may start
// after the example).
func Provider(ctx context.Context) (*oidc.Provider, error) {
	mu.Lock()
	defer mu.Unlock()
	if provider != nil {
		return provider, nil
	}
	// The key set outlives this request: build it on a background context that only carries the HTTP client.
	p, err := oidc.NewProvider(oidc.ClientContext(context.Background(), nexid.HTTP), nexid.Issuer())
	if err != nil {
		return nil, fmt.Errorf("discovery of %s: %w", nexid.Issuer(), err)
	}
	provider = p
	return provider, nil
}

// Access validates an access token and returns its claims.
func Access(ctx context.Context, raw string) (map[string]any, error) {
	header, err := jwtHeader(raw)
	if err != nil {
		return nil, err
	}
	if typ := strings.ToLower(fmt.Sprint(header["typ"])); typ != "at+jwt" && typ != "application/at+jwt" {
		return nil, errors.New("typ must be at+jwt")
	}
	p, err := Provider(ctx)
	if err != nil {
		return nil, err
	}
	verifier := p.Verifier(&oidc.Config{
		SkipClientIDCheck:    true, // user access tokens carry no audience: the API checks client_id / azp instead
		SupportedSigningAlgs: Algorithms,
		Now:                  func() time.Time { return time.Now().Add(-30 * time.Second) }, // 30 s leeway on exp
	})
	token, err := verifier.Verify(oidc.ClientContext(ctx, nexid.HTTP), raw)
	if err != nil {
		return nil, err
	}
	var claims map[string]any
	if err := token.Claims(&claims); err != nil {
		return nil, err
	}
	if _, ok := claims["sub"]; !ok {
		return nil, errors.New("sub claim missing")
	}
	return claims, nil
}

// ID validates an ID token for this client: signature, issuer, audience, expiry (go-oidc), and the nonce.
func ID(ctx context.Context, raw, clientID, nonce string) (map[string]any, error) {
	p, err := Provider(ctx)
	if err != nil {
		return nil, err
	}
	token, err := p.Verifier(&oidc.Config{ClientID: clientID, SupportedSigningAlgs: Algorithms}).Verify(oidc.ClientContext(ctx, nexid.HTTP), raw)
	if err != nil {
		return nil, err
	}
	if token.Nonce == "" || token.Nonce != nonce {
		return nil, errors.New("ID token nonce mismatch")
	}
	var claims map[string]any
	if err := token.Claims(&claims); err != nil {
		return nil, err
	}
	if aud, ok := claims["aud"].([]any); ok && len(aud) > 1 && claims["azp"] != clientID {
		return nil, errors.New("ID token azp is not this client")
	}
	return claims, nil
}

func jwtHeader(raw string) (map[string]any, error) {
	part, _, found := strings.Cut(raw, ".")
	if !found {
		return nil, errors.New("malformed JWT")
	}
	decoded, err := base64.RawURLEncoding.DecodeString(part)
	if err != nil {
		return nil, errors.New("malformed JWT header")
	}
	var header map[string]any
	if err := json.Unmarshal(decoded, &header); err != nil {
		return nil, errors.New("malformed JWT header")
	}
	return header, nil
}
