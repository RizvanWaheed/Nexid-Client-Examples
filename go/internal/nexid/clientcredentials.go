package nexid

import (
	"net/url"
	"sync"
	"time"
)

// ClientCredentials is a client-credentials access token reused until a minute before it expires (Nexid issues
// 15-minute access tokens), safe for concurrent use: one request to Nexid at a time.
type ClientCredentials struct {
	IDKey, SecretKey string // settings holding the client id and secret
	Scope            string // optional

	mu      sync.Mutex
	token   string
	renewAt time.Time
}

// Token returns a valid access token, asking Nexid when the cached one is about to expire.
func (c *ClientCredentials) Token() (string, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.token != "" && time.Now().Before(c.renewAt) {
		return c.token, nil
	}
	form := url.Values{"grant_type": {"client_credentials"}}
	if c.Scope != "" {
		form.Set("scope", c.Scope)
	}
	tokens, err := TokenRequest(form, Required(c.IDKey), Required(c.SecretKey))
	if err != nil {
		return "", err
	}
	lifetime := tokens.ExpiresIn
	if lifetime <= 0 {
		lifetime = 900
	}
	c.token = tokens.AccessToken
	c.renewAt = time.Now().Add(time.Duration(max(lifetime-60, lifetime/2)) * time.Second)
	return c.token, nil
}

// Forget drops the cached token, for example after a 401 (key rotation, revoked client).
func (c *ClientCredentials) Forget() {
	c.mu.Lock()
	c.token = ""
	c.mu.Unlock()
}
