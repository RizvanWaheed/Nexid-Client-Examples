// Nexid example · Orders API in Go (http://localhost:7702). Same contract as the .NET, NestJS, Spring, FastAPI, PHP
// and Rust Orders APIs:
//
//	GET  /orders              permission order:read from the caller's entitlements
//	GET  /orders/{id}         AuthZEN "read" on order {id}
//	POST /orders/{id}/approve AuthZEN "approve" with resource properties (RBAC role AND ABAC limit)
//	GET  /orders/{id}/export  AuthZEN "export"; honours the "watermark" obligation
//	GET  /orders/{id}/actions AuthZEN batch: which of read / approve / export the caller may do (for UIs)
//	GET  /documents/{id}      AuthZEN "view" on document {id} (ReBAC)
//	GET  /me                  subject, client and entitlements
//
//	go run ./cmd/api
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net"
	"net/http"
	"slices"
	"strconv"
	"strings"
	"time"

	"github.com/nexid/nexid/examples/go/internal/accesstoken"
	"github.com/nexid/nexid/examples/go/internal/nexid"
)

type ctxKey struct{}

func main() {
	allowed := nexid.List("ORDERS_API_ALLOWED_CLIENTS")
	if len(allowed) == 0 {
		nexid.Required("ORDERS_API_ALLOWED_CLIENTS")
	}
	// The browser SPAs (examples/node/spa :7103, examples/angular :7403, examples/react :7503) call this API directly.
	origins := nexid.List("ORDERS_API_CORS_ORIGINS")
	if len(origins) == 0 {
		origins = []string{"http://localhost:7103", "http://localhost:7403", "http://localhost:7503"}
	}

	mux := http.NewServeMux()
	auth := func(h func(http.ResponseWriter, *http.Request, map[string]any)) http.Handler {
		return authenticate(allowed, h)
	}
	mux.Handle("GET /orders", auth(listOrders))
	mux.Handle("GET /orders/{id}", auth(getOrder))
	mux.Handle("POST /orders/{id}/approve", auth(approve))
	mux.Handle("GET /orders/{id}/export", auth(export))
	mux.Handle("GET /orders/{id}/actions", auth(actions))
	mux.Handle("GET /documents/{id}", auth(document))
	mux.Handle("GET /me", auth(me))
	mux.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{"service": "Nexid examples · Orders API (Go)", "issuer": nexid.Issuer()})
	})

	server := &http.Server{Addr: "localhost:7702", Handler: cors(origins, mux), ReadHeaderTimeout: 10 * time.Second}
	log.Printf("Orders API on http://%s (issuer %s)", server.Addr, nexid.Issuer())
	log.Fatal(server.ListenAndServe())
}

// authenticate validates the bearer token offline: signature (JWKS), issuer, expiry, typ "at+jwt" (RFC 9068: ID
// tokens are refused), and the client. Nexid user access tokens carry no audience unless an authz.* scope was
// requested, so callers are identified by client_id / azp.
func authenticate(allowed []string, next func(http.ResponseWriter, *http.Request, map[string]any)) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		scheme, token, found := strings.Cut(r.Header.Get("Authorization"), " ")
		if !found || !strings.EqualFold(scheme, "Bearer") || strings.TrimSpace(token) == "" {
			w.Header().Set("WWW-Authenticate", "Bearer")
			problem(w, http.StatusUnauthorized, "Bearer token required.", nil)
			return
		}
		claims, err := accesstoken.Access(r.Context(), strings.TrimSpace(token))
		if err != nil {
			w.Header().Set("WWW-Authenticate", `Bearer error="invalid_token"`)
			problem(w, http.StatusUnauthorized, "Invalid token: "+err.Error(), nil)
			return
		}
		if client := clientOf(claims); !slices.Contains(allowed, client) {
			w.Header().Set("WWW-Authenticate", `Bearer error="invalid_token"`)
			problem(w, http.StatusUnauthorized, fmt.Sprintf("Client %s may not call this API.", client), nil)
			return
		}
		next(w, r.WithContext(context.WithValue(r.Context(), ctxKey{}, claims)), claims)
	})
}

func listOrders(w http.ResponseWriter, _ *http.Request, claims map[string]any) {
	e := entitlements(claims)
	if !hasPermission(e, "order:read", "/") {
		problem(w, http.StatusForbidden, fmt.Sprintf("Permission order:read required (entitlements from %s).", e.Source), nil)
		return
	}
	writeJSON(w, http.StatusOK, store.all())
}

func getOrder(w http.ResponseWriter, r *http.Request, claims map[string]any) {
	id := r.PathValue("id")
	if d := evaluate(claims, "read", map[string]any{"type": "order", "id": id}, nil); !d.Decision {
		problem(w, http.StatusForbidden, fmt.Sprintf("Not allowed to read order %s.", id), &d)
		return
	}
	order, ok := store.find(id)
	if !ok {
		problem(w, http.StatusNotFound, "Not found.", nil)
		return
	}
	writeJSON(w, http.StatusOK, order)
}

