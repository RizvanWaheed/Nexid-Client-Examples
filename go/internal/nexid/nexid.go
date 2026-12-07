package nexid

import (
	"bytes"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/url"
	"strings"
	"sync"
	"time"
)

// HTTP is the client of every example: a timeout, and TLS verification left on.
var HTTP = &http.Client{Timeout: 10 * time.Second}

// Issuer is the public origin of Nexid (NEXID_ISSUER), without a trailing slash.
func Issuer() string { return strings.TrimRight(Required("NEXID_ISSUER"), "/") }

// IssuerIsLocal: plain HTTP is accepted only for a loopback issuer (the local development stack).
func IssuerIsLocal() bool {
	u, err := url.Parse(Issuer())
	if err != nil {
		return false
	}
	host := u.Hostname()
	if host == "localhost" {
		return true
	}
	ip := net.ParseIP(host)
	return ip != nil && ip.IsLoopback()
}

// OrdersAPI is the Orders API the clients call (ORDERS_API_URL, default the Go API on 7702).
func OrdersAPI() string {
	return strings.TrimRight(Optional("ORDERS_API_URL", "http://localhost:7702"), "/")
}

// Discovery is the part of /.well-known/openid-configuration the examples use.
type Discovery struct {
	Issuer                      string `json:"issuer"`
	AuthorizationEndpoint       string `json:"authorization_endpoint"`
	TokenEndpoint               string `json:"token_endpoint"`
	UserinfoEndpoint            string `json:"userinfo_endpoint"`
	EndSessionEndpoint          string `json:"end_session_endpoint"`
	RevocationEndpoint          string `json:"revocation_endpoint"`
	DeviceAuthorizationEndpoint string `json:"device_authorization_endpoint"`
	JwksURI                     string `json:"jwks_uri"`
}

var (
	discoveryMu      sync.Mutex
	discovery        *Discovery
	discoveryExpires time.Time
)

// GetDiscovery returns the discovery document, cached for 10 minutes.
func GetDiscovery() (*Discovery, error) {
	discoveryMu.Lock()
	defer discoveryMu.Unlock()
	if discovery != nil && time.Now().Before(discoveryExpires) {
		return discovery, nil
	}
	var d Discovery
	status, err := Do(http.MethodGet, Issuer()+"/.well-known/openid-configuration", nil, nil, &d)
	if err != nil {
		return nil, fmt.Errorf("discovery failed: %w (is Nexid running at %s?)", err, Issuer())
	}
	if status != http.StatusOK {
		return nil, fmt.Errorf("discovery failed: HTTP %d (is Nexid running at %s?)", status, Issuer())
	}
	discovery, discoveryExpires = &d, time.Now().Add(10*time.Minute)
	return discovery, nil
}

// OAuthError is an error response of the token endpoint (RFC 6749 §5.2).
type OAuthError struct {
	Code        string `json:"error"`
	Description string `json:"error_description"`
	Status      int    `json:"-"`
}

func (e *OAuthError) Error() string {
	if e.Description != "" {
		return e.Code + ": " + e.Description
	}
	return e.Code
}

// Tokens is a token endpoint response.
type Tokens struct {
	AccessToken  string `json:"access_token"`
	TokenType    string `json:"token_type"`
	ExpiresIn    int64  `json:"expires_in"`
	RefreshToken string `json:"refresh_token,omitempty"`
	IDToken      string `json:"id_token,omitempty"`
	Scope        string `json:"scope,omitempty"`
}

