// Nexid example · SAML 2.0 service provider with github.com/crewjam/saml (http://localhost:7704).
//
// Registered by the seed as "Examples · SAML SP (go)": entity id urn:nexid:examples:saml:go, ACS
// http://localhost:7704/saml/acs (HTTP-POST), NameID e-mail, Basic attributes. The IdP's entity id, signing
// certificates and SSO endpoint come from Nexid's metadata. crewjam/saml verifies the signature, the destination,
// the audience, the time window and InResponseTo.
//
//	go run ./cmd/saml
package main

import (
	"context"
	"crypto/rand"
	"crypto/rsa"
	"crypto/subtle"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/xml"
	"html/template"
	"log"
	"math/big"
	"net/http"
	"net/url"
	"sync"
	"time"

	"github.com/crewjam/saml"
	"github.com/crewjam/saml/samlsp"

	"github.com/nexid/nexid/examples/go/internal/nexid"
	"github.com/nexid/nexid/examples/go/internal/page"
)

const base = "http://localhost:7704"

// samlSession is what the SP keeps after a successful assertion (server-side; the cookie holds a random id).
type samlSession struct {
	NameID, NameIDFormat, SessionIndex string
	Attributes                         map[string][]string
	CSRF                               string
}

var (
	mu        sync.Mutex
	requests  = map[string]time.Time{}    // AuthnRequest ids waiting for a Response (InResponseTo)
	signedIn  = map[string]*samlSession{} // session id → session
	sp        *saml.ServiceProvider
	spOnce    sync.Once
	spInitErr error
)

// serviceProvider reads Nexid's metadata once (NEXID_SAML_IDP_METADATA). The seed registers no SP certificate and
// does not require signed AuthnRequests; crewjam/saml still wants a key pair for its metadata, so one is generated
// at start (nothing is signed with it).
func serviceProvider() (*saml.ServiceProvider, error) {
	spOnce.Do(func() {
		metadataURL, err := url.Parse(nexid.Required("NEXID_SAML_IDP_METADATA"))
		if err != nil {
			spInitErr = err
			return
		}
		idp, err := samlsp.FetchMetadata(context.Background(), nexid.HTTP, *metadataURL)
		if err != nil {
			spInitErr = err
			return
		}
		key, cert := ephemeralKeyPair()
		root, _ := url.Parse(base)
		acs, _ := url.Parse(base + "/saml/acs")
		metadata, _ := url.Parse(base + "/saml/metadata")
		sp = &saml.ServiceProvider{
			EntityID:           nexid.Required("NEXID_SAML_SP_ENTITY_ID_GO"),
			Key:                key,
			Certificate:        cert,
			MetadataURL:        *metadata,
			AcsURL:             *acs,
			IDPMetadata:        idp,
			AuthnNameIDFormat:  saml.EmailAddressNameIDFormat,
			AllowIDPInitiated:  true,
			SignatureMethod:    "", // AuthnRequests are not signed (the IdP does not require it)
			DefaultRedirectURI: root.String(),
		}
	})
	return sp, spInitErr
}

func main() {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /{$}", home)
	mux.HandleFunc("GET /login", login)
	mux.HandleFunc("POST /saml/acs", acs)
	mux.HandleFunc("GET /saml/metadata", metadata)
	mux.HandleFunc("POST /logout", logout)
	server := &http.Server{Addr: "localhost:7704", Handler: mux, ReadHeaderTimeout: 10 * time.Second}
	log.Printf("SAML SP on %s (IdP metadata %s)", base, nexid.Required("NEXID_SAML_IDP_METADATA"))
	log.Fatal(server.ListenAndServe())
}

func current(r *http.Request) *samlSession {
	c, err := r.Cookie("nexid-example-go-saml")
	if err != nil {
		return nil
	}
	mu.Lock()
	defer mu.Unlock()
	return signedIn[c.Value]
}

func home(w http.ResponseWriter, r *http.Request) {
	s := current(r)
	if s == nil {
		page.Write(w, http.StatusOK, "Nexid · Go SAML SP", `<h1>Nexid example · SAML 2.0 service provider (crewjam/saml)</h1>
<p>AuthnRequest by HTTP-Redirect; the signed Response is posted to /saml/acs.</p>
<p><a href="/login"><button>Sign in with Nexid (SAML)</button></a> · <a href="/saml/metadata">SP metadata</a></p>`)
		return
	}
	rows := ""
	for name, values := range s.Attributes {
		rows += "<tr><th>" + page.E(name) + "</th><td>" + page.E(values) + "</td></tr>"
	}
	page.Write(w, http.StatusOK, "Nexid · SAML session", template.HTML(`<h1>Signed in with SAML as `+page.E(s.NameID)+`</h1>
<form method="post" action="/logout"><input type="hidden" name="csrf" value="`+page.E(s.CSRF)+`"><button>Sign out (local)</button></form>
<p>NameID format `+page.E(s.NameIDFormat)+`, session index `+page.E(s.SessionIndex)+`</p><table>`+rows+`</table>`))
}

