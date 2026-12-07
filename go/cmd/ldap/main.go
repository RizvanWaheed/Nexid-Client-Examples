// Nexid LDAP server (read-only LDAPv3) with github.com/go-ldap/ldap: service bind, paged search, user bind.
//
//	go run ./cmd/ldap [login] [password]
//
// NEXID_LDAP_URL: ldap://localhost:3389 (Aspire), ldap://localhost:389 (Compose), ldaps://… ; LDAP_STARTTLS=true for StartTLS.
package main

import (
	"crypto/tls"
	"encoding/json"
	"fmt"
	"net/url"
	"os"
	"time"

	"github.com/go-ldap/ldap/v3"

	"github.com/nexid/nexid/examples/go/internal/nexid"
)

// connect returns a connection bound as dn; the bind travels inside TLS with ldaps:// or StartTLS.
func connect(address string, startTLS bool, dn, password string) (*ldap.Conn, error) {
	conn, err := ldap.DialURL(address, ldap.DialWithTLSConfig(&tls.Config{MinVersion: tls.VersionTLS12})) // the TLS settings apply to ldaps://
	if err != nil {
		return nil, err
	}
	conn.SetTimeout(10 * time.Second)
	if startTLS {
		u, _ := url.Parse(address)
		if err := conn.StartTLS(&tls.Config{ServerName: u.Hostname(), MinVersion: tls.VersionTLS12}); err != nil {
			conn.Close()
			return nil, fmt.Errorf("StartTLS failed: %w", err)
		}
	}
	if err := conn.Bind(dn, password); err != nil {
		conn.Close()
		return nil, err
	}
	return conn, nil
}

// list searches one level below base, 100 entries per page (RFC 2696 paged results).
func list(conn *ldap.Conn, base, filter string, attributes []string) []*ldap.Entry {
	result, err := conn.SearchWithPaging(ldap.NewSearchRequest(base, ldap.ScopeSingleLevel, ldap.NeverDerefAliases, 0, 0, false,
		filter, attributes, nil), 100)
	if err != nil {
		fail(fmt.Errorf("search failed: %w", err))
	}
	return result.Entries
}

func attributes(e *ldap.Entry) string {
	out := map[string][]string{}
	for _, a := range e.Attributes {
		out[a.Name] = a.Values
	}
	b, _ := json.Marshal(out)
	return string(b)
}

func main() {
	address := nexid.Required("NEXID_LDAP_URL")
	baseDN := nexid.Required("NEXID_LDAP_BASE_DN")
	startTLS := nexid.Optional("LDAP_STARTTLS", "") == "true"
	login, password := "alice@acme.test", ""
	if len(os.Args) > 1 {
		login = os.Args[1]
	}
	if len(os.Args) > 2 {
		password = os.Args[2]
	} else {
		password = nexid.Required("EXAMPLE_USER_PASSWORD")
	}

	serviceDN := nexid.Required("NEXID_LDAP_BIND_DN")
	service, err := connect(address, startTLS, serviceDN, nexid.Required("NEXID_LDAP_BIND_PASSWORD"))
	if err != nil {
		fail(fmt.Errorf("bind as %s refused: %w", serviceDN, err))
	}
	defer service.Close()
	fmt.Printf("Bound as %s to %s\n", serviceDN, address)

	users := list(service, "ou=users,"+baseDN, "(objectClass=inetOrgPerson)",
		[]string{"uid", "cn", "mail", "displayName", "title", "departmentNumber", "memberOf", "nexidRole", "entryUUID"})
	fmt.Printf("\n%d user(s):\n", len(users))
	for _, u := range users {
		fmt.Println(u.DN, attributes(u))
	}
	groups := list(service, "ou=groups,"+baseDN, "(objectClass=groupOfNames)", []string{"cn", "member"})
	fmt.Printf("\n%d group(s):\n", len(groups))
	for _, g := range groups {
		fmt.Println(g.DN, attributes(g))
	}

	// Authenticate a user: find the DN (RFC 4515 escaping), then bind as the user (password + 6-digit code when MFA is required).
	value := ldap.EscapeFilter(login)
	found, err := service.Search(ldap.NewSearchRequest(baseDN, ldap.ScopeWholeSubtree, ldap.NeverDerefAliases, 2, 10, false,
		fmt.Sprintf("(&(objectClass=inetOrgPerson)(|(uid=%s)(mail=%s)))", value, value), []string{"uid"}, nil))
	if err != nil || len(found.Entries) != 1 {
		reason := "not found (is the user assigned to the LDAP application?)"
		if err == nil && len(found.Entries) > 1 {
			reason = "ambiguous"
		}
		fmt.Printf("\n%s: %s\n", login, reason)
		os.Exit(1)
	}
	dn := found.Entries[0].DN
	user, err := connect(address, startTLS, dn, password)
	if err != nil {
		fmt.Printf("\nBind as %s refused: invalid credentials (or MFA required and the code was not appended).\n", dn)
		os.Exit(1)
	}
	user.Close()
	fmt.Printf("\nPassword of %s verified by a bind as %s.\n", login, dn)
}

func fail(err error) {
	fmt.Fprintln(os.Stderr, err)
	os.Exit(1)
}
