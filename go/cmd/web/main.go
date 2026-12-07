// Nexid example · OIDC web app in Go (http://localhost:7701).
//
// Authorization code + PKCE (S256) with the confidential client "Examples · Orders web", ID token validated
// (signature, issuer, audience, nonce) with go-oidc, tokens kept in a server-side session, renewal with the refresh
// token before the access token expires, one retry after a 401, end of the Nexid session, revocation and
// RP-initiated logout.
//
//	go run ./cmd/web
package main

import (
	"crypto/subtle"
	"errors"
	"fmt"
	"html/template"
	"log"
	"net/http"
	"net/url"
	"slices"
	"strings"
	"time"

	"github.com/nexid/nexid/examples/go/internal/accesstoken"
	"github.com/nexid/nexid/examples/go/internal/nexid"
	"github.com/nexid/nexid/examples/go/internal/page"
)

const (
	base  = "http://localhost:7701"
	scope = "openid profile email roles groups offline_access authz.entitlements"
	// renewBefore: renew the access token when it has fewer seconds left than this.
	renewBefore = 60 * time.Second
)

var clientID, clientSecret string

func main() {
	clientID = nexid.Required("NEXID_WEB_CLIENT_ID")
	clientSecret = nexid.Required("NEXID_WEB_CLIENT_SECRET")

	mux := http.NewServeMux()
	mux.HandleFunc("GET /{$}", home)
	mux.HandleFunc("GET /login", login)
	mux.HandleFunc("GET /callback", callback)
	mux.HandleFunc("POST /call", call)
	mux.HandleFunc("POST /renew", renewNow)
	mux.HandleFunc("POST /expire", expireNow)
	mux.HandleFunc("POST /logout", logout)

	server := &http.Server{Addr: "localhost:7701", Handler: mux, ReadHeaderTimeout: 10 * time.Second}
	log.Printf("Web app on %s (issuer %s, Orders API %s)", base, nexid.Issuer(), nexid.OrdersAPI())
	log.Fatal(server.ListenAndServe())
}

func home(w http.ResponseWriter, r *http.Request) {
	s := sessions.get(w, r)
	defer s.mu.Unlock()
	render(w, s, "")
}

func render(w http.ResponseWriter, s *session, result string) {
	if s.Tokens == nil {
		ended := ""
		if s.Ended != "" {
			ended = `<p class="note"><strong>Your sign-in session has ended.</strong> ` + page.E(s.Ended) + `</p>`
			s.Ended = ""
		}
		page.Write(w, http.StatusOK, "Nexid · Go example", template.HTML(`<h1>Nexid example · OIDC web app in Go</h1>
<p>Authorization code + PKCE, confidential client, tokens in a server-side session, refresh, RP-initiated logout.</p>`+ended+
			`<p><a href="/login"><button>Sign in with Nexid</button></a></p>`))
		return
	}
	form := func(action, label string, fields ...string) string {
		out := `<form method="post" action="` + action + `" style="display:inline"><input type="hidden" name="csrf" value="` + page.E(s.CSRF) + `">`
		for i := 0; i+1 < len(fields); i += 2 {
			out += `<input type="hidden" name="` + page.E(fields[i]) + `" value="` + page.E(fields[i+1]) + `">`
		}
		return out + `<button>` + page.E(label) + `</button></form>`
	}
	calls := ""
	for _, c := range [][3]string{{"GET", "/me", "GET /me"}, {"GET", "/orders", "GET /orders"}, {"GET", "/orders/o-1001/actions", "Actions on o-1001"},
		{"POST", "/orders/o-1001/approve", "Approve o-1001"}, {"POST", "/orders/o-1002/approve", "Approve o-1002"}, {"GET", "/orders/o-1001/export", "Export o-1001"}} {
		calls += form("/call", c[2], "method", c[0], "path", c[1])
	}
	left := max(time.Until(s.Tokens.ExpiresAt).Round(time.Second), 0)
	refresh := "none"
	if s.Tokens.RefreshToken != "" {
		refresh = "yes, rotated at each renewal"
	}
	user := s.Tokens.IDClaims
	name := firstOf(user, "name", "email", "sub")
	body := `<h1>Signed in as ` + page.E(name) + `</h1>` +
		fmt.Sprintf(`<p>Access token expires in <strong>%d:%02d</strong> (renewed when under %d s at the next request) · refresh token: %s</p>`,
			int(left.Minutes()), int(left.Seconds())%60, int(renewBefore.Seconds()), page.E(refresh)) +
		`<p>` + calls + `</p><p>` + form("/renew", "Renew now") + form("/expire", "Expire access token now") + form("/logout", "Sign out") + `</p>`
	if result != "" {
		body += `<pre>` + page.E(result) + `</pre>`
	}
	body += `<h3>ID token claims</h3>` + page.Claims(user) + `<h3>Access token claims</h3>` + page.Claims(nexid.JWTPayload(s.Tokens.AccessToken))
	page.Write(w, http.StatusOK, "Nexid · signed in", template.HTML(body))
}

