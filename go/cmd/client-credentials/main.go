// Machine to machine: client credentials ("Examples · Orders worker", subject client:{id}, role order_viewer).
//
//	go run ./cmd/client-credentials
package main

import (
	"fmt"
	"os"

	"github.com/nexid/nexid/examples/go/internal/nexid"
)

func main() {
	worker := &nexid.ClientCredentials{IDKey: "NEXID_WORKER_CLIENT_ID", SecretKey: "NEXID_WORKER_CLIENT_SECRET"}
	token, err := worker.Token()
	if err != nil {
		fmt.Fprintln(os.Stderr, "Token request failed:", err)
		os.Exit(1)
	}
	fmt.Println("Access token claims:", nexid.Pretty(nexid.JWTPayload(token)))
	// Expected: /me and /orders 200 (role order_viewer); approve 403 (machines hold no approver role).
	for _, c := range [][2]string{{"GET", "/me"}, {"GET", "/orders"}, {"POST", "/orders/o-1001/approve"}} {
		fmt.Println()
		fmt.Println(nexid.CallAPI(token, c[0], c[1]))
	}
	// A second call within the token's lifetime reuses it: no request to Nexid.
	again, _ := worker.Token()
	fmt.Println("\nToken reused from the cache:", again == token)
}
