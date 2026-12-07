package main

import (
	"net/http"
	"sync"
	"time"

	"github.com/nexid/nexid/examples/go/internal/nexid"
)

const cookieName = "nexid-example-go"

// userTokens are the user's tokens, kept on the server: the cookie carries only a random session id.
type userTokens struct {
	AccessToken  string
	RefreshToken string
	IDToken      string
	ExpiresAt    time.Time
	IDClaims     map[string]any
}

type pendingLogin struct {
	State, Nonce, Verifier string
	At                     time.Time
}

// session is locked for the length of a request (session.mu): two parallel requests of one user never refresh with
// the same refresh token at once (Nexid rotates refresh tokens).
type session struct {
	mu       sync.Mutex
	CSRF     string
	Pending  *pendingLogin
	Tokens   *userTokens
	Ended    string
	lastSeen time.Time
}

type sessionStore struct {
	mu       sync.Mutex
	sessions map[string]*session
}

var sessions = &sessionStore{sessions: map[string]*session{}}

// get returns the request's session, creating one (and its cookie) when there is none. The caller must Unlock it.
func (s *sessionStore) get(w http.ResponseWriter, r *http.Request) *session {
	s.mu.Lock()
	var current *session
	if c, err := r.Cookie(cookieName); err == nil {
		current = s.sessions[c.Value]
	}
	if current == nil {
		current = s.create(w)
	}
	current.lastSeen = time.Now()
	s.mu.Unlock()
	current.mu.Lock()
	return current
}

// renew gives the session a new id after sign-in (session fixation) and returns the new session, locked.
func (s *sessionStore) renew(w http.ResponseWriter, r *http.Request, old *session) *session {
	s.mu.Lock()
	if c, err := r.Cookie(cookieName); err == nil {
		delete(s.sessions, c.Value)
	}
	fresh := s.create(w)
	s.mu.Unlock()
	old.mu.Unlock()
	fresh.mu.Lock()
	return fresh
}

// destroy forgets the session and expires its cookie.
func (s *sessionStore) destroy(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if c, err := r.Cookie(cookieName); err == nil {
		delete(s.sessions, c.Value)
	}
	http.SetCookie(w, &http.Cookie{Name: cookieName, Value: "", Path: "/", MaxAge: -1, HttpOnly: true})
}

// create must be called with s.mu held. Sessions idle for 12 hours are dropped.
func (s *sessionStore) create(w http.ResponseWriter) *session {
	for id, old := range s.sessions {
		if time.Since(old.lastSeen) > 12*time.Hour {
			delete(s.sessions, id)
		}
	}
	id := nexid.RandomString(32)
	fresh := &session{CSRF: nexid.RandomString(32), lastSeen: time.Now()}
	s.sessions[id] = fresh
	http.SetCookie(w, &http.Cookie{Name: cookieName, Value: id, Path: "/", HttpOnly: true,
		SameSite: http.SameSiteLaxMode, Secure: !nexid.IssuerIsLocal()})
	return fresh
}