func login(w http.ResponseWriter, r *http.Request) {
	s := sessions.get(w, r)
	defer s.mu.Unlock()
	d, err := nexid.GetDiscovery()
	if err != nil {
		page.Write(w, http.StatusBadGateway, "Nexid unreachable", template.HTML(`<pre>`+page.E(err)+`</pre>`))
		return
	}
	s.Pending = &pendingLogin{State: nexid.RandomString(24), Nonce: nexid.RandomString(24), Verifier: nexid.RandomString(32), At: time.Now()}
	query := url.Values{
		"response_type":         {"code"},
		"client_id":             {clientID},
		"redirect_uri":          {base + "/callback"},
		"scope":                 {scope},
		"state":                 {s.Pending.State},
		"nonce":                 {s.Pending.Nonce},
		"code_challenge":        {nexid.PKCEChallenge(s.Pending.Verifier)}, // PKCE S256: Nexid requires it from every client
		"code_challenge_method": {"S256"},
	}
	http.Redirect(w, r, d.AuthorizationEndpoint+"?"+query.Encode(), http.StatusFound)
}

func callback(w http.ResponseWriter, r *http.Request) {
	s := sessions.get(w, r)
	pending := s.Pending
	s.Pending = nil
	q := r.URL.Query()
	if e := q.Get("error"); e != "" {
		defer s.mu.Unlock()
		page.Write(w, http.StatusBadRequest, "Sign-in failed", template.HTML(`<h1>Sign-in failed</h1><pre>`+page.E(e+": "+q.Get("error_description"))+`</pre><a href="/">Back</a>`))
		return
	}
	if pending == nil || time.Since(pending.At) > 10*time.Minute || q.Get("state") != pending.State {
		defer s.mu.Unlock()
		page.Write(w, http.StatusBadRequest, "Sign-in failed", `<h1>Invalid or expired sign-in request</h1><a href="/login">Try again</a>`)
		return
	}
	tokens, err := nexid.TokenRequest(url.Values{
		"grant_type":    {"authorization_code"},
		"code":          {q.Get("code")},
		"redirect_uri":  {base + "/callback"},
		"code_verifier": {pending.Verifier},
	}, clientID, clientSecret)
	if err != nil {
		defer s.mu.Unlock()
		page.Write(w, http.StatusBadGateway, "Sign-in failed", template.HTML(`<h1>Token request failed</h1><pre>`+page.E(err)+`</pre><a href="/">Back</a>`))
		return
	}
	idClaims, err := accesstoken.ID(r.Context(), tokens.IDToken, clientID, pending.Nonce)
	if err != nil {
		defer s.mu.Unlock()
		page.Write(w, http.StatusBadRequest, "Sign-in failed", template.HTML(`<h1>ID token rejected</h1><pre>`+page.E(err)+`</pre><a href="/">Back</a>`))
		return
	}
	s = sessions.renew(w, r, s) // new session id after sign-in (session fixation)
	defer s.mu.Unlock()
	store(s, tokens, idClaims)
	http.Redirect(w, r, "/", http.StatusFound)
}

// freshTokens returns the user's tokens, renewed with the refresh token when the access token has less than
// renewBefore left; nil when the user must sign in again (no tokens, or Nexid refused the refresh token).
func freshTokens(s *session, force bool) (*userTokens, error) {
	t := s.Tokens
	if t == nil || (!force && time.Until(t.ExpiresAt) > renewBefore) {
		return t, nil
	}
	if t.RefreshToken == "" {
		endSession(s, "No refresh token: request offline_access and allow refresh tokens for the application.")
		return nil, nil
	}
	renewed, err := nexid.TokenRequest(url.Values{"grant_type": {"refresh_token"}, "refresh_token": {t.RefreshToken}}, clientID, clientSecret)
	var oauthErr *nexid.OAuthError
	switch {
	case errors.As(err, &oauthErr) && oauthErr.Code == "invalid_grant":
		// The Nexid session was signed out, revoked or timed out; the account was disabled; the user lost the
		// application; MFA is now required; or the refresh token expired or was already used.
		reason := oauthErr.Description
		if reason == "" {
			reason = "The refresh token was refused."
		}
		endSession(s, reason)
		return nil, nil
	case errors.As(err, &oauthErr):
		return nil, err
	case err != nil:
		// Nexid unreachable: keep the current access token while it is still valid; the next request retries.
		if time.Now().Before(t.ExpiresAt) {
			return t, nil
		}
		return nil, err
	}
	// A refresh returns a new refresh token (rotation) and a new ID token; keep the ID claims of the sign-in.
	if renewed.RefreshToken == "" {
		renewed.RefreshToken = t.RefreshToken
	}
	if renewed.IDToken == "" {
		renewed.IDToken = t.IDToken
	}
	store(s, renewed, t.IDClaims)
	return s.Tokens, nil
}

