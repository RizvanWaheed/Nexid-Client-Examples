package com.nexid.examples.web;

import java.util.Map;
import java.util.TreeMap;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseBody;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.util.HtmlUtils;

@Controller
public class HomeController {

    private final OAuth2AuthorizedClientManager clients;
    private final RestClient api;

    public HomeController(OAuth2AuthorizedClientManager clients, @Value("${nexid.orders-api}") String ordersApi) {
        this.clients = clients;
        this.api = RestClient.builder().baseUrl(ordersApi).build();
    }

    @GetMapping(value = "/", produces = MediaType.TEXT_HTML_VALUE)
    @ResponseBody
    public String home(Authentication auth, CsrfToken csrf) {
        if (auth == null || !(auth.getPrincipal() instanceof OidcUser user)) {
            return page("""
                <h1>Nexid example · Spring Security OIDC login</h1>
                <p>Authorization code + PKCE, confidential client, refresh token, RP-initiated logout.</p>
                <p><a href="/oauth2/authorization/nexid"><button>Sign in with Nexid</button></a></p>""");
        }
        return page(signedIn(user, csrf, null));
    }

    /** Calls the Orders API with the user's access token (refreshed when needed). */
    @PostMapping(value = "/call", produces = MediaType.TEXT_HTML_VALUE)
    @ResponseBody
    public String call(@RequestParam String path, @RequestParam(defaultValue = "GET") String method, Authentication auth,
                       CsrfToken csrf, HttpServletRequest request, HttpServletResponse response) {
        if (!(auth.getPrincipal() instanceof OidcUser user)) return page("Not signed in.");
        if (!path.startsWith("/") || path.contains("//")) return page("Invalid path.");
        var client = clients.authorize(OAuth2AuthorizeRequest.withClientRegistrationId("nexid").principal(auth)
            .attribute(HttpServletRequest.class.getName(), request).attribute(HttpServletResponse.class.getName(), response).build());
        if (client == null) return page("No access token: sign in again.");
        String result;
        try {
            var body = api.method(org.springframework.http.HttpMethod.valueOf(method)).uri(path)
                .headers(h -> h.setBearerAuth(client.getAccessToken().getTokenValue()))
                .retrieve().toEntity(String.class);
            result = method + " " + path + " → " + body.getStatusCode().value() + "\n" + body.getBody();
        } catch (RestClientResponseException e) {
            result = method + " " + path + " → " + e.getStatusCode().value() + "\n" + e.getResponseBodyAsString();
        } catch (Exception e) {
            result = method + " " + path + " → Orders API unreachable: " + e.getMessage();
        }
        return page(signedIn(user, csrf, result));
    }

    private static String signedIn(OidcUser user, CsrfToken csrf, String result) {
        var form = """
            <form method="post" action="/call" style="display:inline">
              <input type="hidden" name="%s" value="%s"><input type="hidden" name="path" value="%s"><input type="hidden" name="method" value="%s">
              <button>%s</button></form>""";
        var hidden = HtmlUtils.htmlEscape(csrf.getParameterName());
        var token = HtmlUtils.htmlEscape(csrf.getToken());
        var buttons = String.join("",
            form.formatted(hidden, token, "/me", "GET", "GET /me"),
            form.formatted(hidden, token, "/orders", "GET", "GET /orders"),
            form.formatted(hidden, token, "/orders/o-1001/approve", "POST", "Approve o-1001"),
            form.formatted(hidden, token, "/orders/o-1002/approve", "POST", "Approve o-1002"),
            form.formatted(hidden, token, "/orders/o-1001/export", "GET", "Export o-1001"));
        return """
            <h1>Signed in as %s</h1>
            <p>%s</p>
            <form method="post" action="/logout"><input type="hidden" name="%s" value="%s"><button>Sign out</button></form>
            %s
            <h3>ID token claims</h3>%s""".formatted(
            HtmlUtils.htmlEscape(String.valueOf(user.getFullName() != null ? user.getFullName() : user.getSubject())),
            buttons, hidden, token,
            result == null ? "" : "<pre>" + HtmlUtils.htmlEscape(result) + "</pre>",
            table(user.getClaims()));
    }

    private static String table(Map<String, Object> claims) {
        var rows = new StringBuilder("<table>");
        new TreeMap<>(claims).forEach((k, v) -> rows.append("<tr><th>").append(HtmlUtils.htmlEscape(k)).append("</th><td>")
            .append(HtmlUtils.htmlEscape(String.valueOf(v))).append("</td></tr>"));
        return rows.append("</table>").toString();
    }

    private static String page(String body) {
        return """
            <!doctype html><html lang="en"><head><meta charset="utf-8"><title>Nexid · Spring example</title>
            <style>body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem}
            th{text-align:left;padding-right:1rem;vertical-align:top}pre{background:#f4f6f8;padding:.8rem;overflow:auto}
            button{margin:0 .3rem .3rem 0}</style></head><body>%s</body></html>""".formatted(body);
    }
}
