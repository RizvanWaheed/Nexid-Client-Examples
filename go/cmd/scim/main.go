// SCIM 2.0 provisioning (joiner → mover → leaver) against {issuer}/scim/v2/{tenant} with the bearer token nxscim_….
//
//	go run ./cmd/scim [--keep]
package main

import (
	"encoding/json"
	"fmt"
	"net/url"
	"os"
	"slices"
	"strings"
	"time"

	"github.com/nexid/nexid/examples/go/internal/nexid"
)

const (
	userSchema       = "urn:ietf:params:scim:schemas:core:2.0:User"
	enterpriseSchema = "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
	groupSchema      = "urn:ietf:params:scim:schemas:core:2.0:Group"
	patchSchema      = "urn:ietf:params:scim:api:messages:2.0:PatchOp"
)

func scim(method, path string, body any, query url.Values) map[string]any {
	target := strings.TrimRight(nexid.Required("NEXID_SCIM_URL"), "/") + "/" + path
	if len(query) > 0 {
		target += "?" + query.Encode()
	}
	headers := map[string]string{"Authorization": "Bearer " + nexid.Required("NEXID_SCIM_TOKEN"), "Accept": "application/scim+json"}
	if body != nil {
		headers["Content-Type"] = "application/scim+json"
	}
	status, raw, err := nexid.DoRaw(method, target, headers, body)
	if err != nil {
		fmt.Fprintf(os.Stderr, "%s %s → %v\n", method, path, err)
		os.Exit(1)
	}
	out := map[string]any{}
	_ = json.Unmarshal(raw, &out)
	if status < 200 || status >= 300 {
		detail := strings.TrimSpace(fmt.Sprintf("%v %v", orEmpty(out["scimType"]), orEmpty(out["detail"])))
		if detail == "" {
			detail = string(raw)
		}
		fmt.Fprintf(os.Stderr, "%s %s → %d: %s\n", method, path, status, detail)
		os.Exit(1)
	}
	return out
}

func patch(operations ...map[string]any) map[string]any {
	return map[string]any{"schemas": []string{patchSchema}, "Operations": operations}
}

func main() {
	userName := "scim.go." + strings.ToLower(nexid.RandomString(4)) + "@acme.test"

	config := scim("GET", "ServiceProviderConfig", nil, nil)
	patchCfg, _ := config["patch"].(map[string]any)
	filterCfg, _ := config["filter"].(map[string]any)
	fmt.Printf("ServiceProviderConfig: patch=%v, filter=%v (max %v)\n", patchCfg["supported"], filterCfg["supported"], filterCfg["maxResults"])

	created := scim("POST", "Users", map[string]any{
		"schemas": []string{userSchema, enterpriseSchema}, "userName": userName, "externalId": fmt.Sprintf("HR-%d", time.Now().Unix()%100000),
		"active": true, "displayName": "Gus Go", "name": map[string]string{"givenName": "Gus", "familyName": "Go"},
		"emails":         []map[string]any{{"value": userName, "type": "work", "primary": true}},
		enterpriseSchema: map[string]string{"department": "sales"},
	}, nil)
	id := fmt.Sprint(created["id"])
	fmt.Printf("Created %s (id %s)\n", userName, id)

	found := scim("GET", "Users", nil, url.Values{"filter": {fmt.Sprintf("userName eq %q", userName)}, "count": {"1"}})
	if resources, _ := found["Resources"].([]any); len(resources) > 0 {
		fmt.Println("Filter userName eq →", resources[0].(map[string]any)["id"])
	}

	scim("PATCH", "Users/"+id, patch(map[string]any{"op": "replace", "path": enterpriseSchema + ":department", "value": "finance"}), nil)
	fmt.Println("Mover: department → finance")

	group := scim("POST", "Groups", map[string]any{"schemas": []string{groupSchema}, "displayName": "scim-go-" + strings.ToLower(nexid.RandomString(3)),
		"members": []map[string]string{{"value": id}}}, nil)
	groupID := fmt.Sprint(group["id"])
	fmt.Printf("Group %v with the user as member\n", group["displayName"])

	scim("PATCH", "Groups/"+groupID, patch(map[string]any{"op": "remove", "path": fmt.Sprintf("members[value eq %q]", id)}), nil)
	scim("PATCH", "Users/"+id, patch(map[string]any{"op": "replace", "value": map[string]bool{"active": false}}), nil)
	fmt.Println("Leaver: active=false (suspended; sessions and grants revoked)")

	if !slices.Contains(os.Args[1:], "--keep") {
		scim("DELETE", "Groups/"+groupID, nil, nil)
		scim("DELETE", "Users/"+id, nil, nil)
		fmt.Println("Deleted the group and deprovisioned the user")
	}
}

func orEmpty(v any) any {
	if v == nil {
		return ""
	}
	return v
}
