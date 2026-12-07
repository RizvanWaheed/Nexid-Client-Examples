// Device authorization grant (RFC 8628) with the public Native client "Examples · Orders CLI".
//
//	go run ./cmd/device
package main

import (
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"strings"
	"time"

	"github.com/nexid/nexid/examples/go/internal/nexid"
)

const scope = "openid profile email roles groups offline_access authz.entitlements"

func main() {
	clientID := nexid.Required("NEXID_NATIVE_CLIENT_ID")
	d, err := nexid.GetDiscovery()
	if err != nil {
		fail(err)
	}
	var device struct {
		DeviceCode              string `json:"device_code"`
		UserCode                string `json:"user_code"`
		VerificationURI         string `json:"verification_uri"`
		VerificationURIComplete string `json:"verification_uri_complete"`
		ExpiresIn               int    `json:"expires_in"`
		Interval                int    `json:"interval"`
	}
	req, _ := http.NewRequest(http.MethodPost, d.DeviceAuthorizationEndpoint,
		strings.NewReader(url.Values{"client_id": {clientID}, "scope": {scope}}.Encode()))
	req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	resp, err := nexid.HTTP.Do(req)
	if err != nil {
		fail(err)
	}
	if resp.StatusCode != http.StatusOK {
		fail(fmt.Errorf("device authorization failed: HTTP %d", resp.StatusCode))
	}
	if err := decode(resp, &device); err != nil {
		fail(err)
	}

	fmt.Printf("\nTo sign in, open %s and enter the code %s\n", device.VerificationURI, device.UserCode)
	if device.VerificationURIComplete != "" {
		fmt.Printf("(or open %s)\n", device.VerificationURIComplete)
	}
	fmt.Println("Waiting for approval…")
	interval := time.Duration(max(device.Interval, 1)) * time.Second
	deadline := time.Now().Add(time.Duration(max(device.ExpiresIn, 60)) * time.Second)
	var tokens *nexid.Tokens
	for time.Now().Before(deadline) {
		time.Sleep(interval)
		tokens, err = nexid.TokenRequest(url.Values{
			"grant_type":  {"urn:ietf:params:oauth:grant-type:device_code"},
			"device_code": {device.DeviceCode},
			"client_id":   {clientID},
		}, clientID, "")
		var oauthErr *nexid.OAuthError
		if errors.As(err, &oauthErr) {
			switch oauthErr.Code {
			case "authorization_pending":
				continue
			case "slow_down": // RFC 8628 §3.5
				interval += 5 * time.Second
				continue
			}
		}
		if err != nil {
			fail(fmt.Errorf("sign-in failed: %w", err)) // access_denied, expired_token, …
		}
		break
	}
	if tokens == nil {
		fail(errors.New("the device code expired before it was approved"))
	}

	fmt.Printf("\nSigned in. Access token expires in %d s.\n", tokens.ExpiresIn)
	fmt.Println("ID token claims:", nexid.Pretty(nexid.JWTPayload(tokens.IDToken)))
	_, userinfo, err := nexid.DoRaw(http.MethodGet, d.UserinfoEndpoint, map[string]string{"Authorization": "Bearer " + tokens.AccessToken}, nil)
	if err == nil {
		fmt.Println("UserInfo:", string(userinfo))
	}
	for _, path := range []string{"/me", "/orders"} {
		fmt.Println()
		fmt.Println(nexid.CallAPI(tokens.AccessToken, http.MethodGet, path))
	}
	if tokens.RefreshToken != "" {
		renewed, err := nexid.TokenRequest(url.Values{"grant_type": {"refresh_token"}, "refresh_token": {tokens.RefreshToken}, "client_id": {clientID}}, clientID, "")
		if err != nil {
			fail(err)
		}
		fmt.Println("\nRefreshed; refresh token rotated:", renewed.RefreshToken != "" && renewed.RefreshToken != tokens.RefreshToken)
	}
}

func decode(resp *http.Response, out any) error {
	defer resp.Body.Close()
	return jsonDecode(resp, out)
}

func fail(err error) {
	fmt.Fprintln(os.Stderr, err)
	os.Exit(1)
}
