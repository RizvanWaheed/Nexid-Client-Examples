// Nexid Authorization from Go with plain HTTP (any AuthZEN 1.0 client works): decisions with authz.check
// ("Examples · Orders API"), management reads with authz.read ("Examples · Authorization admin").
//
//	go run ./cmd/authz
package main

import (
	"fmt"
	"net/http"
	"strconv"
	"strings"

	"github.com/nexid/nexid/examples/go/internal/nexid"
)

var (
	check = &nexid.ClientCredentials{IDKey: "NEXID_API_CLIENT_ID", SecretKey: "NEXID_API_CLIENT_SECRET", Scope: "authz.check"}
	read  = &nexid.ClientCredentials{IDKey: "NEXID_AUTHZ_ADMIN_CLIENT_ID", SecretKey: "NEXID_AUTHZ_ADMIN_CLIENT_SECRET", Scope: "authz.read authz.check"}
)

type decision struct {
	Decision bool `json:"decision"`
	Context  struct {
		Obligations []struct {
			ID string `json:"id"`
		} `json:"obligations"`
	} `json:"context"`
}

// post fails closed: an error is printed and the result stays a denial.
func post(token *nexid.ClientCredentials, path string, body, out any) {
	t, err := token.Token()
	if err != nil {
		fmt.Printf("  %s → %v\n", path, err)
		return
	}
	status, raw, err := nexid.DoRaw(http.MethodPost, nexid.Issuer()+path, map[string]string{"Authorization": "Bearer " + t}, body)
	if err != nil || status != http.StatusOK {
		fmt.Printf("  %s → %d %s %v\n", path, status, raw, err)
		return
	}
	if err := jsonUnmarshal(raw, out); err != nil {
		fmt.Printf("  %s → %v\n", path, err)
	}
}

func orderResource(id, department string, amount int) map[string]any {
	return map[string]any{"type": "order", "id": id, "properties": map[string]any{"department": department, "amount": amount, "scope": "/org/acme/" + department}}
}

func main() {
	users := [][2]string{{"alice", nexid.Required("EXAMPLE_ALICE_ID")}, {"bob", nexid.Required("EXAMPLE_BOB_ID")}, {"carol", nexid.Required("EXAMPLE_CAROL_ID")}}
	type order struct {
		id, department string
		amount         int
	}
	orders := []order{{"o-1001", "finance", 2500}, {"o-1002", "finance", 25000}, {"o-1003", "sales", 800}}
	actions := []string{"read", "approve", "export"}

	fmt.Println("AuthZEN /access/v1/evaluations — one batch per user (read · approve · export on each order)")
	fmt.Println()
	for _, user := range users {
		var evaluations []map[string]any
		for _, o := range orders {
			for _, a := range actions {
				evaluations = append(evaluations, map[string]any{"action": map[string]string{"name": a}, "resource": orderResource(o.id, o.department, o.amount)})
			}
		}
		var result struct {
			Evaluations []decision `json:"evaluations"`
		}
		post(check, "/access/v1/evaluations", map[string]any{"subject": map[string]string{"type": "user", "id": user[1]},
			"context": map[string]string{"ip": "203.0.113.10"}, "evaluations": evaluations}, &result)
		var cells []string
		for i, o := range orders {
			var marks []string
			for j := range actions {
				var r decision
				if k := i*len(actions) + j; k < len(result.Evaluations) {
					r = result.Evaluations[k]
				}
				mark := "✘"
				if r.Decision {
					mark = "✔"
				}
				var ids []string
				for _, ob := range r.Context.Obligations {
					ids = append(ids, ob.ID)
				}
				if len(ids) > 0 {
					mark += "+" + strings.Join(ids, ",")
				}
				marks = append(marks, mark)
			}
			cells = append(cells, o.id+": "+strings.Join(marks, " "))
		}
		fmt.Printf("%-6s %s\n", user[0], strings.Join(cells, "   "))
	}

	revision, _ := strconv.Atoi(nexid.Optional("NEXID_AUTHZ_REBAC_REVISION", "0"))
	var edit decision
	post(check, "/access/v1/evaluation", map[string]any{
		"subject": map[string]string{"type": "user", "id": users[0][1]}, "action": map[string]string{"name": "edit"},
		"resource": map[string]string{"type": "document", "id": "q3-forecast"},
		"options":  map[string]any{"consistency": map[string]any{"mode": "at_least_as_fresh", "atLeastRevision": revision}},
	}, &edit)
	fmt.Printf("\nalice edit document q3-forecast (at least as fresh as revision %d): %s\n", revision, map[bool]string{true: "✔", false: "✘"}[edit.Decision])

	var lookup any
	post(read, "/v1/rebac/lookup-resources", map[string]any{"resourceType": "document", "permission": "view", "subject": "user:" + users[1][1]}, &lookup)
	fmt.Println("\nReBAC lookup-resources — documents bob can view:", nexid.Pretty(lookup))

	var explain any
	post(read, "/v1/decision/explain", map[string]any{"subject": map[string]string{"type": "user", "id": users[0][1]},
		"action": map[string]string{"name": "approve"}, "resource": orderResource("o-1002", "finance", 25000)}, &explain)
	fmt.Println("\nExplain — why may alice not approve o-1002 (25 000)?")
	fmt.Println(nexid.Pretty(explain))
}
