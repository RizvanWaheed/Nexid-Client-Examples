package com.nexid.examples.cli;

import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

/** A NAS authenticating users against Nexid RADIUS (UDP 1812, PAP, Message-Authenticator, Access-Challenge for MFA). */
final class RadiusExample {
    static int run(Env env, String[] args) throws Exception {
        var host = InetAddress.getByName(env.optional("NEXID_RADIUS_HOST", "127.0.0.1"));
        var port = Integer.parseInt(env.optional("NEXID_RADIUS_PORT", "1812"));
        var secret = env.required("NEXID_RADIUS_SECRET").getBytes(StandardCharsets.UTF_8);

        if (args.length > 0 && args[0].equals("--status")) {
            var status = send(RadiusPacket.request(RadiusPacket.STATUS_SERVER).add(RadiusPacket.NAS_IDENTIFIER, "nexid-examples"), host, port, secret);
            System.out.println("Status-Server → " + name(status.code));
            return status.code == RadiusPacket.ACCESS_ACCEPT ? 0 : 1;
        }

        var login = args.length > 0 ? args[0] : "alice@acme.test";
        var password = args.length > 1 ? args[1] : env.required("EXAMPLE_USER_PASSWORD");
        var request = RadiusPacket.request(RadiusPacket.ACCESS_REQUEST).add(RadiusPacket.USER_NAME, login).add(RadiusPacket.NAS_IDENTIFIER, "nexid-examples");
        request.addPassword(password, secret);
        System.out.println("Access-Request for " + login + " to " + host.getHostAddress() + ":" + port);
        var response = send(request, host, port, secret);

        while (response.code == RadiusPacket.ACCESS_CHALLENGE) {
            System.out.println("Access-Challenge: " + String.join(" ", response.strings(RadiusPacket.REPLY_MESSAGE)));
            var code = env.optional("RADIUS_OTP", null);
            if (code == null) {
                System.out.print("Code: ");
                code = new Scanner(System.in, StandardCharsets.UTF_8).nextLine().strip();
            }
            var next = RadiusPacket.request(RadiusPacket.ACCESS_REQUEST).add(RadiusPacket.USER_NAME, login).add(RadiusPacket.NAS_IDENTIFIER, "nexid-examples");
            next.addPassword(code, secret);
            var state = response.bytes(RadiusPacket.STATE);
            if (state != null) next.add(RadiusPacket.STATE, state);
            response = send(next, host, port, secret);
        }

        System.out.println(name(response.code));
        response.strings(RadiusPacket.REPLY_MESSAGE).forEach(m -> System.out.println("  Reply-Message: " + m));
        response.strings(RadiusPacket.FILTER_ID).forEach(f -> System.out.println("  Filter-Id: " + f));
        response.strings(RadiusPacket.CLASS).forEach(c -> System.out.println("  Class: " + c));
        return response.code == RadiusPacket.ACCESS_ACCEPT ? 0 : 1;
    }

    /** Sends and waits for the matching response, retransmitting the same packet up to 3 times (3 s each). */
    private static RadiusPacket send(RadiusPacket request, InetAddress host, int port, byte[] secret) throws Exception {
        var data = request.encode(secret);
        try (var socket = new DatagramSocket()) {
            socket.setSoTimeout(3000);
            var buffer = new byte[4096];
            for (var attempt = 1; attempt <= 3; attempt++) {
                socket.send(new DatagramPacket(data, data.length, host, port));
                try {
                    while (true) {
                        var received = new DatagramPacket(buffer, buffer.length);
                        socket.receive(received);
                        try {
                            return RadiusPacket.decodeResponse(received.getData(), received.getLength(), request, secret);
                        } catch (IllegalArgumentException e) {
                            if (!"identifier mismatch".equals(e.getMessage())) throw e; // a late answer to an earlier packet
                        }
                    }
                } catch (SocketTimeoutException e) {
                    System.out.println("  no answer from " + host.getHostAddress() + ":" + port + " (attempt " + attempt + "/3)");
                }
            }
        }
        throw new IOException("No answer. Is this address registered as a RADIUS client (NAS) with the same secret?");
    }

    private static String name(int code) {
        return switch (code) {
            case RadiusPacket.ACCESS_ACCEPT -> "Access-Accept";
            case RadiusPacket.ACCESS_REJECT -> "Access-Reject";
            case RadiusPacket.ACCESS_CHALLENGE -> "Access-Challenge";
            default -> "code " + code;
        };
    }

    private RadiusExample() {}
}