func login(w http.ResponseWriter, r *http.Request) {
	sp, err := serviceProvider()
	if err != nil {
		page.Write(w, http.StatusBadGateway, "Metadata unavailable", template.HTML(`<pre>`+page.E(err)+`</pre>`))
		return
	}
	request, err := sp.MakeAuthenticationRequest(sp.GetSSOBindingLocation(saml.HTTPRedirectBinding), saml.HTTPRedirectBinding, saml.HTTPPostBinding)
	if err != nil {
		http.Error(w, err.Error(), http.StatusInternalServerError)
		return
	}
	redirect, err := request.Redirect(base+"/", sp)
	if err != nil {
		http.Error(w, err.Error(), http.StatusInternalServerError)
		return
	}
	mu.Lock()
	for id, at := range requests { // forget requests that were never answered
		if time.Since(at) > 10*time.Minute {
			delete(requests, id)
		}
	}
	requests[request.ID] = time.Now()
	mu.Unlock()
	http.Redirect(w, r, redirect.String(), http.StatusFound)
}

func acs(w http.ResponseWriter, r *http.Request) {
	sp, err := serviceProvider()
	if err != nil {
		http.Error(w, err.Error(), http.StatusBadGateway)
		return
	}
	if err := r.ParseForm(); err != nil {
		http.Error(w, err.Error(), http.StatusBadRequest)
		return
	}
	mu.Lock()
	possible := make([]string, 0, len(requests))
	for id := range requests {
		possible = append(possible, id)
	}
	mu.Unlock()
	assertion, err := sp.ParseResponse(r, possible) // signature, destination, audience, time window, InResponseTo
	if err != nil {
		reason := err.Error()
		if invalid, ok := err.(*saml.InvalidResponseError); ok {
			reason = invalid.PrivateErr.Error()
		}
		page.Write(w, http.StatusBadRequest, "SAML error", template.HTML(`<h1>SAML response rejected</h1><pre>`+page.E(reason)+`</pre><a href="/">Back</a>`))
		return
	}
	s := &samlSession{Attributes: map[string][]string{}, CSRF: nexid.RandomString(32)}
	if assertion.Subject != nil && assertion.Subject.NameID != nil {
		s.NameID, s.NameIDFormat = assertion.Subject.NameID.Value, assertion.Subject.NameID.Format
	}
	for _, statement := range assertion.AuthnStatements {
		s.SessionIndex = statement.SessionIndex
	}
	for _, statement := range assertion.AttributeStatements {
		for _, a := range statement.Attributes {
			name := a.FriendlyName
			if name == "" {
				name = a.Name
			}
			for _, v := range a.Values {
				s.Attributes[name] = append(s.Attributes[name], v.Value)
			}
		}
	}
	id := nexid.RandomString(32)
	mu.Lock()
	if assertion.Subject != nil {
		for _, c := range assertion.Subject.SubjectConfirmations { // the request is answered: it cannot be replayed
			if c.SubjectConfirmationData != nil {
				delete(requests, c.SubjectConfirmationData.InResponseTo)
			}
		}
	}
	signedIn[id] = s
	mu.Unlock()
	// The ACS receives a cross-site POST in production: SameSite=None; Secure there. Locally Lax is enough (same site).
	cookie := &http.Cookie{Name: "nexid-example-go-saml", Value: id, Path: "/", HttpOnly: true, SameSite: http.SameSiteLaxMode}
	if !nexid.IssuerIsLocal() {
		cookie.SameSite, cookie.Secure = http.SameSiteNoneMode, true
	}
	http.SetCookie(w, cookie)
	http.Redirect(w, r, "/", http.StatusSeeOther)
}

func metadata(w http.ResponseWriter, _ *http.Request) {
	sp, err := serviceProvider()
	if err != nil {
		http.Error(w, err.Error(), http.StatusBadGateway)
		return
	}
	out, err := xml.MarshalIndent(sp.Metadata(), "", "  ")
	if err != nil {
		http.Error(w, err.Error(), http.StatusInternalServerError)
		return
	}
	w.Header().Set("Content-Type", "application/samlmetadata+xml")
	_, _ = w.Write(out)
}

// logout signs out locally. SAML Single Logout needs an SP signing certificate registered in Nexid.
func logout(w http.ResponseWriter, r *http.Request) {
	s := current(r)
	if s == nil || subtle.ConstantTimeCompare([]byte(r.PostFormValue("csrf")), []byte(s.CSRF)) != 1 {
		http.Error(w, "CSRF token mismatch", http.StatusBadRequest)
		return
	}
	if c, err := r.Cookie("nexid-example-go-saml"); err == nil {
		mu.Lock()
		delete(signedIn, c.Value)
		mu.Unlock()
	}
	http.SetCookie(w, &http.Cookie{Name: "nexid-example-go-saml", Value: "", Path: "/", MaxAge: -1})
	http.Redirect(w, r, "/", http.StatusSeeOther)
}

func ephemeralKeyPair() (*rsa.PrivateKey, *x509.Certificate) {
	key, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		log.Fatal(err)
	}
	template := &x509.Certificate{SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: "nexid-examples-go-saml"},
		NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().AddDate(1, 0, 0)}
	der, err := x509.CreateCertificate(rand.Reader, template, template, &key.PublicKey, key)
	if err != nil {
		log.Fatal(err)
	}
	cert, err := x509.ParseCertificate(der)
	if err != nil {
		log.Fatal(err)
	}
	return key, cert
}