// TokenRequest posts to the token endpoint. Confidential clients authenticate with HTTP Basic (client_secret_basic,
// id and secret form-encoded first, RFC 6749 §2.3.1); public clients send client_id in the form instead.
func TokenRequest(form url.Values, clientID, clientSecret string) (*Tokens, error) {
	d, err := GetDiscovery()
	if err != nil {
		return nil, err
	}
	headers := map[string]string{"Content-Type": "application/x-www-form-urlencoded"}
	if clientSecret != "" {
		headers["Authorization"] = BasicAuth(clientID, clientSecret)
	}
	req, err := http.NewRequest(http.MethodPost, d.TokenEndpoint, strings.NewReader(form.Encode()))
	if err != nil {
		return nil, err
	}
	for k, v := range headers {
		req.Header.Set(k, v)
	}
	req.Header.Set("Accept", "application/json")
	resp, err := HTTP.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(io.LimitReader(resp.Body, 1<<20))
	if resp.StatusCode != http.StatusOK {
		oauthErr := &OAuthError{Status: resp.StatusCode}
		if json.Unmarshal(body, oauthErr) != nil || oauthErr.Code == "" {
			oauthErr.Code = fmt.Sprintf("http_%d", resp.StatusCode)
		}
		return nil, oauthErr
	}
	var tokens Tokens
	if err := json.Unmarshal(body, &tokens); err != nil {
		return nil, fmt.Errorf("token response: %w", err)
	}
	return &tokens, nil
}

// BasicAuth is the client_secret_basic header value.
func BasicAuth(clientID, clientSecret string) string {
	return "Basic " + base64.StdEncoding.EncodeToString([]byte(url.QueryEscape(clientID)+":"+url.QueryEscape(clientSecret)))
}

// Do sends a request with an optional JSON body and decodes a JSON answer into out (when out is not nil and the
// answer is 2xx). It returns the status code.
func Do(method, target string, headers map[string]string, body any, out any) (int, error) {
	status, raw, err := DoRaw(method, target, headers, body)
	if err != nil {
		return 0, err
	}
	if out != nil && status >= 200 && status < 300 && len(raw) > 0 {
		if err := json.Unmarshal(raw, out); err != nil {
			return status, fmt.Errorf("%s %s: %w", method, target, err)
		}
	}
	return status, nil
}

// DoRaw sends a request and returns the status and the body as is.
func DoRaw(method, target string, headers map[string]string, body any) (int, []byte, error) {
	var reader io.Reader
	if body != nil {
		encoded, err := json.Marshal(body)
		if err != nil {
			return 0, nil, err
		}
		reader = bytes.NewReader(encoded)
	}
	req, err := http.NewRequest(method, target, reader)
	if err != nil {
		return 0, nil, err
	}
	req.Header.Set("Accept", "application/json")
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	for k, v := range headers {
		req.Header.Set(k, v)
	}
	resp, err := HTTP.Do(req)
	if err != nil {
		return 0, nil, err
	}
	defer resp.Body.Close()
	raw, err := io.ReadAll(io.LimitReader(resp.Body, 4<<20))
	return resp.StatusCode, raw, err
}

// CallAPI calls the Orders API with a bearer token and returns "METHOD path → status" and the body, for display.
func CallAPI(token, method, path string) string {
	status, body, err := DoRaw(method, OrdersAPI()+path, map[string]string{"Authorization": "Bearer " + token}, nil)
	if err != nil {
		return fmt.Sprintf("%s %s → Orders API not reachable at %s (%v)", method, path, OrdersAPI(), err)
	}
	return fmt.Sprintf("%s %s → %d\n%s", method, path, status, body)
}

// JWTPayload returns the claims of a JWT for display only: APIs validate the signature (package accesstoken).
func JWTPayload(token string) map[string]any {
	parts := strings.Split(token, ".")
	if len(parts) < 2 {
		return map[string]any{}
	}
	raw, err := base64.RawURLEncoding.DecodeString(parts[1])
	if err != nil {
		return map[string]any{}
	}
	var claims map[string]any
	if json.Unmarshal(raw, &claims) != nil {
		return map[string]any{}
	}
	return claims
}

// Pretty is indented JSON, for display.
func Pretty(v any) string {
	b, err := json.MarshalIndent(v, "", "  ")
	if err != nil {
		return fmt.Sprint(v)
	}
	return string(b)
}
