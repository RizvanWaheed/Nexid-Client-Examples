package com.nexid.examples.saml;

import java.util.TreeMap;

import org.springframework.http.MediaType;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.saml2.provider.service.authentication.Saml2AuthenticatedPrincipal;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.util.HtmlUtils;

@RestController
public class HomeController {

    @GetMapping(value = "/", produces = MediaType.TEXT_HTML_VALUE)
    public String home(Authentication auth, CsrfToken csrf) {
        if (auth == null || !auth.isAuthenticated() || auth instanceof AnonymousAuthenticationToken) {
            return page("""
                <h1>Nexid example · SAML 2.0 service provider (Spring Security)</h1>
                <p>AuthnRequest by HTTP-Redirect; the signed Response is posted to /login/saml2/sso/nexid.</p>
                <p><a href="/saml2/authenticate/nexid"><button>Sign in with Nexid (SAML)</button></a></p>
                <p><a href="/saml2/metadata">SP metadata</a></p>""");
        }
        var rows = new StringBuilder("<table>");
        rows.append("<tr><th>NameID</th><td>").append(HtmlUtils.htmlEscape(auth.getName())).append("</td></tr>");
        if (auth.getPrincipal() instanceof Saml2AuthenticatedPrincipal principal) {
            rows.append("<tr><th>SessionIndex</th><td>").append(HtmlUtils.htmlEscape(String.valueOf(principal.getSessionIndexes()))).append("</td></tr>");
            new TreeMap<>(principal.getAttributes()).forEach((name, values) -> rows.append("<tr><th>").append(HtmlUtils.htmlEscape(name))
            .append("</th><td>").append(HtmlUtils.htmlEscape(String.valueOf(values))).append("</td></tr>"));
        }
        rows.append("</table>");
        return page("""
            <h1>Signed in with SAML as %s</h1>
            <form method="post" action="/logout"><input type="hidden" name="%s" value="%s"><button>Sign out (local)</button></form>
            <p>NameID, session index and attributes (Basic profile):</p>%s""".formatted(
            HtmlUtils.htmlEscape(auth.getName()), HtmlUtils.htmlEscape(csrf.getParameterName()), HtmlUtils.htmlEscape(csrf.getToken()), rows));
    }

    private static String page(String body) {
        return """
            <!doctype html><html lang="en"><head><meta charset="utf-8"><title>Nexid · Spring SAML example</title>
            <style>body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem}
            th{text-align:left;padding-right:1rem;vertical-align:top}</style></head><body>%s</body></html>""".formatted(body);
    }
}
