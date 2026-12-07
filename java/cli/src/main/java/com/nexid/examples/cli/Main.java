package com.nexid.examples.cli;

import java.util.Arrays;

/**
 * Nexid command-line clients in plain Java 21 (java.net.http, javax.naming, Jackson):
 * <pre>
 *   java -jar cli/target/cli.jar client-credentials
 *   java -jar cli/target/cli.jar device
 *   java -jar cli/target/cli.jar ldap   [login] [password]
 *   java -jar cli/target/cli.jar radius [login] [password] | radius --status
 *   java -jar cli/target/cli.jar scim   [--keep]
 *   java -jar cli/target/cli.jar authz
 * </pre>
 */
public final class Main {
    public static void main(String[] args) throws Exception {
        var env = Env.load();
        var rest = args.length > 1 ? Arrays.copyOfRange(args, 1, args.length) : new String[0];
        var command = args.length == 0 ? "" : args[0];
        switch (command) {
            case "client-credentials" -> ClientCredentialsExample.run(env);
            case "device" -> DeviceExample.run(env);
            case "ldap" -> System.exit(LdapExample.run(env, rest));
            case "radius" -> System.exit(RadiusExample.run(env, rest));
            case "scim" -> ScimExample.run(env, rest);
            case "authz" -> AuthzExample.run(env);
            default -> {
                System.err.println("Usage: java -jar cli.jar client-credentials | device | ldap [login] [password] | radius [login] [password] | radius --status | scim [--keep] | authz");
                System.exit(2);
            }
        }
    }

    private Main() {}
}
