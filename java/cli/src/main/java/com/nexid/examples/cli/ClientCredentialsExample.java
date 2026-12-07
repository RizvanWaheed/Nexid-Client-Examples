package com.nexid.examples.cli;

/** Machine to machine: client credentials ("Examples · Orders worker", subject client:{id}, role order_viewer). */
final class ClientCredentialsExample {
    static void run(Env env) throws Exception {
        var oauth = new OAuth(env);
        var token = new OAuth.CachedToken(oauth, env.required("NEXID_WORKER_CLIENT_ID"), env.required("NEXID_WORKER_CLIENT_SECRET"), null).get();
        System.out.println("Access token claims:\n" + Http.pretty(OAuth.payload(token)));
        // Expected: /me and /orders 200 (role order_viewer); approve 403 (machines hold no approver role)
        call(env, token, "GET", "/me");
        call(env, token, "GET", "/orders");
        call(env, token, "POST", "/orders/o-1001/approve");
    }

    static void call(Env env, String token, String method, String path) {
        try {
            var response = Http.send(method, env.ordersApi() + path, token, null, null);
            System.out.println("\n" + method + " " + path + " → " + response.status() + "\n" + response.body());
        } catch (Exception e) {
            System.out.println("\n" + method + " " + path + " → Orders API not reachable at " + env.ordersApi() + ": " + e.getMessage());
        }
    }

    private ClientCredentialsExample() {}
}