func approve(w http.ResponseWriter, r *http.Request, claims map[string]any) {
	order, ok := store.find(r.PathValue("id"))
	if !ok {
		problem(w, http.StatusNotFound, "Not found.", nil)
		return
	}
	if d := evaluate(claims, "approve", orderResource(order), map[string]any{"ip": clientIP(r)}); !d.Decision {
		problem(w, http.StatusForbidden, fmt.Sprintf("Not allowed to approve order %s.", order.ID), &d)
		return
	}
	writeJSON(w, http.StatusOK, store.approve(order.ID))
}

// export honours the obligations of the permit (watermark), or refuses.
func export(w http.ResponseWriter, r *http.Request, claims map[string]any) {
	order, ok := store.find(r.PathValue("id"))
	if !ok {
		problem(w, http.StatusNotFound, "Not found.", nil)
		return
	}
	d := evaluate(claims, "export", orderResource(order), map[string]any{"ip": clientIP(r)})
	if !d.Decision {
		problem(w, http.StatusForbidden, fmt.Sprintf("Not allowed to export order %s.", order.ID), &d)
		return
	}
	var lines []string
	for _, o := range d.Context.Obligations {
		if o.ID != "watermark" {
			problem(w, http.StatusInternalServerError, fmt.Sprintf("Unsupported obligation %s.", o.ID), nil)
			return
		}
		text := "Confidential"
		if t, ok := o.Arguments["text"].(string); ok && t != "" {
			text = t
		}
		lines = append(lines, "# "+text)
	}
	lines = append(lines, "id,customer,department,amount,status",
		strings.Join([]string{order.ID, order.Customer, order.Department, strconv.Itoa(order.Amount), order.Status}, ","))
	w.Header().Set("Content-Type", "text/csv; charset=utf-8")
	fmt.Fprintln(w, strings.Join(lines, "\n"))
}

// actions: what the caller may do with one order, decided by Nexid in one AuthZEN batch. Public clients (mobile apps,
// SPAs) cannot ask Nexid themselves (authz.check is for confidential clients), so they ask the API. Hints for the UI
// only: every action is decided again when it is called.
func actions(w http.ResponseWriter, r *http.Request, claims map[string]any) {
	order, ok := store.find(r.PathValue("id"))
	if !ok {
		problem(w, http.StatusNotFound, "Not found.", nil)
		return
	}
	items := []Item{
		{"read", map[string]any{"type": "order", "id": order.ID}},
		{"approve", orderResource(order)},
		{"export", orderResource(order)},
	}
	decisions := evaluateMany(claims, items, map[string]any{"ip": clientIP(r)})
	type action struct {
		Name        string   `json:"name"`
		Allowed     bool     `json:"allowed"`
		DecisionID  *string  `json:"decisionId"`
		Obligations []string `json:"obligations"`
	}
	out := make([]action, len(items))
	for i, item := range items {
		a := action{Name: item.Action, Allowed: decisions[i].Decision, Obligations: []string{}}
		if id := decisions[i].Context.ID; id != "" {
			a.DecisionID = &id
		}
		for _, o := range decisions[i].Context.Obligations {
			a.Obligations = append(a.Obligations, o.ID)
		}
		out[i] = a
	}
	writeJSON(w, http.StatusOK, map[string]any{"order": order.ID, "actions": out})
}

func document(w http.ResponseWriter, r *http.Request, claims map[string]any) {
	id := r.PathValue("id")
	if d := evaluate(claims, "view", map[string]any{"type": "document", "id": id}, nil); !d.Decision { // ReBAC: the schema permission
		problem(w, http.StatusForbidden, fmt.Sprintf("Not allowed to view document %s.", id), &d)
		return
	}
	writeJSON(w, http.StatusOK, map[string]string{"id": id, "title": "Document " + id})
}

func me(w http.ResponseWriter, _ *http.Request, claims map[string]any) {
	writeJSON(w, http.StatusOK, map[string]any{
		"subject": subject(claims), "client": clientOf(claims), "scopes": claims["scope"], "entitlements": entitlements(claims),
	})
}

// cors answers the browser SPAs; other origins get no CORS headers.
func cors(origins []string, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if origin := r.Header.Get("Origin"); origin != "" && slices.Contains(origins, origin) {
			w.Header().Set("Access-Control-Allow-Origin", origin)
			w.Header().Add("Vary", "Origin")
			if r.Method == http.MethodOptions {
				w.Header().Set("Access-Control-Allow-Methods", "GET, POST")
				w.Header().Set("Access-Control-Allow-Headers", "Authorization, Content-Type")
				w.Header().Set("Access-Control-Max-Age", "600")
				w.WriteHeader(http.StatusNoContent)
				return
			}
		}
		next.ServeHTTP(w, r)
	})
}

func clientIP(r *http.Request) string {
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return r.RemoteAddr
	}
	return host
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

// problem writes RFC 9457 problem details; a 403 carries the decision id, to look the decision up in the decision log.
func problem(w http.ResponseWriter, status int, title string, d *Decision) {
	body := map[string]any{"type": "about:blank", "title": title, "status": status}
	if d != nil {
		body["decisionId"] = d.Context.ID
	}
	w.Header().Set("Content-Type", "application/problem+json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(body)
}
