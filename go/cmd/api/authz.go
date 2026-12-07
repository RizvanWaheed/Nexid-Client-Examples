package main

import (
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"net/url"
	"strings"

	"github.com/nexid/nexid/examples/go/internal/nexid"
)

// Decisions from Nexid Authorization: AuthZEN evaluations, and the caller's entitlements (from the token when the
// tenant delivers them by token, otherwise from the entitlements API). The API calls them with its own
// client-credentials token (scope authz.check). Every failure is a denial: the API fails closed.

var authzToken = &nexid.ClientCredentials{IDKey: "NEXID_API_CLIENT_ID", SecretKey: "NEXID_API_CLIENT_SECRET", Scope: "authz.check"}

// Decision is an AuthZEN 1.0 decision.
type Decision struct {
	Decision bool `json:"decision"`
	Context  struct {
		ID          string `json:"id,omitempty"`
		Error       string `json:"error,omitempty"`
		Obligations []struct {
			ID        string         `json:"id"`
			Arguments map[string]any `json:"arguments,omitempty"`
		} `json:"obligations,omitempty"`
	} `json:"context"`
}

func denied(reason string) Decision {
	var d Decision
	d.Context.Error = reason
	return d
}

// Entitlements of the caller.
type Entitlements struct {
	Source            string         `json:"source"`
	Roles             []string       `json:"roles"`
	Groups            []string       `json:"groups"`
	Permissions       []string       `json:"permissions"`
	DeniedPermissions []string       `json:"deniedPermissions"`
	Attributes        map[string]any `json:"attributes"`
}

// subject is user:{sub} for user tokens, client:{client_id} for client-credentials tokens.
func subject(claims map[string]any) map[string]string {
	client := clientOf(claims)
	if sub, _ := claims["sub"].(string); sub != "" && sub != client {
		return map[string]string{"type": "user", "id": sub}
	}
	return map[string]string{"type": "client", "id": client}
}

func clientOf(claims map[string]any) string {
	if c, _ := claims["client_id"].(string); c != "" {
		return c
	}
	c, _ := claims["azp"].(string)
	return c
}

// evaluate asks one AuthZEN question (POST /access/v1/evaluation).
func evaluate(claims map[string]any, action string, resource map[string]any, context map[string]any) Decision {
	var d Decision
	if !call(http.MethodPost, "/access/v1/evaluation", map[string]any{
		"subject": subject(claims), "action": map[string]string{"name": action}, "resource": resource, "context": orEmpty(context),
	}, &d) {
		return denied("decision point unavailable")
	}
	return d
}

// Item is one question of a batch.
type Item struct {
	Action   string
	Resource map[string]any
}

// evaluateMany asks several questions at once (POST /access/v1/evaluations); any failure denies every item.
func evaluateMany(claims map[string]any, items []Item, context map[string]any) []Decision {
	evaluations := make([]map[string]any, len(items))
	for i, item := range items {
		evaluations[i] = map[string]any{"action": map[string]string{"name": item.Action}, "resource": item.Resource}
	}
	var result struct {
		Evaluations []Decision `json:"evaluations"`
	}
	ok := call(http.MethodPost, "/access/v1/evaluations", map[string]any{
		"subject": subject(claims), "context": orEmpty(context), "evaluations": evaluations,
	}, &result)
	out := make([]Decision, len(items))
	for i := range items {
		if ok && i < len(result.Evaluations) {
			out[i] = result.Evaluations[i]
		} else {
			out[i] = denied("decision point unavailable")
		}
	}
	return out
}

func entitlements(claims map[string]any) Entitlements {
	if claims["authz_mode"] == "token" {
		attributes := map[string]any{}
		switch a := claims["authz_attributes"].(type) {
		case map[string]any:
			attributes = a
		case string:
			_ = json.Unmarshal([]byte(a), &attributes)
		}
		return Entitlements{Source: "token", Roles: list(claims["authz_roles"]), Groups: list(claims["authz_groups"]),
			Permissions: list(claims["authz_permissions"]), DeniedPermissions: list(claims["authz_denied"]), Attributes: attributes}
	}
	s := subject(claims)
	var e Entitlements
	if !call(http.MethodGet, "/v1/decision/entitlements/"+url.PathEscape(s["type"]+":"+s["id"]), nil, &e) {
		return Entitlements{Source: "unavailable", Roles: []string{}, Groups: []string{}, Permissions: []string{}, DeniedPermissions: []string{}, Attributes: map[string]any{}}
	}
	e.Source = "api"
	if e.Attributes == nil {
		e.Attributes = map[string]any{} // {} in JSON even when empty
	}
	return e
}

// hasPermission: granted by a role or group grant that covers the scope, and not denied by a group grant that covers it.
func hasPermission(e Entitlements, permission, scope string) bool {
	wantType, wantAction, _ := strings.Cut(permission, ":")
	matches := func(granted string) bool {
		pattern, at, found := strings.Cut(granted, "@")
		if !found {
			at = "/"
		}
		typ, action, _ := strings.Cut(pattern, ":")
		covers := at == "/" || scope == at || strings.HasPrefix(scope, strings.TrimRight(at, "/")+"/")
		return (typ == "*" || typ == wantType) && (action == "*" || action == wantAction) && covers
	}
	for _, p := range e.Permissions {
		if matches(p) {
			for _, d := range e.DeniedPermissions {
				if matches(d) {
					return false
				}
			}
			return true
		}
	}
	return false
}

func orderResource(o Order) map[string]any {
	return map[string]any{"type": "order", "id": o.ID, "properties": map[string]any{
		"department": o.Department, "amount": o.Amount, "scope": "/org/acme/" + o.Department}}
}

// call sends a request to Nexid with the API's token; false on any failure (logged).
func call(method, path string, body any, out any) bool {
	token, err := authzToken.Token()
	if err != nil {
		log.Printf("Nexid Authorization unavailable: %v", err)
		return false
	}
	status, err := nexid.Do(method, nexid.Issuer()+path, map[string]string{"Authorization": "Bearer " + token}, body, out)
	if status == http.StatusUnauthorized {
		authzToken.Forget() // the cached token was refused (key rotation, revoked client): ask again next time
	}
	if err != nil || status != http.StatusOK {
		log.Printf("Nexid Authorization %s %s: status %d %v", method, path, status, err)
		return false
	}
	return true
}

// list reads a claim that may be a JSON array string, an array or a single value.
func list(value any) []string {
	switch v := value.(type) {
	case nil:
		return []string{}
	case []any:
		out := make([]string, 0, len(v))
		for _, item := range v {
			out = append(out, fmt.Sprint(item))
		}
		return out
	case string:
		if strings.HasPrefix(v, "[") {
			var out []string
			if json.Unmarshal([]byte(v), &out) == nil {
				return out
			}
		}
		return []string{v}
	default:
		return []string{fmt.Sprint(v)}
	}
}

func orEmpty(m map[string]any) map[string]any {
	if m == nil {
		return map[string]any{}
	}
	return m
}