func store(s *session, tokens *nexid.Tokens, idClaims map[string]any) {
	lifetime := tokens.ExpiresIn
	if lifetime <= 0 {
		lifetime = 900
	}
	s.Tokens = &userTokens{AccessToken: tokens.AccessToken, RefreshToken: tokens.RefreshToken, IDToken: tokens.IDToken,
		ExpiresAt: time.Now().Add(time.Duration(lifetime) * time.Second), IDClaims: idClaims}
}

func endSession(s *session, reason string) {
	s.Tokens = nil
	s.Ended = reason
}

func call(w http.ResponseWriter, r *http.Request) {
	s := sessions.get(w, r)
	defer s.mu.Unlock()
	if !checkCSRF(w, r, s) {
		return
	}
	method, path := r.PostFormValue("method"), r.PostFormValue("path")
	if !slices.Contains([]string{"GET", "POST"}, method) || !strings.HasPrefix(path, "/") || strings.Contains(path, "//") {
		http.Error(w, "bad request", http.StatusBadRequest)
		return
	}
	t, err := freshTokens(s, false)
	if err != nil {
		render(w, s, "Renewal failed: "+err.Error())
		return
	}
	if t == nil {
		http.Redirect(w, r, "/", http.StatusSeeOther)
		return
	}
	status, body, err := nexid.DoRaw(method, nexid.OrdersAPI()+path, map[string]string{"Authorization": "Bearer " + t.AccessToken}, nil)
	if err == nil && status == http.StatusUnauthorized {
		// Expired in flight, or the API's clock is ahead: renew once and repeat. A second 401 is shown as is.
		if t, err = freshTokens(s, true); err == nil && t == nil {
			http.Redirect(w, r, "/", http.StatusSeeOther)
			return
		}
		if err == nil {
			status, body, err = nexid.DoRaw(method, nexid.OrdersAPI()+path, map[string]string{"Authorization": "Bearer " + t.AccessToken}, nil)
		}
	}
	if err != nil {
		render(w, s, fmt.Sprintf("%s %s → %v", method, path, err))
		return
	}
	render(w, s, fmt.Sprintf("%s %s → %d\n%s", method, path, status, body))
}

func renewNow(w http.ResponseWriter, r *http.Request) {
	s := sessions.get(w, r)
	defer s.mu.Unlock()
	if !checkCSRF(w, r, s) {
		return
	}
	t, err := freshTokens(s, true)
	switch {
	case err != nil:
		render(w, s, "Renewal failed: "+err.Error())
	case t == nil:
		http.Redirect(w, r, "/", http.StatusSeeOther)
	default:
		render(w, s, "Renewed: new access token and new refresh token.")
	}
}

// expireNow (for testing) treats the access token as expired, so the next API call renews it first.
func expireNow(w http.ResponseWriter, r *http.Request) {
	s := sessions.get(w, r)
	defer s.mu.Unlock()
	if !checkCSRF(w, r, s) {
		return
	}
	if s.Tokens != nil {
		s.Tokens.ExpiresAt = time.Now().Add(-time.Second)
	}
	render(w, s, "Access token marked as expired. The next API call renews it first.")
}

func logout(w http.ResponseWriter, r *http.Request) {
	s := sessions.get(w, r)
	if !checkCSRF(w, r, s) {
		s.mu.Unlock()
		return
	}
	t := s.Tokens
	s.mu.Unlock()
	sessions.destroy(w, r)
	if t == nil {
		http.Redirect(w, r, "/", http.StatusSeeOther)
		return
	}
	d, err := nexid.GetDiscovery()
	if err != nil {
		http.Redirect(w, r, "/", http.StatusSeeOther)
		return
	}
	if t.RefreshToken != "" && d.RevocationEndpoint != "" {
		// RFC 7009: the refresh token stops working at once. Best effort: the end-session request also ends the session.
		req, _ := http.NewRequest(http.MethodPost, d.RevocationEndpoint,
			strings.NewReader(url.Values{"token": {t.RefreshToken}, "token_type_hint": {"refresh_token"}}.Encode()))
		req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
		req.Header.Set("Authorization", nexid.BasicAuth(clientID, clientSecret))
		if resp, err := nexid.HTTP.Do(req); err == nil {
			resp.Body.Close()
		}
	}
	query := url.Values{"id_token_hint": {t.IDToken}, "post_logout_redirect_uri": {base + "/"}, "client_id": {clientID}}
	http.Redirect(w, r, d.EndSessionEndpoint+"?"+query.Encode(), http.StatusSeeOther)
}

func checkCSRF(w http.ResponseWriter, r *http.Request, s *session) bool {
	if subtle.ConstantTimeCompare([]byte(r.PostFormValue("csrf")), []byte(s.CSRF)) != 1 {
		http.Error(w, "CSRF token mismatch", http.StatusBadRequest)
		return false
	}
	return true
}

func firstOf(claims map[string]any, names ...string) string {
	for _, n := range names {
		if v, ok := claims[n].(string); ok && v != "" {
			return v
		}
	}
	return ""
}
