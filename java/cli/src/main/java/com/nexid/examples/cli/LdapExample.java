package com.nexid.examples.cli;

import java.util.Hashtable;

import javax.naming.AuthenticationException;
import javax.naming.Context;
import javax.naming.directory.SearchControls;
import javax.naming.ldap.Control;
import javax.naming.ldap.InitialLdapContext;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.PagedResultsControl;
import javax.naming.ldap.PagedResultsResponseControl;
import javax.naming.ldap.StartTlsRequest;
import javax.naming.ldap.StartTlsResponse;

/**
 * Nexid LDAP server (read-only LDAPv3) with JNDI, no library: service bind, paged search, user bind.
 * NEXID_LDAP_URL: ldap://localhost:3389 (Aspire), ldap://localhost:389 (Compose), ldaps://… ; LDAP_STARTTLS=true for StartTLS.
 */
final class LdapExample {
    static int run(Env env, String[] args) throws Exception {
        var url = env.required("NEXID_LDAP_URL");
        var baseDn = env.required("NEXID_LDAP_BASE_DN");
        var login = args.length > 0 ? args[0] : "alice@acme.test";
        var password = args.length > 1 ? args[1] : env.required("EXAMPLE_USER_PASSWORD");
        var startTls = "true".equals(env.optional("LDAP_STARTTLS", "false"));

        var service = connect(url, env.required("NEXID_LDAP_BIND_DN"), env.required("NEXID_LDAP_BIND_PASSWORD"), startTls);
        try {
            System.out.println("Bound as " + env.required("NEXID_LDAP_BIND_DN") + " to " + url);
            search(service, "ou=users," + baseDn, "(objectClass=inetOrgPerson)",
                "uid", "cn", "mail", "displayName", "title", "departmentNumber", "memberOf", "nexidRole", "entryUUID");
            search(service, "ou=groups," + baseDn, "(objectClass=groupOfNames)", "cn", "member");

            // Authenticate a user: find the DN ({0} is escaped by JNDI, RFC 4515), then bind as the user
            // (password + 6-digit code when the application requires MFA).
            var controls = new SearchControls(SearchControls.SUBTREE_SCOPE, 2, 10_000, new String[] { "uid" }, false, false);
            var found = service.search(baseDn, "(&(objectClass=inetOrgPerson)(|(uid={0})(mail={0})))", new Object[] { login }, controls);
            String dn = null;
            var count = 0;
            while (found.hasMore()) { dn = found.next().getNameInNamespace(); count++; }
            if (count != 1) {
                System.out.println("\n" + login + ": " + (count == 0 ? "not found (is the user assigned to the LDAP application?)" : "ambiguous"));
                return 1;
            }
            try {
                connect(url, dn, password, startTls).close();
                System.out.println("\nPassword of " + login + " verified by a bind as " + dn + ".");
                return 0;
            } catch (AuthenticationException e) {
                System.out.println("\nBind as " + dn + " refused: invalid credentials (or MFA required and the code was not appended).");
                return 1;
            }
        } finally {
            service.close();
        }
    }

    private static LdapContext connect(String url, String dn, String password, boolean startTls) throws Exception {
        var env = new Hashtable<String, Object>();
        env.put(Context.INITIAL_CONTEXT_FACTORY, "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL, url);
        env.put("com.sun.jndi.ldap.connect.timeout", "10000");
        env.put("com.sun.jndi.ldap.read.timeout", "10000");
        env.put("java.naming.ldap.version", "3");
        if (!startTls) {
            env.put(Context.SECURITY_AUTHENTICATION, "simple");
            env.put(Context.SECURITY_PRINCIPAL, dn);
            env.put(Context.SECURITY_CREDENTIALS, password);
            return new InitialLdapContext(env, null);
        }
        // StartTLS first (anonymous), then the simple bind travels inside TLS.
        env.put(Context.SECURITY_AUTHENTICATION, "none");
        var ctx = new InitialLdapContext(env, null);
        var tls = (StartTlsResponse) ctx.extendedOperation(new StartTlsRequest());
        tls.negotiate();
        ctx.addToEnvironment(Context.SECURITY_AUTHENTICATION, "simple");
        ctx.addToEnvironment(Context.SECURITY_PRINCIPAL, dn);
        ctx.addToEnvironment(Context.SECURITY_CREDENTIALS, password);
        ctx.reconnect(null); // binds now
        return ctx;
    }

    /** One-level search with the simple paged results control (RFC 2696). */
    private static void search(LdapContext ctx, String base, String filter, String... attributes) throws Exception {
        var controls = new SearchControls(SearchControls.ONELEVEL_SCOPE, 0, 10_000, attributes, false, false);
        byte[] cookie = null;
        var total = 0;
        System.out.println();
        do {
            ctx.setRequestControls(new Control[] { new PagedResultsControl(100, cookie, Control.CRITICAL) });
            var results = ctx.search(base, filter, controls);
            while (results.hasMore()) {
                var entry = results.next();
                total++;
                System.out.println(entry.getNameInNamespace());
                var all = entry.getAttributes().getAll();
                while (all.hasMore()) System.out.println("  " + all.next());
            }
            cookie = null;
            var response = ctx.getResponseControls();
            if (response != null)
                for (var control : response)
                    if (control instanceof PagedResultsResponseControl paged) cookie = paged.getCookie();
        } while (cookie != null && cookie.length > 0);
        ctx.setRequestControls(null);
        System.out.println(total + " entr" + (total == 1 ? "y" : "ies") + " under " + base);
    }

    private LdapExample() {}

}
