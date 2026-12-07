package com.nexid.examples.cli;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/** RADIUS (RFC 2865) packets with Message-Authenticator (RFC 3579 §3.2), as a NAS sends them. */
final class RadiusPacket {
    static final int ACCESS_REQUEST = 1, ACCESS_ACCEPT = 2, ACCESS_REJECT = 3, ACCESS_CHALLENGE = 11, STATUS_SERVER = 12;
    static final int USER_NAME = 1, USER_PASSWORD = 2, FILTER_ID = 11, REPLY_MESSAGE = 18, STATE = 24, CLASS = 25, NAS_IDENTIFIER = 32, MESSAGE_AUTHENTICATOR = 80;
    private static final SecureRandom RANDOM = new SecureRandom();

    record Attribute(int type, byte[] value) {}

    final int code;
    final int identifier;
    final byte[] authenticator;
    final List<Attribute> attributes = new ArrayList<>();

    private RadiusPacket(int code, int identifier, byte[] authenticator) {
        this.code = code; this.identifier = identifier; this.authenticator = authenticator;
    }

    static RadiusPacket request(int code) {
        var authenticator = new byte[16];
        RANDOM.nextBytes(authenticator);
        return new RadiusPacket(code, RANDOM.nextInt(256), authenticator);
    }

    RadiusPacket add(int type, byte[] value) {
        if (value.length > 253) throw new IllegalArgumentException("A RADIUS attribute holds at most 253 bytes.");
        attributes.add(new Attribute(type, value));
        return this;
    }

    RadiusPacket add(int type, String value) { return add(type, value.getBytes(StandardCharsets.UTF_8)); }

    /** User-Password hidden with the shared secret and the request authenticator (RFC 2865 §5.2). */
    RadiusPacket addPassword(String password, byte[] secret) throws GeneralSecurityException {
        var plain = password.getBytes(StandardCharsets.UTF_8);
        if (plain.length > 128) throw new IllegalArgumentException("A PAP password is at most 128 bytes.");
        var padded = Arrays.copyOf(plain, Math.max(16, (plain.length + 15) / 16 * 16));
        var hidden = new byte[padded.length];
        var previous = authenticator;
        for (var offset = 0; offset < padded.length; offset += 16) {
            var md5 = MessageDigest.getInstance("MD5");
            md5.update(secret);
            md5.update(previous);
            var b = md5.digest();
            for (var i = 0; i < 16; i++) hidden[offset + i] = (byte) (padded[offset + i] ^ b[i]);
            previous = Arrays.copyOfRange(hidden, offset, offset + 16);
        }
        return add(USER_PASSWORD, hidden);
    }

    /** Serialises with Message-Authenticator as the first attribute (BlastRADIUS, CVE-2024-3596), signed with HMAC-MD5. */
    byte[] encode(byte[] secret) throws GeneralSecurityException {
        var out = new ByteArrayOutputStream();
        out.write(code); out.write(identifier); out.write(0); out.write(0);
        out.writeBytes(authenticator);
        out.write(MESSAGE_AUTHENTICATOR); out.write(18); out.writeBytes(new byte[16]);
        for (var a : attributes) {
            if (a.type() == MESSAGE_AUTHENTICATOR) continue;
            out.write(a.type()); out.write(a.value().length + 2); out.writeBytes(a.value());
        }
        var data = out.toByteArray();
        if (data.length > 4096) throw new IllegalStateException("RADIUS packets are at most 4096 bytes.");
        data[2] = (byte) (data.length >> 8);
        data[3] = (byte) data.length;
        System.arraycopy(hmac(secret, data), 0, data, 22, 16);
        return data;
    }

    /** Parses a response and verifies its Response Authenticator and Message-Authenticator against the request. */
    static RadiusPacket decodeResponse(byte[] data, int size, RadiusPacket request, byte[] secret) throws GeneralSecurityException {
        if (size < 20) throw new IllegalArgumentException("RADIUS packet too short.");
        var length = ((data[2] & 0xff) << 8) | (data[3] & 0xff);
        if (length < 20 || length > size) throw new IllegalArgumentException("Invalid RADIUS length.");
        if ((data[1] & 0xff) != request.identifier) throw new IllegalArgumentException("identifier mismatch");

        var check = Arrays.copyOf(data, length);
        System.arraycopy(request.authenticator, 0, check, 4, 16);
        var md5 = MessageDigest.getInstance("MD5");
        md5.update(check);
        md5.update(secret);
        if (!MessageDigest.isEqual(md5.digest(), Arrays.copyOfRange(data, 4, 20)))
            throw new SecurityException("Response Authenticator mismatch: wrong shared secret?");

        var response = new RadiusPacket(data[0] & 0xff, data[1] & 0xff, Arrays.copyOfRange(data, 4, 20));
        var macOffset = -1;
        for (var offset = 20; offset + 2 <= length; ) {
            int type = data[offset] & 0xff, len = data[offset + 1] & 0xff;
            if (len < 2 || offset + len > length) throw new IllegalArgumentException("Malformed attribute.");
            if (type == MESSAGE_AUTHENTICATOR) macOffset = offset + 2;
            response.attributes.add(new Attribute(type, Arrays.copyOfRange(data, offset + 2, offset + len)));
            offset += len;
        }
        if (macOffset < 0) throw new SecurityException("Response without Message-Authenticator.");
        var signed = Arrays.copyOf(data, length);
        System.arraycopy(request.authenticator, 0, signed, 4, 16);
        Arrays.fill(signed, macOffset, macOffset + 16, (byte) 0);
        if (!MessageDigest.isEqual(hmac(secret, signed), Arrays.copyOfRange(data, macOffset, macOffset + 16)))
            throw new SecurityException("Message-Authenticator mismatch.");
        return response;
    }

    List<String> strings(int type) {
        return attributes.stream().filter(a -> a.type() == type).map(a -> new String(a.value(), StandardCharsets.UTF_8)).toList();
    }

    byte[] bytes(int type) {
        return attributes.stream().filter(a -> a.type() == type).map(Attribute::value).findFirst().orElse(null);
    }

    private static byte[] hmac(byte[] secret, byte[] data) throws GeneralSecurityException {
        var mac = Mac.getInstance("HmacMD5");
        mac.init(new SecretKeySpec(secret, "HmacMD5"));
        return mac.doFinal(data);
    }
}
